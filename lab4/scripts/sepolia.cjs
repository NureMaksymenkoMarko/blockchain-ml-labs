// Real Sepolia-only measurement; uses already configured lab2 roles. No keys printed.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const home=path.resolve(process.env.MLPAY_LAB2||path.join(__dirname,'../../lab2'));
process.chdir(home);process.env.HARDHAT_NETWORK='sepolia';
const {ethers,network,load,receipt,settle,PRICE}=require(path.join(home,'scripts/lib.cjs'));
const out=path.join(__dirname,'../results/sepolia.json');
const rows=[];function save(){fs.writeFileSync(out,JSON.stringify({network:'sepolia',chainId:11155111,started,rows},null,2))}
const started=new Date().toISOString();
async function main(){
 if(fs.existsSync(out))throw Error('Existing results: archive/rename sepolia.json first; do not overwrite or repeat unintentionally.');
 if((await ethers.provider.getNetwork()).chainId!==11155111n)throw Error('Sepolia only');
 const f=await load();const addresses=[f.client,f.relayer,f.providerA];
 console.log('Public test roles balances:');
 for(const w of addresses)console.log(w.address,ethers.formatEther(await ethers.provider.getBalance(w.address)));
 const fee=await ethers.provider.getFeeData();console.log('Estimated max fee (gwei):',ethers.formatUnits(fee.maxFeePerGas||fee.gasPrice||0n,'gwei'));
 if(process.env.CONFIRM_SEPOLIA_TEST!=='YES'){console.log('Preflight only. Set CONFIRM_SEPOLIA_TEST=YES to execute 30 test transactions.');return}
 // Same operation classes as local; sequential submissions. Deposit covers the subsequent unit charge.
 async function measure(op,rep,fn){
  const row={op,rep,status:'pending',started:new Date().toISOString()};rows.push(row);save();
  const begin=performance.now();const tx=await fn();row.hash=tx.hash;row.submit_ms=performance.now()-begin;save();
  const rec=await tx.wait(1,180000);row.ms=performance.now()-begin;row.status=rec.status;row.gas=String(rec.gasUsed);row.block=rec.blockNumber;save();
  console.log(op,rep,row.ms.toFixed(1)+' ms',row.gas,row.hash);
  if(rec.status!==1)throw Error('reverted');
 }
 for(let i=1;i<=10;i++){
  await measure('deposit',i,()=>f.billing.connect(f.client).deposit({value:3n*PRICE}));
  const item=await receipt(f,{id:ethers.hexlify(crypto.randomBytes(32)),units:1,maxCharge:2n*PRICE});
  await measure('settle',i,()=>settle(f,[item]));
  await measure('claim',i,()=>f.revenue.connect(f.providerA).claim());
 }
 console.log('DONE:',out);
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
