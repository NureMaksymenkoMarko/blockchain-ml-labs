const hre=require("hardhat");
const {ethers,network}=hre;
const fs=require("node:fs");
const path=require("node:path");
const PRICE=1000000000000n;
const receiptTypes={Receipt:[
 {name:"id",type:"bytes32"},{name:"client",type:"address"},{name:"epoch",type:"uint64"},
 {name:"units",type:"uint32"},{name:"maxCharge",type:"uint256"},{name:"validUntil",type:"uint64"},
 {name:"issuedAt",type:"uint64"},{name:"signerEpoch",type:"uint64"},{name:"resultHash",type:"bytes32"}
]};
const decisionTypes={Decision:[
 {name:"epoch",type:"uint64"},{name:"price",type:"uint256"},{name:"demand",type:"uint256"},
 {name:"modelVersion",type:"bytes32"},{name:"inputHash",type:"bytes32"},{name:"oracleEpoch",type:"uint64"}
]};
const hash=(x)=>ethers.keccak256(ethers.toUtf8Bytes(x));
const now=async()=>Number((await ethers.provider.getBlock("latest")).timestamp);
const wait=async tx=>(await tx).wait();
const domain=async(contract,name)=>({name,version:"1",chainId:(await ethers.provider.getNetwork()).chainId,verifyingContract:await contract.getAddress()});
async function deploy(signers){
 const [admin,oracle,attestor,relayer,service,client,providerA,providerB,platform,other]=signers||await ethers.getSigners();
 const addresses=await Promise.all([admin,oracle,attestor,relayer,service,client,providerA,providerB,platform,other].map(s=>s.getAddress()));
 const [a,o,t,r,s,c,p1,p2,p3,x]=addresses;
 const pricing=await ethers.deployContract("DynamicPricing",[a,o,t],admin);await pricing.waitForDeployment();
 const revenue=await ethers.deployContract("RevenueDistribution",[a,[p1,p2,p3],[7000,2000,1000]],admin);await revenue.waitForDeployment();
 const billing=await ethers.deployContract("UsageBilling",[a,await pricing.getAddress(),await revenue.getAddress()],admin);await billing.waitForDeployment();
 await wait(pricing.connect(admin).bindBilling(await billing.getAddress()));await wait(revenue.connect(admin).bindBilling(await billing.getAddress()));
 await wait(billing.connect(admin).setRelayer(r,true));await wait(billing.connect(admin).setSigner(s,true));
 return {admin,oracle,attestor,relayer,service,client,providerA,providerB,platform,other,pricing,revenue,billing,addresses};
}
let serial=0;
async function receipt(f,overrides={},clientSigner=f.client,serviceSigner=f.service){
 const issuedAt=await now();
 const r={id:hash("receipt-"+(++serial)),client:await clientSigner.getAddress(),epoch:Math.floor(issuedAt/3600),units:1,maxCharge:2n*PRICE,validUntil:issuedAt+600,issuedAt,signerEpoch:await f.billing.signerEpoch(),resultHash:hash("synthetic result "+serial),...overrides};
 const d=await domain(f.billing,"MLPayBilling");
 return {r,cs:await clientSigner.signTypedData(d,receiptTypes,r),ss:await serviceSigner.signTypedData(d,receiptTypes,r)};
}
async function decision(f,overrides={},signer=f.attestor){
 const d={epoch:(await f.pricing.currentEpoch())+1n,price:PRICE*11n/10n,demand:150,modelVersion:hash("stub-v1"),inputHash:hash("synthetic-input"),oracleEpoch:await f.pricing.oracleEpoch(),...overrides};
 return {d,sig:await signer.signTypedData(await domain(f.pricing,"MLPayPricing"),decisionTypes,d)};
}
const submit=(f,d,signer=f.oracle)=>f.pricing.connect(signer).proposePrice(d.d.epoch,d.d.price,d.d.demand,d.d.modelVersion,d.d.inputHash,d.sig);
const settle=(f,items,signer=f.relayer)=>f.billing.connect(signer).settleBatch(items.map(x=>x.r),items.map(x=>x.cs),items.map(x=>x.ss));
const register=(f,x,signer=f.relayer)=>f.billing.connect(signer).registerReceipt(x.r,x.cs,x.ss);
const forward=async secs=>{await network.provider.send("evm_increaseTime",[secs]);await network.provider.send("evm_mine");};
const toEpoch=async epoch=>{await network.provider.send("evm_setNextBlockTimestamp",[Number(epoch)*3600]);await network.provider.send("evm_mine");};
async function roles(){
 if(network.name!=="sepolia")return ethers.getSigners();
 // One funded deployer supplies all test roles. Independent generated keys are required.
 // Public beneficiary addresses are separate from operational keys.
 const [admin]=await ethers.getSigners();const names=["ORACLE","ATTESTOR","RELAYER","SERVICE","CLIENT","PROVIDER_A","PROVIDER_B","PLATFORM","OTHER"];
 return [admin,...names.map(name=>{const k=process.env[name+"_PRIVATE_KEY"];if(!k)throw new Error("Set "+name+"_PRIVATE_KEY locally");return new ethers.Wallet(k,ethers.provider);})];
}
const deploymentFile=()=>path.join(__dirname,"..","deployments",network.name+".json");
async function saveDeployment(f){
 const result={chainId:String((await ethers.provider.getNetwork()).chainId),network:network.name,roles:f.addresses,contracts:{}};
 for(const name of ["pricing","revenue","billing"]){const c=f[name];const tx=c.deploymentTransaction();const rec=await tx.wait();result.contracts[name]={address:await c.getAddress(),tx:tx.hash,gasUsed:String(rec.gasUsed),block:rec.blockNumber};}
 fs.mkdirSync(path.dirname(deploymentFile()),{recursive:true});fs.writeFileSync(deploymentFile(),JSON.stringify(result,null,2));return result;
}
async function load(){
 const j=JSON.parse(fs.readFileSync(deploymentFile(),"utf8"));
 const [admin,oracle,attestor,relayer,service,client,providerA,providerB,platform,other]=await roles();
 const addresses=await Promise.all([admin,oracle,attestor,relayer,service,client,providerA,providerB,platform,other].map(s=>s.getAddress()));
 if(addresses.some((x,i)=>x.toLowerCase()!==j.roles[i].toLowerCase()))throw new Error("Role key mismatch");
 return {admin,oracle,attestor,relayer,service,client,providerA,providerB,platform,other,addresses,pricing:await ethers.getContractAt("DynamicPricing",j.contracts.pricing.address),revenue:await ethers.getContractAt("RevenueDistribution",j.contracts.revenue.address),billing:await ethers.getContractAt("UsageBilling",j.contracts.billing.address)};
}
module.exports={hre,ethers,network,PRICE,hash,now,wait,domain,deploy,receipt,decision,submit,settle,register,forward,toEpoch,roles,saveDeployment,load,receiptTypes,decisionTypes};
