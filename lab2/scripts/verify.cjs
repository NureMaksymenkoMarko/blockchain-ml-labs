const {hre,load,network}=require("./lib.cjs");
(async()=>{if(network.name!=="sepolia")throw Error("Use --network sepolia");const f=await load();const [a,o,t,,,,p1,p2,p3]=f.addresses;
 for(const [instance,args] of [[f.pricing,[a,o,t]],[f.revenue,[a,[p1,p2,p3],[7000,2000,1000]]],[f.billing,[a,await f.pricing.getAddress(),await f.revenue.getAddress()]]]){
  try{await hre.run("verify:verify",{address:await instance.getAddress(),constructorArguments:args});}
  catch(e){if(!String(e.message).toLowerCase().includes("already verified"))throw e;}
 }
})().catch(e=>{console.error(e);process.exitCode=1});
