# -*- coding: utf-8 -*-
"""独立校核集中电池式 AUV 的装配与配平。Python 3.9+，仅用标准库。坐标 (s,Y,Z) 均为 mm，s=-X。
检查外形包络、静水配平、舵系质量矩与扭矩预算。充油舵机、传动件和线缆为方案预留，须实测复核。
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
# 水平、垂向各两片，等效体积按对称弦向厚度分布。外支座中心取各自轴位。
finsets=[(.24,1985,0),(.24,2015,0),(.06,1960,0),(.06,1990,0)]
finv,fins,_=vsmz(finsets)
assert abs(fins/finv-1995)<1e-9
V,Vs,Vz=vsmz([shell,(1.472,1043,twz),(2.4/1.025,2407.95,0),*finsets])
M=1.025*V
B=Vs/V;ZB=Vz/V
vwin,zwin=acoustic()
vol,ms,mz=vsmz([shell,(-(830+1000/3)*pi*250**2*1e-6,1043,0),
                 (-pi*55**2*134e-6,320,-120),(-pi*56**2*170e-6,320,155),(-vwin,320,zwin)])
assert abs(M-373.859030)<1e-5
LF,LA=180.,1820.
FOAM=.390
KPB=1-FOAM/11.34  # 每千克压铅替代等体积浮力材后的净增量
MOTOR_L=pi*32**2*110e-6
MOTOR_KG=1.000+.390*MOTOR_L  # 以单台净质量分配额反算含油及补偿器的毛重目标
MOTOR_NET=MOTOR_KG-FOAM*MOTOR_L
tray_s=(668,740,812,884,962,1034,1106,1178)
cells=(360,360,360,360,336,320,320,320)
def lead_geometry(fb,ab):
    """各站左右对称分块，返回每块厚度和该站外缘相对艇体最小径向余量（mm）。"""
    fore=fb*1e6/(2*11.34*110*105)
    aft=ab*1e6/(2*11.34*100*90)
    fg=min(radius(LF-55),radius(LF+55))-hypot(110,135+fore/2)
    ag=min(radius(LA-50),radius(LA+50))-hypot(95,135+aft/2)
    return fore,aft,fg,ag

def balance(extras=()):
    """extras 各项为(等效净增量kg, s坐标mm, Z坐标mm)。
    本函数只计算最终构型，负铅表示该位置不能配平。
    """
    objects=[(mass(0)+7-2*pi*((238**2-214**2)*20-20**3/3)*2.81e-6,1043,0),
             (15,1421,32),(5,504,10),(3,1043,0),(2*MOTOR_NET,1840,32.5),
             (2.6,320,-120),(2.6,320,155),(vwin*1.025,320,zwin),(2.8,1043,twz),
             (7.5,2407.95,0),(3,1840,0),(FOAM*vol,ms/vol,mz/vol)]
    objects+=[(n*.0455+14/8,s,5) for n,s in zip(cells,tray_s)]
    objects+=[(v*2.5,s,z) for v,s,z in finsets]
    objects+=[(3,528,0),(2,528,0)]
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

def extra_limit(u,extras=()):
    """在给定工况基础上，仅在 s=u、Z=0 增重。给出首先耗尽一端铅的净质量上界。"""
    f,a,bg,cl,_=balance(extras)
    assert min(f,a,bg,cl)>0
    candidates=[]
    if u<LA:candidates.append((KPB*f*(LA-LF)/(LA-u),'前铅'))
    if u>LF:candidates.append((KPB*a*(LA-LF)/(u-LF),'后铅'))
    limit,end=min(candidates)
    # 按质量矩回代，临界点一端为零，超过 1 g 则出现负铅；同时检查 BG 和体内余量。
    p,q,h,g,_=balance((*extras,(limit,u,0)))
    assert abs(min(p,q))<1e-8 and min(h,g)>0
    assert min(balance((*extras,(limit+.001,u,0)))[:2])<0
    return limit,end

boxes=[('主控',1421,0,32,400,200,200),('惯导',504,0,10,150,145,147)]
for k in [-1,1]:
    boxes += [('稳压器',528,104*k,0,86,50,160),('电池管理',528,0,114*k,90,140,36)]
def boxgap(a,b):
    return hypot(*(max(0,abs(a[i]-b[i])-(a[i+3]+b[i+3])/2) for i in (1,2,3)))
def drychecks():
    for name,s,y,z,L,W,H in boxes:
        r=hypot(abs(y)+W/2,abs(z)+H/2)
        dx=max(0,abs(s-1043)+L/2-415)
        assert min(214-r,238-hypot(r,dx))>0
        assert s+L/2<=579 or s-L/2>=1221
        print(name,(s,y,z),'通环/球面余量',round(214-r,4),round(238-hypot(r,dx),4))
    assert min(boxgap(a,b) for a,b in combinations(boxes,2))==6.5
    assert sum(cells[:4])==10*144 and sum(cells[4:])==(21+3*20)*16==81*16
    assert cells[4:]==(21*16,20*16,20*16,20*16)
    assert sum(tray_s)/8==923
    assert [b-a-70 for a,b in zip(tray_s,tray_s[1:])]==[2,2,2,8,2,2,2]
    assert tray_s[0]-35-628==5 and 1221-(tray_s[-1]+35)==8
    assert 214-204-5==5
    assert LF+55<320-56 and 320+56<628-250 and LA-50>1458+250
    print('首盘距接缝、末盘距主控、通环余量及收缩起点处后封头径向余量',5,8,214-204-5,250-sqrt(250**2-(1550-1458)**2))
    # φ56 局部凸台投影按半径28；球壳内加厚后的内半径226，端面只计几何开口。
    assert 628-sqrt(226**2-hypot(72.5,28)**2)<429
    # 控制缆穿舱前的顶部纵向通道，半径按8预留，主控上缘 z=-68。
    assert 128-68-8==52
    assert hypot(80,136)<214
    assert 2*72>56 and hypot(72,128)>56
    assert abs((1458+sqrt(250**2-72**2-128**2))-1660.31658)<1e-4

# 去流段仅布置与海水等压的湿式执行件，无独立耐压壳。控制器位于耐压舱。
# 两台充油舵机由柔性补偿器跟随外压，减速输出经纵向短轴和锥齿轮带动舵杆。
# 坐标为 s、Y、Z 和三个方向的全尺寸。圆柱外接方盒用于碰撞筛查，扣泡沫按圆柱实占。
m1=('水平舵机',1840,-72,0,110,64,64)
m2=('垂向舵机',1840,0,65,110,64,64)
g1=('水平舵锥齿副',1960,-72,0,32,32,32)
g2=('垂向舵锥齿副',1990,0,65,32,32,32)
a1=('水平舵输入轴',1919.5,-72,0,49,12,12)
a2=('垂向舵输入轴',1934.5,0,65,79,12,12)
blocks=[('后铅',LA,k*50,135,100,90,lead_geometry(*balance()[:2])[1]) for k in [-1,1]]
plug=('R3静接头',1723,0,0,30,30,30)
def cable(s):
    if s<=1738 or s>=2170:return 0.
    if s<1940:return 25*(1-cos(pi*(s-1738)/202))
    if s<=2010:return 50.
    return 25*(1+cos(pi*(s-2010)/160))

def support():
    """核对净质量及三轴一阶矩。每项净增量=含油/封装毛重−实占泡沫体积×0.390。
    下列质量是装配分项预算，净重给定时用反算毛重约束选型，不能用外接方盒做体积扣除。
    """
    print('单台充油等压舵机体积L、净重kg、对应含油毛重kg',MOTOR_L,MOTOR_NET,MOTOR_KG)
    # 固定件与舵杆不重复计入舵翼及外支座。每侧轴承按内置对称件计。
    items=[(.32,1960,0,0),(.32,1990,0,0),(.12,1960,0,0),(.12,1990,0,0),
           (.16,*g1[1:4]),(.16,*g2[1:4]),(.045,*a1[1:4]),(.070,*a2[1:4]),
           (.20,1700,-72,-100),(.20,1700,72,-100)]
    print('Φ12 两段输入轴净重预算及按圆柱体积反算毛重kg',
          [(w,w+FOAM*pi*6**2*a[4]*1e-6) for w,a in [(.045,a1),(.070,a2)]])
    # 余量分给两侧纵向支承，质量不对称以抵消偏心。给出等效装配区，具体开孔按实件复核。
    rem=3-sum(t[0] for t in items)
    x,y,z=[(goal-sum(t[0]*t[i] for t in items))/rem for i,goal in enumerate((3*1840,72,0),1)]
    assert abs(y)<130 and abs(rem-1.285)<1e-9
    frames=[]
    for k in (-1,1):
        w=rem*(1+k*y/130)/2
        frames.append(('纵向支承',x,k*130,z,100,36,40))
        items.append((w,x,k*130,z))
        print('支承净质量及目标重心 kg / mm',*items[-1])
        # 若等效材料密度7.85 kg/L，所需实体体积应小于装配区。镂空区保留浮力材。
        assert w/(7.85-FOAM)<100*36*40e-6
        assert hypot(x-50-1458,130-18)>250
    for group,massmom in [(items,(3,5520,72,0)),(items+[(MOTOR_NET,*m1[1:4]),(MOTOR_NET,*m2[1:4])],(5,9200,0,65))]:
        vals=[sum(t[0] for t in group)]+[sum(t[0]*t[i] for t in group) for i in (1,2,3)]
        assert max(abs(a-b) for a,b in zip(vals,massmom))<1e-8
        print('传动支承或合计：净质量 kg、s/Y/Z 一阶矩 kg·mm',*vals)
    return frames

def controlpath(k):
    # R1、R2 经静水密穿舱件沿 s 直引。两相切四分圆之间是一条横向直线。
    y0=72*k
    dy,dz=(0,128) if k<0 else (-52,193)
    d=hypot(dy,dz)
    start=1458+sqrt(250**2-72**2-128**2)
    def point(s,u):return ('控制缆心',s,y0+dy*u/d,-128+dz*u/d,0,0,0)
    for i in range(501):yield point(start+(1705-start)*i/500,0)
    for i in range(701):
        a=i*pi/1400
        yield point(1705+40*sin(a),40*(1-cos(a)))
    for i in range(1201):yield point(1745,40+(d-80)*i/1200)
    for i in range(701):
        a=i*pi/1400
        yield point(1785-40*cos(a),d-40+40*sin(a))

def aftchecks():
    frames=support()
    hardware=[m1,m2,g1,g2,a1,a2,*frames]
    for b in hardware:
        n,s,y,z,L,W,H=b
        delta=radius(s+L/2)-hypot(abs(y)+W/2,abs(z)+H/2)
        print(n,'至艇体外缘径向余量',round(delta,4))
        assert delta>50
    assert min(boxgap(a,b) for a in [m1,a1,g1] for b in [m2,a2,g2])>8
    assert min(boxgap(b,k) for b in frames for k in hardware if b is not k)>=8
    assert min(boxgap(b,plug) for b in hardware)>0
    gap=min(boxgap(b,k) for b in hardware for k in blocks)
    print('两台舵机外接方盒间隙、名义后铅至舵系最小间隙',boxgap(m1,m2),gap)
    assert gap>0
    assert 1990-1960-12==18
    # 垂向舵的纵向输入轴在水平舵轴下方通过。每只齿轮箱只与本组轴相交。
    assert 65-6-6==53 and 65-16-6>0 and 72-16-6>0
    # 以 R3 缆心第一段的包围盒筛查控制缆。s>1805 后与任一控制缆的轴向距离≥20。
    assert cable(1805)<14
    first=('推进缆心前段',1771.5,7,-7,67,14,14)
    for k,own in [(-1,m1),(1,m2)]:
        path=list(controlpath(k))
        port=(1785,-72.,0.) if k<0 else (1785,20.,65.)
        assert max(abs(a-b) for a,b in zip(path[-1][1:4],port))<1e-8
        assert max(hypot(*(a[j]-b[j] for j in (1,2,3))) for a,b in zip(path,path[1:]))<.1
        # 缆心折线采样步长<0.1；每段真弧长也<0.1，扣0.1覆盖距离插值误差。
        # 不检查自身接入端和穿舱口，s≥1705 后按球壳最外半径逐点排除回穿。
        conn=min(boxgap(t,plug) for t in path)-4-.1
        prop=min(20,min(boxgap(t,first) for t in path))-4-8-.1
        others=min(boxgap(t,b) for t in path for b in hardware+blocks if b is not own)-4-.1
        skin=min(radius(t[1]+4)-hypot(t[2],t[3]) for t in path)-4-.1
        head=min(hypot(t[1]-1458,t[2],t[3]) for t in path if t[1]>=1705)-250-4-.1
        print('控制缆',k,'R40，距R3接头、推进缆、其余安装件、艇体及转弯后距球壳下界',conn,prop,others,skin,head)
        assert min(conn,prop,others,skin,head)>0
    assert 20-(-72)-8==84  # 两路控制缆的横向分离下界
    mcable=mcableb=mskin=mcgear=float('inf')
    for i in range(4721):
        s=1738+i/10
        y=cable(s)
        z=-y
        mcable=min(mcable,hypot(s-1960,z)-6-8,hypot(s-1990,y)-6-8)
        point=('推进缆心',s,y,z,0,0,0)
        mcableb=min(mcableb,min(boxgap(point,b) for b in blocks)-8)
        mcgear=min(mcgear,min(boxgap(point,b) for b in hardware)-8)
        mskin=min(mskin,radius(min(2210,s+8))-hypot(y,z)-8)
    print('推进缆距舵轴、后铅、舵系硬件及艇体，0.1 mm 网格',mcable,mcableb,mcgear,mskin)
    print('推进缆最小弯曲半径',2*160**2/(50*sqrt(2)*pi**2))
    slope=25*pi*sqrt(2)/160
    radial=max(abs(p-q) for p,q in zip(rr,rr[1:]))*(250/130)*K/660
    loss=.05*max(hypot(1,slope),slope+radial)
    # 偏移平台外距端点 d，由 1-cos(x)≤x²/2 有 50²-y²≤1250*(πd/160)²<d²。
    assert 1250*(pi/160)**2<1 and mcable==50-6-8
    assert loss<.1 and min(mcableb,mcgear,mskin)-.1>0
    print('网格误差上界、按0.1 mm扣减的非舵轴部件最小净距、解析舵轴净距',loss,min(mcableb,mcgear,mskin)-.1,mcable)
    # 舵对轴向错开30。弦向截面按100×12包络，根半径184，展长150。
    for h,le in [(1960,1935),(1990,1965)]:
        assert (h-le)/100==.25
        print('前缘、轴位、后缘、轴位弦长比',le,h,le+100,(h-le)/100)
    sf=1960-hypot(25,6)
    sa=1990+hypot(75,6)
    tangent=75*sin(radians(25))+6*cos(radians(25))
    print('舵叶最前/最后站位界、根净隙下界、距推进器下界、最大直径上界',sf,sa,184-radius(sf),2210-sa,2*hypot(334,tangent))
    assert 184-radius(sf)>8.85 and tangent<184 and 2210-sa>144.75
    for v,c in [(4,.7),(2.15,1.2)]:
        fn=.5*1025*(.5144*v)**2*.03*c
        torque=1.5*fn*.075/.70
        print('节、假定法向系数、单对法向力N、计1.5倍与70%效率所需轴矩N·m、Φ12实轴纯扭剪应力MPa',v,c,fn,torque,16*torque*1000/(pi*12**3))

def allcases():
    tol=((mass(.1)-mass(0),1043,0),)
    coat=((1.25,220,0),(2.15,2085,0))
    tail=((4,1845,0),)
    combined=tol+coat+tail
    cases=[('名义',()),('中部8kg',((8,1043,0),)),('正厚差',tol),('罩重等效',coat),('尾增4kg',tail),
           ('正差+罩重',tol+coat),('正差+尾增',tol+tail),('罩重+尾增',coat+tail),('三项联合',combined),
           ('联合再加1kg@2085',combined+((1,2085,0),)),('联合再加1kg@2407.95',combined+((1,2407.95,0),)),
           ('联合再加2kg@1845',combined+((2,1845,0),)), ('联合再加2kg@2407.95',combined+((2,2407.95,0),))]
    print('排水体积、质量、浮心s和Z',V,M,B,ZB)
    print('正厚差增量',tol)
    print('名义前、后单块厚度和前、后外缘净隙',*lead_geometry(*balance()[:2]))
    print('三项联合前、后单块厚度和前、后外缘净隙',*lead_geometry(*balance(combined)[:2]))
    print('各附加工况单独施加。上限取单站增重至某端铅块恰好为零，未计制造公差，不可相加。')
    rows=[]
    for n,extras in cases:
        f,a,bg,cl,x=balance(extras)
        ok=min(f,a,bg,cl)>0
        assert ok and a<=balance()[1]+1e-7  # 后铅干涉检查已按最大厚度进行
        # 所有列示工况均按净增量计，校验载荷与卸除压铅的净质量及其一阶矩。
        f0,a0=balance()[:2]
        assert abs((f0+a0-f-a)*KPB-sum(u[0] for u in extras))<1e-7
        assert abs(((f0-f)*LF+(a0-a)*LA)*KPB-sum(m*s for m,s,z in extras))<1e-6
        row=['充油等压舵机',n,sum(u[0] for u in extras),f,a,bg if ok else '—',cl if ok else '—',x,'可配平' if ok else '解不成立']
        row+=list(lead_geometry(f,a)) if ok else ['—']*4
        row+=[extra_limit(u,extras)[0] if ok else '—' for u in (1845,2085,2407.95)]
        rows.append(row);print(*row)
    for n,extras,stations in [('名义',(),[504,923,1043,1421,1845,2085,2407.95]),('三项联合',combined,[1845,2085,2407.95])]:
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
