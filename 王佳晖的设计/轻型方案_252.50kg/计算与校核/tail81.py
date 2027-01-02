# -*- coding: utf-8 -*-
"""艉部名义安装和转舵包络。只用标准库。长度 mm，质量 kg。
局部坐标 x=s−T，Z 向下。check() 返回各净隙或投影余量。
外缆按整段单调曲线的区间盒包络，扣除半径，不只检查采样点。
机上接头、舵轴与所属齿轮、缆端与所属接头为设计接触面。
不包含电缆实物弯曲寿命、接头压接结构、壳体公差、挠曲和操纵性。
"""
from math import sqrt, hypot, sin, cos, radians, pi

# 与母型去流段等比，端部截在直径94。
R = (130,126.96261682242991,122.22429906542057,115.78504672897196,
     107.1588785046729,96.58878504672897,84.19626168224299,70.10280373831776,
     52.242990654205606,31.953271028037385,10.570093457943925)
K = 9+(R[9]-47*130/250)/(R[9]-R[10])
def radius(x):
    u = min(K,max(0,(620+x)*K/620))
    j = min(9,int(u))
    return (R[j]+(R[j+1]-R[j])*(u-j))*250/130

def aft_mass(b,lead_offset):
    # 轻型方案名义后铅的基准质量，取自 T−300 站。前铅固定在 s=140。
    # 等量置换同质浮力材，后铅对前铅位置的净力矩不变。
    ref = {790:2.319933182847967,830:7.054799909455169}[b]
    return ref*(b+760-300-140)/(b+760-lead_offset-140)

def box(p,q):
    return (min(p[0],q[0]),min(p[1],q[1]),min(p[2],q[2]),
            max(p[0],q[0]),max(p[1],q[1]),max(p[2],q[2]))

def distance(a,b):
    return hypot(max(0,a[0]-b[3],b[0]-a[3]), max(0,a[1]-b[4],b[1]-a[4]),
                 max(0,a[2]-b[5],b[2]-a[5]))

def boxes(points):
    return [box(a,b) for a,b in zip(points,points[1:])]

def gap(A,B):
    aa,ra=A
    bb,rb=B
    return min(distance(a,b) for a in aa for b in bb)-ra-rb

def solid(x,y,z,dx,dy,dz):
    return [(x-dx,y-dy,z-dz,x+dx,y+dy,z+dz)],0

def line(x,y,z,X,Y,Z,r):
    return [box((x,y,z),(X,Y,Z))],r

def to_skin(wire):
    # 单调收缩外形，截面按区间盒最后缘再后移缆半径取值。
    # 艉端接插件的对接面在 T，导线沿轴接入。
    return min(radius(q[3]+wire[1])-hypot(max(abs(q[1]),abs(q[4])),
               max(abs(q[2]),abs(q[5])))-wire[1] for q in wire[0])

def power(T):
    pts=[(1100-T,0,0)]
    for x,sign in [(-430,1),(-190,-1)]:
        for j in range(86):
            v=22.5*(1-sign*cos(pi*j/85))
            pts.append((x+2*j,v,-v))
    return boxes(pts+[(0,0,0)]),8

def servo_wire(T,y,Y,Z):
    L=hypot(Y-y,Z+118)
    assert L>80
    def at(x,d):
        return x,y+(Y-y)*d/L,-118+(Z+118)*d/L
    boss=830+sqrt(250**2-131**2-118**2)-T
    p=[at(boss+20,0)]
    for j in range(41):
        a=pi*j/80
        p.append(at(-490+40*sin(a),40*(1-cos(a))))
    for j in range(1,81):
        p.append(at(-450,40+(L-80)*j/80))
    for j in range(1,41):
        a=pi*j/80
        p.append(at(-410-40*cos(a),L-40+40*sin(a)))
    return boxes(p),4

def check(b=790,lead_offset=None,ma=None):
    if not __debug__:
        raise RuntimeError('请保留断言。')
    if lead_offset is None:
        lead_offset=360 if b==830 else 300
    if ma is None:
        ma=aft_mass(b,lead_offset)
    assert ma>0 and b>=790 and 300<=lead_offset<=360
    T=b+760
    g={}
    # 舵根从半径184开始。轴位为前缘后25，厚12，弦100，展150。
    # 两个轴向极值对应 arctan(6/25) 和 arctan(6/75)，均在 ±25° 内。
    front=hypot(25,6)
    back=hypot(75,6)
    side=75*sin(radians(25))+6*cos(radians(25))
    g['舵根至艇体径向']=184-radius(-240-front)
    g['舵根至支座']=184-182
    g['支座外端最小凸出']=182-radius(-240-12)
    g['两对舵扫掠横向']=184-side
    g['舵翼至推进器轴向']=210-back
    g['两舵轴']=30-12
    # 每组左右对称铅块的宽68，中心在 Y=±39，Z=140。
    h=ma*1e6/(11.34*80*136*2)
    lead=solid(-lead_offset,0,140,40,73,h)  # 同时包住两块铅，保守忽略中间10宽缝
    g['后铅至艇体径向']=radius(-lead_offset+40)-hypot(73,140+h)
    g['后铅至舵机垂向']=140-h-97
    g['后铅至前舵轴轴向']=lead_offset-40-240-6
    g['两舵机']=hypot(72,65)-64
    g['舵机至艇体径向']=radius(-300)-72-32
    # 壳体圆柱按矩形外包络。两根输入轴分别在 Y−72、Z+65。
    m1=solid(-355,-72,0,55,32,32)
    m2=solid(-355,0,65,55,32,32)
    i1=line(-300,-72,0,-256,-72,0,6)
    i2=line(-300,0,65,-226,0,65,6)
    h1=solid(-240,-72,0,16,16,16)
    h2=solid(-210,0,65,16,16,16)
    r1=line(-240,-184,0,-240,184,0,6)
    r2=line(-210,0,-184,-210,0,184,6)
    g['两组传动件']=min(gap(a,b1) for a in (i1,h1,r1) for b1 in (i2,h2,r2))
    g['齿轮箱至舵机轴向']=300-240-16
    g['传动件至后铅']=min(gap(lead,a) for a in (i1,h1,r1,i2,h2,r2))
    g['齿轮箱至艇体径向']=radius(-194)-hypot(88,16)
    # 两舵控缆在尾盖套筒末端接出，经过两次 R40 和中间直线。
    # 第二根以 Y20 接入舵机前端面，离开推进缆。
    w1=servo_wire(T,-131,-72,0)
    w2=servo_wire(T,131,20,65)
    w3=power(T)
    plug=line(1080-T,0,0,1100-T,0,0,15)
    g['舵控缆接入端至舵机外缘']=32-20-4
    g['舵控套筒至首次弯曲轴向']=T-490-(830+sqrt(250**2-131**2-118**2)+20)
    g['推进套筒至首次弯曲轴向']=T-430-1100
    g['推进接头至舵控缆']=min(gap(plug,w) for w in (w1,w2))
    g['舵控缆至球盖']=hypot(830+sqrt(250**2-131**2-118**2)+20-830,hypot(131,118))-250-4
    g['推进缆至球盖轴向']=1100-1080-8
    g['舵控缆至艇体径向']=min(to_skin(w1),to_skin(w2))
    g['舵控两缆']=gap(w1,w2)
    g['舵控缆至推进缆']=min(gap(w1,w3),gap(w2,w3))
    g['舵控缆至异侧舵机']=min(gap(w1,m2),gap(w2,m1))
    g['舵控缆至后铅']=min(gap(w1,lead),gap(w2,lead))
    g['推进缆至后铅']=gap(w3,lead)
    g['推进缆至舵机']=min(gap(w3,m1),gap(w3,m2))
    g['推进缆至输入轴及齿轮箱']=min(gap(w3,q) for q in (i1,i2,h1,h2))
    g['推进缆至舵轴']=min(gap(w3,r1),gap(w3,r2))
    g['推进缆至艇体径向']=to_skin(w3)
    assert min(g.values())>0,{k:v for k,v in g.items() if v<=0}
    return g

if __name__=='__main__':
    for b,d in ((790,300),(830,360)):
        T=b+760
        print('平行段', b,'后铅站位',T-d,'后铅质量',round(aft_mass(b,d),6),'kg')
        print('舵翼扫掠站位',round(T-240-hypot(25,6),3),'至',round(T-210+hypot(75,6),3))
        for k,v in check(b,d).items():
            print(k,f'{v:.4f} mm')
    print('推进缆半余弦区最小曲率半径',round(2*170**2/(45*sqrt(2)*pi**2),3),'mm')
    print('舵控缆转弯半径40 mm。须按供货数据核实缆线弯曲半径和接头出线长度。')
