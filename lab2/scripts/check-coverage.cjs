const fs=require("node:fs");const c=JSON.parse(fs.readFileSync("coverage.json"));
let line=[0,0],branch=[0,0];for(const x of Object.values(c)){const lines={};for(const [key,v] of Object.entries(x.s)){const loc=x.statementMap[key].start.line;lines[loc]=Math.max(lines[loc]||0,v);}for(const v of Object.values(lines)){line[1]++;if(v>0)line[0]++;}for(const v of Object.values(x.b).flat()){branch[1]++;if(v>0)branch[0]++;}}
console.log("Lines",line,"branches",branch);
if(line[0]/line[1]<.85||branch[0]/branch[1]<.85)process.exitCode=1;
