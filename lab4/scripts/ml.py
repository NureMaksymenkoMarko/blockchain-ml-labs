from pathlib import Path
import sys,json,time,hashlib
import joblib,numpy as np,pandas as pd
from sklearn.metrics import mean_absolute_error
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
ROOT=Path(__file__).resolve().parents[1]; LAB3=ROOT.parent/'lab3'
sys.path.insert(0,str(LAB3/'ml'))
from train import prepare,metrics,FEATURES,choose,expected
d,h,x,y,a,b,clean=prepare(); X=x.to_numpy();Y=y.to_numpy();test=X[b:];truth=Y[b:]
models={n:joblib.load(LAB3/'results'/f'{n}.joblib') for n in ['HGB','Ridge']}
m=json.loads((LAB3/'results/metrics.json').read_text());pred={n:np.maximum(0,e.predict(test)) for n,e in models.items()};pred['naive']=test[:,2]
rows=[];learn=[];noise=[];adversary=[];interval=[];timing=[]
rng=np.random.default_rng(13);n=len(truth);absent=np.abs(truth-pred['naive'])
for nme,p in pred.items():
 rows.append({'model':nme,**metrics(truth,p)})
 err=np.abs(truth-p);delta=absent-err
 for i in range(1000):
  idx=np.concatenate([np.arange(j,j+24) for j in rng.integers(0,n-23,size=(n+23)//24)])[:n]
  interval.append({'model':nme,'rep':i,'mae':float(err[idx].mean()),'improvement':float(delta[idx].mean())})
low=np.quantile(X[:a,:6],.01,axis=0);high=np.quantile(X[:a,:6],.99,axis=0)
for i in range(5):
 rng=np.random.default_rng(100+i)
 for lev in [0,.05,.10,.20]:
  corrupt=test.copy();corrupt[:,:6]*=1+rng.normal(0,lev,corrupt[:,:6].shape);corrupt[:,:6]=np.maximum(0,corrupt[:,:6])
  for name,e in models.items():noise.append({'type':'noise','level':lev,'rep':i,'model':name,**metrics(truth,np.maximum(0,e.predict(corrupt)))})
 # shift past only, never future; five different starting phases, same test segment length n-6.
 for lev in [0,1,3,6]:
  # vary a start offset, common subset across shift sizes within repetition.
  take=np.arange(b+6+i,len(Y))
  corrupt=X[take].copy();corrupt[:,:6]=X[take-lev,:6]
  for name,e in models.items():noise.append({'type':'shift_hours','level':lev,'rep':i,'model':name,**metrics(Y[take],np.maximum(0,e.predict(corrupt)))})
 corrupt=test.copy();mask=rng.choice(len(test),size=int(.2*len(test)),replace=False);corrupt[mask,0]*=10
 clip=corrupt.copy();clip[:,:6]=np.clip(clip[:,:6],low,high)
 guard=corrupt.copy();flag=guard[:,0]>1.5*X[:a,0].max();guard[flag,0]=guard[flag,1]
 for variant,z in [('clean',test),('attack',corrupt),('clip',clip),('fallback_lag2',guard)]:
  p=np.maximum(0,models['HGB'].predict(z));old=10**12;viol=0
  for v in p:
   q=choose(v,old,m['calibration']);viol+=not(old*90<=q*100<=old*110);old=q
  adversary.append({'variant':variant,'rep':i,**metrics(truth,p),'price_violations':int(viol),'flags':int(flag.sum()),'attacked':len(mask),'true_positive':int(np.isin(np.flatnonzero(flag),mask).sum())})
 for share in [.25,.5,.75,1]:
  size=int(a*share)
  for name in ['Ridge','HGB']:
   e=make_pipeline(StandardScaler(),Ridge(alpha=m['chosen']['Ridge']['alpha'])) if name=='Ridge' else HistGradientBoostingRegressor(**m['chosen']['HGB'],l2_regularization=2,random_state=13+i)
   t=time.perf_counter();e.fit(X[:size],Y[:size]);duration=time.perf_counter()-t
   learn.append({'model':name,'share':share,'train_size':size,'rep':i,'fit_ms':duration*1000,**metrics(truth,np.maximum(0,e.predict(test)))})
 for name,e in models.items():
  t=time.perf_counter()
  for _ in range(100):e.predict(test[:1])
  timing.append({'model':name,'rep':i,'ms':(time.perf_counter()-t)*10})
peak=m['scenarios']['peak']['features'];peakx=np.array([[peak[k] for k in FEATURES]])
version=[{'name':n,'sha256':'0x'+hashlib.sha256((LAB3/'results'/f'{n}.joblib').read_bytes()).hexdigest(),'demand':round(float(e.predict(peakx)[0]))} for n,e in models.items()]
out={'base':rows,'bootstrap':interval,'noise':noise,'learning':learn,'adversary':adversary,'timing':timing,'versions':version,'peak':peak,'policy':m['policy'],'seed':13}
(ROOT/'results/ml.json').write_text(json.dumps(out,indent=2))
print('ML complete',len(interval),len(noise),len(learn),len(adversary),version)
