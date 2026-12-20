const {deploy,roles,saveDeployment,network}=require("./lib.cjs");
(async()=>{const f=await deploy(await roles());const d=await saveDeployment(f);console.log(JSON.stringify(d,null,2));console.log("Deployment network:",network.name);})().catch(e=>{console.error(e);process.exitCode=1;});
