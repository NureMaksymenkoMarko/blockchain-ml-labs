"""Reproducible experiment on entirely synthetic usage data; no real payments."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
import joblib

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'; RESULTS=ROOT/'results'
DATA.mkdir(exist_ok=True); RESULTS.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':130})
BLUE='#226b87'; GREEN='#26845d'; ORANGE='#b66b28'
def generate():
    rng=np.random.default_rng(13)
    t=pd.date_range('2026-09-01',periods=24*90,freq='h',tz='UTC')
    ids=np.arange(600)
    loyal=rng.random(len(ids))<.30
    willingness=rng.lognormal(0.08,.36,len(ids))
    services=np.array(['text','vision','embedding'])
    rows=[]
    for i,ts in enumerate(t):
        daily=1+.43*np.sin(2*np.pi*(ts.hour-7)/24)
        weekly=.77 if ts.dayofweek>=5 else 1.10
        shock=1.65 if 42*24<=i<44*24 or 77*24<=i<78*24 else 1
        count=rng.poisson(65*daily*weekly*shock*(1+i/12000))
        # Exogenous randomized quoted price, not optimized policy.
        price=round(float(rng.choice([.8,.9,1.,1.1,1.2])),2)
        clients=rng.choice(ids,count)
        srv=rng.choice(services,count,p=[.50,.30,.20])
        for j,(cid,service) in enumerate(zip(clients,srv)):
            discount=.10 if loyal[cid] else 0
            effective=price*(1-discount)
            # willingness to pay is latent and never written to CSV
            accepted=bool(willingness[cid]*rng.lognormal(0,.15)>=effective)
            latency=round(float(rng.lognormal(5.3,.50)),2) if accepted else np.nan
            if accepted and rng.random()<.005:latency*=8
            if accepted and rng.random()<.012:latency=np.nan
            rows.append((f'R{i:04d}-{j:03d}',ts.isoformat(),f'C{cid:03d}',service,int(loyal[cid]),price,discount,round(effective,2),int(accepted),latency))
    df=pd.DataFrame(rows,columns=['request_id','hour_utc','client_id','service','loyal','quoted_price','discount_rate','effective_price','accepted','latency_ms'])
    df.to_csv(DATA/'calls.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    return df
def aggregate(df):
    indexed=df.assign(hour_utc=pd.to_datetime(df.hour_utc,utc=True))
    h=indexed.groupby('hour_utc').agg(attempts=('request_id','size'),accepted=('accepted','sum'),price=('quoted_price','first'),loyal_share=('loyal','mean'))
    h['conversion']=h.accepted/h.attempts
    h.to_csv(DATA/'hourly.csv')
    return h
def save(fig,name):
    fig.tight_layout();fig.savefig(RESULTS/name,bbox_inches='tight');plt.close(fig)
def eda(df,h):
    fig,ax=plt.subplots(figsize=(9,3));ax.plot(h.index,h.attempts,color=BLUE,lw=.6,label='Запити');ax.plot(h.index,h.accepted,color=GREEN,lw=.6,label='Оплачені');ax.set(xlabel='Дата (UTC)',ylabel='Кількість / год');ax.legend();save(fig,'01_series.png')
    fig,ax=plt.subplots(figsize=(7.5,3));ax.hist(h.attempts,bins=28,color=BLUE,edgecolor='white');ax.set(xlabel='Запити за годину',ylabel='Кількість годин');save(fig,'02_hist.png')
    fig,ax=plt.subplots(figsize=(7.5,3));prices=df.groupby('quoted_price').accepted.agg(['mean','size']);ax.plot(prices.index,100*prices['mean'],marker='o',color=GREEN);ax.set(xlabel='Тариф, тестові одиниці',ylabel='Частка прийнятих, %',ylim=(0,100));save(fig,'03_price.png')
    fig,ax=plt.subplots(figsize=(7.5,3));missing=df.isna().sum();ax.bar(missing.index,missing.values,color=ORANGE);ax.tick_params(axis='x',rotation=35,labelsize=8);ax.set(ylabel='Кількість пропусків');save(fig,'04_missing.png')
    fig,ax=plt.subplots(figsize=(6,4));c=h.corr();im=ax.imshow(c,vmin=-1,vmax=1,cmap='RdBu_r');ax.set_xticks(range(len(c)),c.columns,rotation=35,ha='right');ax.set_yticks(range(len(c)),c.columns)
    for i in range(len(c)):
        for j in range(len(c)):ax.text(j,i,f'{c.iloc[i,j]:.2f}',ha='center',va='center',color='white' if abs(c.iloc[i,j])>.65 else 'black')
    fig.colorbar(im,ax=ax,label='Pearson r');save(fig,'05_corr.png')
    fig,ax=plt.subplots(figsize=(7.5,3));ax.boxplot([df.loc[(df.service==s)&(df.accepted==1),'latency_ms'].dropna() for s in ['text','vision','embedding']],tick_labels=['text','vision','embedding'],showfliers=True);ax.set(ylabel='Затримка, мс',yscale='log');save(fig,'06_outliers.png')
    fig,ax=plt.subplots(figsize=(7.5,3));by=h.groupby(h.index.hour).attempts.mean();ax.plot(by.index,by.values,marker='.',color=BLUE);ax.set(xlabel='Година UTC',ylabel='Середня кількість запитів',xticks=range(0,24,3));save(fig,'07_hour.png')
    accepted=df[df.accepted==1]; lat=accepted.latency_ms.dropna(); q1,q3=lat.quantile([.25,.75]); stats={'rows':len(df),'hours':len(h),'accepted':int(df.accepted.sum()),'declined':int((1-df.accepted).sum()),'missing_latency':int(df.latency_ms.isna().sum()),'missing_accepted_latency':int(accepted.latency_ms.isna().sum()),'duplicates':int(df.request_id.duplicated().sum()),'attempts_mean':float(h.attempts.mean()),'attempts_max':int(h.attempts.max()),'latency_outliers':int(((lat<q1-1.5*(q3-q1))|(lat>q3+1.5*(q3-q1))).sum()),'conversion_by_price':{str(k):round(float(v),4) for k,v in prices['mean'].items()},'peak_hour':int(by.idxmax()),'corr_price_conversion':float(c.loc['price','conversion'])}
    return stats
def forecast(h):
    x=pd.DataFrame(index=h.index); y=h.attempts
    for lag in [1,2,24,48,168]: x[f'lag_{lag}']=y.shift(lag)
    x['mean_24']=y.shift(1).rolling(24).mean()
    x['sin_h']=np.sin(2*np.pi*x.index.hour/24);x['cos_h']=np.cos(2*np.pi*x.index.hour/24)
    x['weekend']=(x.index.dayofweek>=5).astype(int); x['trend']=np.arange(len(x))
    x=x.dropna();y=y.loc[x.index]
    n=len(x);a=int(.60*n);b=int(.80*n)
    models={'Ridge':make_pipeline(StandardScaler(),Ridge(alpha=10)), 'HistGradientBoosting':HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=15,l2_regularization=2,random_state=13)}
    scores={};preds={}
    def metrics(actual,pred):
        return {'MAE':float(mean_absolute_error(actual,pred)), 'RMSE':float(np.sqrt(mean_squared_error(actual,pred))), 'WAPE_pct':float(100*np.abs(actual-pred).sum()/actual.sum())}
    for name,model in models.items():
        model.fit(x.iloc[:a],y.iloc[:a])
        scores[name]={'validation':metrics(y.iloc[a:b],model.predict(x.iloc[a:b]))}
    scores['Seasonal naive']={'validation':metrics(y.iloc[a:b],x.lag_24.iloc[a:b])}
    # Fixed hyperparameters; refit both using train+validation; untouched test, rolling one-step.
    for name,model in models.items():
        model.fit(x.iloc[:b],y.iloc[:b]);preds[name]=np.maximum(0,model.predict(x.iloc[b:]))
        scores[name]['test']=metrics(y.iloc[b:],preds[name])
        joblib.dump(model,RESULTS/(name+'.joblib'))
    preds['Seasonal naive']=x.lag_24.iloc[b:].to_numpy()
    scores['Seasonal naive']['test']=metrics(y.iloc[b:],preds['Seasonal naive'])
    fig,ax=plt.subplots(figsize=(9,3));ax.plot(y.index[b:],y.iloc[b:],label='Факт',color='#263342',lw=1);ax.plot(y.index[b:],preds['Ridge'],label='Ridge',color=BLUE,lw=.9);ax.plot(y.index[b:],preds['HistGradientBoosting'],label='HGB',color=GREEN,lw=.8);ax.set(xlabel='Дата UTC (test)',ylabel='Запити / год');ax.legend(ncol=3);save(fig,'08_predictions.png')
    return {'train':a,'validation':b-a,'test':n-b,'train_end':str(x.index[a-1]),'validation_end':str(x.index[b-1]),'test_start':str(x.index[b]),'scores':scores,'features':list(x.columns)}
def main():
    df=generate();h=aggregate(df);s=eda(df,h);s.update(forecast(h));(RESULTS/'metrics.json').write_text(json.dumps(s,ensure_ascii=False,indent=2));print(json.dumps(s,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
