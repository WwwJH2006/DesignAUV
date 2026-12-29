import json,math,numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.integrate import quad
from scipy.optimize import brentq
from pathlib import Path
from openpyxl import load_workbook
from functools import lru_cache
from independent_search import pairs,cellR
D=json.load(open('inspect/design460_light.json'));g=D['geometry'];a=D['structure'];rads=np.array(sorted([math.hypot(*x) for x in pairs]));rho=1025;f=390;grav=9.81;eps=.01;R=.25;Ln=g['Ln'];Lt=g['Lt'];Vn=g['buoy'][0][0];Vt=g['buoy'][2][0];Vbody0=sum(t[0] for t in g['buoy'][:3]);Vwet=-sum(t[0] for t in g['buoy'][6:10]);Vext=sum(t[0] for t in g['buoy'][3:6]);Vdis0=Vbody0-g['foam_volume']-Vwet
shell0=a['mass'];cv=math.pi*.23**2;cm=math.pi*(.23**2-.209**2)*2700;fixed0=g['mass']-g['foam_mass']
w=load_workbook(next(Path('unpacked').glob('**/*.xlsx')),data_only=True).active;x=np.array([w.cell(i,6).value for i in range(10,21)])/1000;y=np.array([w.cell(i,7).value for i in range(10,21)])/1000
xt=x*Lt/.44;rt=y*.5/.26;rt[0]=.060
tail=PchipInterpolator(xt,rt);td=tail.derivative();fm=PchipInterpolator(x,y);dm=fm.derivative()
def nose(a,b):
 e=math.sqrt(1-(b/a)**2);return math.pi*b*b*(1+a/b/e*math.asin(e))
Sm=nose(.21,.13)+2*math.pi*.13*1.69+quad(lambda s:2*math.pi*fm(s)*math.sqrt(1+dm(s)**2),0,.44,points=x)[0]
Sends=nose(Ln,.25)+quad(lambda s:2*math.pi*tail(s)*math.sqrt(1+td(s)**2),0,Lt,points=xt)[0]
ks=np.arange(1,5.01,.5);rr=[3.72,8.13,14.2,21.89,31.21,42.12,54.64,68.74,84.42];kv=1852/3600;cf=lambda U,L:.075/(np.log10(U*L/1.3e-6)-2)**2
cr=PchipInterpolator(ks,[v/(.5*rho*(k*kv)**2*Sm)-cf(k*kv,2.34) for k,v in zip(ks,rr)])
@lru_cache(None)
def group(n,gn):
 dep=np.arange(90,201,.5);xs=-dep[:,None]+70.2*np.arange(12)[None,:];d=np.maximum(0,-xs+1);rb=np.minimum(209,np.sqrt(np.maximum(0,217.5**2-d**2)))
 cap=2*np.searchsorted(rads,rb-cellR-3.5,side='right');cap=cap//gn*gn
 cs=np.cumsum(cap,axis=1);ok=(cs>=n)&(cap[:,0,None]>0)
 ends=xs+65.2;idx=np.argmin(np.where(ok,ends,np.inf));j,i=np.unravel_index(idx,ok.shape)
 if not ok[j,i]:return None
 rem=n;rows=[]
 for k in range(i+1):
  ct=int(min(rem,cap[j,k]));rows.append(dict(start=float(xs[j,k]),count=ct,R=float(rb[j,k])));rem-=ct
 return float(ends[j,i]),float(dep[j]),rows
k=np.arange(2,3.00001,.001)
def evaluate(s,p,c):
 nc=7*c;npow=s*p;C=group(nc,14);Q=group(npow,p if p%2==0 else p*2)
 if Q is None or C is None:return
 # for odd p, total odd with odd s means no symmetrical disk assignment: skip.
 if sum(x['count'] for x in Q[2])!=npow:return
 Lc=math.ceil((C[0]+Q[0]+420)/5)*.005 # mm rounded to 5mm
 Lc=max(.6,Lc)
 ds=Lc-.805;ms=shell0+cm*ds
 dm=.0455*(nc+npow-3262);mfix=fixed0+dm+ms-shell0
 Vdis=Vdis0+cv*ds;shrink=g['shrink']*(Lc+0.46)/(0.805+.46)
 vb=(mfix-f*(Vdis+Vwet)-rho*(Vext-Vwet+eps*(Vdis+Vwet)-shrink))/(rho*(1-eps)-f)
 foam=vb-Vdis-Vwet;m=mfix+f*foam;lm=(vb-Vn-Vt)/(math.pi*R**2);L=Ln+lm+Lt;Sd=Sends+math.pi*.5*lm
 # reject if body can't contain pressure chamber plus available service space
 if lm+Ln< Lc+.46+.205:return
 u=k*kv;dyn=.5*rho*u*u;Rt=1.15*dyn*Sd*(cf(u,L)+cr(k*np.sqrt(2.34/L)))+dyn*(2*.046*.032*1.2+.06885*.02+.0006)
 pp=47*Rt/grav+.4*(Rt/grav)**2+20;tc=nc*8.14*.8*.9/151;tp=npow*8.14*.8*.95/pp;ra=np.minimum(tc,tp)*k*1.852;i=int(np.argmax(ra))
 return dict(s=s,p=p,c=c,nc=nc,npow=npow,packc=C,packp=Q,Lc=Lc,L=L,m=m,ms=ms,foam=foam*f,range=float(ra[i]),k=float(k[i]),R=float(Rt[i]),P=float(pp[i]),tc=tc,tp=float(tp[i]),current=1800/(3*s*.95),vol=vb)
rs=[]
for s in [70,71]:
 for p in range(22,29,2):
  for c in range(156,187,2):
   r=evaluate(s,p,c)
   if r:rs.append(r)
rs.sort(key=lambda r:r['m'])
print('lowest passing:')
for r in [r for r in rs if r['range']>=200][:12]:print({k:round(v,4) if isinstance(v,float) else v for k,v in r.items() if k not in ['packc','packp']})
print('fixed control:')
for r in [r for r in rs if r['c']==186 and r['s']==71]:print({k:round(v,4) if isinstance(v,float) else v for k,v in r.items() if k not in ['packc','packp']})
json.dump(rs,open('inspect/battery_voltage_screen.json','w'),indent=2)
