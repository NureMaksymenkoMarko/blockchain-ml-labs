const E=require('../../lab2/node_modules/ethers'),assert=require('node:assert/strict'),fs=require('node:fs'),base='http://127.0.0.1:8000';
const api=async(u,b,s=200)=>{const r=await fetch(base+u,b===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});const d=await r.json();assert.equal(r.status,s,JSON.stringify(d));return d};
(async()=>{
const c=await api('/api/config'),d=c.dep,p=new E.JsonRpcProvider(base+'/rpc',31337,{staticNetwork:true,cacheTimeout:-1});p.pollingInterval=100;
const client=await p.getSigner(d.client),admin=await p.getSigner(d.admin),provider=await p.getSigner(d.provider),billing=new E.Contract(d.contracts.billing,c.abis.billing,client),revenue=new E.Contract(d.contracts.revenue,c.abis.revenue,provider);
const out={deployment:d,txs:[]};const record=(name,hash)=>{out.txs.push({name,hash});console.log(name,hash)};
const tx=await billing.deposit({value:1000n*10n**12n});await tx.wait();record('deposit',tx.hash);
async function batch(units,count){const items=[];for(let i=0;i<count;i++){const q=await api('/api/quote',{client:d.client,units});items.push({...q,cs:await client.signTypedData({name:'MLPayBilling',version:'1',chainId:31337,verifyingContract:d.contracts.billing},c.receiptTypes,q.r)})}const rec=await api('/api/settle',{items});record('settled_batch',rec.tx);return items}
const items=await batch(20,5);const a=await api('/api/status?address='+d.client);assert.equal(a.balance,'900000000000000');assert.equal(a.discount,'500');await api('/api/settle',{items},409);
const scenario='peak',stale=String(BigInt(a.epoch)+1n);
const staleSignature=await admin.signMessage('MLPay oracle '+d.contracts.pricing+' '+stale+' '+scenario);
// Simulate idle chain crossing a wall-clock hour before submission.
await p.send('evm_setNextBlockTimestamp',[Number(stale)*3600]);
const conflict=await api('/api/oracle',{epoch:stale,scenario,signature:staleSignature},409);
assert.match(conflict.error,/Епоха змінилась/);assert.equal((await api('/api/audit')).length,0);
console.log('PASS: stale epoch rejected, no decision duplicated');
const current=await api('/api/status');
const epoch=String(BigInt(current.epoch)+1n),signature=await admin.signMessage('MLPay oracle '+d.contracts.pricing+' '+epoch+' '+scenario);
const first=await api('/api/oracle',{epoch,scenario,signature});record('oracle',first.chain.tx);assert.equal(first.chain.modelVersion,c.modelVersion);assert.equal(first.chain.price,'1100000000000');out.decision=first;
const twice=await api('/api/oracle',{epoch,scenario,signature});assert.equal(twice.replayed,true);assert.equal(twice.chain.tx,first.chain.tx);assert.equal((await api('/api/audit')).length,1);
const blob=await api('/api/blob?hash='+first.chain.inputHash);assert.equal((await api('/api/integrity',blob)).valid,true);assert.equal((await api('/api/integrity',{...blob,body:blob.body+'!'})).valid,false);
for(const days of [0,30]){const s=await api('/api/status');const sig=await admin.signMessage('MLPay advance '+d.contracts.pricing+' '+s.epoch+' '+days);await api('/api/advance',{days,signature:sig})}
const s=await api('/api/status?address='+d.client);assert.equal(s.discount,'1000');assert.equal(s.price,'1100000000000');await batch(1,1);
const after=await api('/api/status?address='+d.client);assert.equal(BigInt(s.balance)-BigInt(after.balance),990000000000n);const claim=await revenue.claim();await claim.wait();record('claim',claim.hash);assert.equal((await api('/api/status?address='+d.provider)).claimable,'0');
for(const t of out.txs){const r=await api('/api/tx?hash='+t.hash);assert.equal(r.status,1);t.block=r.block;t.gasUsed=r.gasUsed}
out.final=after;fs.writeFileSync(require('node:path').join(__dirname,'../evidence/integration-regression.json'),JSON.stringify(out,null,2));console.log('PASS: deposit, 5 receipts, replay reject, oracle signature/version, idempotency, integrity, tariff activation, 30d loyalty, claim');
})().catch(e=>{console.error(e);process.exitCode=1})
