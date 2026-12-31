"""1160毫米方案独立复核。参数取既有设计，重新积分、求根及计算；非入级审查。"""
from pathlib import Path
import csv, json, math
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.integrate import quad
from scipy.optimize import brentq, minimize_scalar
from scipy.spatial.distance import pdist
ROOT=Path(__file__).resolve().parent
d=json.loads((ROOT/'design.json').read_text()); g=d['geometry']; a=d['structure']
rho=1025.; grav=9.81; f=390.; eps=.01; E=70000.; nu=.33; sy=240.; p=rho*grav*1000/1e6; pc=1.5*p; kv=1852/3600
def output(name,rows):
    with (ROOT/name).open('w',encoding='utf-8-sig',newline='') as file:
        w=csv.DictWriter(file,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
x0,y0=np.loadtxt(ROOT/'tail_input.csv',delimiter=',',skiprows=1,unpack=True)
x=x0*g['Lt']/.44; y=y0*.5/.26; y[0]=.06
tail=PchipInterpolator(x,y); tm=PchipInterpolator(x0,y0)
def sr(t,L):
    return quad(lambda s:2*math.pi*t(s)*math.sqrt(1+t.derivative()(s)**2),0,L,points=t.x)[0]
def sn(A,R):
    e=math.sqrt(1-(R/A)**2);return math.pi*R**2*(1+A/R/e*math.asin(e))
Sm=sn(.21,.13)+2*math.pi*.13*1.69+sr(tm,.44)
Sd=sn(g['Ln'],.25)+math.pi*.5*g['Lm']+sr(tail,g['Lt'])
Vn=2/3*math.pi*.25**2*g['Ln']; Vt=quad(lambda s:math.pi*tail(s)**2,0,g['Lt'],points=x)[0]; Vm=math.pi*.25**2*g['Lm']; Vb=Vn+Vm+Vt
mr=g['rows']; br=g['buoy']; mass=sum(q['mass'] for q in mr); vol=sum(q[0] for q in br)
SG=sum(q['mass']*q['s'] for q in mr)/mass; ZG=sum(q['mass']*q['z'] for q in mr)/mass
SB=sum(v*s for v,s,z in br)/vol; ZB=sum(v*z for v,s,z in br)/vol; BG=ZG-ZB
output('mass_moments.csv',[{'name':q['name'],'kg':q['mass'],'X_mm':-q['s']*1000,'Y_mm':0,'Z_mm':q['z']*1000,'mX_kg_mm':-q['mass']*q['s']*1000,'mZ_kg_mm':q['mass']*q['z']*1000} for q in mr])
names=['nose','middle','tail','rudders','sonar transducers','external thruster','DVL opening','servo wet space','fore ballast pocket','aft ballast pocket','foam compression','hull compression']
output('buoyancy_moments.csv',[{'name':n,'volume_L':v*1000,'X_mm':-s*1000,'Z_mm':z*1000,'VX_L_mm':-v*s*1e6,'VZ_L_mm':v*z*1e6} for n,(v,s,z) in zip(names,br)])
# buoyancy closure on nominal design assumptions
Vf=g['Vfoam']; Vw=-sum(v for v,s,z in br[6:10]); Vext=sum(v for v,s,z in br[3:6]); Ve=g['Vbody']-Vf-Vw; m0=mass-f*Vf
Vb_solve=(m0-f*(Ve+Vw)-rho*(Vext-Vw+eps*(Ve+Vw)-g['shrink']))/(rho*(1-eps)-f)
Vsurface=vol-br[-1][0]-br[-2][0]
buoy_sense=[]
for den,comp,dm in [(1025,0,0),(1025,.005,0),(1025,.01,0),(1025,.015,0),(1025,.02,0),(1020,.01,0),(1030,.01,0),(1025,.01,1),(1025,.01,3)]:
    shrink=g['shrink'] if comp else 0
    vv=Vsurface-comp*Vf-shrink
    buoy_sense.append(dict(depth_m=0 if comp==0 else 1000,rho=den,foam_compression=comp,extra_mass_kg=dm,net_buoyancy_kg=den*vv-mass-dm))
output('buoyancy_sensitivity.csv',buoy_sense)
# exact nominal meridian profile as prior FEM, independent radius & mass quadrature
ro=a['ro']; t=a['t']; th=a['th']; lc=a['L']; b=a['b']; h=a['h']; nr=a['nr']
def prof(s,t=t,th=th,h=h):
    D=max(0,-s,s-lc); r=ro if D==0 else math.sqrt(max(0,ro*ro-D*D))
    ri=ro-t
    if D>0:
        rs=math.sqrt(max(0,(ro-th)**2-D*D));u=min(1,max(0,(D-12)/40));u=u*u*(3-2*u);ri=ri*(1-u)+rs*u
    e=min(abs(s),abs(s-lc))
    if e<25:
        u=min(1,max(0,(e-18)/7));u=u*u*(3-2*u);r=r+(245-r)*(1-u)
    if 0<=s<=lc:
        for c in np.arange(1,nr+1)*lc/(nr+1):
            e=abs(s-c);u=min(1,max(0,(e-b/2+4)/4));u=u*u*(3-2*u);r=max(r,ro+h*(1-u))
    return ri,r
breaks=sorted(set([-ro,-ro+th,-52,-25,-18,-12,0,18,25,lc-25,lc-18,lc,lc+12,lc+18,lc+25,lc+52,lc+ro-th,lc+ro]+[c+j for c in np.arange(1,nr+1)*lc/(nr+1) for j in [-b/2,-b/2+4,b/2-4,b/2]]))
vs=sum(quad(lambda s:math.pi*(prof(s)[1]**2-prof(s)[0]**2),u,v)[0] for u,v in zip(breaks,breaks[1:]))/1e9
def rb(s):
    if s<g['Ln']:return 250*math.sqrt(max(0,1-((s-g['Ln'])/g['Ln'])**2))
    return 250 if s<=g['be'] else float(tail(g['L']-s))*1000
hullgap=min(rb(g['cylstart']+s/1000)-prof(s)[1]-1 for s in np.linspace(-ro,lc+ro,10001))
grp=sorted(g['groups'],key=lambda z:z['s']); disks=[];cells=[]
for i,q in enumerate(grp,1):
    pts=np.array(q['points']); rr=np.linalg.norm(pts,axis=1).max()+9.15
    rel=(q['s']-g['cylstart'])*1000; axial=np.linspace(rel-32.6,rel+32.6,200); ri=min(prof(s)[0] for s in axial); md=pdist(pts).min()
    n=q['count']; disks.append(dict(disk=i,type=q['kind'],cells=n,center_s_mm=q['s']*1000,axial_min_mm=q['s']*1000-32.6,axial_max_mm=q['s']*1000+32.6,outer_diameter_mm=2*rr,minimum_radial_gap_mm=ri-rr,minimum_cell_gap_mm=md-18.3,cell_mass_kg=n*.0455,series_or_parallel=n//(24 if q['kind']=='power' else 8)))
    for j,(Y,Z) in enumerate(pts,1):cells.append(dict(disk=i,cell=j,type=q['kind'],X_mm=-q['s']*1000,Y_mm=Y,Z_mm=Z+1))
output('battery_disks.csv',disks);output('cell_coordinates.csv',cells)
main_a=(g['em']*1000-200,g['em']*1000+200)
main_gap=min(main_a[0]-disks[2]['axial_max_mm'],disks[3]['axial_min_mm']-main_a[1])
# actual control front three and rear one each 8S separately (parallel blocks), power disk series blocks.
Cg=sum(q['series_or_parallel'] for q in disks if q['type']=='control'); Pg=sum(q['series_or_parallel'] for q in disks if q['type']=='power')
# nominal thickness reduction and formula, independently reimplement original screen
tt=t-.5; hh=th-.5; bb=b-.5; hr=h-.5; R=ro-tt/2; l=lc/(nr+1); F=bb*hr
alpha=1.285/math.sqrt(R*tt); N=(math.cosh(alpha*l)-math.cos(alpha*l))/(math.sinh(alpha*l)+math.sin(alpha*l))
st=[]
def inel(s):return s if s<=sy/2 else sy*(1-sy/(4*s))
for n in range(2,31):
    le=min(l,1.556*math.sqrt(R*tt)*N/math.sqrt(math.sqrt(1+.5*n**4*(tt/R)**2)+n*n*(tt/R)/math.sqrt(3)))
    As=le*tt;zc=(-As*tt/2+F*hr/2)/(As+F); I=le*tt**3/12+As*(-tt/2-zc)**2+bb*hr**3/12+F*(hr/2-zc)**2; M=math.pi*R/(lc+.8*ro)
    pe=E/(n*n-1+.5*M*M)*(tt/R*(M*M/(M*M+n*n))**2+I*(n*n-1)**2/(R**3*l)); st.append(dict(n=n,effective_width_mm=le,I_mm4=I,p_elastic_MPa=pe))
output('buckling_modes.csv',st);mode=min(st,key=lambda q:q['p_elastic_MPa']);pe=mode['p_elastic_MPa']
pg=.83*inel(pe*R/(tt+F/l))*(tt+F/l)/R
u=.643*l/math.sqrt(R*tt);pel=E*(tt/R)**2*.6/(u-.37);pl=.75*inel(pel*R/tt)*tt/R
C=.93*hh/(ro-hh/2);phe=.84*E*C*C;ph=.9*phe*inel(phe/(2*C))/(phe/(2*C))
sc=math.sqrt(3)*pc*ro**2/(ro**2-(ro-tt)**2);sh=1.5*pc*ro**3/(ro**3-(ro-hh)**3);sring=pc*R/(tt+F/l)
# Resistance: equal-Froude transfer of residual coefficient; not independent CFD.
ks=np.arange(1,5.01,.5); rs=np.array([3.72,8.13,14.2,21.89,31.21,42.12,54.64,68.74,84.42]); cf=lambda k,L:.075/(math.log10(k*kv*L/1.3e-6)-2)**2
cm=np.array([cf(k,2.34) for k in ks]); CT=rs/(.5*rho*(ks*kv)**2*Sm); CR=CT-cm; cr=PchipInterpolator(ks,CR)
output('mother_resistance.csv',[dict(kn=k,R_N=r,Re=k*kv*2.34/1.3e-6,Cf=c,CT=ct,CR=res) for k,r,c,ct,res in zip(ks,rs,cm,CT,CR)])
Ec=8*153*3.7*2.2;Ep=71*24*3.7*2.2
def point(k,rf=1,pf=1,cfact=1,ef=1,current=0):
    v=k*kv;dyn=.5*rho*v*v;cc=cf(k,g['L']);crr=float(cr(k*math.sqrt(2.34/g['L']))); main=1.15*dyn*Sd*(cc+crr); app=dyn*(2*.046*.032*1.2+.06885*.02+.0006); r=(main+app)*rf; pin=(47*r/grav+.4*(r/grav)**2+20)*pf
    tc=Ec*.8*.9*ef/(151*cfact); tp=Ep*.8*.95*ef/pin
    return dict(kn=k,mother_kn=k*math.sqrt(2.34/g['L']),Re=v*g['L']/1.3e-6,Cf=cc,CR=crr,R_main_N=main,R_appendage_N=app,R_N=r,Pe_W=r*v,Pin_W=pin,Tc_h=tc,Tp_h=tp,range_km=min(tc,tp)*(k-current)*1.852)
def optimum(**kw):
    v=minimize_scalar(lambda k:-point(k,**kw)['range_km'],bounds=(2,3),method='bounded',options={'xatol':1e-11}).x;return point(v,**kw)
best=optimum(); output('resistance_power_range.csv',[point(float(k)) for k in np.arange(1,5.001,.05)])
output('cruise_search.csv',[point(float(k)) for k in np.arange(2,3.0001,.001)])
scen=[('baseline',{}),('resistance +5%',{'rf':1.05}),('resistance +10%',{'rf':1.1}),('propulsion power +5%',{'pf':1.05}),('control power +5%',{'cfact':1.05}),('both usable energies -5%',{'ef':.95}),('both usable energies -10%',{'ef':.9}),('head current 0.1 kn',{'current':.1}),('head current 0.2 kn',{'current':.2})]
ss=[dict(scenario=n,**optimum(**kw)) for n,kw in scen];output('range_sensitivity.csv',ss)
T=lambda k:grav*(25-4.25*(k-3)); vmax=brentq(lambda k:T(k)-point(k)['R_N'],4,5)
vm_sense=[dict(thrust_discount=dt,drag_increase=dr,max_kn=brentq(lambda k:(1-dt)*T(k)-(1+dr)*point(k)['R_N'],3,5)) for dt,dr in [(0,0),(.10,0),(.2,0),(.1,.1),(.2,.1)]]
output('speed_sensitivity.csv',vm_sense)
# reserve at same optimum, no reoptimizing mass
t200=200/(best['kn']*1.852); pctrl_cap=Ec*.8*.9/t200; pprop_cap=Ep*.8*.95/t200
# Electrical and rudder supplement (illustrative shaft loads, not strength certification)
output('electrical.csv',[dict(type='control',series=8,parallel=153,cells=1224,nominal_V=29.6,min_V=24,max_V=33.6,Ah=336.6,Wh=Ec,usable_Wh=Ec*.8*.9,cell_mass_kg=55.692,design_current_A=151/(24*.9)),dict(type='power',series=71,parallel=24,cells=1704,nominal_V=262.7,min_V=213,max_V=298.2,Ah=52.8,Wh=Ep,usable_Wh=Ep*.8*.95,cell_mass_kg=77.532,design_current_A=1800/(213*.95))])
rudder=[]
for label,diam,span,area,Tq in [('vertical',.012,.105,.014175,5.704),('horizontal',.015,.15,.02025,4.217)]:
    qd=.5*rho*(1.2*vmax*kv)**2;AR=2*span**2/area;alpha=2*math.pi*AR/(2+math.sqrt(4+AR**2));Fy=2*qd*area*alpha*math.radians(15);Mb=Fy*span/2
    sb=32*Mb/(math.pi*diam**3)/1e6; tau=16*Tq/(math.pi*diam**3)/1e6
    rudder.append(dict(type=label,diameter_mm=diam*1000,span_mm=span*1000,area_m2=area,AR=AR,F_N=Fy,M_Nm=Mb,torque_Nm=Tq,bending_MPa=sb,shear_MPa=tau,VM_MPa=math.sqrt(sb**2+3*tau**2)))
output('rudder_example.csv',rudder)
res={'mass_kg':mass,'volume_m3':vol,'mass_error_kg':mass-rho*vol,'SG_mm':SG*1000,'SB_mm':SB*1000,'ZG_mm':ZG*1000,'ZB_mm':ZB*1000,'BG_mm':BG*1000,'restore_Nm_rad':mass*grav*BG,'surface_positive_buoyancy_kg':rho*Vsurface-mass,'Vbody_integrated_m3':Vb,'Vbody_solved_m3':Vb_solve,'Lm_solved_mm':(Vb_solve-Vn-Vt)/(math.pi*.25**2)*1000,'Vdis_m3':Ve,'Vwet_m3':Vw,'Vext_m3':Vext,'m0_kg':m0,'hull_mass_integrated_kg':vs*2700,'hull_gap_mm':hullgap,'min_disk_gap_mm':min(q['minimum_radial_gap_mm'] for q in disks),'min_cell_gap_mm':min(q['minimum_cell_gap_mm'] for q in disks),'min_axial_gap_mm':min(z['axial_min_mm']-q['axial_max_mm'] for q,z in zip(disks,disks[1:])),'main_axial_gap_mm':main_gap,'main_INS_vertical_gap_mm':(g['zmain']-.1-g['zins']-.0735)*1000,'main_radial_gap_mm':(ro-t)-math.hypot(100, max(abs(g['zmain']*1000-1+100),abs(g['zmain']*1000-1-100))),'INS_radial_gap_mm':(ro-t)-math.hypot(72.5,max(abs(g['zins']*1000-1+73.5),abs(g['zins']*1000-1-73.5))),'control_parallel':Cg,'power_series':Pg,'pwork_MPa':p,'pcalc_MPa':pc,'cyl_MPa':sc,'head_MPa':sh,'ring_MPa':sring,'global_MPa':pg,'local_MPa':pl,'head_buckle_MPa':ph,'elastic_mode':mode,'Sm_m2':Sm,'Sd_m2':Sd,'max_kn':vmax,'best':best,'Pcontrol_allow_200_W':pctrl_cap,'Pprop_allow_200_W':pprop_cap,'cell_mass_kg':(8*153+71*24)*.0455,'ctrl_current_A':151/(24*.9),'power_current_A':1800/(213*.95),'trim_shift_moment_kgm':.25*(1.5459397934348367-.235)}
(ROOT/'audit_summary.json').write_text(json.dumps(res,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(res,ensure_ascii=False,indent=2))
