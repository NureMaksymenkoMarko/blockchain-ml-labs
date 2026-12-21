const assert=require('node:assert/strict'),base='http://127.0.0.1:8000';
let n=0;async function req(path,body,status=200){const r=await fetch(base+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});assert.equal(r.status,status,path);return r.json()}
async function test(name,fn){await fn();console.log('PASS',++n,name)}
(async()=>{
let cfg;
await test('configuration and chain',async()=>{cfg=await req('/api/config');assert.equal(cfg.dep.chainId,31337)});
await test('metrics',async()=>assert.ok((await req('/api/metrics')).models.HGB.MAE>0));
await test('empty audit',async()=>assert.deepEqual(await req('/api/audit'),[]));
await test('read status',async()=>assert.equal((await req('/api/status?address='+cfg.dep.client)).balance,'0'));
await test('bad address',async()=>req('/api/status?address=bad',undefined,400));
await test('invalid scenario',async()=>req('/api/oracle',{scenario:'bad'},400));
await test('unauthorized oracle',async()=>{const s=await req('/api/status');return req('/api/oracle',{scenario:'peak',epoch:String(BigInt(s.epoch)+1n),signature:'bad'},403)});
await test('quote invalid units',async()=>req('/api/quote',{client:cfg.dep.client,units:0},400));
let q;await test('signed quote',async()=>{q=await req('/api/quote',{client:cfg.dep.client,units:20});assert.equal(q.r.units,20);assert.ok(q.ss)});
await test('blob and valid integrity',async()=>{const b=await req('/api/blob?hash='+q.r.resultHash);assert.equal((await req('/api/integrity',b)).valid,true)});
await test('tamper rejected',async()=>{const b=await req('/api/blob?hash='+q.r.resultHash);assert.equal((await req('/api/integrity',{...b,body:b.body+'!'})).valid,false)});
await test('invalid settlement',async()=>req('/api/settle',{items:[{...q,cs:'bad'}]},403));
await test('unknown decision',async()=>req('/api/decision?epoch=0',undefined,404));
await test('malformed transaction hash',async()=>req('/api/tx?hash=bad',undefined,400));
await test('unknown path',async()=>req('/api/missing',undefined,404));
console.log(n+' passing');
})().catch(e=>{console.error(e);process.exitCode=1})
