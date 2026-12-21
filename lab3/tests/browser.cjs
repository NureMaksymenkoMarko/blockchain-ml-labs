const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs');
(async()=>{
 const dir=path.join(__dirname,'../evidence/browser');fs.mkdirSync(dir,{recursive:true});
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:1440,height:1200},deviceScaleFactor:1});page.on('pageerror',e=>console.error('PAGE',e.message));page.on('console',m=>{if(m.type()==='error')console.error('CONSOLE',m.text())});
 const click=async(id,expected)=>{await page.locator('#'+id).click();if(expected)await page.waitForFunction(([id,s])=>document.getElementById(id).textContent.includes(s),['notice',expected],{timeout:30000});await page.waitForFunction(()=>!document.getElementById('demo').disabled)};
 const shot=async(n)=>{await page.screenshot({path:path.join(dir,n+'.png'),fullPage:true});console.log('PASS browser',n)};
 await page.goto('http://127.0.0.1:8000/');await page.waitForFunction(()=>document.querySelector('#price').textContent!=='—');
 await click('demo','Гаманець підключено');await click('deposit','Депозит підтверджено');await shot('01_deposit');
 await click('settle','Списання підтверджено');await page.waitForFunction(()=>document.querySelector('#discount').textContent==='5.0%');await shot('02_batch');
 await click('replay','Квитанцію вже списано');await shot('03_replay_rejected');
 await page.selectOption('#role','admin');await click('demo','Гаманець підключено');await click('oracle','Нове рішення');await shot('04_model');
 await click('oracle','повтор не записано');await shot('05_oracle_idempotent');
 await click('loadblob','Вхідні дані завантажено');await click('verify');assert.match(await page.locator('#valid').innerText(),/підтверджено/);await shot('06_integrity');
 await click('tamper');assert.match(await page.locator('#valid').innerText(),/підміну/);await shot('07_tamper');
 await click('advance','Локальний час');await click('loyal','Локальний час');await page.selectOption('#role','client');await click('demo','Гаманець підключено');await page.waitForFunction(()=>document.querySelector('#discount').textContent==='10.0%');await page.fill('#units','1');await page.fill('#count','1');await click('settle','Списання підтверджено');await shot('08_loyalty');
 await page.selectOption('#role','provider');await click('demo','Гаманець підключено');await click('claim','Дохід отримано');await shot('09_claim');
 const audit=await (await page.request.get('http://127.0.0.1:8000/api/audit')).json();assert.equal(audit.length,1);
 fs.writeFileSync(path.join(__dirname,'../evidence/browser-audit.json'),JSON.stringify(audit,null,2));
 fs.writeFileSync(path.join(__dirname,'../evidence/browser-txs.txt'),await page.locator('#txs').innerText());
 console.log('E2E success; actual local transactions, one oracle decision');await browser.close()
})().catch(e=>{console.error(e);process.exit(1)})
