"""抗横滚与侧扫作业筛查。仅为设计工况，不代替实测。角度内部 rad，输出 °。"""
from light81 import *
from math import degrees,tan
from itertools import product
def moment_limit(v,ratio=.9,slope=2.2,arm=.259):
    return .5*1025*(v*.5144*ratio)**2*.03*arm*slope*radians(14)
def stiffness(w):return w['M']*9.81*w['BG']/1000
def budget(v):
    # 测线取有效值 2 N·m。高速段线性提高预算，4 kn 取 6 N·m。
    return 2*min(1,(v/2.5)**2)+4*max(0,v-2.5)/1.5
def pt(w,v,loss=False,err=0,load=155,m=None,mode='wet'):
    m=budget(v) if m is None else m
    base=trial(w,v,torque=m)
    ratio={'wet':1,'LD':w['T']*500/(2340*260)*e.MODEL_AREA/w['S'],'front':(500/260)**2*e.MODEL_AREA/w['S']}[mode]
    r=base['总阻']+base['剩余阻']*(ratio-1)
    x=trial(w,v,r/e.G0/(.95 if loss else 1)+err-base['查图推力'],load,m)
    x['剩余阻']*=ratio
    x['裸阻']=x['剩余阻']+x['摩擦阻']
    x['总阻']=r
    return x
def worst(w,v):return pt(w,v,True,.38,160)
def scenario(k,I=8.5,tau=.15,eff=1,dt=.005,feed=1.80,bias=0):
    # 测线已进入定速状态。1.8 N·m 稳态偏矩，0.25 N·m 正弦及一秒 0.40 N·m 脉冲。
    # 不计船体被动阻尼，执行器受 ±14° 差动、45°/s 速率限制。每20 ms更新指令。
    g=moment_limit(cruise)/radians(14)
    cmd=0
    angle=rate=fin=0
    hist=[]
    for i in range(round(40/dt)):
        t=i*dt
        disturbance=1.8+.25*sin(2*pi*.25*t)+(.40 if 12<=t<13 else 0)
        if i%round(.02/dt)==0:
            cmd=max(-radians(14),min(radians(14),-(feed+34*(angle+radians(bias))+21*rate)/g))
        finrate=max(-radians(45),min(radians(45),(cmd-fin)/tau))
        torque=eff*g*fin
        hist.append((t,degrees(angle),degrees(rate),degrees(fin),torque,disturbance,degrees(cmd)))
        acc=(disturbance+torque-k*sin(angle))/I
        rate+=dt*acc
        angle+=dt*rate
        fin+=dt*finrate
    return hist
def perf(H):
    z=[a for a in H if a[0]>=5]
    return [max(abs(a[1]) for a in H),max(abs(a[1]) for a in z),max(abs(a[2]) for a in z),max(abs(a[3]) for a in z),sqrt(sum(a[4]**2 for a in z)/len(z)),sum(abs(a[6])>13.999 for a in z)/len(z)]
def matrix():
    for name,x in [cases(870)[i] for i in (0,5)]:
        k=stiffness(calc(870,x))
        for I,tau,eff,bias in product([6,8.5,12],[.1,.15,.25],[.8,1,1.1],[-.2,.2]):
            r=perf(scenario(k,I,tau,eff,bias=bias))
            yield [name,I,tau,eff,bias,*r,r[1]<=2 and r[2]<=3 and r[4]<=2]
def scan(w):
    return [(i/1000,pt(w,i/1000),worst(w,i/1000)) for i in range(2000,3001)]
if __name__=='__main__':
    w=calc()
    for _,ex in (cases(870)[0],cases(870)[-1]):
        k=stiffness(calc(870,ex))
        print(k,perf(scenario(k)),perf(scenario(k,12,.25,.8)))
    for v in (2,2.5,4):
        print(v,moment_limit(v),14*budget(v)/moment_limit(v))
    s=scan(w)
    for i in [1,2]:
        group1=[r[0] for r in s if r[i]['航程']>=200]
        print(min(group1),max(group1),max((r[i]['航程'],r[0]) for r in s))
    for l in ['wet','LD','front']:
        print(l,[(v,pt(w,v,mode=l)['总阻'],pt(w,v,mode=l)['图表原功率'],pt(w,v,mode=l)['航程']) for v in (2.5,4)])
    m=list(matrix());print('测试总数、通过数',len(m),sum(r[-1] for r in m))
    print([max(r[i] for r in m) for i in range(5,11)])
