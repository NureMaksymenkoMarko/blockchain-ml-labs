const fs=require('node:fs'),path=require('node:path'),{DatabaseSync}=require('node:sqlite');
const E=require('../../lab2/node_modules/ethers');
const root=process.env.LAB3_COPY;if(!root)throw Error('Use isolated copy only (LAB3_COPY)');
const api='http://127.0.0.1:8000/api/';
async function call(route,body){const r=await fetch(api+route,body?{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)}:{});return {status:r.status,data:await r.json()}}
(async()=>{
const {dep}= (await call('config')).data;const p=new E.JsonRpcProvider('http://127.0.0.1:8545');const admin=await p.getSigner(0);
const model=path.join(root,'results/HGB.joblib'), db=new DatabaseSync(path.join(root,'.runtime','service-'+dep.runId+'.sqlite'));
let rows=[];
for(let rep=1;rep<=5;rep++){
 let epoch=String(BigInt((await call('status')).data.epoch)+1n),scenario='peak';
 const body={epoch,scenario,signature:await admin.signMessage('MLPay oracle '+dep.contracts.pricing+' '+epoch+' '+scenario)};
 const before=(await call('audit')).data.length;
 let bad;fs.renameSync(model,model+'.bak');try{bad=await call('oracle',body)}finally{fs.renameSync(model+'.bak',model)}
 const after=(await call('audit')).data.length,good=await call('oracle',body);
 rows.push({rep,name:'model unavailable',status:bad.status,auditBefore:before,auditAfter:after,recoveryStatus:good.status,valid:bad.status!==200&&before===after&&good.status===200});
 const h=good.data.chain.inputHash,blob=db.prepare('SELECT body FROM blobs WHERE hash=?').get(h);
 db.prepare('DELETE FROM blobs WHERE hash=?').run(h);let missing,still;
 try{missing=await call('blob?hash='+h);still=(await call('audit')).data.some(x=>x.inputHash===h)}finally{db.prepare('INSERT INTO blobs VALUES (?,?)').run(h,blob.body)}
 const restored=await call('blob?hash='+h);
 rows.push({rep,name:'missing blob',status:missing.status,auditPreserved:still,recoveryStatus:restored.status,valid:missing.status===404&&still&&restored.data.body===blob.body});
 epoch=String((await call('status')).data.epoch);await call('advance',{days:0,signature:await admin.signMessage('MLPay advance '+dep.contracts.pricing+' '+epoch+' 0')});
 console.log(rep,rows.slice(-2).map(v=>v.valid));
}
db.close();fs.writeFileSync(path.join(__dirname,'../results/failure.json'),JSON.stringify(rows,null,2));if(!rows.every(r=>r.valid))process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1});
