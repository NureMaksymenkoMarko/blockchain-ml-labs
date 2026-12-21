const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),{spawn}=require('node:child_process'),{DatabaseSync}=require('node:sqlite'),crypto=require('node:crypto');
const ROOT=__dirname,LAB2=path.resolve(ROOT,'../lab2'),RUNTIME=path.join(ROOT,'.runtime');
const E=require(path.join(LAB2,'node_modules/ethers'));
if(fs.existsSync(path.join(RUNTIME,'roles.env')))process.loadEnvFile(path.join(RUNTIME,'roles.env'));
const dep=JSON.parse(fs.readFileSync(path.join(RUNTIME,'deployment.json'))),metrics=JSON.parse(fs.readFileSync(path.join(ROOT,'results/metrics.json')));
const p=new E.JsonRpcProvider('http://127.0.0.1:8545',31337,{staticNetwork:true,cacheTimeout:-1});p.pollingInterval=100;
function abi(n){return require(path.join(LAB2,'artifacts/contracts',n+'.sol',n+'.json')).abi}
const abis={pricing:abi('DynamicPricing'),billing:abi('UsageBilling'),revenue:abi('RevenueDistribution')};
const pricing=new E.Contract(dep.contracts.pricing,abis.pricing,p),billing=new E.Contract(dep.contracts.billing,abis.billing,p),revenue=new E.Contract(dep.contracts.revenue,abis.revenue,p);
const wallets={};for(const n of ['ORACLE','ATTESTOR','RELAYER','SERVICE']){if(!process.env[n+'_PRIVATE_KEY'])throw Error('Missing role environment variable');wallets[n]=new E.Wallet(process.env[n+'_PRIVATE_KEY'],p)}
const db=new DatabaseSync(path.join(RUNTIME,'service-'+(dep.runId||'legacy')+'.sqlite'));db.exec('CREATE TABLE IF NOT EXISTS blobs(hash TEXT PRIMARY KEY, body TEXT); CREATE TABLE IF NOT EXISTS jobs(key TEXT PRIMARY KEY, body TEXT NOT NULL, tx TEXT, state TEXT); CREATE TABLE IF NOT EXISTS log(at TEXT,kind TEXT,detail TEXT)');
const json=x=>JSON.stringify(x,(_,v)=>typeof v==='bigint'?String(v):v);
function log(k,v){db.prepare('INSERT INTO log VALUES (?,?,?)').run(new Date().toISOString(),k,String(v));console.log(k,v)}
function put(body){const h=E.keccak256(E.toUtf8Bytes(body));db.prepare('INSERT OR IGNORE INTO blobs VALUES (?,?)').run(h,body);return h}
const RCPT={Receipt:[{name:'id',type:'bytes32'},{name:'client',type:'address'},{name:'epoch',type:'uint64'},{name:'units',type:'uint32'},{name:'maxCharge',type:'uint256'},{name:'validUntil',type:'uint64'},{name:'issuedAt',type:'uint64'},{name:'signerEpoch',type:'uint64'},{name:'resultHash',type:'bytes32'}]};
const DEC={Decision:[{name:'epoch',type:'uint64'},{name:'price',type:'uint256'},{name:'demand',type:'uint256'},{name:'modelVersion',type:'bytes32'},{name:'inputHash',type:'bytes32'},{name:'oracleEpoch',type:'uint64'}]};
const dom=(kind,contract)=>({name:'MLPay'+kind,version:'1',chainId:31337,verifyingContract:contract});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function retry(fn){let last;for(let i=0;i<3;i++){try{return await fn()}catch(e){last=e;if(e.code==='CALL_EXCEPTION'||e.status)throw e;await sleep(250*2**i)}}throw last}
function error(status,msg){throw Object.assign(Error(msg),{status})}
function verifyRole(address,msg,signature){try{if(E.verifyMessage(msg,signature).toLowerCase()===address.toLowerCase())return}catch{}error(403,'Підпис не належить потрібній ролі')}
function predict(scenario,old){return new Promise((resolve,reject)=>{const c=spawn(process.env.PYTHON||'python3',['ml/infer.py'],{cwd:ROOT,env:{...process.env,OMP_NUM_THREADS:'1',OPENBLAS_NUM_THREADS:'1'}});let out='',err='';c.stdout.on('data',s=>out+=s);c.stderr.on('data',s=>err+=s);c.on('error',reject);c.on('close',code=>{if(code!==0)return reject(Error(err));try{resolve(JSON.parse(out))}catch(e){reject(e)}});c.stdin.end(json({scenario,old}))})}
let serialized=Promise.resolve();function serial(fn){const task=serialized.then(fn,fn);serialized=task.catch(()=>{});return task}
async function audit(){const events=await retry(()=>pricing.queryFilter(pricing.filters.PriceUpdated(),dep.deploymentBlock,'latest'));return events.map(e=>({epoch:String(e.args.epoch),price:String(e.args.price),demand:String(e.args.demand),modelVersion:e.args.modelVersion,inputHash:e.args.inputHash,tx:e.transactionHash,block:e.blockNumber})).reverse()}
const clientAddr=a=>{if(!E.isAddress(a))error(400,'Некоректна адреса');return E.getAddress(a)};
async function oracle(b){
 if(!['peak','normal'].includes(b.scenario))error(400,'Невідомий сценарій');
 const requested=String(b.epoch);
 if(!/^\d+$/.test(requested))error(400,'Некоректна епоха');
 verifyRole(dep.admin,'MLPay oracle '+dep.contracts.pricing+' '+requested+' '+b.scenario,b.signature);
 // Hardhat may have an old latest block after idle time. Synchronize the local chain before selecting an epoch.
 await p.send('evm_mine',[]);
 const epoch=String(await retry(()=>pricing.currentEpoch())+1n);
 if(requested!==epoch)error(409,'Епоха змінилась, оновіть стан');
 const key=dep.contracts.pricing+':'+epoch;
 const row=db.prepare('SELECT * FROM jobs WHERE key=?').get(key);
 const existing=await retry(()=>pricing.decisions(epoch));
 if(existing.price!==0n){const e=(await audit()).find(x=>x.epoch===epoch);return {replayed:true,chain:e,details:row?JSON.parse(row.body):null}}
 let details=row?JSON.parse(row.body):null;
 if(row?.tx){const mined=await retry(()=>p.getTransactionReceipt(row.tx));if(mined&&mined.status===0)error(409,'Попередню транзакцію відхилено; перевірте журнал');if(mined&&mined.status===1){const e=(await audit()).find(x=>x.epoch===epoch);return {replayed:true,chain:e,details}}}
 if(!details){const old=await retry(()=>pricing.priceAt(BigInt(epoch)-1n));details=await predict(b.scenario,old);const raw=json({source_hour:details.source_hour,features:details.features,scenario:details.scenario});details.inputHash=put(raw);db.prepare('INSERT INTO jobs VALUES (?,?,NULL,?)').run(key,json(details),'prepared')}
 const d={epoch,price:details.price,demand:details.demand,modelVersion:details.modelVersion,inputHash:details.inputHash,oracleEpoch:String(await pricing.oracleEpoch())};
 const sig=await wallets.ATTESTOR.signTypedData(dom('Pricing',dep.contracts.pricing),DEC,d);
 // Sign and persist the exact raw transaction before broadcasting. Identical retransmission after failure.
 const c=pricing.connect(wallets.ORACLE);let txhash;
 const pending=db.prepare('SELECT tx,state FROM jobs WHERE key=?').get(key);
 if(pending?.state?.startsWith('raw:')){const raw=pending.state.slice(4);txhash=E.keccak256(raw);try{await retry(()=>p.broadcastTransaction(raw))}catch(e){if(!await p.getTransaction(txhash))throw e}}
 else {
  const tx=await c.proposePrice.populateTransaction(epoch,d.price,d.demand,d.modelVersion,d.inputHash,sig);
  const populated=await wallets.ORACLE.populateTransaction(tx);const raw=await wallets.ORACLE.signTransaction(populated);txhash=E.keccak256(raw);
  db.prepare('UPDATE jobs SET tx=?,state=? WHERE key=?').run(txhash,'raw:'+raw,key);
  try{await retry(()=>p.broadcastTransaction(raw))}catch(e){if(!await p.getTransaction(txhash))throw e}
 }
 const rec=await retry(()=>p.waitForTransaction(txhash,1,15000));if(!rec||rec.status!==1)error(409,'Рішення не підтверджене');
 db.prepare('UPDATE jobs SET state=? WHERE key=?').run('confirmed',key);log('oracle_confirmed',txhash);
 return {chain:(await audit()).find(x=>x.epoch===epoch),details,replayed:false};
}
async function quote(b){const client=clientAddr(b.client),units=Number(b.units);if(!Number.isInteger(units)||units<1||units>100)error(400,'1–100 викликів');
 const block=await p.getBlock('latest');const issuedAt=block.timestamp,epoch=Math.floor(issuedAt/3600),signerEpoch=String(await billing.signerEpoch());
 const price=await pricing.priceAt(epoch);const resultHash=put(json({kind:'demo ML service',units,nonce:crypto.randomUUID(),result:'synthetic response'}));
 const r={id:E.hexlify(crypto.randomBytes(32)),client,epoch,units,maxCharge:String(price*BigInt(units)),validUntil:Math.min(issuedAt+600,(epoch+2)*3600),issuedAt,signerEpoch,resultHash};
 const ss=await wallets.SERVICE.signTypedData(dom('Billing',dep.contracts.billing),RCPT,r);return {r,ss};
}
async function settle(b){if(!Array.isArray(b.items)||b.items.length<1||b.items.length>50)error(400,'Некоректний пакет');
 const items=b.items;for(const x of items){try{if(E.verifyTypedData(dom('Billing',dep.contracts.billing),RCPT,x.r,x.cs).toLowerCase()!==x.r.client.toLowerCase())error(403,'Підпис клієнта недійсний')}catch(e){error(403,'Підпис клієнта недійсний')}}
 if(await billing.used(items[0].r.id))error(409,'Квитанцію вже списано');
 const tx=await billing.connect(wallets.RELAYER).settleBatch(items.map(x=>x.r),items.map(x=>x.cs),items.map(x=>x.ss));const rec=await tx.wait();log('settled',rec.hash);return {tx:rec.hash,block:rec.blockNumber};
}
const endpoints={
 'GET /api/config':async()=>({dep,abis,receiptTypes:RCPT,modelVersion:metrics.model_sha256,local:true}),
 'GET /api/metrics':async()=>({winner:metrics.winner,models:metrics.models,policy:metrics.policy}),
 'GET /api/audit':audit,
 'GET /api/status':async(_,url)=>{const a=clientAddr(url.searchParams.get('address')||dep.client),epoch=await pricing.currentEpoch();const current=await pricing.priceAt(epoch);const next=await pricing.priceAt(epoch+1n);return {address:a,epoch,price:current,next,balance:await billing.balances(a),discount:await pricing.discountBps(a),claimable:await revenue.claimable(a),logs:db.prepare('SELECT * FROM log ORDER BY rowid DESC LIMIT 10').all()}},
 'GET /api/decision':async(_,url)=>{const epoch=url.searchParams.get('epoch');if(!/^\d+$/.test(epoch||''))error(400,'epoch');const row=db.prepare('SELECT body FROM jobs WHERE key=?').get(dep.contracts.pricing+':'+epoch);if(!row)error(404,'Дані не знайдено');return JSON.parse(row.body)},
 'GET /api/blob':async(_,url)=>{const h=url.searchParams.get('hash'),row=db.prepare('SELECT body FROM blobs WHERE hash=?').get(h);if(!row)error(404,'Дані не знайдено');return {hash:h,body:row.body}},
 'POST /api/integrity':async b=>({valid:typeof b.body==='string'&&E.keccak256(E.toUtf8Bytes(b.body))===b.hash}),
 'POST /api/quote':quote,
 'POST /api/settle':b=>serial(()=>settle(b)),
 'POST /api/oracle':b=>serial(()=>oracle(b)),
 'POST /api/advance':b=>serial(async()=>{const e=String(await pricing.currentEpoch());verifyRole(dep.admin,'MLPay advance '+dep.contracts.pricing+' '+e+' '+b.days,b.signature);if(![0,30].includes(b.days))error(400,'Невідомий інтервал');await p.send('evm_setNextBlockTimestamp',[(Number(e)+1)*3600+b.days*86400]);await p.send('evm_mine',[]);log('local_time_simulation',b.days);return {epoch:await pricing.currentEpoch()}}),
 'GET /api/tx':async(_,url)=>{const hash=url.searchParams.get('hash');if(!E.isHexString(hash,32))error(400,'Хеш');const r=await p.getTransactionReceipt(hash);if(!r)error(404,'Транзакцію не знайдено');return {hash:r.hash,status:r.status,block:r.blockNumber,from:r.from,to:r.to,gasUsed:r.gasUsed}}
};
const staticFiles={'/':'index.html','/app.js':'app.js','/style.css':'style.css'};
const server=http.createServer(async(req,res)=>{const url=new URL(req.url,'http://localhost');const send=(status,val)=>{res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(json(val))};try{
 if(req.headers.origin && !['http://127.0.0.1:8000','http://localhost:8000'].includes(req.headers.origin))error(403,'Origin not allowed');
 if(staticFiles[url.pathname]&&req.method==='GET'){const f=staticFiles[url.pathname];res.writeHead(200,{'Content-Type':f.endsWith('.js')?'application/javascript':f.endsWith('.css')?'text/css':'text/html; charset=utf-8'});return res.end(fs.readFileSync(path.join(ROOT,'web',f)))}
 if(url.pathname==='/ethers.js'){res.writeHead(200,{'Content-Type':'application/javascript'});return res.end(fs.readFileSync(path.join(LAB2,'node_modules/ethers/dist/ethers.umd.min.js')))}
 let b={};if(req.method==='POST'){let raw='';for await(const c of req){raw+=c;if(raw.length>100000)error(413,'Request too large')}try{b=JSON.parse(raw)}catch{error(400,'Некоректний JSON')}}
 // Only for browser-based local test wallet. Hardhat RPC is explicitly local and never exposed externally.
 if(url.pathname==='/rpc'&&req.method==='POST'){const r=await fetch('http://127.0.0.1:8545',{method:'POST',headers:{'Content-Type':'application/json'},body:json(b)});res.writeHead(r.status,{'Content-Type':'application/json'});return res.end(await r.text())}
 const fn=endpoints[req.method+' '+url.pathname];if(!fn)error(404,'Не знайдено');send(200,await fn(b,url))
 }catch(e){let decoded;for(const data of [e.data,e.info?.error?.data?.data,e.info?.error?.data]){try{if(typeof data==='string')decoded=pricing.interface.parseError(data)?.name;if(decoded)break}catch{}}
 const msg=decoded==='BadEpoch'?'Епоха змінилась, оновіть стан':e.status?e.message:decoded?('Контракт відхилив операцію: '+decoded):e.shortMessage||'Операцію не виконано: '+e.message.slice(0,300);log('error',msg);send(decoded==='BadEpoch'?409:e.status||400,{error:msg})}});
(async()=>{if((await p.getNetwork()).chainId!==31337n)throw Error('Local network required');if((await pricing.oracle()).toLowerCase()!==wallets.ORACLE.address.toLowerCase())throw Error('Role mismatch');server.listen(8000,'127.0.0.1',()=>console.log('MLPay: http://localhost:8000'))})().catch(e=>{console.error(e.message);process.exitCode=1});
