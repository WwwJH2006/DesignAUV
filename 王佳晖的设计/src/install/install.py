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
    if s<=1505: return 250.
    j=(s-1505)*K/660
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
    for i in range(2165*50):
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
V,Vs,Vz=vsmz([shell,(1.472,1055,twz),(2.4/1.025,2362.95,0),(.6,1930,0)])
M=1.025*V
B=Vs/V;ZB=Vz/V
vwin,zwin=acoustic()
vol,ms,mz=vsmz([shell,(-(830+1000/3)*pi*250**2*1e-6,1055,0),
                 (-pi*55**2*134e-6,332,-120),(-pi*56**2*170e-6,332,155),(-vwin,332,zwin)])
assert abs(M-364.802407)<1e-5

def balance(extras=(),updated=True):
    objects=[(mass(0)+7-2*pi*((238**2-214**2)*20-20**3/3)*2.81e-6,1055,0),(1280*.0455,755,8),(1296*.0455,1065,8),(13,910,8),
             (15,1426,32),(5,516,10),(3,1055,0),(2,1321,-122),
             (2.6,332,-120),(2.6,332,155),(vwin*1.025,332,zwin),(2.8,1055,twz),
             (7.5,2362.95,0),(1.5,1930,0),(3,1795,0),(.425*vol,ms/vol,mz/vol)]
    objects+=([(3,540,0),(2,540,0)] if updated else [(3,1356,40),(2,1476,-92)])
    objects+=list(extras)
    initial,si,zi=vsmz(objects)
    net=M-initial
    aft=(M*B-si-net*200)/(1795-200)
    fore=net-aft
    scale=11.34/(11.34-.425)
    mc,mcs,mcz=vsmz(objects+[(fore,200,135),(aft,1795,135)])
    assert abs(mc-M)<1e-8 and abs(mcs/M-B)<1e-8
    fb,ab=fore*scale,aft*scale
    fg=min(radius(145),radius(255))-hypot(110,135+fb*1e6/(4*11.34*110*105))
    ag=min(radius(1745),radius(1845))-hypot(95,135+ab*1e6/(4*11.34*100*90))
    return fb,ab,mcz/M-ZB,min(fg,ag),(M*B-si)/net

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
    assert hypot(208,36)<238 and 214-208==6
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
g1=('水平舵锥齿副',1915,-72,0,32,32,32)
g2=('垂向舵锥齿副',1945,0,-128,32,32,32)
blocks=[('后铅',1795,k*50,135,100,90,37.294) for k in [-1,1]]
plug=('后端静接头',1735,0,0,30,30,30)
def cable(s):
    if s<=1750 or s>=2125:return 0.
    if s<1895:return 25*(1-cos(pi*(s-1750)/145))
    if s<=1965:return 50.
    return 25*(1+cos(pi*(s-1965)/160))

def aftchecks():
    for b in (belt1,belt2,g1,g2):
        n,s,y,z,L,W,H=b
        delta=radius(s+L/2)-hypot(abs(y)+W/2,abs(z)+H/2)
        print(n,'距艇体最小余量',round(delta,4))
        assert delta>4.53
    assert boxgap(belt1,belt2)==40
    assert min(boxgap(b,plug) for b in (belt1,belt2))==41
    assert min(boxgap(b,k) for b in (belt1,belt2,g1,g2) for k in blocks)>100
    assert 1945-1915-12==18
    # 推进缆外包络半径8，额外采用球形包络及0.1 mm取样的0.1 mm安全扣减
    mcable=mcableb=mskin=mcgear=float('inf')
    for i in range(4151):
        s=1750+i/10
        y=z=cable(s)
        mcable=min(mcable,hypot(s-1915,z)-6-8,hypot(s-1945,y)-6-8)
        point=('电缆中心',s,y,z,0,0,0)
        mcableb=min(mcableb,min(boxgap(point,b) for b in blocks)-8)
        mcgear=min(mcgear,min(boxgap(point,b) for b in [g1,g2,belt1,belt2])-8)
        mskin=min(mskin,radius(min(2165,s+8))-hypot(y,z)-8)
    print('电缆距舵轴/后铅/带轮及齿轮箱/艇体，0.1mm网格',mcable,mcableb,mcgear,mskin)
    print('最小弯曲半径',2*145**2/(50*sqrt(2)*pi**2))
    assert min(mcable,mcableb,mcgear,mskin)>35.9
    # 以100×12矩形包住弦向剖面：舵偏角±25°，平均厚度8；外露叶根半径184，展长150
    sf=min(h-hypot(h-1880,6) for h in [1915,1945])
    sa=max(h+hypot(1980-h,6) for h in [1915,1945])
    tangent=65*sin(radians(25))+6*cos(radians(25))
    print('舵叶最前/最后站位界、根净隙下界、最大直径上界',sf,sa,184-radius(sf),2*hypot(334,tangent))
    assert 184-radius(sf)>5.5 and tangent<184 and 2165-sa>184
    for v,c in [(4,.7),(2.29,1.2)]:
        fn=.5*1025*(.5144*v)**2*.03*c
        torque=1.5*fn*.065/.70
        print('节、假定法向系数、单对法向力N、计1.5倍与70%效率所需轴矩N·m',v,c,fn,torque)

def allcases():
    tol=((mass(.1)-mass(0),1055,0),)
    coat=((1.25,220,0),(2.15,2040,0))
    tail=((4,1800,0),)
    cases=[('名义',()),('中部8kg',((8,1055,0),)),('正厚差',tol),('罩重等效',coat),('尾增4kg',tail),
           ('正差+罩重',tol+coat),('正差+尾增',tol+tail),('罩重+尾增',coat+tail),('三项联合',tol+coat+tail)]
    print('排水体积、质量、浮心s和Z',V,M,B,ZB)
    print('正厚差增量',tol)
    rows=[]
    for updated in [False,True]:
        for n,extras in cases:
            f,a,bg,cl,x=balance(extras,updated)
            ok=min(f,a,bg,cl)>0
            if updated:assert ok
            row=['前移后' if updated else '原布局',n,sum(u[0] for u in extras),f,a,bg if ok else '',cl if ok else '',x,'可配平' if ok else '解不成立']
            rows.append(row);print(*row)
    with (root/'安装与配平复核.tsv').open('w',encoding='utf-8-sig',newline='') as fp:
        t=csv.writer(fp,delimiter='\t')
        t.writerow(['配置','工况','等效净增kg','前铅kg','后铅kg','BG_mm','压铅净隙mm','等效调重中心s_mm','结论'])
        t.writerows(rows)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('请保留 Python 断言。')
    drychecks();aftchecks();allcases()
