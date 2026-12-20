const {load,receipt,settle,hash}=require("./lib.cjs");
const storage=require("./storage.cjs");

(async()=>{
    const f=await load();
    const decision=await f.pricing.decisions(499389);
    const original=storage.get(decision.inputHash);
    console.log("Original file:",storage.verify(original,decision.inputHash));
    console.log("Modified file:",storage.verify(Buffer.concat([original,Buffer.from("!")]),decision.inputHash));

    console.log("Volume discount BPS:",String(await f.pricing.discountBps(f.client.address)));

    const resultHash=storage.put(Buffer.from("MLPay result: simulated computation; no PII"));
    const id=hash("sepolia-resume-499389");

    if (!(await f.billing.used(id))) {
        const x=await receipt(f,{id,resultHash});
        const rec=await (await settle(f,[x])).wait(2);
        console.log("Discounted debit:",rec.hash);
        console.log("Receipt state:",String((await f.billing.receipts(id,{blockTag:rec.blockNumber})).state));
    }

    const amount=await f.revenue.claimable(f.providerA.address);
    if(amount>0n){
        const claim=await (await f.revenue.connect(f.providerA).claim()).wait(2);
        console.log("Claim transaction:",claim.hash);
    }
})().catch(e=>{console.error(e);process.exitCode=1;});
