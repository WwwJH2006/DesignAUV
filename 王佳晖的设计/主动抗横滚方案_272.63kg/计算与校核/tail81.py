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
            pts.append((x+2*j,v*2/3,-v*52/45))
    return boxes(pts+[(0,0,0)]),8

def servo_wire(T,y,Y,Z,bias=0,shift=0):
    L=hypot(Y-y-bias,Z+118)
    assert L>80
    def at(x,d):
        return x,y+bias+(Y-y-bias)*d/L,-118+(Z+118)*d/L
    boss=830+sqrt(250**2-131**2-118**2)-T
    p=[at(boss+20,0)]
    for j in range(41):
        a=pi*j/80
        p.append(at(-490+shift+40*sin(a),40*(1-cos(a))))
    for j in range(1,81):
        p.append(at(-450+shift,40+(L-80)*j/80))
    for j in range(1,41):
        a=pi*j/80
        p.append(at(-410+shift-40*cos(a),L-40+40*sin(a)))
    if shift:p.append((-410,Y,Z))
    return boxes(p),4

def check(b=870,lead_offset=360,ma=None):
    # 采用相对艉端坐标。与艇艏相关的接头站位用 s−30，故本地 T 取主艇全长减 30。
    if ma is None:
        from light81 import calc
        ma=calc(b,lead_offset=lead_offset)['ma']
    assert ma>0 and b>=800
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
    g['三台舵机最小间隔']=hypot(72,65)-64
    g['舵机至艇体径向']=radius(-300)-72-32
    # 壳体圆柱按矩形外包络。两根输入轴分别在 Y−72、Z+65。
    m1=solid(-355,-72,0,55,32,32)
    m2=solid(-355,0,65,55,32,32)
    i1=line(-300,-72,0,-256,-72,0,6)
    i2=line(-300,0,65,-226,0,65,6)
    h1=solid(-240,-72,0,16,16,16)
    h2=solid(-210,0,65,16,16,16)
    m3=solid(-355,72,0,55,32,32)
    i3=line(-300,72,0,-256,72,0,6)
    h3=solid(-240,72,0,16,16,16)
    r1=line(-240,-184,0,-240,-72,0,6)
    r3=line(-240,72,0,-240,184,0,6)
    g['双半轴端间隙']=gap(r1,r3)
    g['两侧齿轮箱间隙']=gap(h1,h3)
    r2=line(-210,0,-184,-210,0,184,6)
    g['两组传动件']=min(gap(a,b1) for a in (i1,h1,r1,i3,h3,r3) for b1 in (i2,h2,r2))
    g['齿轮箱至舵机轴向']=300-240-16
    g['传动件至后铅']=min(gap(lead,a) for a in (i1,h1,r1,i3,h3,r3,i2,h2,r2))
    g['齿轮箱至艇体径向']=radius(-194)-hypot(88,16)
    # 三条舵控缆在尾盖套筒末端接出，经过两次 R40 和中间直线。
    # 第二根以 Y20 接入舵机前端面，离开推进缆。
    w1=servo_wire(T,-131,-72,0)
    w2=servo_wire(T,131,20,65,-5,-40)
    w4=servo_wire(T,131,72,0,5)
    w3=power(T)
    plug=line(1080-T,0,0,1100-T,0,0,15)
    g['舵控缆接入端至舵机外缘']=32-20-4
    g['舵控套筒至首次弯曲轴向']=T-530-(830+sqrt(250**2-131**2-118**2)+20)
    g['推进套筒至首次弯曲轴向']=T-430-1100
    g['推进接头至舵控缆']=min(gap(plug,w) for w in (w1,w2,w4))
    g['舵控缆至球盖']=hypot(sqrt(250**2-131**2-118**2)+20,hypot(126,118))-250-4
    g['推进缆至球盖轴向']=1100-1080-8
    g['舵控缆至艇体径向']=min(to_skin(w1),to_skin(w2))
    g['三条舵控缆']=min(gap(w1,w2),gap(w4,w2),gap(w1,w4))
    g['舵控缆至推进缆']=min(gap(w1,w3),gap(w2,w3))
    g['舵控缆至异侧舵机']=min(gap(a,bb) for a,ms in ((w1,[m2,m3]),(w2,[m1,m3]),(w4,[m1,m2])) for bb in ms)
    g['舵控缆至后铅']=min(gap(w1,lead),gap(w2,lead))
    g['推进缆至后铅']=gap(w3,lead)
    g['推进缆至舵机']=min(gap(w3,a) for a in (m1,m2,m3))
    g['推进缆至输入轴及齿轮箱']=min(gap(w3,q) for q in (i1,i2,i3,h1,h2,h3))
    g['推进缆至舵轴']=min(gap(w3,a) for a in (r1,r2,r3))
    g['推进缆至艇体径向']=to_skin(w3)
    assert min(g.values())>0,{k:v for k,v in g.items() if v<=0}
    return g

if __name__=="__main__":
    for k,v in check().items():print(k,round(v,3))
