from pathlib import Path
import numpy as np,math,json
from scipy.optimize import brentq
from functools import lru_cache
from itertools import product
P=Path.cwd()
pitch=19.3; cellR=9.15;length=65.2;pitchx=70.2
points=sorted([(i*pitch+(j%2)*pitch/2,j*pitch*math.sqrt(3)/2) for j in range(-15,16) for i in range(-15,16)],key=lambda p:(math.hypot(*p),p))
pairs=[p for p in points if p[1]>1e-6 or abs(p[1])<1e-6 and p[0]>1e-6]
def bore(d,ro,t,th):
 if d<=12:return ro-t
 ri=math.sqrt(max(0,(ro-th)**2-d*d))
 if d<52:
  u=(d-12)/40;u=u*u*(3-2*u);return (ro-t)*(1-u)+ri*u
 return ri
@lru_cache(None)
def group(ro,t,th,n,groupn):
 best=[]
 for depth in np.arange(80,191,.5):
  remaining=n;rows=[]
  for i in range(20):
   x=-depth+i*pitchx;r=min(bore(max(0,-u),ro,t,th) for u in [x-1,x+length+1]+[v for v in [-52,-12,0] if x-1<=v<=x+length+1])
   cap=2*sum(math.hypot(*p)+cellR+3.5<=r for p in pairs)
   ncell=int(min(remaining,cap//groupn*groupn))
   if ncell<=0:break
   rows.append(dict(start=float(x),count=ncell,R=r,cap=cap));remaining-=ncell
   if remaining==0:
    end=x+length;best.append((end,depth,rows));break
 return sorted(best,key=lambda q:q[0])
if __name__=="__main__":
 for ro,t,th,ele in [(215,20,12,555),(220,20.5,12.5,400),(222,21,13,400)]:
  for npow in [32,34,36]:
   C=group(ro,t,th,1176,14)[0];Q=group(ro,t,th,70*npow,npow)[0];lc=C[0]+Q[0]+ele+12
   print(ro,t,npow,'lc',round(lc,2),'control',[(r['start'],r['count']) for r in C[2]],'power',[(r['start'],r['count']) for r in Q[2]])
