from pathlib import Path
import subprocess
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
P=Path(__file__).parent
def dot(name,src):
    f=P/(name+'.dot');f.write_text('digraph G { graph [bgcolor="white",pad=".15",nodesep=".35",ranksep=".4",fontname="DejaVu Sans"]; node [shape=box,style="rounded,filled",fillcolor="#edf5f8",color="#326881",fontname="DejaVu Sans",fontsize=12]; edge [color="#526776",fontname="DejaVu Sans",fontsize=10]; '+src+'}',encoding='utf8')
    subprocess.run(['dot','-Tpng','-Gdpi=180',str(f),'-o',str(P/(name+'.png'))],check=True)
dot('01_usecase',r'''
rankdir=LR;
client [shape=plaintext,label="Клієнт"]; provider [shape=plaintext,label="Постачальник"]; oracle [shape=plaintext,label="Оракул"]; relayer [shape=plaintext,label="Релеєр"]; admin [shape=plaintext,label="Адміністратор"]; auditor [shape=plaintext,label="Аудитор"];
subgraph cluster_app { label="MLPay"; style=rounded; color="#326881"; node [shape=ellipse]; top [label="Поповнити / вивести"]; use [label="Виклик ML та квитанція"]; view [label="Баланс, тариф, історія"]; earn [label="Перегляд доходу / claim"]; batch [label="Пакетне списання"]; price [label="Оновити тариф"]; config [label="Ролі, пауза, частки"]; audit [label="Перевірка подій"]; }
client -> {top use view} [arrowhead=none]; provider -> {earn use} [arrowhead=none]; oracle -> price [arrowhead=none]; relayer -> batch [arrowhead=none]; admin -> config [arrowhead=none]; auditor -> {audit view} [arrowhead=none];
''')
dot('02_components',r'''
rankdir=TB; ui[label="React UI + гаманець"]; subgraph cluster_off {label="Позаланцюговий сервер"; api[label="FastAPI: виклики, резерв"]; worker[label="Inference + квитанції"]; oracle[label="Oracle: прогноз → ціна"]; relayer[label="Релеєр / індексатор"]; db[shape=cylinder,label="PostgreSQL\nжурнал, резерв, PII"]; artifacts[shape=cylinder,label="Моделі та CSV\nлокальне сховище"]; api -> worker; api -> db; worker -> db; db -> oracle; artifacts -> oracle; db -> relayer; }
subgraph cluster_chain {label="Ethereum / Sepolia (EVM)"; billing[label="UsageBilling"]; pricing[label="DynamicPricing"]; revenue[label="RevenueDistribution"]; billing -> pricing[label="quote + record"];billing -> revenue[label="allocate{value}"]; }
ui -> api[label="HTTPS"]; ui -> billing[label="deposit / requestWithdraw / withdraw"];ui -> revenue[label="claim"]; oracle -> pricing[label="proposePrice"]; relayer -> billing[label="settleBatch"]; billing -> relayer[label="events",style=dashed]; pricing -> relayer[label="events",style=dashed]; revenue -> relayer[label="events",style=dashed];
''')
dot('03_classes',r'''
rankdir=TB; node [shape=record,style=filled,fontsize=11];
bill[label="{UsageBilling|+ balances : mapping(address ⇒ uint256)\l+ used : mapping(bytes32 ⇒ bool)\l+ signerEpoch : uint\l+ withdrawals : mapping\l+ paused : bool\l|+ deposit() payable\l+ requestWithdraw(amount)\l+ withdraw()\l+ settleBatch(Receipt[],clientSig[],serviceSig[])\l+ setSigner(address,bool)\l+ pause(bool)\l|Deposited, WithdrawalRequested, Withdrawn, Settled, SignerChanged, Paused\lonlyAdmin, nonReentrant, whenNotPaused\l}"];
price[label="{DynamicPricing|+ prices : mapping(epoch ⇒ uint256)\l+ volume : mapping(address ⇒ uint)\l+ firstUse : mapping(address ⇒ uint)\l+ lastEpoch : uint\l|+ proposePrice(epoch,price,modelHash)\l+ quote(client,epoch,units)\l+ record(client,units)\l+ setOracle(address)\l|PriceUpdated, UsageRecorded, OracleChanged\lonlyOracle, onlyBilling, onlyAdmin\l}"];
rev[label="{RevenueDistribution|+ weights : mapping(address ⇒ uint)\l+ claimable : mapping(address ⇒ uint256)\l+ providers : address[]\l|+ allocate() payable\l+ claim()\l+ setShares(address[],uint16[])\l|Allocated, Claimed, SharesChanged\lonlyBilling, onlyAdmin, nonReentrant\l}"];
receipt[label="{Receipt (struct)|id : bytes32\lclient : address\lepoch : uint64\lunits : uint32\lmaxCharge : uint256\lvalidUntil : uint64\lissuedAt : uint64\lsignerEpoch : uint64\lresultHash : bytes32\l}"];
bill -> price[label="1 → 1"];bill -> rev[label="1 → 1"]; bill -> receipt[label="0..50"];
''')
dot('06_state',r'''
rankdir=TB; start[shape=point,label=""]; quoted[label="Quoted"]; reserved[label="Reserved"]; executed[label="Executed"]; signed[label="Signed"]; submitted[label="Submitted"]; settled[label="Settled",shape=doublecircle]; rejected[label="Rejected",shape=doublecircle]; expired[label="Expired",shape=doublecircle]; start->quoted;quoted->reserved[label="достатній залишок"];quoted->rejected[label="відмова"];reserved->executed[label="ML успішно"];reserved->rejected[label="ML помилка"];executed->signed[label="підпис"];signed->submitted[label="пакет"];submitted->settled[label="Settled + підтвердження"];submitted->signed[label="revert / retry"];signed->expired[label="validUntil минув"];submitted->expired[label="строк минув"]; 
''')
dot('07_deployment',r'''
rankdir=TB; subgraph cluster_device {label="Пристрій користувача"; browser[label="Браузер React"];wallet[label="Wallet / test ETH"];browser->wallet;}
subgraph cluster_host {label="Сервер Docker (локально / VM)"; api[label="FastAPI + ML inference"];worker[label="Oracle + relayer"];db[shape=cylinder,label="PostgreSQL volume"];model[shape=cylinder,label="Моделі / dataset"]; api->db;worker->db;worker->model;}
subgraph cluster_net {label="Blockchain"; rpc[label="RPC HTTPS"]; net[label="Sepolia / Hardhat\n3 контракти EVM"];rpc->net;}
browser->api[label="HTTPS"];wallet->rpc[label="signed tx"];worker->rpc[label="JSON-RPC HTTPS"];api->rpc[label="eth_call"];
''')
dot('08_pipeline',r'''
rankdir=TB; a[label="Логи спроб / Events Settled"]; b[label="Агрегація за годинами\nвалідація, лаги"]; c[label="Train 60% / val 20% / test 20%\nхронологічно"]; d[label="Seasonal naive / Ridge / HGB"]; e[label="Прогноз попиту t+1\nMAE RMSE WAPE"]; f[label="Оцінка конверсії та дохід\nсітка цін + межі"]; g[label="Oracle: epoch, price, modelHash"]; h[label="DynamicPricing.proposePrice\nролі, діапазон, крок"]; i[label="PriceUpdated → UI + аналітика"];a->b->c->d->e->f->g->h->i;i->a[style=dashed,label="наступний цикл"];
''')
def sequence(name,actors,steps):
    fig,ax=plt.subplots(figsize=(11,6)); ax.set_xlim(-.45,len(actors)-.55); ax.set_ylim(-.6,len(steps)+1.15);ax.axis('off')
    for i,actor in enumerate(actors):
        ax.add_patch(Rectangle((i-.44,len(steps)+.2),.88,.7,facecolor='#e5f0f4',edgecolor='#326881'))
        ax.text(i,len(steps)+.55,actor,ha='center',va='center',fontsize=9)
        ax.plot([i,i],[-.2,len(steps)+.2],linestyle='--',color='#8396a2',lw=.8)
    for k,(a,b,label,ret) in enumerate(steps):
        y=len(steps)-k-.05;ax.annotate('',xy=(b,y),xytext=(a,y),arrowprops=dict(arrowstyle='->',lw=1,color='#305b70',linestyle='--' if ret else '-'));ax.text((a+b)/2,y+.12,label,ha='center',va='bottom',fontsize=9,color='#172d3d')
    fig.tight_layout();fig.savefig(P/(name+'.png'),dpi=180,bbox_inches='tight');plt.close(fig)
sequence('04_sequence_billing',['Клієнт','FastAPI','ML / signer','Релеєр','UsageBilling','Pricing','Revenue'],[
(0,4,'deposit() payable',False),(0,1,'POST /calls (maxCharge)',False),(1,5,'quote(client, epoch, units)',False),(5,1,'Тариф / знижка',True),(1,2,'Резерв, виклик ML',False),(2,1,'Hash результату + Receipt',True),(1,0,'Receipt для підтвердження',True),(0,1,'Підпис клієнта',False),(1,3,'Два підписи; результат клієнту',False),(3,4,'settleBatch(receipts, clientSig, svcSig)',False),(4,5,'quote / record',False),(4,6,'allocate{value}',False),(4,3,'Settled(id, charge)',True),(3,0,'Статус, залишок',True)])
sequence('05_sequence_oracle',['Журнал / DB','ML model','Oracle','DynamicPricing','Indexer / UI'],[
(0,1,'Закриті годинні агрегати',False),(1,2,'D̂(t+1), modelHash',True),(2,3,'quote / current epoch',False),(3,2,'Тариф p(t)',True),(2,3,'proposePrice(epoch, p, hash)',False),(3,4,'PriceUpdated(epoch, price)',True),(4,0,'Запис події / метрик',False)])
