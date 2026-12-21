const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{spawn}=require('node:child_process'),{DatabaseSync}=require('node:sqlite'),http=require('node:http');
const E=require('../../lab2/node_modules/ethers');const root=path.join(__dirname,'..'),base='http://127.0.0.1:8000';
const api=async(u,b,origin=base)=>{const t=performance.now(),r=await fetch(origin+u,b===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});const data=await r.json();if(!r.ok)throw Error(r.status+' '+data.error);return data};
const duration=async(fn)=>{const t=performance.now();const data=await fn();return {ms:performance.now()-t,data}};
function infer(old){return new Promise((resolve,reject)=>{const child=spawn(process.env.PYTHON||'python3',['ml/infer.py'],{cwd:path.join(root,'../lab3'),env:{...process.env,OPENBLAS_NUM_THREADS:'1',OMP_NUM_THREADS:'1'}});let o='',e='';child.stdout.on('data',s=>o+=s);child.stderr.on('data',s=>e+=s);child.on('error',reject);child.on('close',c=>c?reject(Error(e)):resolve(JSON.parse(o)));child.stdin.end(JSON.stringify({scenario:'peak',old}))})}
function central(){
 const db=new DatabaseSync(':memory:');db.exec('CREATE TABLE account(balance INTEGER, units INTEGER, revenue INTEGER, price INTEGER); CREATE TABLE audit(id INTEGER PRIMARY KEY,hash TEXT,price INTEGER);');
 const state=()=>db.prepare('SELECT * FROM account').get();
 const server=http.createServer(async(req,res)=>{try{let s='';for await(const x of req)s+=x;let b=JSON.parse(s||'{}'),r;
 if(req.url==='/deposit'){db.exec('DELETE FROM account');db.prepare('INSERT INTO account VALUES (?,?,?,?)').run(b.balance,0,0,b.price);r=state()}
 else if(req.url==='/quote'){r={units:b.units,price:state().price}}
 else if(req.url==='/settle'){db.exec('BEGIN');try{const a=state(),u=b.units,charge=u*a.price;assert.ok(a.balance>=charge);db.prepare('UPDATE account SET balance=balance-?,units=units+?,revenue=revenue+?').run(charge,u,Math.floor(charge*.7));db.exec('COMMIT');r=state()}catch(e){db.exec('ROLLBACK');throw e}}
 else if(req.url==='/oracle'){const a=state(),out=await infer(String(a.price));assert.ok(Number(out.price)*100<=a.price*110&&Number(out.price)*100>=a.price*90);db.prepare('INSERT INTO audit(hash,price) VALUES (?,?)').run(out.modelVersion,Number(out.price));db.prepare('UPDATE account SET price=?').run(Number(out.price));r=out}
 else if(req.url==='/claim'){const a=state();db.exec('UPDATE account SET revenue=0');r={amount:a.revenue}}
 else throw Error('unknown');res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify(r));
 }catch(e){res.writeHead(400,{'Content-Type':'application/json'});res.end(JSON.stringify({error:e.message}))}});
 return {db,server};
}
(async()=>{
 const c=await api('/api/config'),d=c.dep,p=new E.JsonRpcProvider(base+'/rpc',31337,{staticNetwork:true,cacheTimeout:-1});p.pollingInterval=100;
 const user=await p.getSigner(d.client),admin=await p.getSigner(d.admin),provider=await p.getSigner(d.provider);
 const billing=new E.Contract(d.contracts.billing,c.abis.billing,user),revenue=new E.Contract(d.contracts.revenue,c.abis.revenue,provider);
 const addresses=Array.from({length:150},(_,i)=>E.getAddress('0x'+(10000+i).toString(16).padStart(40,'0')));
 const loads=[],seq=[],parts=[],centralParts=[],mutations=[];
 for(let i=0;i<100;i++)seq.push((await duration(()=>api('/api/quote',{client:addresses[i],units:1}))).ms);
 for(const n of [10,50,100,150])for(let rep=1;rep<=5;rep++){
  const t=performance.now(),r=await Promise.all(addresses.slice(0,n).map(async client=>{const a=performance.now();try{await api('/api/quote',{client,units:1});return {ok:true,ms:performance.now()-a}}catch(e){return {ok:false,ms:performance.now()-a,error:e.message}}}));
  loads.push({n,rep,elapsed_ms:performance.now()-t,requests:r});
 }
 const cen=central();await new Promise(r=>cen.server.listen(8001,'127.0.0.1',r));const b='http://127.0.0.1:8001';
 try{
 for(let i=1;i<=5;i++){
  const s=await api('/api/status?address='+d.client);const price=Number(s.price);const rec={rep:i};
  rec.deposit=(await duration(async()=>{const tx=await billing.deposit({value:1000n*10n**12n});return tx.wait()})).ms;
  const q=(await duration(async()=>{let items=[];for(let j=0;j<5;j++){const v=await api('/api/quote',{client:d.client,units:20});items.push({...v,cs:await user.signTypedData({name:'MLPayBilling',version:'1',chainId:31337,verifyingContract:d.contracts.billing},c.receiptTypes,v.r)})}return items}));rec.quote=q.ms;
  rec.settle=(await duration(()=>api('/api/settle',{items:q.data}))).ms;
  const state=await api('/api/status');const epoch=String(BigInt(state.epoch)+1n);const sig=await admin.signMessage('MLPay oracle '+d.contracts.pricing+' '+epoch+' peak');
  const oracle=(await duration(()=>api('/api/oracle',{scenario:'peak',epoch,signature:sig})));rec.oracle=oracle.ms;rec.infer_only=(await duration(()=>infer(String(price)))).ms;
  rec.claim=(await duration(async()=>{const tx=await revenue.claim();return tx.wait()})).ms;parts.push(rec);
  const local={rep:i};
  local.deposit=(await duration(()=>api('/deposit',{balance:1000*10**12,price},b))).ms;
  local.quote=(await duration(async()=>{for(let j=0;j<5;j++)await api('/quote',{units:20},b)})).ms;
  local.settle=(await duration(()=>api('/settle',{units:100},b))).ms;
  local.oracle=(await duration(()=>api('/oracle',{},b))).ms;
  local.claim=(await duration(()=>api('/claim',{},b))).ms;centralParts.push(local);
  const last=cen.db.prepare('SELECT * FROM audit ORDER BY id DESC LIMIT 1').get();cen.db.prepare('UPDATE audit SET price=price+1 WHERE id=?').run(last.id);
  mutations.push({rep:i,central_changed:cen.db.prepare('SELECT price FROM audit WHERE id=?').get(last.id).price!==last.price,chain_price_unchanged:(await api('/api/audit'))[0].price===oracle.data.chain.price});
  const latest=await api('/api/status');const sig2=await admin.signMessage('MLPay advance '+d.contracts.pricing+' '+latest.epoch+' 0');await api('/api/advance',{days:0,signature:sig2});
 }
 }finally{cen.server.close();cen.db.close()}
 fs.writeFileSync(path.join(root,'results/api.json'),JSON.stringify({seq,loads,parts,centralParts,mutations},null,2));console.log('API completed',seq.length,loads.length,parts.length)
})().catch(e=>{console.error(e);process.exitCode=1})
