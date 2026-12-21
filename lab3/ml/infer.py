import sys,json,hashlib
from pathlib import Path
import joblib,numpy as np
from train import choose,expected,FEATURES
root=Path(__file__).resolve().parents[1]/'results'
m=json.loads((root/'metrics.json').read_text()); file=root/(m['winner']+'.joblib')
def infer(req):
    if req['scenario'] not in m['scenarios']:raise ValueError('Unknown replay scenario')
    scenario=m['scenarios'][req['scenario']];f=scenario['features'];x=np.array([[f[k] for k in FEATURES]])
    est=joblib.load(file);pred=max(0,float(est.predict(x)[0]));old=int(req['old'])
    # local perturbation around measured features, not SHAP or causal effect
    effects=[]
    for i,k in enumerate(FEATURES):
        altered=x.copy();altered[0,i]=0 if k in ['sin_hour','cos_hour','weekend'] else (x[0,i]*.9 if k!='trend' else x[0,i]-24)
        effects.append({'feature':k,'value':f[k],'delta':float(pred-est.predict(altered)[0])})
    lo,hi=m['interval_residual_quantiles']
    price=choose(pred,old,m['calibration'])
    return {'scenario':req['scenario'],'source_hour':scenario['source_hour'],'features':f,'demand':round(pred),'prediction':pred,'interval':[max(0,round(pred+lo,1)),max(0,round(pred+hi,1))],'interval_nominal':90,'factors':sorted(effects,key=lambda x:abs(x['delta']),reverse=True)[:4],'price':str(price),'old':str(old),'model':m['winner'],'modelVersion':'0x'+hashlib.sha256(file.read_bytes()).hexdigest(),'estimated_dynamic':expected(pred,price/1e12,m['calibration']),'estimated_fixed':expected(pred,1,m['calibration'])}
if __name__=='__main__':print(json.dumps(infer(json.load(sys.stdin)),ensure_ascii=False,separators=(',',':')))
