import json,math,numpy as np
from functools import lru_cache
# load screening base data, functions for shell and hydrodynamic calculation; no earlier search
s=open('inspect/pressure_opt_8s.py').read();exec(s[:s.rindex('rs=[]')],globals())
# Existing pack rows: 65.2-mm maximum cell length, 19.3 nominal pitch, 3.5 mm bare wall clearance.
@lru_cache(None)
def lattice(pitch):
 pts=sorted([(i*pitch+(j%2)*pitch/2,j*pitch*math.sqrt(3)/2) for j in range(-15,16) for i in range(-15,16)],key=lambda p:(math.hypot(*p),p))
 return np.array(sorted(math.hypot(*p) for p in pts if p[1]>1e-6 or abs(p[1])<1e-6 and p[0]>1e-6))
@lru_cache(None)
def packnew(ro,t,th,nn,gn,px,pr):
 rads=lattice(pr);dep=np.arange(90,ro-29,.5);xs=-dep[:,None]+px*np.arange(12)[None,:];rb=np.minimum(ro-t,np.sqrt(np.maximum(0,(ro-th)**2-np.maximum(0,-xs+1)**2)))
 cap=2*np.searchsorted(rads,rb-9.15-3.5,side='right');cap=cap//gn*gn;cs=np.cumsum(cap,axis=1);ok=(cs>=nn)&(cap[:,0,None]>0)
 if not ok.any():return
 ends=xs+65.2;idx=np.argmin(np.where(ok,ends,np.inf));j,i=np.unravel_index(idx,ok.shape);rem=nn;rows=[]
 for kk in range(i+1):
  ct=int(min(rem,cap[j,kk]));rows.append(dict(start=float(xs[j,kk]),count=ct,R=float(rb[j,kk])));rem-=ct
 return float(ends[j,i]),float(dep[j]),rows
def trans_saving(ro,t,th,T):
 d=(np.arange(3000)+.5)*ro/3000;ri=np.sqrt(np.maximum(0,(ro-th)**2-d*d));u=np.clip((d-12)/T,0,1);u=u*u*(3-2*u);r1=(ro-t)*(1-u)+ri*u;u0=np.clip((d-12)/70,0,1);u0=u0*u0*(3-2*u0);r0=(ro-t)*(1-u0)+ri*u0
 return 2700*2*np.pi*np.sum(r1*r1-r0*r0)*ro/3000*1e-9
def newcalc(ro,t,th,cp,px,pr,clear=410):
 nc=8*cp;npow=1704;C=packnew(ro,t,th,nc,8,px,pr);Q=packnew(ro,t,th,npow,24,px,pr)
 if not C or not Q:return
 Lc=math.ceil((C[0]+Q[0]+clear)/5)*5
 s0=strengthbest(ro,t,th,Lc)
 if s0 is None:return
 vr,n,b,h,st=s0;vv,ve=endvol(ro,t,th);r=ro/1000;tt=t/1000;hh=th/1000;lc=Lc/1000
 massshell=2700*(math.pi*(r*r-(r-tt)**2)*lc+vv+vr)+7-trans_saving(ro,t,th,40)
 Vp=math.pi*r*r*lc+4/3*math.pi*r**3;Vr=ve+vr+baseext;Vdis=Vdis0-(math.pi*.23**2*.805+4/3*math.pi*.23**3+.004455637198687801)+Vp+Vr
 E=70e9;po=.33;ri=r-tt;A=-pw*r*r/(r*r-ri*ri);B=-pw*r*r*ri*ri/(r*r-ri*ri);sr=A-B/r**2;sk=A+B/r**2;sz=A;shc=-math.pi*r*r*lc*(2*(sk-po*(sr+sz))/E+(sz-po*(sr+sk))/E)
 ri=r-hh;A=-pw*r**3/(r**3-ri**3);B=-pw*r**3*ri**3/(r**3-ri**3);sr=A-B/r**3;sk=A+B/(2*r**3);shh=-4/3*math.pi*r**3*3*(sk-po*(sr+sk))/E
 mfix=fixed0+.0455*(nc+npow-3262)+massshell-shell0
 vb=(mfix-f*(Vdis+Vwet)-rho*(Vext-Vwet+eps*(Vdis+Vwet)-shc-shh))/(rho*(1-eps)-f)
 foam=vb-Vdis-Vwet;m=mfix+f*foam;lm=(vb-Vn-Vt)/(math.pi*R**2);L=Ln+lm+Lt;Sd=Sends+math.pi*.5*lm
 if Ln+lm<lc+2*r+.185:return
 u=k*kv;dyn=.5*rho*u*u;Rt=1.15*dyn*Sd*(cf(u,L)+cr(k*np.sqrt(2.34/L)))+dyn*(2*.046*.032*1.2+.06885*.02+.0006);pin=47*Rt/grav+.4*(Rt/grav)**2+20
 tc=nc*8.14*.8*.9/151;tp=npow*8.14*.8*.95/pin;ra=np.minimum(tc,tp)*k*1.852;i=int(np.argmax(ra))
 return dict(ro=ro,t=t,th=th,cp=cp,nc=nc,npow=npow,px=px,pr=pr,packc=C,packp=Q,Lc=Lc,L=L,m=m,ms=massshell,foam=foam*f,range=float(ra[i]),k=float(k[i]),n=n,b=b,h=h,Vr=Vr,st=st,clearance=clear)
rs=[]
for pr in (19.3,19.1,19.0):
 for px in (70.2,69.2,68.7,68.2,67.7,67.2):
  for ro in (229.5,230.,230.5,231.5,233.,235.):
   for cp in (152,153,154):
    r=newcalc(ro,21. if ro<235 else 21.5,12.5 if ro<235 else 13.,cp,px,pr)
    if r and r['range']>=200:rs.append(r)
rs.sort(key=lambda r:r['m'])
for pr in (19.3,19.1,19.0):
 for px in (70.2,69.2,68.7,68.2,67.7,67.2):
  r=next((r for r in rs if r['pr']==pr and r['px']==px),None)
  if r:print({k:round(v,4) if isinstance(v,float) else v for k,v in r.items() if k not in ['packc','packp','st']})
json.dump(rs,open('inspect/support_compact_scan.json','w'),indent=2)
