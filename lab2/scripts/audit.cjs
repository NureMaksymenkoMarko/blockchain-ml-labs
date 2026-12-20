const {spawnSync}=require("node:child_process");
const fs=require("node:fs");
const args=[".","--compile-force-framework","hardhat","--hardhat-ignore-compile","--filter-paths","node_modules|contracts/bench|contracts/test","--json","evidence/slither.json"];
if(fs.existsSync("evidence/slither.json"))fs.unlinkSync("evidence/slither.json");
const proc=spawnSync("slither",args,{encoding:"utf8",shell:process.platform==="win32"});
const out=(proc.stdout||"")+(proc.stderr||"");
console.log(out);fs.writeFileSync("evidence/slither.txt",out);
if(proc.error||!fs.existsSync("evidence/slither.json")){console.error("Slither not installed or execution failed",proc.error);process.exitCode=2;}
else {const r=JSON.parse(fs.readFileSync("evidence/slither.json"));if(!r.success){console.error(r.error);process.exitCode=2;}else console.log("Review all detector results:",r.results.detectors?.length||0);}
