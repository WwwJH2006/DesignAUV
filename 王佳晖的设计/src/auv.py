# -*- coding: utf-8 -*-
"""AUV 课程方案复算。仅需 Python 3.9+ 标准库，所有尺寸用 mm，容积 L，功率 W，质量 kg。"""
import math
from math import pi, sqrt, sin, cos, radians, hypot, log10, acos
from pressure import calc
RHO=1.025
radii=[130,126.96261682242991,122.22429906542057,115.78504672897196,107.1588785046729,96.58878504672897,84.19626168224299,70.10280373831776,52.242990654205606,31.953271028037385,10.570093457943925]
def body(a=210,b=1690,c=440,r=130,N=10):
    # c 为截短前的尾段长，取前 N 个圆台
    t=acos(r/a)
    sn=pi*r**2*(1+(t/sin(t) if t else 1)*a/r)*1e-6
    vn=2/3*pi*r*r*a*1e-6
    sm=2*pi*r*b*1e-6
    vm=pi*r*r*b*1e-6
    step=c/10
    vt=st=mt=0
    for i in range(N):
        p,q=radii[i]*r/130,radii[i+1]*r/130
        vi=pi*step*(p*p+p*q+q*q)/3*1e-6
        dx=step/4*(p*p+2*p*q+3*q*q)/(p*p+p*q+q*q)
        vt+=vi; mt+=vi*(i*step+dx); st+=pi*(p+q)*hypot(step,p-q)*1e-6
    data=[('进流段',vn,5*a/8),('平行中体',vm,a+b/2),('去流段',vt,a+b+mt/vt)]
    return data,sn+sm+st,(sn,sm,st)
def mean(rows,index):return sum(row[index] for row in rows)/len(rows)
# 母型与推进器读表
vs=[1+.5*i for i in range(9)]
Rm=[3.72,8.13,14.2,21.89,31.21,42.12,54.64,68.74,84.42]
def cf(v,L):return .075/(log10(v*.5144*L/1.307e-6)-2)**2
def q(v):return .5*1025*(v*.5144)**2
Sm=body()[1]
Cr=[r/q(v)/Sm-cf(v,2.34) for v,r in zip(vs,Rm)]
def interp(x,xx,yy):
    if not xx[0]<=x<=xx[-1]:raise ValueError('插值超出数据范围')
    for i in range(1,len(xx)):
        if x<=xx[i]:
            return yy[i-1]+(x-xx[i-1])*(yy[i]-yy[i-1])/(xx[i]-xx[i-1])
def drag(v,w=None,K=1.35):
    if w is None:w=FINAL
    L=w['T']*.001
    S=w['S'];vm=v*sqrt(2.34/L)
    cr=interp(vm,vs,Cr)
    rf=q(v)*S*cf(v,L);rr=q(v)*S*cr
    bare=rf+rr;rd=K*bare
    # alt 只作另一面积口径对照，课程计算使用湿表面积，即上式的 rd
    alt=rf+q(v)*Sm*cr*(500/260)**2
    return vm,cr,rf,rr,bare,rd,alt
pows=[100,150,200,250,300,400,500,600,800,1000,1200,1400,1600,1800,2000,2200,2300]
thrust=[[4.1,5.4,6.6,7.8,9,11.2,13.4,15.4,19.2,22.7,25.8,28.5,30.8,32.7,34.3,35.4,35.9],
[3.5,4.6,5.6,6.6,7.5,9.4,11.2,12.9,16,18.9,21.4,23.7,25.6,27.2,28.5,29.4,29.8],
[2.9,3.8,4.6,5.4,6.2,7.7,9.1,10.5,13,15.4,17.4,19.2,20.8,22.1,23.2,24,24.3]]
CRUISE=2.15
# K 修正阻力，eta_T 修正推力，error 为图上推力偏差，kp 只放大输入功率。
# eta_p 和 eta_c 为供电能量系数，eta_p 不用于判断端电压。
def energy(v,K=1.35,derating=.85,kp=1.10,w=None,error=.38,eta_T=.95,eta_p=.98,eta_c=.93,load=153):
    if w is None:w=FINAL
    Ts=[9.80665*interp(v,[2,3,4],t) for t in zip(*thrust)]
    rd=drag(v,w=w,K=K)[5]
    watts=kp*interp(max(Ts[0],rd/eta_T+error*9.80665),Ts,pows)
    tp=81*w['dp']*8.14*derating*eta_p/watts
    th=10*w['cp']*8.14*derating*eta_c/load
    return rd,watts,tp,th,min(th,tp)*1.852*v

from functools import lru_cache
@lru_cache(None)
def tail(t,k):
 h=t/k
 ts=[]
 for i in range(10):
  p=radii[i]*250/130; q=radii[i+1]*250/130 if i<9 else (radii[9]+(k-9)*(radii[10]-radii[9]))*250/130
  step=h if i<9 else h*(k-9)
  vi=pi*step*(p*p+p*q+q*q)/3*1e-6
  dx=step/4*(p*p+2*p*q+3*q*q)/(p*p+p*q+q*q)
  ts.append((vi,i*h+dx,pi*(p+q)*hypot(step,q-p)*1e-6))
 return sum(i[0] for i in ts),sum(i*j for i,j,_ in ts)/sum(i[0] for i in ts),sum(i[2] for i in ts)
KEND=9+(radii[9]-47*130/250)/(radii[9]-radii[10])
@lru_cache(None)
def structure(l=830):
    spec=dict(l=l,nspan=6,b=42,h=18,t0=18,s0=12,w=42)
    mid=calc(**spec)
    end=calc(**spec,L_override=mid['L'],Le_override=min(mid['Le'],42+(mid['L']-42)/2))
    return mid,end
@lru_cache(None)
def window():
    # DVL 垂直投影与艇体外轮廓之间的透声区按等水密度填充
    vol=mz=0
    for i in range(5600):
        y=(i+.5)*.01
        h=sqrt(250**2-y*y)
        dv=4*sqrt(56**2-y*y)*.01*(h-240)*1e-6
        vol+=dv
        mz+=dv*(240+h)*.5
    return vol,mz/vol

def design(a=260,L=830,f=368,g=92,t=660,ds=5,lead1=180,lead2=1820,foam=.390):
    # a 艏长，L 压力舱直筒长，f、g 为前后切面与中体两端的距离
    b=f+L+g
    T=a+b+t
    assert lead2>lead1
    c=a+f
    x=c+L/2
    mid,end=structure(L)
    hull,_,(sn,sm,_)=body(a,b,440,250)
    vt,xt,st=tail(t,KEND)
    shape=hull[:2]+[('去流段',vt,a+b+xt)]
    S=sn+sm+st
    dp,cp=16,144
    B=[(name,v,s,0)for name,v,s in shape]
    tr=c+L/2
    ztr=266*sin(radians(25))
    prop=T+197.95
    rud=T-215 # 两对舵翼形心平均距艉端210，支座平均距艉端235，体积比4:1
    B += [('换能器×2',1.472,tr,ztr),('推进器',2.4/RHO,prop,0),('舵翼与外支座',.60,rud,0)]
    V=sum(u for _,u,_,_ in B)
    M=RHO*V
    xb=sum(u*s for _,u,s,z in B)/V
    zb=sum(u*z for _,u,s,z in B)/V
    # 8盘，盘厚70、组内距2、两组间净距8
    centers=[c+ds+35+72*i+(6 if i>=4 else 0) for i in range(8)]
    ctrl=sum(centers[:4])/4
    power=(centers[4]+20*sum(centers[4:]))/81
    mc=centers[-1]+35+8+200
    nav=c-124
    wet=c-308
    va=pi*55**2*134e-6
    vd=pi*56**2*170e-6
    vw,zw=window()
    v=mid['V']
    G=[('耐压舱金属',mid['m'],x,0),('口缘与密封附件',7,x,0),
    ('控制电芯',cp*10*.0455,ctrl,5),('动力电芯',dp*81*.0455,power,5),
    ('盘架与汇流排',14,sum(centers)/8,5),('主控',15,mc,32),('惯导',5,nav,10),
    ('稳压器×2',3,c-100,0),('电池管理×2',2,c-100,0),
    ('线束与保护',3,x,0),('补偿舵机×2净增',2,T-370,32.5),
    ('声呐电子舱',2.6,wet,-120),('DVL',2.6,wet,155),
    ('等密度声窗',vw*1.025,wet,zw),('换能器×2',2.8,tr,ztr),
    ('推进器',7.5,prop,0),('舵翼与外支座',1.5,rud,0),
    ('艉部支承与传动净增',3,T-370,0)]
    rest=[(u,s,0)for _,u,s in shape]+[(-v,x,0),(-va-vd,wet,0),(-vw,wet,zw)]
    vol=sum(u for u,s,z in rest)
    mx=sum(u*s for u,s,z in rest)
    mz=va*120-vd*155-vw*zw
    dm=M-sum(u for _,u,s,z in G)-foam*vol
    xl=(M*xb-sum(u*s for _,u,s,z in G)-foam*mx)/dm
    vl=dm/(11.34-foam)
    zl=135
    vf=vol-vl
    xf=(mx-vl*xl)/vf
    zf=(mz-vl*zl)/vf
    G.extend([('LD浮力材',foam*vf,xf,zf),('配重铅',11.34*vl,xl,zl)])
    xg=sum(u*s for _,u,s,z in G)/M
    zg=sum(u*z for _,u,s,z in G)/M
    bg=zg-zb
    reserve=dm*min(1,(xl-lead1)/(x-lead1),(lead2-xl)/(lead2-x))
    return locals()

def describe(w):
    print(' '.join(f"{k}={w[k]:.2f}"for k in 'a b t T M x xb dm xl reserve bg'.split()))
FINAL=design()


def trim(w,extra=0):
    # 在舱心增重并将两端部分铅块恢复为浮力材，保持排水体积和纵向力矩平衡
    f,a=w['lead1'],w['lead2']
    d=w['dm']
    ratio=11.34/(11.34-w['foam'])
    rear=((w['xl']-f)*d-(w['x']-f)*extra)/(a-f)
    return (d-extra-rear)*ratio,rear*ratio

@lru_cache(None)
def tray(n):
    assert n in (360,336,320)
    pitch=19.2 if n==360 else 19.5
    half=[]
    for j in range(-13,14):
        for i in range(-12,13):
            y=pitch*(i+(j%2)*.5)
            z=pitch*sqrt(3)*j/2
            if (y>0 or y==0 and z>0) and hypot(y,z)>20:
                half.append((y,z))
    half.sort(key=lambda p:(round(hypot(*p),8),*p))
    return [(sign*y,sign*z) for y,z in half[:n//2] for sign in (1,-1)]

def cells(w):
    for k,s in enumerate(w['centers'],1):
        for i,(y,z) in enumerate(tray(360 if k<5 else 336 if k==5 else 320),1):
            yield '控制' if k<5 else '动力',k,i,-s,y,z+5

def radius(s,w=FINAL):
    if s<w['a']:return 250*sqrt(1-(1-s/w['a'])**2)
    if s<=w['a']+w['b']:return 250.
    return interp((s-w['a']-w['b'])*KEND/w['t'],list(range(11)),radii)*250/130

def boxes(w=FINAL):
    m=w['mc']
    out=[('惯导',w['nav'],0,10,150,145,147),('主控',m,0,32,400,200,200)]
    for e in [-1,1]:
        out.extend([('稳压器',w['c']-100,e*104,0,86,50,160),('电池管理',w['c']-100,0,e*114,90,140,36)])
    return out

def frontal(v,w=FINAL,K=1.35):
    """附加假设为等弗劳德数下迎流面积剩余阻力系数相同，仍按各自湿面积计算摩擦。"""
    rd=drag(v,w,K)[-1]*K
    target=rd/(.95*9.80665)+.38
    series=[interp(v,[2,3,4],t) for t in zip(*thrust)]
    if target>series[-1]:return rd,target,None,None
    watts=1.1*interp(max(target,series[0]),series,pows)
    hours=min(10549.44*.85*.98/watts,11721.6*.85*.93/153)
    return rd,target,watts,hours*1.852*v

def stress(v,w=FINAL):
    return energy(v,1.45,.8,w=w,load=158)[4]
def rollup(v,idx,w=FINAL):
    # 表16a，顺序 A～E。各工况各自独立。
    K=(1.35,1.45,1.45,1.35,1.2075)[idx]
    return energy(v,K,(.85,.80,.80,.72,.72)[idx],1.25 if idx==4 else 1.1,w,
                  eta_p=.98 if idx<2 else .95,eta_c=(.93,.93,.90,.95,.95)[idx],
                  load=158 if idx in (1,2) else 153)
def peak(w=FINAL):
    return max((energy(i/1000,w=w)[4],i/1000) for i in range(2000,3001))
def lead_after(w,extras=()):
    """按实际站位同时平衡质量与纵向力矩。Z 向下，额外质量按替代泡沫后的净值输入。"""
    f,a=trim(w)
    sf,sa=w['lead1'],w['lead2']
    k=1-w['foam']/11.34
    bg=w['bg']
    for m,u,z in extras:
        f-=m*(sa-u)/(sa-sf)/k
        a-=m*(u-sf)/(sa-sf)/k
        bg+=m*(z-w['zl'])/w['M']
    return f,a,bg
def allowance(w,u,extras=()):
    """指定站位、Z=0 的压铅调节上限，只考虑两端铅量非负。"""
    f,a,_=lead_after(w,extras)
    if min(f,a)<0: return 0.
    sf,sa=w['lead1'],w['lead2']
    k=1-w['foam']/11.34
    return k*(sa-sf)*min(f/(sa-u) if u<sa else math.inf,a/(u-sf) if u>sf else math.inf)
def combined(w):
    # 0.1 mm 向内正厚差，包括端部口缘。外轮廓与内肋径向高度不变。
    def metal(d):
        ri,rf,rc=232-d,214-d,238-d
        return 2.81e-6*pi*((250**2-ri**2)*830+4*(250**3-rc**3)/3+(ri**2-rf**2)*294+2*((rc**2-rf**2)*20-20**3/3))
    return [(1.25,220,0),(2.15,w['T']-125,0),(metal(.1)-metal(0),w['x'],0),(4,w['T']-365,0)]

def verify(w=FINAL,verbose=True):
    from itertools import combinations
    say=print if verbose else lambda *a:None
    assert 350<=w['M']<=400
    assert abs(w['M']-sum(z[1] for z in w['G']))<1e-7
    assert abs(w['xb']-w['xg'])<1e-7 and w['bg']>0
    say('排水体积(L)、空气质量(kg)、Xg、Zg、Xb、Zb、BG(mm)',w['V'],w['M'],-w['xg'],w['zg'],-w['xb'],w['zb'],w['bg'])
    for n in [360,336,320]:
        pts=tray(n)
        assert len(pts)==n
        assert abs(sum(y for y,z in pts))+abs(sum(z for y,z in pts))<1e-8
        sep=min(hypot(y-Y,z-Z) for (y,z),(Y,Z) in combinations(pts,2))-18.3
        bore=min(hypot(y,z) for y,z in pts)-9.15
        rim=204-max(hypot(y,z) for y,z in pts)-9.15
        assert sep>=(.89999 if n==360 else 1.19999) and bore>18 and rim>0
        say(n,'只/盘。单芯间隙、中心空余半径、外缘余量(mm)',sep,bore,rim)
    assert len(list(cells(w)))==2736
    cs=w['centers']
    assert [q-p for p,q in zip(cs,cs[1:])]==[72,72,72,78,72,72,72]
    assert 204+5<=w['mid']['rf'] and cs[0]-35==w['c']+5
    assert w['mc']-200-cs[-1]-35==8 and w['mc']+200-w['L']-w['c']==163
    for name,s,y,z,l,d,h in boxes(w):
        r=hypot(abs(y)+d/2,abs(z)+h/2)
        dx=max(0,abs(s-w['x'])+l/2-w['L']/2)
        assert r<214 and hypot(dx,r)<238
        assert s+l/2<cs[0]-35 or s-l/2>cs[-1]+35
        say(name,s,'半球内余量及通环余量(mm)',238-hypot(dx,r),214-r)
    for u,v in combinations(boxes(w),2):
        assert max(abs(u[j]-v[j])-(u[j+3]+v[j+3])/2 for j in range(1,4))>0
    assert w['wet']-56>=w['a'] and w['wet']+56<w['c']-250
    assert w['tr']-250>=w['a'] and w['tr']+250<=w['a']+w['b']
    assert hypot(240,56)<250 and hypot(187,55)<250
    # 比较半球外表面与逐段直线外形的最小间隙。除顶点外检查两曲线斜率相等处
    j0=w['c']+w['L']; h=w['t']/KEND
    for j in range(10):
        left=w['a']+w['b']+j*h
        if left>=j0+250:break
        right=min(j0+250,left+h)
        k=(radii[j]-radii[j+1])*250/130/h
        for x in (left,right,min(right,max(left,j0+250*k/hypot(k,1)))):
            assert radius(x,w)+1e-6>=sqrt(max(0,250**2-(x-j0)**2))
    assert radius(w['T']-275,w)<184
    for extra in [0,8]:
        f,a=trim(w,extra)
        assert min(f,a)>0
        assert abs((f*w['lead1']+a*w['lead2'])*(1-w['foam']/11.34)+extra*w['x']-w['dm']*w['xl'])<1e-7
        bg=w['bg']-extra*135/w['M']
        assert bg>0
        say('增重(kg)、前铅、后铅、BG(mm)',extra,f,a,bg)
        for m,s,l,d in [(f,w['lead1'],110,105),(a,w['lead2'],100,90)]:
            thick=m*1e6/(2*11.34*l*d)
            gap=min(radius(s-l/2,w),radius(s+l/2,w))-hypot(d+5,135+thick/2)
            say('铅块站位、块厚、最小径向余量(mm)',s,thick,gap)
            assert gap>0
    assert w['lead1']+55<w['wet']-56 and w['lead2']-50>j0+250
    for m in [w['mid'],w['end']]:
        assert min(m['Pa'])>=m['p'] and m['slender']<m['smax']
        say('肋间、纵向、总体、弯压、惯性矩、封头(MPa)',m['Pa'])
    assert 81*3.25*.98>=255 and 81*4.2<=345
    assert 2300/(81*3.25*.98)<10 and 2300*1.2<81*3.25*.98*16*1.1
    assert 263/(10*3.25*.90)<10
    assert energy(CRUISE,w=w)[4]>200 and stress(CRUISE,w)>200
    assert energy(4,w=w)[1]<2300 and .95*23.4*9.80665>drag(4,w)[5]
    say('最大航程(km)及对应速度(kn)，叠加不利工况航程(km)',peak(w),stress(CRUISE,w))
    say('速度kn,阻力N,输入功率W,动力时长h,控制时长h,航程km')
    for v in [2,2.1,CRUISE,peak(w)[1],2.2,2.25,2.4,2.5,2.75,3,3.5,4]:say(v,*energy(v,w=w))
    say('中体后平段(mm)、质量(kg)、舱心增重余量(kg)')
    for g in range(67,103,5):
        r=design(g=g);say(g,r['M'],r['reserve'])
    say('课程模型数值与几何断言全部通过。')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('请用普通模式运行，以保留断言。')
    verify()
