"""Read-only, same-origin HTML explorer for the local blockchain demo."""

from fastapi.responses import HTMLResponse


EXPLORER_HTML = r'''<!doctype html>
<html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Blockchain PZ1 · Оглядач блоків</title>
<style>
:root{color-scheme:dark;font:16px system-ui,Arial,sans-serif;background:#0d1423;color:#f1f5ff}
*{box-sizing:border-box}body{max-width:1080px;margin:auto;padding:32px 22px}h1{font-size:2rem;margin:0 0 8px}
p{color:#b2bed3}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:25px 0}
.stat,.block{background:#17243a;border:1px solid #30405a;border-radius:12px;padding:18px}
.stat strong{display:block;font-size:1.6rem;margin-top:6px}.muted{color:#b2bed3}.row{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.block{margin:14px 0}.block h3{margin:0 0 12px}.hash{font:0.8rem ui-monospace,Consolas,monospace;overflow-wrap:anywhere;color:#a9c5ff}
.tx{border-top:1px solid #30405a;margin-top:12px;padding-top:12px}.error{color:#ffb9ba}
button{border:0;background:#6f95ff;color:#091327;padding:10px 16px;border-radius:8px;cursor:pointer}
</style></head><body>
<div class="row"><div><h1>Blockchain PZ1</h1><p>Вебоглядач блоків, транзакцій, адрес та стану вузла</p></div><button id="refresh">Оновити</button></div>
<div id="status" class="muted">Завантаження...</div><section id="stats" class="stats"></section>
<h2>Історія блоків</h2><main id="blocks"></main>
<script>
const esc = v => String(v ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function get(path){const response=await fetch(path,{cache:'no-store'});if(!response.ok)throw Error(path+': HTTP '+response.status);return response.json()}
function statistic(label,value){return `<div class="stat"><span class="muted">${esc(label)}</span><strong>${esc(value)}</strong></div>`}
async function refresh(){
 const status=document.getElementById('status');status.textContent='Оновлення...';
 try{
 const [health,chain,mempool,peers]=await Promise.all([get('/health'),get('/chain'),get('/mempool'),get('/peers')]);
 document.getElementById('stats').innerHTML=statistic('Висота',health.height)+statistic('Сумарна робота',health.cumulative_work)+statistic('Сусіди',peers.count)+statistic('Mempool',mempool.count)+statistic('Валідність',health.valid?'Так':'Ні');
 document.getElementById('blocks').innerHTML=chain.blocks.slice().reverse().map(b=>`<article class="block"><h3>Блок #${esc(b.index)} · ${esc(b.transactions.length)} транзакцій</h3><div class="hash">Хеш: ${esc(b.hash)}</div><div class="hash">Попередній: ${esc(b.previous_hash)}</div><div class="hash">Merkle: ${esc(b.merkle_root)}</div><p>Складність: ${esc(b.difficulty)} · Nonce: ${esc(b.nonce)}</p>${b.transactions.map(tx=>`<div class="tx"><div>Відправник</div><div class="hash">${esc(tx.sender)}</div><div>Одержувач</div><div class="hash">${esc(tx.recipient)}</div><p>Сума: ${esc(tx.amount)} · Комісія: ${esc(tx.fee)} · Nonce: ${esc(tx.nonce)}</p></div>`).join('')}</article>`).join('');
 status.textContent='Дані оновлено. Джерело: '+location.origin;
 }catch(err){status.textContent='Помилка: '+err.message;status.className='error'}
}
document.getElementById('refresh').addEventListener('click',refresh);refresh();
</script></body></html>'''


def explorer_page() -> HTMLResponse:
    return HTMLResponse(EXPLORER_HTML)
