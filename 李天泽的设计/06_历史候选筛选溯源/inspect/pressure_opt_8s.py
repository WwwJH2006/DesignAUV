import math, numpy as np,json
from functools import lru_cache
# previous performance model, base geometry and pack coordinates
s=open('inspect/battery_voltage_screen.py').read();exec(s[:s.index('rs=[]')].split('def evaluate(s,p,c):')[0],globals())
st=open('inspect/diameter_opt_fine.py').read();ns={'math':math,'np':np,'E':70000.,'sy':240.,'p':15.082875};exec(st[st.index('def strength('):st.index('old=json.load')],ns)
pw=1025*9.81*1000
@lru_cache(None)
def pack(ro,t,th,nn,gn):
 dep=np.arange(90,ro-29,.5);xs=-dep[:,None]+70.2*np.arange(12)[None,:];rb=np.minimum(ro-t,np.sqrt(np.maximum(0,(ro-th)**2-np.maximum(0,-xs+1)**2)))
 cap=2*np.searchsorted(rads,rb-cellR-3.5,side='right');cap=cap//gn*gn;cs=np.cumsum(cap,axis=1);ok=(cs>=nn)&(cap[:,0,None]>0)
 if not ok.any():return None
 ends=xs+65.2;idx=np.argmin(np.where(ok,ends,np.inf));j,i=np.unravel_index(idx,ok.shape);rem=nn;rows=[]
 for kk in range(i+1):
  ct=int(min(rem,cap[j,kk]));rows.append(dict(start=float(xs[j,kk]),count=ct,R=float(rb[j,kk])));rem-=ct
 return float(ends[j,i]),float(dep[j]),rows
@lru_cache(None)
def endvol(ro,t,th):
 d=(np.arange(2000)+.5)*ro/2000;h=ro/2000
 r0=np.sqrt(np.maximum(0,ro**2-d*d));r1=np.sqrt(np.maximum(0,(ro-th)**2-d*d));u=np.clip((d-12)/70,0,1);u=u*u*(3-2*u);ri=(ro-t)*(1-u)+r1*u
 a=np.clip((d-18)/7,0,1);a=a*a*(3-2*a);rr=r0+(ro+10-r0)*(1-a)
 # flange on cylinder sides
 dd=(np.arange(300)+.5)*25/300;w=np.clip((dd-18)/7,0,1);w=w*w*(3-2*w);rc=ro+10*(1-w)
 vc=2*np.pi*np.sum(rc**2-ro**2)*25/300*1e-9
 mh=2*np.pi*np.sum(rr**2-ri**2)*h*1e-9
 ve=2*np.pi*np.sum(rr**2-r0**2)*h*1e-9+vc
 return mh+vc,ve
@lru_cache(None)
def rings(ro,n,b,h):
 u=(np.arange(500)+.5)/500;hh=h*u*u*(3-2*u)
 return n*math.pi*((b-8)*((ro+h)**2-ro**2)+8*np.mean((ro+hh)**2-ro**2))*1e-9
@lru_cache(None)
def strengthbest(ro,t,th,Lc):
 candidates=[]
 for n in range(3,9):
  for b in range(25,66,5):
   if Lc/(n+1)-b<25:continue
   for h in range(6,min(14,int(246-ro)+1)):
    if max(ro+10,ro+h)>246:continue
    st=ns['strength'](ro,Lc,t,th,n,b,h)
    if st['margin']<1.03:continue
    candidates.append((rings(ro,n,b,h),n,b,h,st))
 return min(candidates,key=lambda q:q[0]) if candidates else None
# calibrate old volume estimate to exact original pressure external volume, using same geometry.
ev,ex=endvol(230,21,12.5)
# original mass geometry baseline measured from prior model, external volume approximation is close but preserve known baseline.
baseext=.004045466912404353-(ex+rings(230,5,35,12))
print('volume baseline delta',baseext,flush=True)
def calc(ro,t,th,cp,clear):
 nc=8*cp;npow=1704;C=pack(ro,t,th,nc,8);Q=pack(ro,t,th,npow,24)
 if C is None or Q is None:return
 Lc=math.ceil((C[0]+Q[0]+clear)/5)*5
 s0=strengthbest(ro,t,th,Lc)
 if s0 is None:return
 vr,n,b,h,st=s0
 vv,ve=endvol(ro,t,th);r=ro/1000;tt=t/1000;hh=th/1000;lc=Lc/1000
 massshell=2700*(math.pi*(r*r-(r-tt)**2)*lc+vv+vr)+7
 Vp=math.pi*r*r*lc+4/3*math.pi*r**3;Vr=ve+vr+baseext
 # exact pressure volume and reduction
 Vdis=Vdis0-(math.pi*.23**2*.805+4/3*math.pi*.23**3+.004455637198687801)+Vp+Vr
 E=70e9;po=.33;ri=r-tt;A=-pw*r*r/(r*r-ri*ri);B=-pw*r*r*ri*ri/(r*r-ri*ri);sr=A-B/r**2;sk=A+B/r**2;sz=A;shc=-math.pi*r*r*lc*(2*(sk-po*(sr+sz))/E+(sz-po*(sr+sk))/E)
 ri=r-hh;A=-pw*r**3/(r**3-ri**3);B=-pw*r**3*ri**3/(r**3-ri**3);sr=A-B/r**3;sk=A+B/(2*r**3);shh=-4/3*math.pi*r**3*3*(sk-po*(sr+sk))/E
 mfix=fixed0+.0455*(nc+npow-3262)+massshell-shell0
 vb=(mfix-f*(Vdis+Vwet)-rho*(Vext-Vwet+eps*(Vdis+Vwet)-shc-shh))/(rho*(1-eps)-f)
 foam=vb-Vdis-Vwet;m=mfix+f*foam;lm=(vb-Vn-Vt)/(math.pi*R**2);L=Ln+lm+Lt;Sd=Sends+math.pi*.5*lm
 if Ln+lm<lc+2*r+.185:return
 u=k*kv;dyn=.5*rho*u*u;Rt=1.15*dyn*Sd*(cf(u,L)+cr(k*np.sqrt(2.34/L)))+dyn*(2*.046*.032*1.2+.06885*.02+.0006);pin=47*Rt/grav+.4*(Rt/grav)**2+20
 tc=nc*8.14*.8*.9/151;tp=npow*8.14*.8*.95/pin;ra=np.minimum(tc,tp)*k*1.852;i=int(np.argmax(ra))
 return dict(ro=ro,t=t,th=th,cp=cp,nc=nc,npow=npow,packc=C,packp=Q,Lc=Lc,L=L,m=m,ms=massshell,foam=foam*f,range=float(ra[i]),k=float(k[i]),tc=tc,tp=float(tp[i]),n=n,b=b,h=h,Vr=Vr,st=st,clearance=clear)
rs=[]
for ro in np.arange(228,236.01,.5):
 for t in np.arange(20.5,22.01,.5):
  if ro-t<208:continue
  for th in [12.,12.5,13.]:
   # cheap membrane precheck to skip incompatible candidates
   sc=math.sqrt(3)*15.082875*ro**2/(ro**2-(ro-(t-.5))**2);sh=1.5*15.082875*ro**3/(ro**3-(ro-(th-.5))**3)
   if max(sc,sh)>160/1.03:continue
   for cp in range(150,157):
    r=calc(float(ro),float(t),float(th),cp,410)
    if r and r['range']>=200:rs.append(r)
 print('checked D',ro*2,'passing',len(rs),flush=True)
rs.sort(key=lambda r:r['m'])
for r in rs[:20]:print({k:round(v,5) if isinstance(v,float) else v for k,v in r.items() if k not in ['packc','packp','st']},flush=True)
json.dump(rs,open('inspect/pressure_opt_8s.json','w'),indent=2)
