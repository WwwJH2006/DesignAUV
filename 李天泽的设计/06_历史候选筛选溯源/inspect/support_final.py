import json,math,numpy as np
from pathlib import Path
from scipy.integrate import quad
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq
from openpyxl import load_workbook
from independent_search import pairs
P=Path.cwd();a=next(q for q in json.load(open('inspect/diameter_opt.json')) if q['ro']==230);old=json.load(open('inspect/course_pressure_rebalance.json'))['geometry'];a.update({'ro': 231.5, 't': 21.0, 'th': 12.5, 'L': 725, 'c': [107.80000000000003, 163.5, [{'start': -163.5, 'count': 160, 'R': 144.57091685397862}, {'start': -94.8, 'count': 336, 'R': 196.93491310582795}, {'start': -26.099999999999994, 'count': 376, 'R': 210.5}, {'start': 42.60000000000002, 'count': 360, 'R': 210.5}]], 'q': [206.7, 202.0, [{'start': -202.0, 'count': 24, 'R': 82.17055433669655}, {'start': -133.3, 'count': 240, 'R': 172.98702263464736}, {'start': -64.6, 'count': 360, 'R': 208.94410735888198}, {'start': 4.100000000000023, 'count': 360, 'R': 210.5}, {'start': 72.80000000000001, 'count': 360, 'R': 210.5}, {'start': 141.5, 'count': 360, 'R': 210.5}]], 'mass': 98.1048463121034, 'continuous_solid_mass': 91.1048463121034, 'fitting_allowance': 7, 'nr': 3, 'b': 50, 'h': 13, 'cyl': 154.3403972779431, 'head': 153.29581826968152, 'ring_stress': 139.54649851297762, 'global_screen': 18.869089136814132, 'local_screen': 16.32812445941444, 'head_screen': 20.498056925652744, 'pe': 52.46331696956846, 'n': 2, 'margin': 1.0319141041479318})
rho=1025.;f=390.;g=9.81;E=70e9;nu=.33;ro=.25;rp=a["ro"]/1000;zoff=.25-rp-a["h"]/1000-.004;tc=a['t']/1000;th=a['th']/1000;lc=a['L']/1000;Ln=.21*.5/.26;Lt=.45
w=load_workbook(next(P.glob('unpacked/**/*.xlsx')),data_only=True).active
x=np.array([w.cell(i,6).value for i in range(10,21)])/1000;y=np.array([w.cell(i,7).value for i in range(10,21)])/1000;xt=x*Lt/.44;rt=y*.5/.26;rt[0]=.060;tail=PchipInterpolator(xt,rt);taild=tail.derivative();Vn=2/3*math.pi*ro**2*Ln;Vt=quad(lambda x:math.pi*tail(x)**2,0,Lt)[0];tailbar=quad(lambda x:x*math.pi*tail(x)**2,0,Lt)[0]/Vt
Vp=math.pi*rp**2*lc+4/3*math.pi*rp**3;Vr=0.003978938458077778
# Elastic volume change based on outer strains at operating pressure, no external ring volume.
p=rho*g*1000
ri=rp-tc;A=-p*rp**2/(rp**2-ri**2);B=-p*rp**2*ri**2/(rp**2-ri**2);sr=A-B/rp**2;st=A+B/rp**2;sz=A
shrink_cyl=-math.pi*rp**2*lc*(2*(st-nu*(sr+sz))/E+(sz-nu*(sr+st))/E)
ri=rp-th;A=-p*rp**3/(rp**3-ri**3);B=-p*rp**3*ri**3/(rp**3-ri**3);sr=A-B/rp**3;st=A+B/(2*rp**3)
shrink_head=-4/3*math.pi*rp**3*3*(st-nu*(sr+st))/E;shrink=shrink_cyl+shrink_head
Vd=math.pi*.056**2*.17;Vs=math.pi*.055**2*.134;Vsonar=2*.5*.046*.032;Va=3*(math.pi*.035**2*.145+.55/7850);Vgear=3*.100*.075*.170-Va;Vlink=2.8/2700;Vdepth=.3/2700;Vfin=old['volume_fin'];Vpropin=.001;Vpropout=.0006;Vdwin=old['dvl_window_volume'];zwin=.231503694
lead=2.5;tray=.5;vl=lead/11340;vtray=tray/7850;vpocket=.0012;vwet=vpocket-vl-vtray
# All inside pressure-volume items are excluded once through Vp. Side sonar and fins external.
Vframe=7.5/2700
Vdis=Vp+Vr+Vd+Vs+Va+Vlink+Vdepth+Vpropin+vl+vtray+Vframe
Vwet=Vgear+Vdwin+vwet
Vext=Vfin+Vsonar+Vpropout
# Fixed mass based on previous design's actual tabulated equipment mass budget with new pressure structure.
mfix=old['mass']-next(q['mass'] for q in old['rows'] if q['name']=='浮力材料')-old['pressure_mass']+a['mass']+(1232+1704-3262)*.0455
eps=.01
# mfix+f*(Vbody-Vdis-Vwet)=rho*(Vbody+Vext-Vwet-eps*(Vbody-Vdis-Vwet)-shrink)
Vbody=(mfix-f*(Vdis+Vwet)-rho*(Vext-Vwet+eps*(Vdis+Vwet)-shrink))/(rho*(1-eps)-f)
Vfoam=Vbody-Vdis-Vwet;Lm=(Vbody-Vn-Vt)/(math.pi*ro**2);be=Ln+Lm;L=be+Lt;Vdeep=Vbody+Vext-Vwet-eps*Vfoam-shrink;mass=mfix+f*Vfoam
# rectangular device bay immediately ahead of tail (170mm radial DVL, 112mm axial, electronics 134mm). 
# keep 220 mm service bay behind spherical head, motor spans last 231.4mm inside tail.
camin=Ln;camax=be-lc-rp-.185
sD=be-.090; sfin=L-.232; sfshaft=L-.249; sprop=L-.05345; # center of full prop near duct front; actual CoG not specified
# forward and aft paired adjustable pockets in free fore/aft spaces, z below axis.
sf=.22;sa=be-.145;zlead=.15
# exact centroid of wet spaces and equipment; relative coordinate s positive aft.
def evaluate(ca,orient,shift=0.,leadfore=1.25):
 ce=ca+lc;cp=ca+lc/2;sonar=min(max(cp,Ln+.260),be-.260);zf=-.11933333333
 C,Q=(a['c'],a['q']) if orient=='front' else (a['q'],a['c'])
 groups=[]
 for k,gg,side in [('control' if orient=='front' else 'power',C,'front'),('power' if orient=='front' else 'control',Q,'rear')]:
  for row in gg[2]:
   ss=ca+(row['start']+32.6)/1000 if side=='front' else ce-(row['start']+32.6)/1000
   groups.append(dict(kind=k,side=side,s=ss,count=row['count'],R=row['R'],points=[list(p) for p in pairs[:row['count']//2]]+[[-p[0],-p[1]] for p in pairs[:row['count']//2]]))
 cg=lambda k:sum(q['s']*q['count'] for q in groups if q['kind']==k)/sum(q['count'] for q in groups if q['kind']==k)
 em=(ca+C[0]/1000+.005+ce-Q[0]/1000-.005)/2
 zmain=.0682+shift+zoff;zins=-.1093+shift+zoff
 sbody=(Vn*Ln*.625+math.pi*ro**2*Lm*(Ln+Lm/2)+Vt*(L-tailbar))/Vbody
 # displacement components excluded from foam, including paired ballast compartments 
 # two equal-volume cavities (lead division changes water fraction).
 trayfore=tray/2;trayaft=tray/2;lf=leadfore/11340;la=(lead-leadfore)/11340
 Vwf=vpocket/2-lf-trayfore/7850;Vwa=vpocket/2-la-trayaft/7850
 sframef=ca-rp-.035;sframer=ce+rp+.035
 parts=[(1.5/2700,sframef,.16),(2.5/2700,sframer,.16),(3.5/2700,sfshaft,.07),(Vp+Vr,cp,zoff),(Vd,sD,.13),(Vs,sD,-.10),(Va,sD,zf),(Vlink,(sD+sfshaft)/2,0),(Vdepth,sD,-.03),(Vpropin,L-.12,0),(lf+trayfore/7850,sf,zlead),(la+trayaft/7850,sa,zlead)]
 wets=[(Vdwin,sD,zwin),(Vgear,sD,zf),(Vwf,sf,zlead),(Vwa,sa,zlead)]
 SF=(Vbody*sbody-sum(v*s for v,s,z in parts+wets))/Vfoam;ZF=-sum(v*z for v,s,z in parts+wets)/Vfoam
 buoy=[(Vn,Ln*.625,0),(math.pi*ro**2*Lm,Ln+Lm/2,0),(Vt,L-tailbar,0),(Vfin,sfin,0),(Vsonar,sonar,.266*math.sin(math.radians(25))),(Vpropout,L+.07,0)]+[(-v,s,z) for v,s,z in wets]+[(-eps*Vfoam,SF,ZF),(-shrink,cp,zoff)]
 SB=sum(v*s for v,s,z in buoy)/Vdeep;ZB=sum(v*z for v,s,z in buoy)/Vdeep
 q=[]
 def ad(name,m,s,z=0):q.append(dict(name=name,mass=m,s=s,z=z))
 ad('控制电池',1232*.0455,cg('control'),zoff);ad('动力电池',1704*.0455,cg('power'),zoff);ad('主控',15,em,zmain);ad('INS',5,em+.070,zins);ad('DVL',2.6,sD,.13);ad('声呐电子舱',2.6,sD,-.10);ad('两侧换能器',2.8,sonar,.266*math.sin(math.radians(25)));ad('耐压舱及连接预留',a['mass'],cp,zoff);ad('推进器',8,sprop);ad('前部框架',1.5,sframef,.16);ad('后部框架',2.5,sframer,.16);ad('尾部框架',3.5,sfshaft,.07);ad('声呐支架',.5,sonar);ad('DC/BMS附件',4,em,.105);ad('舵机及减速级',6.15,sD,zf);ad('湿式连杆支承',2.8,(sD+sfshaft)/2);ad('控制线束',1.2,cp);ad('深度传感器',.3,sD,-.03);ad('四片尾舵',next(x['mass'] for x in old['rows'] if x['name']=='四片实体舵'),sfin);ad('电池绝缘支架',2,(1232*cg('control')+1704*cg('power'))/2936);ad('前配重',leadfore,sf,zlead);ad('后配重',lead-leadfore,sa,zlead);ad('配重固定件',tray,(sf+sa)/2,zlead);ad('浮力材料',f*Vfoam,SF,ZF)
 SG=sum(x['mass']*x['s'] for x in q)/mass;ZG=sum(x['mass']*x['z'] for x in q)/mass
 return dict(cylstart=ca,cylend=ce,headstart=ca-rp,headend=ce+rp,sD=sD,sonar=sonar,sfin=sfin,sfshaft=sfshaft,sprop=sprop,SB=SB,ZB=ZB,SG=SG,ZG=ZG,BG=ZG-ZB,rows=q,buoy=buoy,groups=groups,em=em,zmain=zmain,zins=zins,leadfore=leadfore,orient=orient)
print('base', mfix,Vbody,Vfoam,mass,L,Lm,be,'ca',camin,camax,'shrink',shrink)
sol=[]
for orient in ('front','rear'):
 for shift in (.004,.008,.010,.012):
  for lf in (1.25,.75,.5,.25,0.,2.,2.5):
   aa=evaluate(camin,orient,shift,lf);bb=evaluate(camax,orient,shift,lf);print('trim',orient,shift,lf,aa['SG']-aa['SB'],bb['SG']-bb['SB'])
   if (aa['SG']-aa['SB'])*(bb['SG']-bb['SB'])>0:continue
   z=brentq(lambda ca:(lambda d:d['SG']-d['SB'])(evaluate(ca,orient,shift,lf)),camin,camax)
   r=evaluate(z,orient,shift,lf);sol.append(r)
if not sol:raise ValueError('no trim')
# prefer balanced adjustable lead and shift preserving 5mm clearance flange
r=min(sol,key=lambda r:(abs(r['zmain']-(.0782+zoff))>1e-5,r['orient']!='front',abs(r['leadfore']-.25)))
assert abs(sum(q['mass'] for q in r['rows'])-mass)<1e-5
assert abs(sum(v for v,s,z in r['buoy'])-Vdeep)<1e-8
# Check radial containment of full pressure envelope vs body
def rb(s):
 if s<Ln:return ro*math.sqrt(max(0,1-((s-Ln)/Ln)**2))
 if s<=be:return ro
 return float(tail(L-s))
def rpr(s):
 d=max(0,r['cylstart']-s,s-r['cylend']);return math.sqrt(max(0,rp*rp-d*d))
gap=min(rb(s)-rpr(s)-zoff for s in np.linspace(r['headstart'],r['headend'],1001))
print('result', {k:r[k] for k in ('cylstart','cylend','headstart','headend','SG','SB','ZG','ZB','BG','em','leadfore','orient','zmain','zins')},'gap',gap,'service',be-r['headend'])
# resistance re-evaluated using task source
def nose(a,b):
 e=math.sqrt(1-(b/a)**2);return math.pi*b*b*(1+a/b/e*math.asin(e))
fm=PchipInterpolator(x,y);dm=fm.derivative();Sm=nose(.21,.13)+2*math.pi*.13*1.69+quad(lambda s:2*math.pi*fm(s)*math.sqrt(1+dm(s)**2),0,.44,points=x)[0]
Sd=nose(Ln,.25)+math.pi*.5*Lm+quad(lambda s:2*math.pi*tail(s)*math.sqrt(1+taild(s)**2),0,Lt,points=xt)[0]
kns=np.arange(1,5.01,.5);rr=[3.72,8.13,14.2,21.89,31.21,42.12,54.64,68.74,84.42];knot=1852/3600;cf=lambda U,L:.075/(math.log10(U*L/1.3e-6)-2)**2
cr=PchipInterpolator(kns,[R/(.5*rho*(k*knot)**2*Sm)-cf(k*knot,2.34) for k,R in zip(kns,rr)])
Ec=1232*8.14*.8*.9;Ep=1704*8.14*.8*.95
def point(k):
 U=k*knot;C=cf(U,L);CR=float(cr(k*math.sqrt(2.34/L)));q=.5*rho*U*U;R=1.15*q*Sd*(C+CR)+q*(2*.046*.032*1.2+.06885*.02+.0006);pin=47*R/g+.4*(R/g)**2+20;return dict(kn=k,Cf=C,CR=CR,R=R,Pe=R*U,Pin=pin,Tc=Ec/151,Tp=Ep/pin,range=min(Ec/151,Ep/pin)*k*1.852)
best=max((point(float(k)) for k in np.arange(2,3.0001,.001)),key=lambda a:a['range']);vmax=brentq(lambda k:g*(25-4.25*(k-3))-point(k)['R'],4,5)
print('performance',Sd,best,vmax,point(4))
out=dict(structure=a,geometry=dict(L=L,Ln=Ln,Lm=Lm,Lt=Lt,Lc=lc,be=be,mass=mass,volume=Vdeep,volume_surface=Vbody+Vext-Vwet,foam_mass=f*Vfoam,foam_volume=Vfoam,shrink=shrink,pressure_volume=Vp+Vr,headgap=gap,**r),wet_area=Sd,best=best,vmax=vmax,R4=point(4),resistance=[point(float(k)) for k in np.arange(1,5.001,.1)])
json.dump(out,open('inspect/support_final.json','w'),indent=2,ensure_ascii=False)
