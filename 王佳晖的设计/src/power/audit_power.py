# -*- coding:utf-8 -*-
"""独立复算。Python 3.9+ 标准库，运行 python -X utf8 audit_power.py
从任务书母型实测值、附件 2 去流段站值和附件 3 推进图读数重建模型，不导入原设计程序。
几何用 m、速度用 kn、阻力用 N、功率用 W、时间用 h，航程用 km。
“借用 V3 系数”仅用于本艇的灵敏度检验。旧版诊断单独打印，主表仅含修订版。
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

SPEED=2.150
LENGTH=2.210
INSTALL=.95
POWER_WH=81*16*3.7*2.2
CONTROL_WH=10*144*3.7*2.2

def wetted(ours,parallel=1.290):
    r,a,b,c=(.25,.26,parallel,.66) if ours else (.13,.21,1.69,.44)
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
def bare(v,length=LENGTH,area=S):
    return q(v)*area*(interp(M,CR,v*sqrt(2.34/length))+f(v,length))
@lru_cache(None)
def powers(v,K,kgf=.38):
    assert 2<=v<=4
    T=[interp([2,3,4],t,v) for t in zip(T2,T3,T4)]
    # 实装推力 = 0.95 × (画册推力 − 读图偏差)。2～4 kn 始终采用同一关系。
    return interp(T,P,max(T[0],K*bare(v)/9.80665/INSTALL+kgf))

SCENARIOS={
# K 仅修正艇体阻力。F 只留推进器输入功率偏高的余量，不再代替安装损失。
# U 为电芯可用能量系数。d、h 为动力和控制的能量交付效率，与端电压校核分开。
# 设备130 W + 信号3 W + 管理5 W + 舵机平均15 W。B、C保留额外5 W负载。
#  K、F、U、d、h、控制总负载 W、推力读图偏差 kgf
'基准':(1.35,1.1,.85,.98,.93,153,.38),
'三项不利':(1.45,1.1,.80,.98,.93,158,.38),
'再叠加供电降效':(1.45,1.1,.80,.95,.90,158,.38),
'原设计阻力与V3电量':(1.35,1.10,.80*.90,.95,.95,153,.38),
'借用V3固定降效系数':(1.05*1.15,1/.80,.80*.90,.95,.95,153,.38),
}
def check(v,scenario):
    K,F,U,d,h,load,reading=SCENARIOS[scenario]
    prop=powers(v,K,reading)*F
    tp=POWER_WH*d*U/prop
    tc=CONTROL_WH*h*U/load
    return K*bare(v),prop,tp,tc,min(tp,tc)*1.852*v

def previous_design():
    """复现原 364.80 kg 版本。此处使用旧尺度、旧控制组、旧负载和原表14列选。"""
    print('【旧版诊断，独立于修订版主表】原艇 2.165 m，10S128P，2.29 kn。')
    old_area=wetted(True,1.245)
    assert abs(old_area-3.127688443)<1e-7
    speed=2.29
    thrust=[.71*a+.29*b for a,b in zip(T2,T3)]
    # 各行分别为 K、功率倍率、单体电量系数、动力和控制效率、控制负载。
    previous=[(1.35,1.10,.85,.98,.93,150),(1.45,1.10,.80,.98,.93,155),
              (1.45,1.10,.80,.95,.90,155),(1.35,1.10,.72,.95,.95,150),
              (1.2075,1.25,.72,.95,.95,150)]
    reference=[(232.87,230.36),(211.13,196.69),(204.67,190.67),
               (201.50,189.15),(201.50,192.71)]
    print('工况    原算法/km    仅增加5%安装损失/km    仅将舵机12 W改为15 W/km')
    for letter,(k,mult,u,d,h,load),expected in zip('ABCDE',previous,reference):
        required=k*bare(speed,2.165,old_area)/9.80665
        def distance(eta,extra):
            watts=mult*interp(thrust,P,max(thrust[0],required/eta+.38))
            t1=1296*8.14*u*d/watts
            t2=1280*8.14*u*h/(load+extra)
            return min(t1,t2)*speed*1.852
        original,installed,servo=distance(1,0),distance(.95,0),distance(1,3)
        assert (round(original,2),round(installed,2))==expected
        if letter in 'DE':assert round(servo,2)==197.55
        print(f'{letter}       {original:.2f}              {installed:.2f}                     {servo:.2f}')
    req=1.35*bare(4,2.165,old_area)/9.80665+.38
    sparse=[P.index(p) for p in (100,150,200,300,400,500,600,800,2300)]
    brief=1.10*interp([T4[j] for j in sparse],[P[j] for j in sparse],req)
    full=1.10*interp(T4,P,req)
    assert (round(brief,2),round(full,2))==(972.11,937.82)
    print(f'旧艇4 kn原算法。旧表14跨800～2300 W插值为{brief:.2f} W，完整表按800～1000 W插值为{full:.2f} W。')

def electric_limits():
    volts=81*3.25*.98
    high=81*4.2
    rated,reserve=2300/volts,2760/volts
    assert 255<=volts and high<=345 and rated<10
    assert .60*reserve<10 and reserve<16*1.1
    print('动力端按300 V ±15%，线缆与接点总压降上限2%。0.95为能量折减工况，端电压仍须单独验收。')
    print('低端V、最高端V、额定电流A、120%电源能力电流A、60%分流最大支路A',volts,high,rated,reserve,.60*reserve)
    print('动力回路允许总电阻上限，分别按额定和120%电源能力，Ω')
    print((263.25-volts)/rated,(263.25-volts)/reserve)
    print('81串满充340.2 V，普通300 V接头超压。120%为电源能力校验，推进器连续输入上限2300 W。')
    peak=130+2*60+3+5
    assert peak==258 and 130/24<10 and 120/24<10
    print('控制组带载下限32.50 V，分别核对258 W和额外5 W时的263 W峰值。')
    for load in (peak,peak+5):
        for eff in (.93,.90):
            current=load/(32.5*eff)
            assert current<10 and current/144<1.1
            print(f'{load} W，效率{eff:.2f}，控制共缆{current:.4f} A，单芯{current/144:.5f} A')

def main():
    if not __debug__:raise RuntimeError('请勿关闭断言。')
    previous_design()
    print('\n【修订版】主艇长2.210 m，81S16P与10S144P。巡航和4 kn均按5%安装损失反算。')
    print('母型和本艇面积 m²',SM,S)
    assert abs(S-3.198374277)<1e-7 and abs(SM-1.781981884)<1e-7
    u=[3.91,3.78,3.71,3.64,3.59,3.54,3.49,3.45,3.4,3.32,3.25]
    wh=2.2*sum((x+y)/2*(.05 if i==9 else .1) for i,(x,y) in enumerate(zip(u,u[1:])))
    print('单体0℃0.5C估算能量和再扣7%后可用系数',wh,wh*.93/8.14)
    assert .85<=wh*.93/8.14
    print('1000 W列，2、3、4 kn推力kgf',*(t[P.index(1000)] for t in (T2,T3,T4)))
    for name in SCENARIOS:
        rd,prop,*_=check(4,name)
        assert rd<23.4*9.80665*INSTALL and prop<2300
        print(f'4 kn {name}，阻力{rd:.5f} N，反查推力{rd/9.80665/INSTALL+.38:.6f} kgf，预算输入{prop:.5f} W')
    req=check(4,'基准')[0]/9.80665/INSTALL+.38
    assert 13<req<15.4
    assert abs(1.10*(800+200*(req-13)/(15.4-13))-check(4,'基准')[1])<1e-7
    electric_limits()
    vs=[i/1000 for i in range(2000,3001)]
    rows=[]
    envelopes=[]
    print('巡航速度kn、阻力N、推进输入W、动力h、控制h、航程km')
    for letter,name in zip('ABCDE',SCENARIOS):
        vals=[]
        for v in vs:
            r=check(v,name)
            vals.append((r[-1],v))
            rows.append([name,f'{v:.3f}']+[f'{x:.6f}' for x in r])
        lo=min(v for L,v in vals if L>=200)
        hi=max(v for L,v in vals if L>=200)
        assert all(L>=200 for L,v in vals if lo<=v<=hi)
        envelopes.append(vals)
        print(letter,name, '达标区间kn',round(lo,3),round(hi,3),'最大航程与航速',max(vals))
        for v in (2.13,SPEED,2.17):
            print(v,*(round(x,4) for x in check(v,name)))
    worst=[min(group) for group in zip(*envelopes)]
    good=[v for distance,v in worst if distance>=200]
    assert good==[i/1000 for i in range(2061,2198)]
    assert max(worst)[1]==2.151 and SPEED in good
    print('共同达标区间kn',good[0],good[-1],'最短航程最大值km与对应速度kn',max(worst))
    lower=min(check(SPEED,n)[4] for n in SCENARIOS)
    assert abs(lower-208.656064)<1e-5
    need=200/(SPEED*1.852)
    dmax=POWER_WH*.72*.95/need
    cmax=CONTROL_WH*.72*.95/need
    print('2.150 kn最低航程km、裕量km、时间裕量h',lower,lower-200,(lower-200)/(SPEED*1.852))
    print('200 km任务时间h，工况D动力、控制功率上限W，舵机平均功率上限W',need,dmax,cmax,cmax-138)
    assert len(rows)==5005
    file=Path(__file__).resolve().with_name('power_sweep.tsv')
    with file.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f,delimiter='\t')
        w.writerow(['本艇工况','航速kn','设计阻力N','推进输入W','动力h','控制h','航程km'])
        w.writerows(rows)
if __name__=='__main__':main()
