from pathlib import Path
import numpy as np,math,json
P=Path.cwd();src=(P/'inspect/axisym_fem.py').read_text()
src=src.replace('Lc=875.;TRANS=20.;TC=20.;TH=12.','Lc=690.;TRANS=40.;TC=21.;TH=12.5;RO=235.;BW=60.;RH=9.5;NR=3;FL=25.')
i=src.index('def profiles');j=src.index('def solve',i)
src=src[:i]+'''def profiles(s,kind):
 d=max(0,-s,s-Lc);ro=RO if d==0 else math.sqrt(max(0,RO**2-d*d))
 if d==0:ri=RO-TC
 else:
  rs=math.sqrt(max(0,(RO-TH)**2-d*d))
  if d<=12:ri=RO-TC
  elif d<12+TRANS:
   u=(d-12)/TRANS;u=u*u*(3-2*u);ri=(RO-TC)*(1-u)+rs*u
  else:ri=rs
 # continuous flange surrogate: 245. outer radius, smooth taper, pressure bearing shoulder, no holes
 e=min(abs(s),abs(s-Lc))
 if e<=18:ro=max(ro,245.)
 elif e<25:
  u=(e-18)/7;u=u*u*(3-2*u);ro=ro+(245.-ro)*(1-u)
 if 0<=s<=Lc:
  for c in np.arange(1,NR+1)*Lc/(NR+1):
   e=abs(s-c)
   if e<=BW/2-4:ro=max(ro,RO+RH)
   elif e<BW/2:
    u=(e-(BW/2-4))/4;u=u*u*(3-2*u);ro=max(ro,RO+RH*(1-u))
 return ri,ro
''' +src[j:]
src=src.replace('start,end=-215.,Lc+215;','start,end=-235.,Lc+235.;')
i=src.index("  ss+=[-(215-TH)");j=src.index(' ss=np.unique',i)
src=src[:i]+'''  ss +=[-(RO-TH),-12-TRANS,-25,-18,-12,0,18,25,Lc-25,Lc-18,Lc,Lc+12,Lc+18,Lc+25,Lc+12+TRANS,Lc+RO-TH]
  for c in np.arange(1,NR+1)*Lc/(NR+1):ss += [c-BW/2,c-BW/2+4,c,c+BW/2-4,c+BW/2]
'''+src[j:]
src=src.replace('cent[:,0]<215','cent[:,0]<235.').replace("P/f'inspect/fem_{kind}_T{TRANS}_t{TC}_{dx}_{nr}.npz'","P/f'inspect/round_modules_fem_{dx}_{nr}.npz'")
ns={'__name__':'d460'};exec(src,ns)
out=[]
for dx,nr in [(1.,8),(.5,10)]:
 r=ns['solve']('hull',dx,nr);out.append(r);print(r,flush=True)
# nominal volume per component and geometrical flange/transition extra
from scipy.integrate import quad
ns['TC']=21.5;ns['TH']=13.;ns['RH']=10.
f=ns['profiles'];V=quad(lambda s:math.pi*(f(s,'hull')[1]**2-f(s,'hull')[0]**2),-235.,690+235.,limit=250,epsabs=.01)[0]
print('nominal continuous solid mass',V*2700/1e9,flush=True)
json.dump(dict(results=out,continuous_mass=V*2700/1e9),open('inspect/round_modules_fem.json','w'),indent=2)
