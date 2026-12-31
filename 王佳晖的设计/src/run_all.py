# -*- coding: utf-8 -*-
"""解压后，在本目录执行 python -X utf8 run_all.py，不需要第三方依赖。"""
from pathlib import Path
from math import pi, sin, radians
from auv import cells,frontal, tray
from bus import group,audit
from shell.shell_audit import bayonet
from collections import Counter
import subprocess,sys
from auv import FINAL as w, trim,verify,drag,energy,stress,design,combined,lead_after,allowance,CRUISE,peak,rollup
from install.install import balance,mass,M,V,B,ZB,drychecks,aftchecks
from shell.shell_audit import section,holes,clearances
from power.audit_power import check,SCENARIOS
def close(a,b,tol=1e-5):
    if abs(a-b)>tol:raise ValueError((a,b,tol))
def main():
    if not __debug__:raise RuntimeError('请保留断言。')
    root=Path(__file__).resolve().parent
    for folder,f in [('install','install'),('power','audit_power'),('shell','shell_audit')]:
        result=subprocess.run([sys.executable,'-X','utf8','-B',str(root/folder/(f+'.py'))],cwd=root,encoding='utf8',capture_output=True)
        if result.returncode: raise RuntimeError(result.stderr)
        (root/folder/'复核记录.txt').write_text(result.stdout,encoding='utf-8-sig')
    verify(verbose=False)
    for a,b in zip([M,V,B,ZB],[w['M'],w['V'],w['xb'],w['zb']]): close(a,b,1e-6)
    for a,b in zip(balance(),(*trim(w),w['bg'],7.90819769335,w['xl'])):close(a,b)
    print('分段外形与独立切片积分一致。',M,V,B,ZB)
    print('名义前铅、后铅、BG、最小净隙、铅中心',balance())
    extras=combined(w)
    close(extras[2][0],mass(.1)-mass(),1e-8)
    print('联合增重 kg / s_mm / Z_mm',extras)
    for extra in [[],[(.535,1845,0)],[(2,1845,0)],[(1,2085,0)],[(1,2407.95,0)],[(2,2407.95,0)]]:
        vals=balance(extras+extra)
        assert min(vals)>0
        for a,b in zip(lead_after(w,extras+extra),vals[:3]): close(a,b)
        print('联合后另加',extra,'前铅、后铅、BG、径向净隙、压铅中心',vals)
    for u in [1845,2085,2407.95]:
        m=allowance(w,u,extras)
        print('联合后站位与额外净增上限',u,m)
        close(balance(extras+[(m,u,0)])[1],0)
        assert balance(extras+[(m+.001,u,0)])[1]<0
    print('中体后平段比选。长度mm、总重kg、前铅、后铅、推进器中心净增上限kg')
    for g in range(67,103,5):
        r=design(g=g)
        print(g,r['M'],*lead_after(r,combined(r))[:2],round(allowance(r,r['prop'],combined(r)),5))
    assert allowance(w,w['prop'],extras)>2
    for name,d in [('中环','mid'),('端环','end')]:
        f=w[d]
        ind=section(f['L'],f['Le'])
        for a,b in zip(ind['Pa'],f['Pa']):close(a,b,1e-7)
        print(name,'n=2~30 二次方程与 n=2~100 二分解一致',ind['Pa'])
    print('端环敏感性：工况、最小许用工作压力MPa、裕量%')
    for a in [dict(),dict(Le_max=(42+w['mid']['Le'])/2),dict(E=68000),dict(t=16.),dict(Y=320),dict(oval=.006),dict(oval=.006,Y=320)]:
        a.setdefault('Le_max',w['end']['Le'])
        d=section(**a)
        print(a,min(d['Pa']),100*(min(d['Pa'])/10.05525-1))
    print('压差、单端荷载MN、满接触应力、80%接触应力')
    for p in [10.05525,10.05525*1.05,10.05525*1.25]:
        s=p*250**2/(246**2-234**2)
        print(p,p*pi*250**2/1e6,s,s/.8)
    mx,sx,zx=holes(800)
    b=bayonet()
    close(mx+b['m_lip']+b['m_net']+b['m_rem'],7)
    print('五孔净增、爪槽净增、余件净重及目标s/Z',mx,b['m_net'],b['m_rem'],b['s_rem'],b['z_rem'])
    print('两段正交舵轴均在前缘后25%；舵系横矩和',2*(-36)+3*24)
    close(2*(-36)+3*24,0)
    for foam in [.425,.390]:
        a=design(foam=foam)
        h=lead_after(a,combined(a))
        print('密度kg/L、等效泡沫L、前后铅kg、BG mm、横倾10度恢复力矩Nm、联合前铅后铅与BG',
              foam,a['vf'],trim(a),a['bg'],a['M']*.00981*a['bg']*sin(radians(10)),h)
    old=design(foam=.425)
    close((sum(trim(w))-sum(trim(old)))*(1-.390/11.34),.035*old['vf'])
    print('同净重条件换材释放量kg、实铅增量kg、BG增量mm',.035*old['vf'],sum(trim(w))-sum(trim(old)),w['bg']-old['bg'])
    for count in [360,336,320]:
        delta=audit(count)
        assert set(tray(count))=={(y,z) for y,z,_,_ in group(count)}
        print('盘芯数、盘内邻芯最大串号差、对应端子压差上界V',count,delta,(delta+1)*4.2)
    assert list(w['centers'])==[668,740,812,884,962,1034,1106,1178]
    dp=Counter()
    vstack=[0.]
    for n in (336,320,320,320):
        base=len(dp)
        dp.update(base+j for y,z,j,k in group(n))
        vstack.append(len(dp)*4.2)
    assert dp==Counter({i:16 for i in range(1,82)})
    cp=Counter(j for i in range(4) for y,z,j,k in group(360))
    assert cp==Counter({i:144 for i in range(1,11)})
    print('串联盘满电节点电位V',vstack)
    for kind,center in [('控制',w['ctrl']),('动力',w['power'])]:
        xs=[-x for g,k,i,x,y,z in cells(w) if g==kind]
        close(center,sum(xs)/len(xs))
    for speed in [2,2.15,2.5,3,3.5,4]:
        print('航速kn、湿面积法N、迎流假设(N,查表kgf,W,km)',speed,drag(speed)[5],frontal(speed))
    assert frontal(4)[2] is None and frontal(2.15)[3]<200
    print('名义几何检查',clearances())
    v=CRUISE
    common=[]
    worst=[]
    assert len(SCENARIOS)==5
    for i in range(2000,3001):
        u=i/1000
        distances=[]
        for idx,k in enumerate(SCENARIOS):
            primary=rollup(u,idx)
            for a,b in zip(primary,check(u,k)):close(a,b,1e-6)
            distances.append(primary[4])
        worst.append((min(distances),u))
        if min(distances)>=200:common.append(i)
    assert common==list(range(2061,2198))
    print('五工况各1001点的阻力、输入功率、双电池时长与航程均经交叉检查。')
    print('共同达标航速 kn',common[0]/1000,common[-1]/1000)
    print('基准最大航程及速度',peak(),'五组最短航程的最大值及速度',max(worst))
    h=200/(1.852*v)
    for idx,k in enumerate(SCENARIOS):
        row=check(v,k)
        print(v,'kn',k,row)
        assert row[4]>208
        high=check(4,k)
        for a,b in zip(rollup(4,idx),high):close(a,b,1e-6)
        assert high[1]<2300 and high[0]<(23.4-.38)*9.80665*.95
        print('4 kn 阻力N、输入功率W',*high[:2])
    print('200km任务时间、工况D动力及控制平均功率上限、舵机上限')
    print(h,10549.44*.684/h,11721.6*.684/h,11721.6*.684/h-138)
    maxP=10549.44*.684/h
    maxR=(4.01+((maxP/1.1-100)*1.27/50)-.38)*.95*9.80665
    close(energy(v,K=maxR/drag(v)[4],derating=.72,eta_p=.95,eta_c=.95)[-1],200)
    print('工况D沿用功率图时200km阻力上限N',maxR)
    for load in [153,158,160]:
        val=energy(v,derating=.72,eta_p=.95,eta_c=.95,load=load)[4]
        print('工况D总控制负载W、航程km',load,val)
        assert (val>200)==(load<160)
    print('4 kn 查图推力kgf与输入功率W。1000 W 对应15.4 kgf。')
    tgt=drag(4)[5]/(.95*9.80665)+.38
    fast=1.10*(800+200*(tgt-13)/(15.4-13))
    close(fast,energy(4)[1],1e-7)
    print(tgt,fast)
    print('原方案采用普通300V级接头时不满足。修订要求为600V级，按两正两负动力接点核对。')
    assert 340.2>300 and 340.2<600
    assert 2760/257.985*.6<10
    print('完成静水、安装、规则壳体与五组航程复算。实物密封、接头、舵载、功耗须另验。')
if __name__=='__main__':main()
