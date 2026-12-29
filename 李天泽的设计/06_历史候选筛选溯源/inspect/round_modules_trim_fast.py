import json,math,copy,numpy as np
from pathlib import Path
src=Path('inspect/external_trim_final.py').read_text();exec(src[:src.index("base=json.load")],globals())
data=json.load(open('inspect/round_modules_fast.json'))
out=[]
for rec in data:
 a=rec['structure'];nc=8*rec['cp']
 body2=body.replace('1232',str(nc)).replace('/2936',f'/{nc+1704}')
 perf2=perf.replace('1232',str(nc)).replace("best=max((point(float(k)) for k in np.arange(2,3.0001,.001)),key=lambda a:a['range'])","from scipy.optimize import minimize_scalar\nkk=minimize_scalar(lambda k:-point(k)['range'],bounds=(2,3),method='bounded').x;best=max((point(k) for k in [2.,3.,kk]),key=lambda a:a['range'])")
 for lead in [.5,1.,1.5]:
  ns=baseNS.copy();ns.update(a=a,lead_value=lead,off_dvl=.015,off_sonar=.010);exec(body2,ns)
  if ns['camin']>ns['camax']:continue
  ev=ns['evaluate'];lo=ns['camin'];hi=ns['camax']
  for orient in ('front','rear'):
   for fore in np.arange(.25,lead-.25+.001,.25):
    f=lambda ca:(lambda r:r['SG']-r['SB'])(ev(ca,orient,.010,float(fore)))
    if f(lo)*f(hi)>0:continue
    r=ev(ns['brentq'](f,lo,hi),orient,.010,float(fore))
    if r['BG']<=0:continue
    if min(r['sdvl']-.056,r['ssonar']-.067,r['sD']-.085)<r['headend']+.005-1e-8:continue
    if max(r['sdvl']+.056,r['ssonar']+.067,r['sD']+.085)>ns['be']-.005+1e-8:continue
    ns['r']=r;exec(perf2,ns)
    if ns['best']['range']<200:continue
    g={k:ns[k] for k in ('L','Ln','Lm','Lt','lc','be','mass','Vdeep','Vfoam','shrink','Vbody')}
    out.append(dict(cp=rec['cp'],lead=lead,structure=a,geometry={**g,**r},best=ns['best'],vmax=ns['vmax'],foam_mass=ns['f']*ns['Vfoam']))
    break
out.sort(key=lambda x:x['geometry']['mass'])
for r in out[:15]:
 a=r['structure'];g=r['geometry'];print('mass',round(g['mass'],4),'ro',a['ro'],'wall',a['t'],'length',a['L']+2*a['ro'],'cp',r['cp'],'lead',r['lead'],'body',round(g['L']*1000,2),'bg',round(g['BG']*1000,3),'range',round(r['best']['range'],3),'orient',g['orient'],'check',sum(q['mass'] for q in g['rows'])-g['mass'],flush=True)
print('shortest:')
for r in sorted(out,key=lambda x:(x['structure']['L']+2*x['structure']['ro'],x['geometry']['mass']))[:8]:
 a=r['structure'];g=r['geometry'];print('mass',round(g['mass'],4),'ro',a['ro'],'wall',a['t'],'length',a['L']+2*a['ro'],'cp',r['cp'],'lead',r['lead'],'body',round(g['L']*1000,2),'bg',round(g['BG']*1000,3),'range',round(r['best']['range'],3),flush=True)
# save pareto candidates only
pareto=[]
for r in out:
 a=r['structure'];l=a['L']+2*a['ro'];m=r['geometry']['mass']
 if not any(p['structure']['L']+2*p['structure']['ro']<=l and p['geometry']['mass']<=m for p in pareto):pareto.append(r)
json.dump(pareto,open('inspect/round_modules_pareto_fast.json','w'),indent=2,ensure_ascii=False)
