// Run from lab2 via HARDHAT_NETWORK=hardhat node ../lab4/scripts/local-chain.cjs.
const path=require('node:path'),fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const home=path.resolve(__dirname,'../../lab2');process.chdir(home);process.env.HARDHAT_NETWORK='hardhat';
const {ethers,network,deploy,receipt,settle,decision,submit,PRICE,toEpoch,now}=require(path.join(home,'scripts/lib.cjs'));
const out=path.join(__dirname,'../results/chain.json'),rows=[],attacks=[],oracle=[],recovery=[],versions=[];
const modelDir=path.join(__dirname,'../../lab3/results');
const sha=n=>'0x'+crypto.createHash('sha256').update(fs.readFileSync(path.join(modelDir,n+'.joblib'))).digest('hex');
async function measure(group,op,rep,size,fn,extra={}){const t=performance.now();const tx=await fn();const r=await tx.wait();rows.push({group,op,rep,size,ms:performance.now()-t,gas:Number(r.gasUsed),hash:r.hash,...extra});assert.equal(r.status,1);return r}
async function reject(name,rep,fn){let rejected=false,reason='';try{await (await fn()).wait()}catch(e){rejected=true;reason=e.shortMessage||e.message.slice(0,160)}attacks.push({name,rep,rejected,reason});assert.ok(rejected,name)}
async function batch(f,n){const a=[];for(let i=0;i<n;i++)a.push(await receipt(f));return a}
async function main(){
 if(network.name!=='hardhat')throw Error('local only');
 for(let i=1;i<=10;i++){const f=await deploy();await measure('latency','deposit',i,1,()=>f.billing.connect(f.client).deposit({value:100n*PRICE}));const a=await batch(f,1);await measure('latency','settle',i,1,()=>settle(f,a));await measure('latency','claim',i,1,()=>f.revenue.connect(f.providerA).claim())}
 for(const n of [1,5,10,20,50])for(let i=1;i<=5;i++){const f=await deploy();await(await f.billing.connect(f.client).deposit({value:1000n*PRICE})).wait();const a=await batch(f,n);await measure('batch','settle',i,n,()=>settle(f,a))}
 for(const hist of [0,30,100,300])for(let i=1;i<=5;i++){
  const f=await deploy();await(await f.billing.connect(f.client).deposit({value:1000n*PRICE})).wait();
  for(let k=0;k<hist;k+=50)await(await settle(f,await batch(f,Math.min(50,hist-k)))).wait();
  const a=await batch(f,1);await measure('history','settle',i,1,()=>settle(f,a),{history:hist});
 }
 const f=await deploy();await(await f.billing.connect(f.client).deposit({value:1000n*PRICE})).wait();
 for(let i=1;i<=5;i++){
  const a=await receipt(f);await reject('forged client',i,()=>settle(f,[{...a,cs:a.ss}]));
  await reject('forged service',i,()=>settle(f,[{...a,ss:a.cs}]));
  const old=(await now())-10;const expired=await receipt(f,{issuedAt:old,validUntil:old+1,epoch:Math.floor(old/3600)});
  await reject('expired',i,()=>settle(f,[expired]));
  await(await settle(f,[a])).wait();await reject('replay',i,()=>settle(f,[a]));
  await reject('unauthorized relayer',i,()=>settle(f,[a],f.other));
  const d=await decision(f);await reject('unauthorized oracle',i,()=>submit(f,d,f.other));
  const forged=await decision(f,{},f.other);await reject('forged attestor',i,()=>submit(f,forged));
  const big=await decision(f,{price:2n*PRICE});await reject('step over 10%',i,()=>submit(f,big));
 }
 // Two actual model versions on a common deployment, each with actual artifact hash.
 const ml=JSON.parse(fs.readFileSync(path.join(__dirname,'../results/ml.json')));const inputHash=ethers.keccak256(ethers.toUtf8Bytes(JSON.stringify(ml.peak)));
 for(const [name,price] of [['Ridge',PRICE],['HGB',PRICE*11n/10n]]){
  const demand=ml.versions.find(v=>v.name===name).demand;const d=await decision(f,{price,demand,modelVersion:sha(name),inputHash});const rr=await(await submit(f,d)).wait();versions.push({name,demand,inputHash,modelVersion:d.d.modelVersion,epoch:String(d.d.epoch),hash:rr.hash});await toEpoch(d.d.epoch)
 }
 for(let i=0;i<100;i++){
  const old=await f.pricing.priceAt(await f.pricing.currentEpoch());const price=i%2===0?old*105n/100n:old*95n/100n;
  const d=await decision(f,{price,modelVersion:sha('HGB')});await(await submit(f,d)).wait();const accepted=await f.pricing.decisions(d.d.epoch);
  const ok=accepted.price*100n<=old*110n&&accepted.price*100n>=old*90n;
  oracle.push({i,old:String(old),price:String(accepted.price),ok});assert.ok(ok);await toEpoch(d.d.epoch)
 }
 const paid=await f.billing.balances(f.client.address);assert.ok(paid>=0n);
 // Five reconstructions from chain events, independent query, last 30 decisions.
 for(let i=1;i<=5;i++){const all=await f.pricing.queryFilter(f.pricing.filters.PriceUpdated());const target=all.slice(-30);const t=performance.now();const got=await f.pricing.queryFilter(f.pricing.filters.PriceUpdated(),target[0].blockNumber,target.at(-1).blockNumber);recovery.push({rep:i,count:got.length,expected:30,ms:performance.now()-t,match:got.map(x=>x.transactionHash).join()===target.map(x=>x.transactionHash).join()})}
 fs.writeFileSync(out,JSON.stringify({rows,attacks,oracle,recovery,versions,balance:String(paid)},null,2));console.log('chain done',rows.length,attacks.length,oracle.length)
}
main().catch(e=>{console.error(e);process.exitCode=1})
