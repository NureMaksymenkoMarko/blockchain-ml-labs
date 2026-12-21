from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
fig,ax=plt.subplots(figsize=(11,6.4)); names=['Браузер /\nгаманець','API /\nRelayer','Python\nHGB','SQLite','Hardhat\nконтракти']; xs=range(len(names))
for x,n in zip(xs,names):
 ax.add_patch(FancyBboxPatch((x-.36,0.1),.72,.55,boxstyle='round,pad=.03',fc='#e1efed',ec='#376858'));ax.text(x,.37,n,ha='center',va='center',fontsize=10);ax.plot([x,x],[.7,10.5],':',color='#79939b')
steps=[(0,4,'deposit (wallet)'),(0,1,'quote / підпис квитанції'),(1,4,'settleBatch (EIP-712)'),(4,1,'receipt / події'),(0,1,'підписаний запит oracle'),(1,2,'ознаки → predict'),(2,1,'demand, price, SHA-256'),(1,3,'Keccak, job, signed raw tx'),(1,4,'proposePrice'),(4,1,'PriceUpdated / receipt'),(1,0,'audit, результат, tx'),(0,1,'перевірити BLOB'),(0,4,'claim (wallet)')]
for i,(a,b,t) in enumerate(steps):
 y=1+i*.72;ax.annotate('',(b,y),(a,y),arrowprops=dict(arrowstyle='->',lw=1.2,color='#285d67'));ax.text((a+b)/2,y-.1,t,ha='center',va='bottom',fontsize=9,color='#193f49',bbox=dict(fc='white',ec='none',pad=.6))
ax.set(xlim=(-.55,4.55),ylim=(10.55,0));ax.axis('off');fig.tight_layout();fig.savefig(Path(__file__).with_name('sequence.png'),dpi=160,bbox_inches='tight')
