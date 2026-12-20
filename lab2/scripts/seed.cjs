const {load,deploy,roles,network,wait,PRICE}=require("./lib.cjs");
async function seed(f){const r=await wait(f.billing.connect(f.client).deposit({value:1000n*PRICE}));console.log("Seed: deposit 1000 units",r.hash);return r;}
if(require.main===module)(async()=>{const f=network.name==="hardhat"?await deploy(await roles()):await load();await seed(f);})().catch(e=>{console.error(e);process.exitCode=1;});
module.exports={seed};
