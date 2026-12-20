const fs=require("node:fs");const {Wallet}=require("ethers");
const names=["ORACLE","ATTESTOR","RELAYER","SERVICE","CLIENT","PROVIDER_A","PROVIDER_B","PLATFORM","OTHER"];
const file=".env";let text=fs.existsSync(file)?fs.readFileSync(file,"utf8"):"";
for(const n of names){const name=n+"_PRIVATE_KEY";if(!new RegExp("^"+name+"=.+","m").test(text)){const w=Wallet.createRandom();text+="\n"+name+"="+w.privateKey+"\n";console.log(n,w.address);}}
fs.writeFileSync(file,text,{mode:0o600});console.log("Local .env updated: never commit or share its contents.");
