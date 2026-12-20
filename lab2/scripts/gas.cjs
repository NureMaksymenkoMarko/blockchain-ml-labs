const fs=require("node:fs");
const {deploy,receipt,decision,submit,settle,register,forward,wait,PRICE,ethers,network}=require("./lib.cjs");
const {scenario}=require("./demo.cjs");
(async()=>{
 const rows=[];const record=async(name,tx)=>{const r=await wait(tx);rows.push({name,gas:Number(r.gasUsed)});return r;};
 const f=await deploy();
 for(const n of ["pricing","revenue","billing"])rows.push({name:"deploy "+n,gas:Number((await f[n].deploymentTransaction().wait()).gasUsed)});
 // Fresh deployment to measure one-time binding and roles separately.
 const p=await ethers.deployContract("DynamicPricing",[f.admin.address,f.oracle.address,f.attestor.address]);await p.waitForDeployment();
 const r=await ethers.deployContract("RevenueDistribution",[f.admin.address,[f.providerA.address,f.providerB.address,f.platform.address],[7000,2000,1000]]);await r.waitForDeployment();
 const b=await ethers.deployContract("UsageBilling",[f.admin.address,await p.getAddress(),await r.getAddress()]);await b.waitForDeployment();
 await record("pricing.bindBilling",p.bindBilling(await b.getAddress()));await record("revenue.bindBilling",r.bindBilling(await b.getAddress()));
 await record("billing.setRelayer",f.billing.setRelayer(f.other.address,true));await record("billing.setSigner",f.billing.setSigner(f.other.address,true));
 await record("billing.pause",f.billing.pause(true));await f.billing.pause(false);
 await record("pricing.pause",f.pricing.pause(true));await f.pricing.pause(false);
 await record("pricing.setOracle",f.pricing.setOracle(f.oracle.address,f.attestor.address));
 await record("revenue.setShares",f.revenue.setShares([f.providerA.address,f.providerB.address,f.platform.address],[7000,2000,1000]));
 await record("billing.deposit",f.billing.connect(f.client).deposit({value:1000n*PRICE}));
 await record("pricing.proposePrice",submit(f,await decision(f)));
 let x=await receipt(f);await record("billing.registerReceipt",register(f,x));await record("billing.settleBatch (registered)",settle(f,[x]));
 x=await receipt(f);const traced=await record("billing.settleBatch (1 new; includes record & allocate)",settle(f,[x]));
 const traces=await network.provider.send("debug_traceTransaction",[traced.hash,{disableMemory:true,disableStorage:true}]);
 const gasCalls=[];const paddr=(await f.pricing.getAddress()).toLowerCase().slice(2);const raddr=(await f.revenue.getAddress()).toLowerCase().slice(2);
 for(let i=0;i<traces.structLogs.length-1;i++){
  const x=traces.structLogs[i];if(!["CALL","STATICCALL"].includes(x.op)||x.depth!==1)continue;
  const target=x.stack[x.stack.length-2].slice(-40).toLowerCase();
  if(target!==paddr&&target!==raddr)continue;
  const first=traces.structLogs[i+1];if(first.depth!==2)continue;let j=i+1;while(j+1<traces.structLogs.length&&traces.structLogs[j+1].depth>1)j++;
  const last=traces.structLogs[j];gasCalls.push({name:target===raddr?"revenue.allocate":x.op==="STATICCALL"?"pricing.quote":"pricing.record",gas:Number(first.gas)-Number(last.gas)+Number(last.gasCost),note:"callee execution gas, excludes CALL overhead and intrinsic gas"});
 }
 let list=[];for(let i=0;i<5;i++)list.push(await receipt(f));await record("billing.settleBatch (5 new)",settle(f,list));
 x=await receipt(f);await register(f,x);await forward(601);await record("billing.expireReceipt",f.billing.expireReceipt(x.r.id));
 await record("revenue.claim",f.revenue.connect(f.providerA).claim());
 await record("billing.requestWithdraw",f.billing.connect(f.client).requestWithdraw(PRICE));await forward(7200);await record("billing.withdraw",f.billing.connect(f.client).withdraw());
 // Fair batch vs independent transactions, same snapshot and identical signed receipts.
 const g=await deploy();await wait(g.billing.connect(g.client).deposit({value:1000n*PRICE}));
 list=[];for(let i=0;i<5;i++)list.push(await receipt(g));const snap=await network.provider.send("evm_snapshot",[]);
 let singles=0;for(const x of list)singles+=Number((await wait(settle(g,[x]))).gasUsed);
 await network.provider.send("evm_revert",[snap]);const batched=Number((await wait(settle(g,list))).gasUsed);
 const wide=await ethers.deployContract("WideCheckpointBench");await wide.waitForDeployment();
 const packed=await ethers.deployContract("PackedCheckpointBench");await packed.waitForDeployment();
 let wideTotal=0,packedTotal=0;for(let i=0;i<10;i++){wideTotal+=Number((await wait(wide.append(i+1,PRICE))).gasUsed);packedTotal+=Number((await wait(packed.append(i+1,PRICE))).gasUsed);}
 const demo=await deploy();const txs=await scenario(demo);const scenarioRows=txs.map(([name,r])=>({name,gas:Number(r.gasUsed),hash:r.hash}));
 const result={rows,internalCalls:gasCalls,optimization:[{name:"5 independent settlements vs one 5-receipt batch",before:singles,after:batched},{name:"10 wide vs packed checkpoint writes (isolated benchmark)",before:wideTotal,after:packedTotal}],scenario:scenarioRows,scenarioTotal:scenarioRows.reduce((s,r)=>s+r.gas,0),note:"pricing.record and revenue.allocate are internal cross-contract effects measured as part of settleBatch; internalCalls separates callee execution gas, not added to scenario total"};
 fs.writeFileSync("evidence/gas.json",JSON.stringify(result,null,2));console.log(JSON.stringify(result,null,2));
})().catch(e=>{console.error(e);process.exitCode=1});
