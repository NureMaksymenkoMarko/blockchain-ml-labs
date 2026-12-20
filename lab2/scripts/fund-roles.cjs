const {roles,network,ethers,wait}=require("./lib.cjs");
(async()=>{if(network.name!=="sepolia")throw Error("Only Sepolia");
 const ss=await roles();const [admin]=ss;
 const target=ethers.parseEther(process.env.SEPOLIA_ROLE_TARGET||"0.01");
 if(target<=0n||target>ethers.parseEther("0.1"))throw Error("Test funding cap per role: 0.1 ETH");
 // Oracle, relayer, client, provider A need to submit transactions.
 for(const i of [1,3,5,6]){const address=await ss[i].getAddress();const balance=await ethers.provider.getBalance(address);
  if(balance<target){const rec=await wait(admin.sendTransaction({to:address,value:target-balance}));console.log("Funded test role",address,rec.hash);}
 }
})().catch(e=>{console.error(e);process.exitCode=1});
