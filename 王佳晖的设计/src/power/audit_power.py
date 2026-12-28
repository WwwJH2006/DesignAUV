# -*- coding:utf-8 -*-
"""独立复算。Python 3.9+ 标准库，运行 python -X utf8 audit_power.py
从任务书母型实测值、附件 2 去流段站值和附件 3 推进图读数重建模型，不导入原设计程序。
几何用 m、速度用 kn、阻力用 N、功率用 W、时间用 h，航程用 km。
本程序的“借用 V3 系数”是本艇的灵敏度检验；不等于李德康原艇复算。
"""
from math import pi, log10, sqrt, sin, cos, hypot
from bisect import bisect_left
from functools import lru_cache
from pathlib import Path
import csv
RHO, NU, KNOT = 1025.,1.307e-6,.5144
RM=[3.72,8.13,14.20,21.89,31.21,42.12,54.64,68.74,84.42]
M=[1+i*.5 for i in range(9)]
RAD=[.130,.126962616822,.122224299065,.115785046729,.107158878505,
 .096588785047,.084196261682,.070102803738,.052242990654,.031953271028,.010570093458]
P=[100,150,200,250,300,400,500,600,800,1000,1200,1400,1600,1800,2000,2200,2300]
T2=[4.1,5.4,6.6,7.8,9,11.2,13.4,15.4,19.2,22.7,25.8,28.5,30.8,32.7,34.3,35.4,35.9]
T3=[3.5,4.6,5.6,6.6,7.5,9.4,11.2,12.9,16,18.9,21.4,23.7,25.6,27.2,28.5,29.4,29.8]
T4=[2.9,3.8,4.6,5.4,6.2,7.7,9.1,10.5,13,15.4,17.4,19.2,20.8,22.1,23.2,24,24.3]

def interp(X,Y,x):
    assert X[0]<=x<=X[-1], (X,x)
    j=max(1,bisect_left(X,x))
    t=(x-X[j-1])/(X[j]-X[j-1])
    return (1-t)*Y[j-1]+t*Y[j]

def wetted(ours):
    r,a,b,c=(.25,.26,1.245,.66) if ours else (.13,.21,1.69,.44)
    # 艏部用等角中点法积分，尾部按型值分段精确累积
    h=pi/40000
    front=sum(2*pi*r*sin(t)*hypot(a*sin(t),r*cos(t))*h
              for t in (h*(i+.5) for i in range(20000)))
    R=[u*r/.13 for u in RAD]
    last=9+(R[9]-.047)/(R[9]-R[10]) if ours else 10
    if ours:R[10]=.047
    aft=sum(pi*(u+v)*hypot(c/last*min(1,last-i),v-u)
            for i,(u,v) in enumerate(zip(R,R[1:])))
    return front+2*pi*r*b+aft
SM=wetted(False)
S=wetted(True)
def q(v):return .5*RHO*(v*KNOT)**2
def f(v,l):return .075/(log10(v*KNOT*l/NU/100))**2
CR=[r/q(v)/SM-f(v,2.34) for r,v in zip(RM,M)]
@lru_cache(None)
def bare(v):
    return q(v)*S*(interp(M,CR,v*sqrt(2.34/2.165))+f(v,2.165))
@lru_cache(None)
def powers(v,K,kgf=.38):
    assert 2<=v<=4
    T=[interp([2,3,4],t,v) for t in zip(T2,T3,T4)]
    return interp(T,P,max(T[0],K*bare(v)/9.80665+kgf))

SCENARIOS={
#  设计阻力系数, 读图功率修正, 单体可用电量系数, 动力及控制线路效率, 控制设备总功率, 读图误差kgf
'基准':(1.35,1.1,.85,.98,.93,150,.38),
'三项不利':(1.45,1.1,.80,.98,.93,155,.38),
'再叠加供电降效':(1.45,1.1,.80,.95,.90,155,.38),
'原设计阻力与V3电量':(1.35,1.10,.80*.90,.95,.95,150,.38),
'借用V3固定降效系数':(1.05*1.15,1/.80,.80*.90,.95,.95,150,.38),
}
def check(v,scenario):
    K,F,U,d,h,load,reading=SCENARIOS[scenario]
    prop=powers(v,K,reading)*F
    tp=1296*3.7*2.2*d*U/prop
    tc=1280*3.7*2.2*h*U/load
    return K*bare(v),prop,tp,tc,min(tp,tc)*1.852*v
def main():
    print('母型和本艇面积 m²',SM,S)
    assert abs(S-3.127688443)<1e-7 and abs(SM-1.781981884)<1e-7
    u=[3.91,3.78,3.71,3.64,3.59,3.54,3.49,3.45,3.4,3.32,3.25]
    wh=2.2*sum((x+y)/2*(.05 if i==9 else .1) for i,(x,y) in enumerate(zip(u,u[1:])))
    print('单体0℃0.5C估算能量和再扣7%后可用系数',wh,wh*.93/8.14)
    assert .85<=wh*.93/8.14
    assert abs(check(2.25,'基准')[-1]-228.80657)<.0001
    assert abs(check(2.25,'三项不利')[-1]-208.40067)<.0001
    assert check(4,'基准')[0]<23.4*9.80665*.95 and check(4,'基准')[1]<2300
    print('4kn基准阻力，输入功率，动力h，控制h，航程km',check(4,'基准'))
    print('300V档按±15%供电。低端、最高端、额定电流、120%电源储备核算电流，控制峰值')
    volts=81*3.25*.98
    print(volts,81*4.2,2300/volts,2760/volts,258/(.93*32.5))
    assert 255<=volts and 81*4.2<=345 and 2300/volts<10 and 258/(.93*32.5)<10
    print('动力回路允许总电阻上限，分别按额定和120%电源能力，Ω')
    print((263.25-volts)*volts/2300,(263.25-volts)*volts/2760)
    print('注：81串满充340.2 V，不能据此认定普通300V连接器满足。120%容量校验电流超过10 A，不是单条10 A线许可的持续电流。')
    vs=[i*.001 for i in range(2000,3001)]
    rows=[]
    for name in SCENARIOS:
        vals=[]
        for v in vs:
            r=check(v,name)
            vals.append((r[-1],v))
            rows.append([name,f'{v:.3f}']+[f'{x:.6f}' for x in r])
        lo=min(v for L,v in vals if L>=200)
        hi=max(v for L,v in vals if L>=200)
        assert all(L>=200 for L,v in vals if lo<=v<=hi)
        print(name, '达标区间kn',round(lo,3),round(hi,3),'最大航程与航速',max(vals))
        for v in (2.13,2.25,2.29,2.30,2.332):
            print(v,*(round(x,4) for x in check(v,name)))
    file=Path(__file__).resolve().with_name('power_sweep.tsv')
    with file.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f,delimiter='\t')
        w.writerow(['本艇工况','航速kn','设计阻力N','推进输入W','动力h','控制h','航程km'])
        w.writerows(rows)
if __name__=='__main__':main()
