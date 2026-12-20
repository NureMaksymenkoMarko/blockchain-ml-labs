const {deploy,roles,saveDeployment,load,network,wait,receipt,settle,toEpoch,forward,PRICE,ethers}=require("./lib.cjs");
const {seed}=require("./seed.cjs");
const {propose}=require("./oracle.cjs");
const storage=require("./storage.cjs");
async function scenario(f){
 const txs=[];const d=await seed(f);txs.push(["deposit",d]);
 const synthetic=Buffer.from("MLPay result: simulated computation; no PII");
 const h=storage.put(synthetic);
 const items=[];for(let i=0;i<5;i++)items.push(await receipt(f,{units:20,maxCharge:40n*PRICE,resultHash:h}));
 let rec=await wait(settle(f,items));txs.push(["settleBatch five receipts;100 units",rec]);
 console.log("Batch settled:",rec.hash,"receipt count:",items.length,"balance:",String(await f.billing.balances(f.client.address)));
 console.log("Volume discount BPS:",String(await f.pricing.discountBps(f.client.address)));
 const {d:proposal,rec:oracleTx}=await propose(f);txs.push(["proposePrice",oracleTx]);
 console.log("Notification: next epoch",String(proposal.d.epoch),"price",String(proposal.d.price));
 if(network.name==="hardhat"||network.name==="localhost"){await toEpoch(proposal.d.epoch);await forward(30*86400);console.log("Time travel: volume and loyalty discount",String(await f.pricing.discountBps(f.client.address)));}
 else {console.log("Sepolia: epoch activates naturally; no artificial time advance. Loyalty requires 30 days.");}
 const before=await f.billing.balances(f.client.address);
 const epoch=await f.pricing.currentEpoch();const discount=await f.pricing.discountBps(f.client.address);
 const fixed=PRICE*(10000n-discount)/10000n;
 rec=await wait(settle(f,[await receipt(f,{resultHash:h})]));txs.push(["settle discounted receipt",rec]);
 const debit=before-await f.billing.balances(f.client.address);
 console.log("Same one unit, fixed tariff vs effective tariff (wei):",String(fixed),String(debit),"epoch",String(epoch),"(not ML policy experiment)");
 console.log("Discounted debit:",rec.hash);
 const existing=await f.billing.receipts(items[0].r.id);console.log("Receipt state:",String(existing.state),"hash verified:",storage.verify(storage.get(h),h));
 const claim=await wait(f.revenue.connect(f.providerA).claim());txs.push(["claim",claim]);console.log("Claim transaction:",claim.hash);
 const gas=txs.reduce((a,[,r])=>a+r.gasUsed,0n);
 console.log("Scenario gas (excludes deployment):",gas.toString(),"transactions:",txs.map(([name,r])=>({name,hash:r.hash,gas:String(r.gasUsed)})));
 return txs;
}
if(require.main===module)(async()=>{const f=network.name==="hardhat"?await deploy(await roles()):await load();if(network.name==="hardhat")await saveDeployment(f);await scenario(f);})().catch(e=>{console.error(e);process.exitCode=1;});
module.exports={scenario};
