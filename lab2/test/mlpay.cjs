const {expect}=require("chai");
const {ethers,PRICE,hash,now,wait,deploy,receipt,decision,submit,settle,register,forward,toEpoch}=require("../scripts/lib.cjs");
describe("MLPay: three-contract integration",function(){
 let f;
 beforeEach(async()=>{f=await deploy();});
 const err=(p,c,e)=>expect(p).to.be.revertedWithCustomError(c,e);
 const fund=async(amount=PRICE*1000n)=>wait(f.billing.connect(f.client).deposit({value:amount}));
 describe("DynamicPricing",()=>{
  it("initial price and epoch",async()=>{expect(await f.pricing.priceAt(0)).eq(PRICE);expect(await f.pricing.currentEpoch()).eq(BigInt(Math.floor((await now())/3600)));});
  it("stores signed model evidence and emits event",async()=>{const d=await decision(f);await expect(submit(f,d)).emit(f.pricing,"PriceUpdated").withArgs(d.d.epoch,d.d.price,d.d.demand,d.d.modelVersion,d.d.inputHash,d.d.oracleEpoch);const a=await f.pricing.decisions(d.d.epoch);expect(a.inputHash).eq(d.d.inputHash);expect(a.modelVersion).eq(d.d.modelVersion);expect(a.demand).eq(150);});
  it("only oracle can propose",async()=>{await err(submit(f,await decision(f),f.other),f.pricing,"Unauthorized");});
  it("rejects forged oracle signature",async()=>{await err(submit(f,await decision(f,{},f.other)),f.pricing,"InvalidSignature");});
  it("rejects malformed oracle signature",async()=>{const d=await decision(f);d.sig="0x11";await err(submit(f,d),f.pricing,"InvalidSignature");});
  it("rejects proposals while paused, resumes",async()=>{await expect(f.pricing.pause(true)).emit(f.pricing,"PricingPaused").withArgs(true);await err(submit(f,await decision(f)),f.pricing,"Paused");await f.pricing.pause(false);await submit(f,await decision(f));});
  it("rejects current epoch",async()=>{await err(submit(f,await decision(f,{epoch:await f.pricing.currentEpoch()})),f.pricing,"BadEpoch");});
  it("rejects distant epoch",async()=>{await err(submit(f,await decision(f,{epoch:(await f.pricing.currentEpoch())+2n})),f.pricing,"BadEpoch");});
  it("rejects duplicate epoch",async()=>{const d=await decision(f);await submit(f,d);await err(submit(f,d),f.pricing,"DuplicateEpoch");});
  it("rejects too low absolute price",async()=>{await err(submit(f,await decision(f,{price:1})),f.pricing,"OutOfRange");});
  it("rejects too high absolute price",async()=>{await err(submit(f,await decision(f,{price:3n*PRICE})),f.pricing,"OutOfRange");});
  it("rejects too high step",async()=>{await err(submit(f,await decision(f,{price:PRICE*111n/100n})),f.pricing,"StepTooLarge");});
  it("rejects too low step",async()=>{await err(submit(f,await decision(f,{price:PRICE*89n/100n})),f.pricing,"StepTooLarge");});
  it("rejects missing model version",async()=>{await err(submit(f,await decision(f,{modelVersion:ethers.ZeroHash})),f.pricing,"BadEvidence");});
  it("rejects missing input hash",async()=>{await err(submit(f,await decision(f,{inputHash:ethers.ZeroHash})),f.pricing,"BadEvidence");});
  it("future checkpoint does not change current price; historical search",async()=>{const d=await decision(f);const e=d.d.epoch;await submit(f,d);expect(await f.pricing.priceAt(e-1n)).eq(PRICE);await toEpoch(e);expect(await f.pricing.priceAt(e)).eq(d.d.price);const n=await decision(f,{price:PRICE});await submit(f,n);await toEpoch(n.d.epoch);expect(await f.pricing.priceAt(e)).eq(d.d.price);expect(await f.pricing.priceAt(n.d.epoch+5n)).eq(PRICE);});
  it("rotate oracle and attestor, old signature invalid",async()=>{const d=await decision(f);await expect(f.pricing.setOracle(f.other.address,f.admin.address)).emit(f.pricing,"OracleChanged");await err(submit(f,d),f.pricing,"Unauthorized");await err(submit(f,d,f.other),f.pricing,"InvalidSignature");await submit(f,await decision(f,{},f.admin),f.other);});
  it("oracle rotation disallows zero and nonadmin",async()=>{await err(f.pricing.setOracle(ethers.ZeroAddress,f.attestor.address),f.pricing,"ZeroAddress");await err(f.pricing.setOracle(f.oracle.address,ethers.ZeroAddress),f.pricing,"ZeroAddress");await err(f.pricing.connect(f.other).setOracle(f.oracle.address,f.attestor.address),f.pricing,"Unauthorized");});
  it("cannot bind twice",async()=>{await err(f.pricing.bindBilling(await f.billing.getAddress()),f.pricing,"AlreadyBound");});
  it("quote rejects zero units and distant epoch",async()=>{await err(f.pricing.quote(f.client.address,0,0),f.pricing,"ZeroUnits");await err(f.pricing.quote(f.client.address,(await f.pricing.currentEpoch())+2n,1),f.pricing,"BadEpoch");});
  it("only billing records usage",async()=>{await err(f.pricing.record(f.client.address,1),f.pricing,"Unauthorized");});
  it("only admin pauses",async()=>{await err(f.pricing.connect(f.other).pause(true),f.pricing,"Unauthorized");});
 });
 describe("RevenueDistribution",()=>{
  it("initial shares",async()=>{expect((await f.revenue.getShares())[1]).deep.eq([7000n,2000n,1000n]);});
  it("rejects allocation from client",async()=>{await err(f.revenue.connect(f.client).allocate({value:PRICE}),f.revenue,"Unauthorized");});
  it("cannot bind twice",async()=>{await err(f.revenue.bindBilling(await f.billing.getAddress()),f.revenue,"AlreadyBound");});
  it("no unearned claims",async()=>{await err(f.revenue.connect(f.other).claim(),f.revenue,"NoClaim");});
  it("rejects nonadmin shares",async()=>{await err(f.revenue.connect(f.other).setShares([f.other.address],[10000]),f.revenue,"Unauthorized");});
  for(const [name,p,b] of [["empty",[],[]],["mismatch",["a"],[5000,5000]],["wrong sum",["a"],[9999]],["zero",["z"],[10000]],["zero share",["a","b"],[10000,0]],["duplicate",["a","a"],[5000,5000]],["too many",Array(11).fill("a"),Array(11).fill(1)]]){
   it("invalid shares: "+name,async()=>{const map={a:f.providerA.address,b:f.providerB.address,z:ethers.ZeroAddress};await err(f.revenue.setShares(p.map(x=>map[x]),b),f.revenue,"InvalidShares");});
  }
  it("allocation, claim, no double claim",async()=>{await fund();await expect(settle(f,[await receipt(f)])).emit(f.revenue,"Allocated").withArgs(PRICE);expect(await f.revenue.claimable(f.providerA.address)).eq(PRICE*7n/10n);await expect(f.revenue.connect(f.providerA).claim()).emit(f.revenue,"Claimed").withArgs(f.providerA.address,PRICE*7n/10n);expect(await f.revenue.claimable(f.providerA.address)).eq(0);await err(f.revenue.connect(f.providerA).claim(),f.revenue,"NoClaim");});
  it("shares update prospective only",async()=>{await fund();await settle(f,[await receipt(f)]);const a=await f.revenue.claimable(f.providerA.address);await expect(f.revenue.setShares([f.providerB.address],[10000])).emit(f.revenue,"SharesChanged");await settle(f,[await receipt(f)]);expect(await f.revenue.claimable(f.providerA.address)).eq(a);expect(await f.revenue.claimable(f.providerB.address)).eq(PRICE*12n/10n);});
 });
 describe("UsageBilling and state machine",()=>{
  it("deposit and event, liabilities",async()=>{await expect(f.billing.connect(f.client).deposit({value:PRICE})).emit(f.billing,"Deposited").withArgs(f.client.address,PRICE);expect(await f.billing.balances(f.client.address)).eq(PRICE);expect(await f.billing.totalBalances()).eq(PRICE);});
  it("zero deposit",async()=>{await err(f.billing.deposit(),f.billing,"ZeroAmount");});
  it("admin pause and resume",async()=>{await expect(f.billing.pause(true)).emit(f.billing,"BillingPaused").withArgs(true);await err(f.billing.deposit({value:PRICE}),f.billing,"Paused");await err(register(f,await receipt(f)),f.billing,"Paused");await err(settle(f,[await receipt(f)]),f.billing,"Paused");await f.billing.pause(false);await fund();});
  it("only admin can manage roles and pause",async()=>{await err(f.billing.connect(f.other).setRelayer(f.other.address,true),f.billing,"Unauthorized");await err(f.billing.connect(f.other).setSigner(f.other.address,true),f.billing,"Unauthorized");await err(f.billing.connect(f.other).pause(true),f.billing,"Unauthorized");});
  it("reject zero role addresses",async()=>{await err(f.billing.setRelayer(ethers.ZeroAddress,true),f.billing,"ZeroAddress");await err(f.billing.setSigner(ethers.ZeroAddress,true),f.billing,"ZeroAddress");});
  it("relayer can be revoked",async()=>{await expect(f.billing.setRelayer(f.relayer.address,false)).emit(f.billing,"RelayerChanged");await err(settle(f,[await receipt(f)]),f.billing,"Unauthorized");});
  it("unauthorized registration and settle",async()=>{const x=await receipt(f);await err(register(f,x,f.other),f.billing,"Unauthorized");await err(settle(f,[x],f.other),f.billing,"Unauthorized");});
  it("register -> settle and events",async()=>{await fund();const x=await receipt(f);await expect(register(f,x)).emit(f.billing,"ReceiptRegistered").withArgs(x.r.id,x.r.client,x.r.resultHash);expect((await f.billing.receipts(x.r.id)).state).eq(1);await expect(settle(f,[x])).emit(f.billing,"Settled").withArgs(x.r.id,x.r.client,PRICE,x.r.epoch);expect((await f.billing.receipts(x.r.id)).state).eq(2);expect(await f.billing.used(x.r.id)).eq(true);expect(await f.billing.balances(x.r.client)).eq(999n*PRICE);});
  it("unregistered receipt can be atomically registered and settled",async()=>{await fund();const x=await receipt(f);expect(await f.billing.used(x.r.id)).eq(false);await expect(settle(f,[x])).emit(f.billing,"ReceiptRegistered").and.emit(f.billing,"Settled");});
  it("rejects repeat registration",async()=>{const x=await receipt(f);await register(f,x);await err(register(f,x),f.billing,"InvalidState");});
  it("rejects forged digest for registered ID",async()=>{await fund();const x=await receipt(f);await register(f,x);const y=await receipt(f,{id:x.r.id});await err(settle(f,[y]),f.billing,"InvalidState");});
  it("rejects settled replay",async()=>{await fund();const x=await receipt(f);await settle(f,[x]);await err(settle(f,[x]),f.billing,"Replay");});
  it("rejects unknown expiry",async()=>{await err(f.billing.expireReceipt(hash("unknown")),f.billing,"InvalidState");});
  it("register -> expired after deadline only",async()=>{const x=await receipt(f);await register(f,x);await err(f.billing.expireReceipt(x.r.id),f.billing,"NotReady");await forward(601);await expect(f.billing.expireReceipt(x.r.id)).emit(f.billing,"ReceiptExpired");expect((await f.billing.receipts(x.r.id)).state).eq(3);await err(settle(f,[x]),f.billing,"Replay");await err(f.billing.expireReceipt(x.r.id),f.billing,"InvalidState");});
  it("rejects settled -> expired",async()=>{await fund();const x=await receipt(f);await settle(f,[x]);await forward(601);await err(f.billing.expireReceipt(x.r.id),f.billing,"InvalidState");});
  it("expired unregistered receipt",async()=>{const x=await receipt(f);await forward(601);await err(settle(f,[x]),f.billing,"Expired");});
  for(const [name,field,value] of [["zero id","id",ethers.ZeroHash],["zero client","client",ethers.ZeroAddress],["zero units","units",0],["zero max","maxCharge",0],["zero hash","resultHash",ethers.ZeroHash]]){
   it("invalid receipt: "+name,async()=>{await err(register(f,await receipt(f,{[field]:value})),f.billing,"InvalidReceipt");});
  }
  it("rejects future issuance",async()=>{const t=await now()+300;await err(register(f,await receipt(f,{issuedAt:t,epoch:Math.floor(t/3600)})),f.billing,"BadEpoch");});
  it("rejects wrong epoch",async()=>{await err(register(f,await receipt(f,{epoch:0})),f.billing,"BadEpoch");});
  it("rejects far deadline",async()=>{await err(register(f,await receipt(f,{validUntil:await now()+8000})),f.billing,"BadEpoch");});
  it("rejects deadline before issue",async()=>{const t=await now();await err(register(f,await receipt(f,{issuedAt:t+2,validUntil:t+1})),f.billing,"BadEpoch");});
  it("rejects malformed client signature",async()=>{const x=await receipt(f);x.cs="0x";await err(register(f,x),f.billing,"InvalidSignature");});
  it("rejects wrong client signer",async()=>{const x=await receipt(f,{client:f.client.address},f.other);await err(register(f,x),f.billing,"InvalidSignature");});
  it("rejects wrong service signer",async()=>{const x=await receipt(f,{},f.client,f.other);await err(register(f,x),f.billing,"InvalidSignature");});
  it("rejects modified signed payload",async()=>{const x=await receipt(f);x.r.units=2;await err(register(f,x),f.billing,"InvalidSignature");});
  it("signer epoch invalidation",async()=>{const x=await receipt(f);await expect(f.billing.setSigner(f.other.address,true)).emit(f.billing,"SignerChanged");await err(register(f,x),f.billing,"InvalidSignature");});
  it("rejects empty, mismatched and >50 batches",async()=>{const x=await receipt(f);await err(settle(f,[]),f.billing,"BadLength");await err(f.billing.connect(f.relayer).settleBatch([x.r],[],[x.ss]),f.billing,"BadLength");await err(f.billing.connect(f.relayer).settleBatch([x.r],[x.cs],[]),f.billing,"BadLength");await err(settle(f,Array(51).fill(x)),f.billing,"BadLength");});
  it("rejects exceeded maxCharge",async()=>{await fund();await err(settle(f,[await receipt(f,{maxCharge:1})]),f.billing,"PriceExceeded");});
  it("rejects insufficient balance",async()=>{await err(settle(f,[await receipt(f)]),f.billing,"InsufficientBalance");});
  it("batch failure rolls back valid first debit",async()=>{await fund();const good=await receipt(f),bad=await receipt(f,{maxCharge:1});await err(settle(f,[good,bad]),f.billing,"PriceExceeded");expect(await f.billing.balances(f.client.address)).eq(1000n*PRICE);expect((await f.billing.receipts(good.r.id)).state).eq(0);expect(await f.revenue.totalClaimable()).eq(0);});
  it("withdraw: zero, excessive, absent, duplicate, early",async()=>{await fund();await err(f.billing.connect(f.client).requestWithdraw(0),f.billing,"ZeroAmount");await err(f.billing.connect(f.client).requestWithdraw(1001n*PRICE),f.billing,"InsufficientBalance");await err(f.billing.connect(f.client).withdraw(),f.billing,"NotReady");await expect(f.billing.connect(f.client).requestWithdraw(PRICE)).emit(f.billing,"WithdrawalRequested");await err(f.billing.connect(f.client).requestWithdraw(PRICE),f.billing,"PendingWithdrawal");await err(f.billing.connect(f.client).withdraw(),f.billing,"NotReady");});
  it("withdraw after delay even paused",async()=>{await fund();await f.billing.connect(f.client).requestWithdraw(PRICE);await f.billing.pause(true);await forward(7200);await expect(f.billing.connect(f.client).withdraw()).emit(f.billing,"Withdrawn").withArgs(f.client.address,PRICE);expect(await f.billing.balances(f.client.address)).eq(999n*PRICE);});
  it("pending withdrawal accepts prior receipt, rejects new issuance",async()=>{await fund();const prior=await receipt(f);await f.billing.connect(f.client).requestWithdraw(1000n*PRICE);await settle(f,[prior]);await forward(3);await err(settle(f,[await receipt(f)]),f.billing,"PendingWithdrawal");await forward(7200);await expect(f.billing.connect(f.client).withdraw()).emit(f.billing,"Withdrawn").withArgs(f.client.address,999n*PRICE);});
  it("zero remaining refund emits zero without reverting",async()=>{await fund(PRICE);const x=await receipt(f);await f.billing.connect(f.client).requestWithdraw(PRICE);await settle(f,[x]);await forward(7200);await expect(f.billing.connect(f.client).withdraw()).emit(f.billing,"Withdrawn").withArgs(f.client.address,0);});
  it("volume and time loyalty discounts, tariff historical",async()=>{await fund();await settle(f,[await receipt(f,{units:100,maxCharge:100n*PRICE})]);expect(await f.pricing.discountBps(f.client.address)).eq(500);await expect(settle(f,[await receipt(f)])).emit(f.billing,"Settled");await forward(30*86400);expect(await f.pricing.discountBps(f.client.address)).eq(1000);expect(await f.pricing.quote(f.client.address,await f.pricing.currentEpoch(),1)).eq(PRICE*9n/10n);});
  it("fuzz deterministic batches preserve three invariants",async()=>{await fund();let seed=13n,paid=0n;for(let i=0;i<16;i++){seed=(seed*1103515245n+12345n)&0x7fffffffn;const units=Number(seed%7n)+1;const x=await receipt(f,{units,maxCharge:10n*PRICE});const charge=await f.pricing.quote(f.client.address,x.r.epoch,units);await settle(f,[x]);paid+=charge;expect(await f.billing.totalBalances()).eq(1000n*PRICE-paid);expect(await ethers.provider.getBalance(await f.billing.getAddress())).gte(await f.billing.totalBalances());expect(await f.revenue.totalClaimable()).eq(paid);expect(await ethers.provider.getBalance(await f.revenue.getAddress())).gte(await f.revenue.totalClaimable());expect(await f.billing.used(x.r.id)).eq(true);}});
 });
});
describe("Boundary and adversarial paths",function(){
 let f; beforeEach(async()=>{f=await deploy();});
 const err=(p,c,e)=>expect(p).to.be.revertedWithCustomError(c,e);
 it("constructor rejects zero roles and invalid dependencies",async()=>{
  const P=await ethers.getContractFactory("DynamicPricing"),R=await ethers.getContractFactory("RevenueDistribution"),B=await ethers.getContractFactory("UsageBilling");
  for(const a of [[ethers.ZeroAddress,f.oracle.address,f.attestor.address],[f.admin.address,ethers.ZeroAddress,f.attestor.address],[f.admin.address,f.oracle.address,ethers.ZeroAddress]])await expect(P.deploy(...a)).revertedWithCustomError(P,"ZeroAddress");
  await expect(R.deploy(ethers.ZeroAddress,[f.providerA.address],[10000])).revertedWithCustomError(R,"ZeroAddress");
  for(const a of [[ethers.ZeroAddress,await f.pricing.getAddress(),await f.revenue.getAddress()],[f.admin.address,f.other.address,await f.revenue.getAddress()],[f.admin.address,await f.pricing.getAddress(),f.other.address]])await expect(B.deploy(...a)).revertedWithCustomError(B,"ZeroAddress");
 });
 it("one-time binding rejects EOA, zero, and unauthorized caller",async()=>{const p=await ethers.deployContract("DynamicPricing",[f.admin.address,f.oracle.address,f.attestor.address]);const r=await ethers.deployContract("RevenueDistribution",[f.admin.address,[f.providerA.address],[10000]]);
  for(const c of [p,r]){await c.waitForDeployment();await err(c.bindBilling(ethers.ZeroAddress),c,"ZeroAddress");await err(c.bindBilling(f.other.address),c,"ZeroAddress");await err(c.connect(f.other).bindBilling(await f.billing.getAddress()),c,"Unauthorized");}
 });
 it("failed client refund rolls back balance and withdrawal",async()=>{const a=await ethers.deployContract("RejectEther");await a.waitForDeployment();await a.fund(await f.billing.getAddress(),{value:PRICE});await a.request(await f.billing.getAddress(),PRICE);await forward(7200);await err(a.refund(await f.billing.getAddress()),f.billing,"TransferFailed");expect(await f.billing.balances(await a.getAddress())).eq(PRICE);expect((await f.billing.withdrawals(await a.getAddress())).amount).eq(PRICE);});
 it("failed provider claim rolls back liabilities and zero allocation rejects",async()=>{const a=await ethers.deployContract("RejectEther");await a.waitForDeployment();const r=await ethers.deployContract("RevenueDistribution",[f.admin.address,[await a.getAddress()],[10000]]);await r.waitForDeployment();await r.bindBilling(await a.getAddress());await err(a.allocateTo(await r.getAddress()),r,"ZeroAmount");await a.allocateTo(await r.getAddress(),{value:PRICE});await err(a.payout(await r.getAddress()),r,"TransferFailed");expect(await r.claimable(await a.getAddress())).eq(PRICE);expect(await r.totalClaimable()).eq(PRICE);});
 it("pricing record zero units rejected from bound billing contract",async()=>{const p=await ethers.deployContract("DynamicPricing",[f.admin.address,f.oracle.address,f.attestor.address]);await p.waitForDeployment();const a=await ethers.deployContract("RejectEther");await a.waitForDeployment();await p.bindBilling(await a.getAddress());await ethers.provider.send("hardhat_impersonateAccount",[await a.getAddress()]);await ethers.provider.send("hardhat_setBalance",[await a.getAddress(),"0x1000000000000000000"]);const s=await ethers.getSigner(await a.getAddress());await err(p.connect(s).record(f.client.address,0),p,"ZeroUnits");await ethers.provider.send("hardhat_stopImpersonatingAccount",[await a.getAddress()]);});
});
