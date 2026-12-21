const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),{spawn,spawnSync}=require('node:child_process');
const root=__dirname,lab2=path.resolve(root,'../lab2'),runtime=path.join(root,'.runtime');
const E=require(path.join(lab2,'node_modules/ethers'));
const py=process.env.PYTHON||'python3';
function cmd(file,args,cwd){const r=spawnSync(file,args,{cwd,stdio:'inherit',env:{...process.env,OPENBLAS_NUM_THREADS:'1',OMP_NUM_THREADS:'1'}});if(r.status!==0)throw Error(file+' failed')}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function main(){
 fs.mkdirSync(runtime,{recursive:true,mode:0o700});
 if(!fs.existsSync(path.join(root,'results/metrics.json')))cmd(py,['ml/train.py'],root);
 cmd(process.execPath,[path.join(lab2,'node_modules/hardhat/internal/cli/cli.js'),'compile'],lab2);
 const node=spawn(process.execPath,[path.join(lab2,'node_modules/hardhat/internal/cli/cli.js'),'node','--hostname','127.0.0.1'],{cwd:lab2,stdio:['ignore','ignore','inherit']});
 let server;const stop=()=>{server?.kill();node.kill()};process.on('SIGINT',stop);process.on('SIGTERM',stop);
 try{
 const provider=new E.JsonRpcProvider('http://127.0.0.1:8545',31337,{staticNetwork:true,cacheTimeout:-1});provider.pollingInterval=100;
 for(let i=0;i<80;i++){try{await provider.getBlockNumber();break}catch(e){if(i===79)throw e;await sleep(250)}}
 if(node.exitCode!==null)throw Error('Hardhat node exited; close any other service on port 8545');
 const accounts=await provider.send('eth_accounts',[]);const admin=await provider.getSigner(0);
 const keys={};const wallets={};
 for(const name of ['ORACLE','ATTESTOR','RELAYER','SERVICE']){
  const w=E.Wallet.createRandom().connect(provider);keys[name+'_PRIVATE_KEY']=w.privateKey;wallets[name]=w;await (await admin.sendTransaction({to:w.address,value:E.parseEther('.1')})).wait()
 }
 function artifact(n){return require(path.join(lab2,'artifacts/contracts',n+'.sol',n+'.json'))}
 async function deploy(n,args){const a=artifact(n);const c=await new E.ContractFactory(a.abi,a.bytecode,admin).deploy(...args);await c.waitForDeployment();return c}
 const pricing=await deploy('DynamicPricing',[accounts[0],wallets.ORACLE.address,wallets.ATTESTOR.address]);
 const revenue=await deploy('RevenueDistribution',[accounts[0],[accounts[6],accounts[7],accounts[8]],[7000,2000,1000]]);
 const billing=await deploy('UsageBilling',[accounts[0],await pricing.getAddress(),await revenue.getAddress()]);
 for(const tx of [await pricing.bindBilling(await billing.getAddress()),await revenue.bindBilling(await billing.getAddress()),await billing.setRelayer(wallets.RELAYER.address,true),await billing.setSigner(wallets.SERVICE.address,true)])await tx.wait();
 const deployment={runId:crypto.randomUUID(),chainId:31337,admin:accounts[0],client:accounts[5],provider:accounts[6],contracts:{pricing:await pricing.getAddress(),revenue:await revenue.getAddress(),billing:await billing.getAddress()},deploymentBlock:await provider.getBlockNumber()};
 fs.writeFileSync(path.join(runtime,'deployment.json'),JSON.stringify(deployment,null,2));
 fs.writeFileSync(path.join(runtime,'roles.env'),Object.entries(keys).map(([k,v])=>k+'='+v).join('\n'),{mode:0o600});
 server=spawn(process.execPath,[path.join(root,'server.cjs')],{cwd:root,env:{...process.env,...keys,PYTHON:py},stdio:'inherit'});
 server.on('exit',()=>node.kill());node.on('exit',()=>server?.kill());
 }catch(e){stop();throw e}
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
