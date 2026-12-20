require("dotenv").config();
require("@nomicfoundation/hardhat-ethers");
require("@nomicfoundation/hardhat-chai-matchers");
require("@nomicfoundation/hardhat-verify");
require("solidity-coverage");
const {subtask}=require("hardhat/config");
const {TASK_COMPILE_SOLIDITY_GET_SOLC_BUILD}=require("hardhat/builtin-tasks/task-names");
subtask(TASK_COMPILE_SOLIDITY_GET_SOLC_BUILD).setAction(async ({solcVersion},_,runSuper)=>{
  if(solcVersion==="0.8.28") return {compilerPath:require.resolve("solc/soljson.js"),isSolcJs:true,version:solcVersion,longVersion:require("solc").version().split(".Emscripten")[0]};
  return runSuper();
});
const accounts=process.env.SEPOLIA_PRIVATE_KEY?[process.env.SEPOLIA_PRIVATE_KEY]:[];
module.exports={solidity:{version:"0.8.28",settings:{optimizer:{enabled:true,runs:200},viaIR:true,evmVersion:"cancun",outputSelection:{"*":{"*":["storageLayout"]}}}},networks:{hardhat:{},...(process.env.SEPOLIA_RPC_URL?{sepolia:{url:process.env.SEPOLIA_RPC_URL,accounts,chainId:11155111}}:{})},etherscan:{apiKey:process.env.ETHERSCAN_API_KEY||""},mocha:{timeout:120000}};
