"""Φ500 集中电池轻型方案。仅需 Python 3.9+ 标准库。s=-X，单位 mm、kg、L、N、kn。"""
from math import pi, asin, atanh, sqrt, hypot, cos, sin, radians, log10, dist
from functools import lru_cache
from pathlib import Path
import csv,runpy,contextlib,io
import cells81
import energy81 as e
from vessel import strength
rho=1.025
foam=.390
lead=11.34
k=1-foam/lead
R=[130,126.96261682242991,122.22429906542057,115.78504672897196,107.1588785046729,96.58878504672897,84.19626168224299,70.10280373831776,52.242990654205606,31.953271028037385,10.570093457943925]
K=9+(R[9]-47*130/250)/(R[9]-R[10])
rr=[x*250/130 for x in R[:10]]+[47.]
h=620/K
cruise=2.51
c=460
b_default=790
d=strength(c)
cells=cells81.verify(c,False)
def radius(x,T=1550):
    if x<140:return 250*sqrt(max(0,1-(1-x/140)**2))
    if x<=T-620:return 250.
    assert x<=T+1e-7
    u=(x-T+620)/h
    n=min(9,int(u))
    return rr[n]+(rr[n+1]-rr[n])*(u-n)/(1 if n<9 else K-9)
def aggregate(rows):
    total=sum(r[1] for r in rows)
    return (total,*(sum(r[1]*r[i] for r in rows)/total for i in (2,3,4)))
def shape(b):
    a=140; T=a+b+620
    E=sqrt(1-(a/250)**2)
    sn=pi*.25**2*(1+(1-E**2)*atanh(E)/E)
    sm=2*pi*.25*b*.001
    vn=2*pi*250**2*a/3e6;vm=pi*250**2*b/1e6
    vt=mt=st=0
    for i,(p,q) in enumerate(zip(rr,rr[1:])):
        l=h if i<9 else 620-9*h
        u=l*pi*(p*p+p*q+q*q)/3e6
        dx=l*(p*p+2*p*q+3*q*q)/4/(p*p+p*q+q*q)
        vt+=u;mt+=u*(h*i+dx);st+=pi*(p+q)*hypot(p-q,l)*1e-6
    return [('艏半椭球',vn,5*a/8,0,0),('平行中体',vm,a+b/2,0,0),('去流段',vt,a+b+mt/vt,0,0)],(sn,sm,st)
@lru_cache(None)
def window():
    # 声窗内表面是 DVL 端面，外表面与艇体齐平。沿Y窄条积分。
    v=my=mz=0
    for j in range(11200):
        u=(j+.5)*.01-56
        y=172+u;zi=sqrt(250**2-y**2)
        dv=.02*sqrt(56**2-u**2)*(zi-88)*1e-6
        v+=dv;my+=dv*y;mz+=dv*(88+zi)/2
    return v,my/v,mz/v
@lru_cache(None)
def bases():
    # 每处支座轴向长24、切向宽16，外平面到182。外伸2 mm的Φ12轴颈至184。
    # 最大投影按支座最后缘取全宽外包络，不扣除来自艇体的遮挡。
    result=[];area=0
    for x0 in (1310,1340):
        vol=pi*6**2*2e-6;mom=vol*x0
        for i in range(2400):
            x=x0-12+.01*(i+.5);r=radius(x)
            a=16*182-8*sqrt(r*r-64)-r*r*asin(8/r)
            assert a>0
            vol+=a*1e-8;mom+=a*x*1e-8
        result.append((2*vol,mom/vol-1550))
        area+=2*(16*(182-sqrt(radius(x0+12)**2-64))+12*2)*1e-6
    return result,area
def calc(b=b_default,extras=(),frame=12,lead_offset=300):
    T=760+b
    hull,surfaces=shape(b); S=sum(surfaces)
    shoes,support=bases()
    vb=sum(u for u,x in shoes)
    sb=T+sum(u*x for u,x in shoes)/vb
    zt=266*sin(radians(25))
    B=hull+[('换能器×2',1.472,540,0,zt),('推进器',2.4/rho,T+197.95,0,0),
            ('四片舵翼',.48,T-200,0,0),('外支座及轴颈',vb,sb,0,0)]
    V,xb,yb,zb=aggregate(B);M=rho*V
    va=pi*55**2*134e-6;vd=pi*56**2*170e-6
    vw,yw,zw=window()
    v0=d['mid']['V']
    remain=hull+[('整舱',-v0,645,0,0),('声呐',-va,199,-172,0),('DVL',-vd,199,172,3),('声窗',-vw,199,yw,zw)]
    vg,x0,y0,z0=aggregate(remain)
    G=[('耐压舱总成',d['m_total'],645,0,0)]
    for lbl,tag in [('控制电芯','C'),('动力电芯','P')]:
        pts=[('',.0455,x,y,z) for n,_,x,y,z,_,_ in cells if n.startswith(tag)]
        G.append((lbl,*aggregate(pts)))
    G.extend([('盘架与汇流件',frame,c+sum(cells81.OFFSETS)/8,0,0),('主控',15,663,0,0),('惯导',5,947,0,0),
            ('稳压器×2',3,953,0,0),('管理主板×2',2,954,0,0),('线束与保护',3,645,-16,0),
            ('声呐电子舱',2.6,199,-172,0),('DVL',2.6,199,172,3),('透声填料',vw*rho,199,yw,zw),
            ('换能器×2',2.8,540,0,zt),('推进器',7.5,T+197.95,0,0),('舵翼',1.2,T-200,0,0),
            ('支座及轴颈',2.5*vb,sb,0,0),('补偿舵机净增',2,T-355,-36,32.5),('传动支承净增',3,T-355,24,0)])
    for m,u,y,z in extras:G.append(('附加净重',m,u,y,z))
    initial=G+[('全填',vg*foam,x0,y0,z0)]
    m0,gx,gy,gz=aggregate(initial)
    dm=M-m0;dx=M*xb-m0*gx;dy=M*yb-m0*gy
    lf=140;la=T-lead_offset
    ma=(dx-dm*lf)/(la-lf)/k
    mf=dm/k-ma
    if min(mf,ma)<=0:return dict(M=M,mf=mf,ma=ma,ok=False,b=b,T=T,dm=dm)
    # 后铅左右对称，前铅在横向导轨上移动。
    yf=dy/(k*mf)
    tf=mf*1e6/(lead*80*120);ta=ma*1e6/(lead*80*136)
    fg=radius(lf-40,T)-hypot(abs(yf)+60,165+tf/2)
    ag=radius(la+40,T)-hypot(73,140+ta/2)
    volumes=[('去前铅',-mf/lead,lf,yf,165),('去后铅',-ma/lead,la,0,140)]
    vf,xf,yfoam,zf=aggregate(remain+volumes)
    G.extend([('LD 1000 等效',foam*vf,xf,yfoam,zf),('前铅',mf,lf,yf,165),('后铅',ma,la,0,140)])
    mass,xg,yg,zg=aggregate(G)
    assert abs(mass-M)<1e-7 and abs(xg-xb)+abs(yg-yb)<1e-6
    BG=zg-zb
    moment=M*.00981*BG*sin(radians(10))
    ok=min(fg,ag,BG)>0 and abs(yf)<=70 and 140-ta/2>97
    return locals()
def trial(w,v=cruise,err=0,load=153):
    return e.point(v,w['T'],w['S'],w['support'],err=err,load=load)
def scans(w):
    return [(v,trial(w,v),trial(w,v,.38),trial(w,v,.38,158)) for v in [j/1000 for j in range(2000,3001)]]
def alternative(w,v,mode='frontal',err=0,load=153):
    p=trial(w,v)
    ratio={'frontal':(500/260)**2,'LD':w['T']*500/(2340*260)}[mode]
    new=p['总阻']-p['剩余阻']+p['剩余阻']*e.MODEL_AREA*ratio/w['S']
    curve=[e._interpolate(v,[2,3,4],row[1:]) for row in e.TZ1060]
    raw=e._interpolate(new/e.G0+err,curve,[row[0] for row in e.TZ1060])
    return new,raw,min(4806.5886/max(100,raw),6857.136/load)*v*1.852
def tolerance():
    def metal(u):
        ri,rf,rc=236-u,215-u,239-u
        return 2.81e-6*pi*((250**2-ri**2)*370+4*(250**3-rc**3)/3+(ri**2-rf**2)*168+2*((rc**2-214**2)*20-20**3/3))
    return metal(.1)-metal(0)
def cases(b):
    T=760+b
    a=[(tolerance(),645,0,0),(.5,199,0,0),(1,T-355,0,0)]
    old=[(tolerance(),645,0,0),(1.25,220,0,0),(2.15,T-125,0,0),(4,T-365,0,0)]
    return [('名义',[]),('盘架增重2 kg',[(2,c+sum(cells81.OFFSETS)/8,0,0)]),('推进器增重1 kg',[(1,T+197.95,0,0)]),('厚差与艏艉联合',a),('联合再加0.5 kg推进器',a+[(.5,T+197.95,0,0)]),('上版联合增重映射',old)]
if __name__=='__main__':
    w=calc()
    for k1 in 'M V xb zb xg yg zg BG moment S dm dx dy mf ma yf tf ta fg ag vg vf m0 x0 y0 z0 support vb sb'.split(): print(k1,w[k1])
    print(w['surfaces'],w['G'])
    for v in [2,2.51,2.6,4]:print(v,trial(w,v),alternative(w,v))
    for b in [777,778,780,785,790,795,800,805,810,815,820,825,830]:
        print(b,round(calc(b)['M'],4),[(round(p['mf'],3),round(p['ma'],3),round(p.get('BG',0),3),p['ok']) for _,a in cases(b) for p in [calc(b,a)]])
    data=scans(w)
    for j in [1,2,3]:
        valid=[s[0] for s in data if s[j]['航程']>=200]
        print(j,min(valid),max(valid),max((s[j]['航程'],s[0]) for s in data),trial(w,cruise,0 if j==1 else .38,158 if j==3 else 153)['航程'])
