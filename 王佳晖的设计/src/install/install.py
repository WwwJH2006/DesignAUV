# -*- coding: utf-8 -*-
"""独立校核集中电池式 AUV 的装配与配平。Python 3.9+，仅用标准库。坐标 (s,Y,Z) 均为 mm，s=-X。
计算仅针对外形包络和静水工况，传动支座、线束、密封件按预算，实物需另验强度及水密性。
"""
from math import pi,hypot,sqrt,cos,sin,radians
from itertools import combinations
from pathlib import Path
import csv

root=Path(__file__).resolve().parent
rr=[130,126.96261682243,122.224299065421,115.785046728972,107.158878504673,96.588785046729,84.196261682243,70.102803738318,52.242990654206,31.953271028037,10.570093457944]
K=9+(rr[9]-47*130/250)/(rr[9]-rr[10])
def radius(s):
    if s<260: return 250*sqrt(1-((s-260)/260)**2)
    if s<=1550: return 250.
    j=(s-1550)*K/660
    i=int(j)
    return (rr[i]+(j-i)*(rr[i+1]-rr[i]))*250/130

def mass(add=0):
    """外形不变，筒/封头厚度同步向内增加，内肋高度、口缘长度、附件净重不变。"""
    ri=232-add;rf=214-add;rc=238-add
    return (pi*(250**2-ri**2)*830+4*pi/3*(250**3-rc**3)+pi*(ri**2-rf**2)*294+2*pi*((rc**2-rf**2)*20-20**3/3))*2.81e-6

def vsmz(items):
    return (
        sum(v for v,s,z in items),sum(v*s for v,s,z in items),sum(v*z for v,s,z in items))
def bare():
    # 取0.02mm等距圆盘，独立于圆台公式
    vol=mom=0
    for i in range(2210*50):
        s=(i+0.5)/50
        dv=pi*radius(s)**2*2e-8
        vol+=dv
        mom+=dv*s
    return vol,mom/vol,0

def acoustic():
    vol=m=0
    for i in range(11200):
        y=(i+.5)*.005
        h=sqrt(250**2-y*y)
        dv=4*sqrt(56**2-y*y)*.005*(h-240)*1e-6
        vol+=dv;m+=dv*(h+240)/2
    return vol,m/vol

shell=bare()
twz=266*sin(radians(25))
V,Vs,Vz=vsmz([shell,(1.472,1055,twz),(2.4/1.025,2407.95,0),(.6,1975,0)])
M=1.025*V
B=Vs/V;ZB=Vz/V
vwin,zwin=acoustic()
vol,ms,mz=vsmz([shell,(-(830+1000/3)*pi*250**2*1e-6,1055,0),
                 (-pi*55**2*134e-6,332,-120),(-pi*56**2*170e-6,332,155),(-vwin,332,zwin)])
assert abs(M-373.859030)<1e-5
LF,LA=180.,1820.
KPB=1-.425/11.34  # 每千克压铅替代等体积浮力材后的净增量
def lead_geometry(fb,ab):
    """各站左右对称分块，返回每块厚度和该站外缘相对艇体最小径向余量（mm）。"""
    fore=fb*1e6/(2*11.34*110*105)
    aft=ab*1e6/(2*11.34*100*90)
    fg=min(radius(LF-55),radius(LF+55))-hypot(110,135+fore/2)
    ag=min(radius(LA-50),radius(LA+50))-hypot(95,135+aft/2)
    return fore,aft,fg,ag

def balance(extras=(),updated=True):
    """extras 各项为(等效净增量kg, s坐标mm, Z坐标mm)，两组对照均采用修订艇体。
    updated=False 只恢复稳压器和管理板的原质量矩，其他条件固定。负铅仅表示无解。
    """
    objects=[(mass(0)+7-2*pi*((238**2-214**2)*20-20**3/3)*2.81e-6,1055,0),(1440*.0455,755,5),(1296*.0455,1065,5),(14,910,5),
             (15,1426,32),(5,516,10),(3,1055,0),(2,1321,-122),
             (2.6,332,-120),(2.6,332,155),(vwin*1.025,332,zwin),(2.8,1055,twz),
             (7.5,2407.95,0),(1.5,1975,0),(3,1840,0),(.425*vol,ms/vol,mz/vol)]
    objects+=([(3,540,0),(2,540,0)] if updated else [(3,1356,40),(2,1476,-92)])
    objects+=list(extras)
    initial,si,zi=vsmz(objects)
    net=M-initial
    aft=(M*B-si-net*LF)/(LA-LF)
    fore=net-aft
    mc,mcs,mcz=vsmz(objects+[(fore,LF,135),(aft,LA,135)])
    assert abs(mc-M)<1e-8 and abs(mcs/M-B)<1e-8
    fb,ab=fore/KPB,aft/KPB
    _,_,fg,ag=lead_geometry(fb,ab)
    return fb,ab,mcz/M-ZB,min(fg,ag),(M*B-si)/net if abs(net)>1e-10 else None

def extra_limit(u,extras=(),updated=True):
    """在给定工况基础上，仅在 s=u、Z=0 增重。给出首先耗尽一端铅的净质量上界。"""
    f,a,bg,cl,_=balance(extras,updated)
    assert min(f,a,bg,cl)>0
    candidates=[]
    if u<LA:candidates.append((KPB*f*(LA-LF)/(LA-u),'前铅'))
    if u>LF:candidates.append((KPB*a*(LA-LF)/(u-LF),'后铅'))
    limit,end=min(candidates)
    # 按质量矩回代，临界点一端为零，超过 1 g 则出现负铅；同时检查 BG 和体内余量。
    p,q,h,g,_=balance((*extras,(limit,u,0)),updated)
    assert abs(min(p,q))<1e-8 and min(h,g)>0
    assert min(balance((*extras,(limit+.001,u,0)),updated)[:2])<0
    return limit,end

boxes=[('主控',1426,0,32,400,200,200),('惯导',516,0,10,150,145,147)]
for k in [-1,1]:
    boxes += [('稳压器',540,104*k,0,86,50,160),('电池管理',540,0,114*k,90,140,36),
              ('舵机',1321,72*k,-122,110,64,64)]
def boxgap(a,b):
    return hypot(*(max(0,abs(a[i]-b[i])-(a[i+3]+b[i+3])/2) for i in (1,2,3)))
def drychecks():
    for name,s,y,z,L,W,H in boxes:
        r=hypot(abs(y)+W/2,abs(z)+H/2)
        dx=max(0,abs(s-1055)+L/2-415)
        assert min(214-r,238-hypot(r,dx))>0
        assert s+L/2<=591 or s-L/2>=1226
        print(name,(s,y,z),'通环/球面余量',round(214-r,4),round(238-hypot(r,dx),4))
    assert min(boxgap(a,b) for a,b in combinations(boxes,2))==6.5
    # 首盘前缘 s=604，末盘后缘 s=1216。控制、动力均四盘，盘半径204，中心Z=5。
    assert 4*360==10*144 and 4*324==81*16
    assert hypot(204+5,640-604)<238 and 214-204-5==5
    assert LF+55<332-56 and 332+56<640-250 and LA-50>1470+250
    print('电池盘通环余量、后封头在收缩起点处径向余量',214-204-5,250-sqrt(250**2-(1550-1470)**2))
    # φ56 局部凸台投影按半径28；球壳内加厚后的内半径226，端面只计几何开口。
    assert 640-sqrt(226**2-hypot(72.5,28)**2)<441
    # 顶部纵向通道距主控：中心 z=-128，主控最上面 z=-68
    assert 128-68-8==52
    assert hypot(80,136)<214
    assert 2*72>56 and hypot(72,128)>56
    assert abs((1470+sqrt(250**2-72**2-128**2))-1672.31658)<1e-4

# s=1745 双同步带外包尺寸；齿轮箱预留 32 mm 立方体；坐标为 s,Y,Z 加三向全尺寸。
belt1=('水平舵同步带',1745,-72,-64,20,32,160)
belt2=('垂向舵同步带',1745,36,-128,20,104,32)
g1=('水平舵锥齿副',1960,-72,0,32,32,32)
g2=('垂向舵锥齿副',1990,0,-128,32,32,32)
blocks=[('后铅',LA,k*50,135,100,90,lead_geometry(*balance()[:2])[1]) for k in [-1,1]]
plug=('后端静接头',1735,0,0,30,30,30)
def cable(s):
    if s<=1750 or s>=2170:return 0.
    if s<1940:return 25*(1-cos(pi*(s-1750)/190))
    if s<=2010:return 50.
    return 25*(1+cos(pi*(s-2010)/160))

def aftchecks():
    for b in (belt1,belt2,g1,g2):
        n,s,y,z,L,W,H=b
        delta=radius(s+L/2)-hypot(abs(y)+W/2,abs(z)+H/2)
        print(n,'距艇体最小余量',round(delta,4))
        assert delta>4.53
    assert boxgap(belt1,belt2)==40
    assert min(boxgap(b,plug) for b in (belt1,belt2))==41
    gap=min(boxgap(b,k) for b in (belt1,belt2,g1,g2) for k in blocks)
    print('名义后铅至同步带及齿轮箱的最小包络距离',gap)
    assert gap>0
    assert 1990-1960-12==18
    # 推进缆外包络半径8，额外采用球形包络及0.1 mm取样的0.1 mm安全扣减
    mcable=mcableb=mskin=mcgear=float('inf')
    for i in range(4601):
        s=1750+i/10
        y=z=cable(s)
        mcable=min(mcable,hypot(s-1960,z)-6-8,hypot(s-1990,y)-6-8)
        point=('电缆中心',s,y,z,0,0,0)
        mcableb=min(mcableb,min(boxgap(point,b) for b in blocks)-8)
        mcgear=min(mcgear,min(boxgap(point,b) for b in [g1,g2,belt1,belt2])-8)
        mskin=min(mskin,radius(min(2210,s+8))-hypot(y,z)-8)
    print('电缆距舵轴/后铅/带轮及齿轮箱/艇体，0.1mm网格',mcable,mcableb,mcgear,mskin)
    print('最小弯曲半径',2*min(190,160)**2/(50*sqrt(2)*pi**2))
    # 最近网格点相距最多 0.05 mm。中心线速度及艇体收缩斜率分别约束距离的变化。
    slope=25*pi*sqrt(2)/160
    radial=max(abs(p-q) for p,q in zip(rr,rr[1:]))*(250/130)*K/660
    loss=.05*max(hypot(1,slope),slope+radial)
    # 两轴在偏移平台 [1940,2010] 内，轴心与缆心最短距离恰为50。
    # 平台外距端点 d，轴向差至少 d。由 cos x >= 1-x²/2，
    # 50²-y²=(50-y)(50+y) <= 1250*(πd/160)² < d²，弯段不控制。
    assert 1250*(pi/160)**2<1 and mcable==50-6-8
    assert loss<.1 and min(mcableb,mcgear,mskin)-.1>mcable
    print('网格误差上界、按0.1 mm扣减的非舵轴部件最小净距、解析舵轴净距',loss,min(mcableb,mcgear,mskin)-.1,mcable)
    # 以100×12矩形包住弦向剖面：舵偏角±25°，平均厚度8；外露叶根半径184，展长150
    sf=min(h-hypot(h-1925,6) for h in [1960,1990])
    sa=max(h+hypot(2025-h,6) for h in [1960,1990])
    tangent=65*sin(radians(25))+6*cos(radians(25))
    print('舵叶最前/最后站位界、根净隙下界、最大直径上界',sf,sa,184-radius(sf),2*hypot(334,tangent))
    assert 184-radius(sf)>5.5 and tangent<184 and 2210-sa>184
    for v,c in [(4,.7),(2.15,1.2)]:
        fn=.5*1025*(.5144*v)**2*.03*c
        torque=1.5*fn*.065/.70
        print('节、假定法向系数、单对法向力N、计1.5倍与70%效率所需轴矩N·m',v,c,fn,torque)

def allcases():
    tol=((mass(.1)-mass(0),1055,0),)
    coat=((1.25,220,0),(2.15,2085,0))
    tail=((4,1845,0),)
    combined=tol+coat+tail
    cases=[('名义',()),('中部8kg',((8,1055,0),)),('正厚差',tol),('罩重等效',coat),('尾增4kg',tail),
           ('正差+罩重',tol+coat),('正差+尾增',tol+tail),('罩重+尾增',coat+tail),('三项联合',combined),
           ('联合再加1kg@2085',combined+((1,2085,0),)),('联合再加1kg@2407.95',combined+((1,2407.95,0),)),
           ('联合再加2kg@1845',combined+((2,1845,0),))]
    print('排水体积、质量、浮心s和Z',V,M,B,ZB)
    print('正厚差增量',tol)
    print('名义前、后单块厚度和前、后外缘净隙',*lead_geometry(*balance()[:2]))
    print('三项联合前、后单块厚度和前、后外缘净隙',*lead_geometry(*balance(combined)[:2]))
    print('各附加工况单独施加。上限取单站增重至某端铅块恰好为零，未计制造公差，不可相加。')
    rows=[]
    for updated in [False,True]:
        for n,extras in cases:
            f,a,bg,cl,x=balance(extras,updated)
            ok=min(f,a,bg,cl)>0
            if updated:
                assert ok and a<=balance()[1]+1e-7  # 后铅干涉检查已按最大厚度进行
                # 所有列示工况均按净增量计，校验载荷与卸除压铅的净质量及其一阶矩。
                f0,a0=balance()[:2]
                assert abs((f0+a0-f-a)*KPB-sum(u[0] for u in extras))<1e-7
                assert abs(((f0-f)*LF+(a0-a)*LA)*KPB-sum(m*s for m,s,z in extras))<1e-6
            row=['前移后' if updated else '前移前（同艇型）',n,sum(u[0] for u in extras),f,a,bg if ok else '—',cl if ok else '—',x,'可配平' if ok else '解不成立']
            row+=list(lead_geometry(f,a)) if ok else ['—']*4
            row+=[extra_limit(u,extras,updated)[0] if ok else '—' for u in (1845,2085,2407.95)]
            rows.append(row);print(*row)
    for n,extras,stations in [('名义',(),[516,910,1055,1426,1845,2085,2407.95]),('三项联合',combined,[1845,2085,2407.95])]:
        for u in stations:
            lim,end=extra_limit(u,extras)
            print(n,'额外净增站位、上限kg、先耗尽端',u,lim,end)
    assert min(extra_limit(u,combined)[0] for u in (1845,2085,2407.95))>2
    with (root/'安装与配平复核.tsv').open('w',encoding='utf-8-sig',newline='') as fp:
        t=csv.writer(fp,delimiter='\t')
        t.writerow(['配置','工况','等效净增kg','前铅kg','后铅kg','BG_mm','压铅净隙mm','等效调重中心s_mm','结论',
                    '前铅单块厚度mm','后铅单块厚度mm','前铅净隙mm','后铅净隙mm',
                    '可再净增上限kg@1845','可再净增上限kg@2085','可再净增上限kg@2407.95'])
        t.writerows(rows)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('请保留 Python 断言。')
    drychecks();aftchecks();allcases()
