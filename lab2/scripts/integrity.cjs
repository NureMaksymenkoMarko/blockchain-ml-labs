const {deploy,roles,load,network}=require("./lib.cjs");
const {propose}=require("./oracle.cjs");
(async()=>{const f=network.name==="hardhat"?await deploy(await roles()):await load();await propose(f);})().catch(e=>{console.error(e);process.exitCode=1;});
