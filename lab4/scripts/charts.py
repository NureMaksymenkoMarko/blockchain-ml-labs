from pathlib import Path
import json,numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parents[1]/'results'; C=R/'charts';C.mkdir(exist_ok=True)
chain=json.loads((R/'chain.json').read_text());api=json.loads((R/'api.json').read_text());ml=json.loads((R/'ml.json').read_text())
c=pd.DataFrame(chain['rows']);m=pd.DataFrame(ml['base']);boot=pd.DataFrame(ml['bootstrap']);n=pd.DataFrame(ml['noise']);learn=pd.DataFrame(ml['learning']);adv=pd.DataFrame(ml['adversary'])
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':140})
def fig(name,fn):
 f,a=plt.subplots(figsize=(8,3.7));fn(a);f.tight_layout();f.savefig(C/(name+'.png'));plt.close(f)
def boxes(ax,groups,label,log=False):
 ax.boxplot(list(groups.values()),tick_labels=list(groups),showmeans=True);ax.set_ylabel(label)
 if log:ax.set_yscale('log')
local={k:c[(c.group=='latency')&(c.op==k)].ms.values for k in ['deposit','settle','claim']}
fig('01_local_latency',lambda ax:boxes(ax,local,'Час підтвердження, мс'))
if (R/'sepolia.json').exists():
 se=pd.DataFrame(json.loads((R/'sepolia.json').read_text())['rows']);se=se[se.status==1]
 groups={f'{k}\nlocal':v for k,v in local.items()};groups.update({f'{k}\nSepolia':se[se.op==k].ms.values for k in local if len(se[se.op==k])})
 fig('02_sepolia_latency',lambda ax:boxes(ax,groups,'Час підтвердження, мс (log)',True))
ba=c[c.group=='batch'].copy();ba['per_receipt']=ba.gas/ba['size']
def gas(ax):
 for col,name in [('gas','Пакет'),('per_receipt','Одна квитанція')]:
  g=ba.groupby('size')[col];ax.errorbar(g.mean().index,g.mean(),yerr=g.std(),fmt='o-',capsize=3,label=name)
 ax.set(xlabel='Квитанції в пакеті',ylabel='Gas units',yscale='log');ax.legend()
fig('03_batch_gas',gas)
def history(ax):
 g=c[c.group=='history'].groupby('history').gas;ax.errorbar(g.mean().index,g.mean(),yerr=g.std(),fmt='o-',capsize=3);ax.set(xlabel='Попередні квитанції',ylabel='Gas для нової квитанції')
fig('04_history_gas',history)
groups={str(k):[x['ms'] for r in api['loads'] if r['n']==k for x in r['requests']] for k in [10,50,100,150]}
fig('05_load_latency',lambda ax:(boxes(ax,groups,'HTTP quote, мс'),ax.axhline(500,color='#aa4433',ls='--',label='NFR01 (послідовні запити)'),ax.legend(),ax.set_xlabel('Одночасні запити')))
def throughput(ax):
 for k in [10,50,100,150]:
  v=[k/(r['elapsed_ms']/1000) for r in api['loads'] if r['n']==k];ax.errorbar(k,np.mean(v),yerr=np.std(v,ddof=1),fmt='o',capsize=4,color='#267a69')
 ax.set(xlabel='Одночасні запити',ylabel='Запитів/с')
fig('06_throughput',throughput)
ph=['deposit','quote','settle','oracle','claim']
def parts(ax):
 for i,(key,label) in enumerate([('parts','Blockchain'),('centralParts','SQLite')]):
  a=pd.DataFrame(api[key]);left=0
  for j,k in enumerate(ph):
   v=a[k].mean();ax.barh(label,v,left=left,label=k if i==0 else None,color=plt.cm.tab10(j));left+=v
 ax.set_xlabel('Середній час, мс');ax.legend(ncol=3,loc='lower right')
fig('07_components',parts)
def totals(ax):
 groups={k:[sum(x[p] for p in ph) for x in api[v]] for k,v in [('Blockchain','parts'),('SQLite','centralParts')]};boxes(ax,groups,'Повний сценарій, мс')
fig('08_central_times',totals)
def mutate(ax):
 v=[sum(z['central_changed'] for z in api['mutations']),sum(not z['chain_price_unchanged'] for z in api['mutations'])];ax.bar(['SQLite','Blockchain'],v,color=['#c38a48','#297c68']);ax.set(ylabel='Непомітні зміни (із 5)',ylim=(0,5.5),yticks=range(6))
fig('09_central_mutation',mutate)
def compare(ax):
 v=[m.set_index('model').loc[k,'MAE'] for k in ['naive','Ridge','HGB']];ci=[np.percentile(boot[boot.model==k].mae,[2.5,97.5]) for k in ['naive','Ridge','HGB']];ax.bar(['Naive','Ridge','HGB'],v,yerr=np.array([[x-y[0] for x,y in zip(v,ci)],[y[1]-x for x,y in zip(v,ci)]]),capsize=4);ax.set_ylabel('MAE, 95% block bootstrap')
fig('10_models',compare)
def robustness(ax,kind):
 for model,g in n[n.type==kind].groupby('model'):
  h=g.groupby('level').MAE;ax.errorbar(h.mean().index,h.mean(),yerr=h.std(),fmt='o-',capsize=3,label=model)
 ax.set(xlabel='Частка шуму' if kind=='noise' else 'Зсув лагів, год',ylabel='MAE');ax.legend()
fig('11_noise',lambda ax:robustness(ax,'noise'));fig('12_shift',lambda ax:robustness(ax,'shift_hours'))
def lc(ax):
 for model,g in learn.groupby('model'):
  h=g.groupby('train_size').MAE;ax.errorbar(h.mean().index,h.mean(),yerr=h.std(),fmt='o-',capsize=3,label=model)
 ax.set(xlabel='Навчальні години',ylabel='MAE test');ax.legend()
fig('13_learning',lc)
fig('14_adversarial',lambda ax:boxes(ax,{k:adv[adv.variant==k].MAE.values for k in ['clean','attack','clip','fallback_lag2']},'MAE'))
def costs(ax):
 per=ba.groupby('size').per_receipt.mean();ops=30000
 main=per*10e-9*ops; l2=(per*.05e-9+1e-6/per.index)*ops
 ax.plot(main.index,main,'o-',label='L1: 10 gwei');ax.plot(l2.index,l2,'o-',label='L2: 0,05 gwei + 0,000001 ETH/tx');ax.set(xlabel='Квитанцій/пакет',ylabel='ETH/місяць, 1000/день',yscale='log');ax.legend()
fig('15_cost_scenario',costs)
print('Charts generated',len(list(C.glob('*.png'))))
if (R/'failure.json').exists():
 failure=json.loads((R/'failure.json').read_text())
 def security(ax):
  labels=['Контрактні\nатаки','Відмова\nмоделі','Відсутній\nоб’єкт','Відтворення\nаудиту']
  total=[len(chain['attacks']),5,5,len(chain['recovery'])]
  passed=[sum(r['rejected'] for r in chain['attacks']),sum(r['valid'] for r in failure if r['name']=='model unavailable'),sum(r['valid'] for r in failure if r['name']=='missing blob'),sum(r['match'] for r in chain['recovery'])]
  ax.bar(labels,np.array(passed)/total*100,color='#247b69');ax.set(ylabel='Успішні перевірки, %',ylim=(0,114)); 
  for i,(p,t) in enumerate(zip(passed,total)):ax.text(i,102,f'{p}/{t}',ha='center')
 fig('16_security_recovery',security)
