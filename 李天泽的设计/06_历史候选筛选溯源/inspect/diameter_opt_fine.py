import numpy as np,math,json
from independent_search import pairs,cellR
from functools import lru_cache
rho=2700;E=70000.;sy=240.;p=15.082875
rads=np.array(sorted([math.hypot(*x) for x in pairs]))
@lru_cache(None)
def group(ro,t,th,hi,n,gn):
 ri=ro-t-hi;dep=np.arange(90,ro-29,.5);xs=-dep[:,None]+70.2*np.arange(12)[None,:];rb=np.minimum(ri,np.sqrt(np.maximum(0,(ro-th)**2-np.maximum(0,-xs+1)**2)))
 cap=2*np.searchsorted(rads,rb-cellR-3.5,side='right');cap=cap//gn*gn
 # first row must hold cells
 cs=np.cumsum(cap,axis=1);ok=(cs>=n)&(cap[:,0,None]>0)
 if not ok.any():return None
 ends=xs+65.2;idx=np.argmin(np.where(ok,ends,np.inf));j,i=np.unravel_index(idx,ok.shape)
 rem=n;rows=[]
 for k in range(i+1):
  ct=int(min(rem,cap[j,k]));rows.append(dict(start=float(xs[j,k]),count=ct,R=float(rb[j,k])));rem-=ct
 return (float(ends[j,i]),float(dep[j]),rows)
def strength(ro,L,t,th,nr,b,h):
 t-=.5;th-=.5;b-=.5;h-=.5;R=ro-t/2;l=L/(nr+1);F=b*h;alpha=1.285/math.sqrt(R*t);N=(math.cosh(alpha*l)-math.cos(alpha*l))/(math.sinh(alpha*l)+math.sin(alpha*l));n=np.arange(2,31,dtype=float)
 leff=np.minimum(l,1.556*math.sqrt(R*t)*N/np.sqrt(np.sqrt(1+.5*n**4*(t/R)**2)+n*n*(t/R)/math.sqrt(3)));As=leff*t;zc=(-As*t/2+F*h/2)/(As+F);I=leff*t**3/12+As*(-t/2-zc)**2+b*h**3/12+F*(h/2-zc)**2
 M=math.pi*R/(L+.8*ro);pe=E/(n*n-1+.5*M*M)*(t/R*(M*M/(M*M+n*n))**2+I*(n*n-1)**2/(R**3*l));pe0=float(min(pe));se=pe0*R/(t+F/l);sj=se if se<=sy/2 else sy*(1-sy/(4*se));pg=.83*sj*(t+F/l)/R
 u=.643*l/math.sqrt(R*t);pel=E*(t/R)**2*.6/(u-.37) if u>.37 else 1e5;sel=pel*R/t;sl=sel if sel<=sy/2 else sy*(1-sy/(4*sel));pl=.75*sl*t/R
 sc=math.sqrt(3)*p*ro**2/(ro**2-(ro-t)**2);sh=1.5*p*ro**3/(ro**3-(ro-th)**3);sr=p*R/(t+F/l)
 C=.93*th/(ro-th/2);phe=.84*E*C*C;seh=phe/(2*C);sjh=seh if seh<=sy/2 else sy*(1-sy/(4*seh));ph=.9*phe*sjh/seh
 return dict(cyl=sc,head=sh,ring_stress=sr,global_screen=pg,local_screen=pl,head_screen=ph,pe=pe0,n=int(n[np.argmin(pe)]),margin=min(160/sc,160/sh,144/sr,pg/(1.2*p),pl/p,ph/p))
old=json.load(open('inspect/design500_balance_v2.json'));basefix=old['geometry']['mass']-old['geometry']['foam_mass']-old['structure']['mass']
# constants from same design; exclude capsule and outside ring volume separately
r0=.25;Vother=math.pi*.056**2*.17+math.pi*.055**2*.134+3*(math.pi*.035**2*.145+.55/7850)+2.8/2700+.3/2700+.001+2.5/11340+.5/7850+7.5/2700
Vwet=3*.100*.075*.170-3*(math.pi*.035**2*.145+.55/7850)+.00043628122327191247+.0012-2.5/11340-.5/7850
Vext=.0007812416299999999+.001472+.0006
def calc(ro,t,th,L,mp,ringvol,f):
 r=ro/1000;t=t/1000;th=th/1000;lc=L/1000;Vp=math.pi*r*r*lc+4/3*math.pi*r**3;Vdis=Vp+Vother+ringvol
 p=1025*9.81*1000;E=70e9;nu=.33;ri=r-t;A=-p*r*r/(r*r-ri*ri);B=-p*r*r*ri*ri/(r*r-ri*ri);sr=A-B/r**2;st=A+B/r**2;sz=A;shc=-math.pi*r*r*lc*(2*(st-nu*(sr+sz))/E+(sz-nu*(sr+st))/E)
 ri=r-th;A=-p*r**3/(r**3-ri**3);B=-p*r**3*ri**3/(r**3-ri**3);sr=A-B/r**3;st=A+B/(2*r**3);shh=-4/3*math.pi*r**3*3*(st-nu*(sr+st))/E
 shrink=shc+shh;eps=.01;mfix=basefix+mp
 vb=(mfix-f*(Vdis+Vwet)-1025*(Vext-Vwet+eps*(Vdis+Vwet)-shrink))/(1025*(1-eps)-f)
 vf=vb-Vdis-Vwet;m=mfix+f*vf
 return m,f*vf,vf,vb,shrink
out=[]
for ro in (222.5,227.5,228,229,231,232,232.5,237.5,242.5,247.5):
 ans=[]
 for ring in ('outer','inner'):
  if ring=='outer' and ro>=245:continue
  for t in np.arange(math.ceil(ro*.09*2)/2,ro*.105+.1,.5):
   for th in np.arange(math.ceil(ro*.052*2)/2,ro*.061+.1,.5):
    for h in range(5,14):
     if ring=='outer' and ro+h>244:continue
     hi=h if ring=='inner' else 0
     if ro-t-hi<199.5:continue
     c=group(ro,t,th,hi,1302,14);q=group(ro,t,th,hi,1960,28)
     if c is None or q is None:continue
     L=math.ceil((c[0]+q[0]+416)/5)*5
     for n in range(4,11):
      for b in range(20,66,5):
       if L/(n+1)-b<25:continue
       s=strength(ro,L,t,th,n,b,h)
       if s['margin']<1.03:continue
       mc=math.pi*(ro**2-(ro-t)**2)*L*rho/1e9;mh=4/3*math.pi*(ro**3-(ro-th)**3)*rho/1e9
       mr=n*math.pi*((ro+h)**2-ro**2)*b*rho/1e9 if ring=='outer' else n*math.pi*((ro-t)**2-(ro-t-h)**2)*b*rho/1e9
       mp=mc+mh+mr+15
       m,fm,fv,vb,shrink=calc(ro,t,th,L,mp,mr/2700 if ring=='outer' else 0,390)
       m2,fm2,fv2,vb2,_=calc(ro,t,th,L,mp,mr/2700 if ring=='outer' else 0,425)
       ans.append(dict(ro=ro,ring=ring,t=t,th=th,h=h,b=b,nr=n,L=L,mc=mc,mh=mh,mr=mr,mass=mp,c=c,q=q,whole390=m,foam390=fm,vol390=fv,body390=vb,whole425=m2,foam425=fm2,vol425=fv2,body425=vb2,**s))
 ans.sort(key=lambda x:x['whole390']);out.extend(ans[:80]); print('D',ro*2,'n',len(ans),'best',[(r['ring'],r['t'],r['th'],r['L'],r['nr'],r['b'],r['h'],round(r['mass'],2),round(r['whole390'],2),round(r['whole425'],2),round(r['foam390'],2)) for r in ans[:2]],flush=True)
json.dump(out,open('inspect/diameter_opt_fine.json','w'),indent=2)
