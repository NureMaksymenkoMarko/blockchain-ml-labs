"""Hourly forecasting: deterministic, chronological rolling one-step evaluation."""
from pathlib import Path
import hashlib,json,time
import numpy as np,pandas as pd,joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import mean_absolute_error,mean_squared_error,r2_score
from sklearn.inspection import permutation_importance
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT.parent/'lab1/data/calls.csv.gz'; OUT=ROOT/'results'
SEED=13; FEATURES=['lag_1','lag_2','lag_24','lag_48','lag_168','mean_24','sin_hour','cos_hour','weekend','trend']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':140})
def feature_frame(h):
    y=h.attempts; x=pd.DataFrame(index=h.index)
    for k in [1,2,24,48,168]:x[f'lag_{k}']=y.shift(k)
    x['mean_24']=y.shift(1).rolling(24).mean()
    x['sin_hour']=np.sin(2*np.pi*x.index.hour/24);x['cos_hour']=np.cos(2*np.pi*x.index.hour/24)
    x['weekend']=(x.index.dayofweek>=5).astype(int);x['trend']=np.arange(len(x))
    return x.dropna(),y
def prepare():
    d=pd.read_csv(DATA)
    raw=len(d); miss=d.isna().sum().to_dict()
    d=d.drop_duplicates('request_id');d['hour_utc']=pd.to_datetime(d.hour_utc,utc=True,errors='coerce')
    d=d.dropna(subset=['hour_utc','request_id','accepted','quoted_price','loyal'])
    d=d[d.accepted.isin([0,1])&d.loyal.isin([0,1])&d.quoted_price.between(.5,2)]
    h=d.groupby('hour_utc').agg(attempts=('request_id','size'),accepted=('accepted','sum'),loyal_share=('loyal','mean'))
    idx=pd.date_range(h.index.min(),h.index.max(),freq='h')
    if not h.index.equals(idx):raise ValueError('Missing hours: no silent interpolation of unknown usage')
    x,y=feature_frame(h); y=y.loc[x.index]
    n=len(x);a=int(n*.6);b=int(n*.8)
    # No latency (post-event, missing on rejected calls), client IDs, accepted/loyal outcomes or price at forecast time.
    clean={'raw_rows':raw,'retained_rows':len(d),'duplicates_or_invalid':raw-len(d),'missing':miss,'hours':len(h),'raw_sha256':hashlib.sha256(DATA.read_bytes()).hexdigest()}
    return d,h,x,y,a,b,clean
def fmt(v):return float(v)
def metrics(y,p):
    return {'MAE':fmt(mean_absolute_error(y,p)), 'RMSE':fmt(np.sqrt(mean_squared_error(y,p))), 'WAPE_pct':fmt(100*np.abs(y-p).sum()/y.sum()),'R2':fmt(r2_score(y,p))}
def create(name,param):
    return make_pipeline(StandardScaler(),Ridge(alpha=param['alpha'])) if name=='Ridge' else HistGradientBoostingRegressor(max_iter=param['max_iter'],max_leaf_nodes=param['max_leaf_nodes'],l2_regularization=2,random_state=SEED)
def chart(name,fn):
    fig,ax=plt.subplots(figsize=(8.2,3.45));fn(ax);fig.tight_layout();fig.savefig(OUT/name,bbox_inches='tight');plt.close(fig)
def calibrate(d,cut):
    t=d[d.hour_utc<cut];g=t.groupby(['quoted_price','loyal']).accepted.mean()
    return {'prices':[.8,.9,1.,1.1,1.2], 'ordinary':[float(g.loc[p,0]) for p in [.8,.9,1.,1.1,1.2]], 'loyal':[float(g.loc[p,1]) for p in [.8,.9,1.,1.1,1.2]],'loyal_share':float(t.loyal.mean()),'capacity':45}
def expected(demand,price,c):
    # Capacity assumed for simulation; served calls split by predicted conversions, not latent real outcomes.
    s=c['loyal_share']; p0=float(np.interp(price,c['prices'],c['ordinary']));p1=float(np.interp(price,c['prices'],c['loyal']))
    a=demand*(1-s)*p0; b=demand*s*p1; factor=min(1,c['capacity']/max(a+b,1e-12))
    return factor*price*(a+.9*b)
def choose(demand,old,c):
    # integer ticks in wei ensure contract-compatible strict bounds
    lo=max(500_000_000_000,(old*90+99)//100);hi=min(2_000_000_000_000,old*110//100)
    ticks=sorted(set([lo,hi,old]+[p for p in range(800_000_000_000,1_200_000_000_001,25_000_000_000) if lo<=p<=hi]))
    # Only evaluate calibrated price range where possible.
    supported=[p for p in ticks if 800_000_000_000<=p<=1_200_000_000_000] or ticks
    return max(supported,key=lambda p:(expected(demand,p/1e12,c),-abs(p-old)))
def block_ci(y,p):
    err=np.abs(y-p); rng=np.random.default_rng(SEED);n=len(y)
    draws=[float(np.concatenate([err[i:i+24] for i in rng.integers(0,n-23,size=(n+23)//24)])[:n].mean()) for _ in range(500)]
    return list(map(float,np.percentile(draws,[2.5,97.5])))
def main():
    OUT.mkdir(exist_ok=True);d,h,x,y,a,b,clean=prepare();xa,ya=x.to_numpy(),y.to_numpy();train=xa[:a];yt=ya[:a];val=xa[a:b];yv=ya[a:b];test=xa[b:];actual=ya[b:]
    grids={'Ridge':[{'alpha':v} for v in [.1,1,10,100,1000]],'HGB':[{'max_iter':i,'max_leaf_nodes':j} for i in [50,100,160] for j in [7,15,31]]}
    trials=[];chosen={};models={};preds={'Seasonal naive':test[:,2]};rows={}
    for name,params in grids.items():
        for par in params:
            est=create(name,par);est.fit(train,yt);m=metrics(yv,np.maximum(0,est.predict(val)))
            trials.append({'name':name,**par,**m})
        best=min((r for r in trials if r['name']==name),key=lambda r:r['MAE'])
        chosen[name]={k:best[k] for k in params[0]}
        est=create(name,chosen[name]);t=time.perf_counter();est.fit(xa[:b],ya[:b]);elapsed=time.perf_counter()-t
        preds[name]=np.maximum(0,est.predict(test));models[name]=est
        file=OUT/(name+'.joblib');joblib.dump(est,file,compress=3)
        t=time.perf_counter()
        for _ in range(100):est.predict(test[:1])
        rows[name]={'train_s':elapsed,'predict_ms':(time.perf_counter()-t)*10,'bytes':file.stat().st_size,'validation_MAE':best['MAE']}
    winner=min(chosen,key=lambda n:rows[n]['validation_MAE'])
    t=time.perf_counter()
    for _ in range(1000):_ = test[0,2]
    rows['Seasonal naive']={'train_s':0,'predict_ms':(time.perf_counter()-t),'bytes':0,'validation_MAE':metrics(yv,val[:,2])['MAE']}
    for n,p in preds.items():rows[n].update(metrics(actual,p),MAE_CI=block_ci(actual,p))
    best=models[winner];pr=preds[winner];resid=actual-pr
    # Uncertainty calibrated on validation with train-only fit, not test.
    vmodel=create(winner,chosen[winner]).fit(train,yt);vres=yv-vmodel.predict(val)
    interval=list(map(float,np.quantile(vres,[.05,.95])))
    imp=permutation_importance(best,test,actual,scoring='neg_mean_absolute_error',n_repeats=10,random_state=SEED)
    importance={k:float(v) for k,v in zip(FEATURES,imp.importances_mean)}
    c=calibrate(d,x.index[a]);old=10**12;policy=[]
    for pred,act in zip(pr,actual):
        price=choose(pred,old,c);old=price
        policy.append((price/1e12,expected(act,price/1e12,c),expected(act,1,c)))
    pframe=pd.DataFrame(policy,columns=['price','dynamic','fixed'],index=x.index[b:])
    # Preselect demonstrative peak input by validation-independent forecast, not by target value.
    peak=int(np.argmax(pr));normal=int(np.argmin(np.abs(pr-np.median(pr))))
    scenarios={k:{'source_hour':x.index[b+i].isoformat(),'features':dict(zip(FEATURES,map(float,test[i]))),'actual_for_evaluation':int(actual[i])} for k,i in [('peak',peak),('normal',normal)]}
    result={'seed':SEED,'data':clean,'features':FEATURES,'train':a,'validation':b-a,'test':len(actual),'train_end':str(x.index[a-1]),'validation_end':str(x.index[b-1]),'test_start':str(x.index[b]),'test_end':str(x.index[-1]),'models':rows,'winner':winner,'chosen':chosen,'interval_residual_quantiles':interval,'test_interval_coverage':float(np.mean((resid>=interval[0])&(resid<=interval[1]))),'importance':importance,'calibration':c,'policy':{'dynamic':float(pframe.dynamic.sum()),'fixed':float(pframe.fixed.sum()),'delta_pct':float(100*(pframe.dynamic.sum()/pframe.fixed.sum()-1)),'assumption':'Expected served revenue on synthetic test arrivals; capacity 45; fixed price 1.0; both calibrated acceptance/loyalty; not actual payments'},'scenarios':scenarios}
    file=OUT/(winner+'.joblib');result['model_sha256']='0x'+hashlib.sha256(file.read_bytes()).hexdigest()
    (OUT/'metrics.json').write_text(json.dumps(result,indent=2,ensure_ascii=False));pd.DataFrame(trials).to_csv(OUT/'grid.csv',index=False)
    pd.DataFrame({'hour':x.index[b:],'actual':actual,**preds,**{k:pframe[k].values for k in pframe}}).to_csv(OUT/'predictions.csv',index=False)
    # 9 actual figures; every chart generated from same recorded results.
    sizes=[.25,.5,.75,1.]; curves={}
    for n in chosen:
        curves[n]=[]
        for s in sizes:
            q=int(a*s);m=create(n,chosen[n]).fit(train[:q],yt[:q]);curves[n].append(mean_absolute_error(yv,m.predict(val)))
    def learning(ax):
        for n,v in curves.items():ax.plot(np.array(sizes)*a,v,'o-',label=n)
        ax.set(xlabel='Кількість навчальних годин',ylabel='MAE validation');ax.legend()
    chart('01_learning.png',learning)
    def scatter(ax):
        ax.scatter(actual,pr,s=12,alpha=.45);lo=min(actual.min(),pr.min());hi=max(actual.max(),pr.max());ax.plot([lo,hi],[lo,hi],'k--');ax.set(xlabel='Факт, виклики/год',ylabel='Прогноз')
    chart('02_actual.png',scatter)
    chart('03_residuals.png',lambda ax:(ax.hist(resid,bins=28,color='#246f8c'),ax.axvline(0,color='black'),ax.set(xlabel='Факт − прогноз',ylabel='Години')))
    def importance_chart(ax):
        order=sorted(importance,key=importance.get);ax.barh(order,[importance[k] for k in order],color='#267d65');ax.set(xlabel='Приріст MAE після перестановки')
    chart('04_importance.png',importance_chart)
    def compare(ax):
        names=list(rows);mae=[rows[n]['MAE'] for n in names];ci=[rows[n]['MAE_CI'] for n in names]
        ax.bar(names,mae,yerr=np.array([[max(0,v-c[0]) for v,c in zip(mae,ci)],[max(0,c[1]-v) for v,c in zip(mae,ci)]]),capsize=5,color=['#246f8c','#267d65','#b7a75b']);ax.set(ylabel='MAE, 95% block bootstrap')
    chart('05_comparison.png',compare)
    def grid(ax):
        for m in [50,100,160]:
            r=[q for q in trials if q['name']=='HGB' and q['max_iter']==m];ax.plot([q['max_leaf_nodes'] for q in r],[q['MAE'] for q in r],'o-',label=f'{m} iterations')
        ax.set(xlabel='max_leaf_nodes',ylabel='MAE validation');ax.legend()
    chart('06_grid.png',grid)
    hours=x.index[b:].hour; bins=pd.DataFrame({'hour':hours,'err':np.abs(resid)}).groupby('hour').err.mean()
    chart('07_hour_error.png',lambda ax:(ax.bar(bins.index,bins,color='#246f8c'),ax.set(xlabel='Година UTC',ylabel='MAE',xticks=range(0,24,3))))
    quartiles=pd.qcut(actual,4,duplicates='drop');by=pd.DataFrame({'q':quartiles,'e':np.abs(resid)}).groupby('q',observed=True).e.mean()
    chart('08_demand_error.png',lambda ax:(ax.bar([str(z) for z in by.index],by,color='#b36d3e'),ax.set(xlabel='Квартиль фактичного попиту',ylabel='MAE')))
    def revenue(ax):
        ax.plot(np.cumsum(pframe.dynamic),label='Динамічний');ax.plot(np.cumsum(pframe.fixed),label='Фіксований');ax.set(xlabel='Година test',ylabel='Очікуваний дохід (ум. од.)');ax.legend()
    chart('09_policy.png',revenue)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
