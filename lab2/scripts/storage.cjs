const fs=require("node:fs");
const path=require("node:path");
const {DatabaseSync}=require("node:sqlite");
const {ethers}=require("hardhat");
const hashBytes=(bytes)=>ethers.keccak256(bytes);
const dbPath=()=>path.join(__dirname,"..","storage","mlpay.sqlite");
function open(){fs.mkdirSync(path.dirname(dbPath()),{recursive:true});const db=new DatabaseSync(dbPath());db.exec("CREATE TABLE IF NOT EXISTS blobs(hash TEXT PRIMARY KEY, body BLOB NOT NULL)");return db;}
function put(bytes){const digest=hashBytes(bytes);const db=open();db.prepare("INSERT OR IGNORE INTO blobs(hash,body) VALUES (?,?)").run(digest,bytes);db.close();return digest;}
function get(hash){const db=open();const row=db.prepare("SELECT body FROM blobs WHERE hash=?").get(hash);db.close();if(!row)throw Error("missing blob");return Buffer.from(row.body);}
function verify(bytes,expected){return hashBytes(bytes)===expected;}
module.exports={put,get,verify,hashBytes};
