import json,math,copy,numpy as np
from pathlib import Path
src=Path('inspect/support_final.py').read_text()
head=src[:src.index('P=Path.cwd();')]+"P=Path.cwd();old=json.load(open('inspect/course_pressure_rebalance.json'))['geometry']\n"
body=src[src.index('rho=1025.'):src.index("print('base'")]
body=body.replace('Vr=0.003978938458077778','Vr=a["Vr"]')
body=body.replace('lead=2.5;tray=.5','lead=lead_value;tray=.5').replace('+(1232+1704-3262)*.0455','+(1232+1704-3262)*.0455+lead-2.5+.3')
body=body.replace("for k,gg,side in [('control' if orient=='front' else 'power',C,'front'),('power' if orient=='front' else 'control',Q,'rear')]:","for gg,side in [(C,'front'),(Q,'rear')]:").replace("groups.append(dict(kind=k,side=side","groups.append(dict(kind=row['kind'],side=side")
# DVL and its aperture move together; sonar electronics can move toward aft by 10 mm independently; actuator retains shaft proximity.
body=body.replace('ce=ca+lc;cp=ca+lc/2;sonar=', 'ce=ca+lc;cp=ca+lc/2;sdvl=sD+off_dvl;ssonar=sD+off_sonar;sonar=')
body=body.replace('(Vd,sD,.13),(Vs,sD,-.10)','(Vd,sdvl,.13),(Vs,ssonar,-.10)').replace('(Vdwin,sD,zwin)','(Vdwin,sdvl,zwin)').replace("ad('DVL',2.6,sD,.13);ad('声呐电子舱',2.6,sD,-.10)","ad('DVL',2.6,sdvl,.13);ad('声呐电子舱',2.6,ssonar,-.10)").replace('sD=sD,sonar=sonar','sD=sD,sdvl=sdvl,ssonar=ssonar,sonar=sonar')
body=body.replace("ad('控制线束',1.2,cp)","ad('控制线束',1.5,cp)")
body=body.replace('sf=.22;sa=be-.145','sf=.235;sa=be-.145')
perf=src[src.index('def nose(a,b):'):src.index("print('performance'")]
baseNS={};exec(head,baseNS)
base=json.load(open('inspect/space_relayout_final.json'))['structure'];unsplit=json.load(open('inspect/support_final.json'))['structure'];unsplit['Vr']=.003978938458077778
for k,gg in (('control',unsplit['c']),('power',unsplit['q'])):
 for row in gg[2]:row['kind']=k
results=[]
for name,a in [('split',base)]:
 for lead in [.5,1.,0.]:
  for dvl,son in [(0.,0.),(-.02,.010),(-.03,.010),(.015,.010)]:
   ns=baseNS.copy();ns.update(a=a,lead_value=lead,off_dvl=dvl,off_sonar=son);exec(body,ns)
   if ns['camin']>ns['camax']:continue
   ev=ns['evaluate'];lo=ns['camin'];hi=ns['camax']
   for fore in np.arange(0,lead+.001,.25):
    # Retain front and rear nominal adjustable mass for cases >=.5
    if lead>=.5 and (fore<.25 or lead-fore<.25):continue
    fun=lambda ca: (lambda r:r['SG']-r['SB'])(ev(ca,'front',.010,float(fore)))
    if fun(lo)*fun(hi)>0:continue
    r=ev(ns['brentq'](fun,lo,hi),'front',.010,float(fore))
    if r['BG']<=0:continue
    # both sensor full envelopes within flat-middle and beyond pressure hull 5 mm, actuator envelope 170 mm
    if min(r['sdvl']-.056,r['ssonar']-.067,r['sD']-.085)<r['headend']+.005-1e-8:continue
    if max(r['sdvl']+.056,r['ssonar']+.067,r['sD']+.085)>ns['be']-.005+1e-8:continue
    ns['r']=r;exec(perf,ns)
    g={k:ns[k] for k in ('L','Ln','Lm','Lt','lc','be','mass','Vdeep','Vfoam','shrink','Vbody')}
    results.append(dict(name=name,lead=lead,fore=float(fore),off_dvl=dvl,off_sonar=son,structure=a,geometry={**g,**r},best=ns['best'],vmax=ns['vmax'],foam_mass=ns['f']*ns['Vfoam']))
for name in ('split','unsplit'):
 for lead in [.5,1.,0.]:
  q=[r for r in results if r['name']==name and r['lead']==lead and r['best']['range']>=200]
  if not q:print(name,lead,'NO');continue
  r=max(q,key=lambda r:r['geometry']['be']-r['geometry']['headend'])
  g=r['geometry'];print(name,lead, 'mass',round(g['mass'],4),'L',round(g['L']*1000,2),'BG',round(g['BG']*1000,3),'service',round((g['be']-g['headend'])*1000,2),'fore',r['fore'],'dvl',r['off_dvl'],'son',r['off_sonar'],'range',round(r['best']['range'],3),flush=True)
json.dump(results,open('inspect/external_trim_final_options.json','w'),ensure_ascii=False,indent=2)
