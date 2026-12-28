# -*- coding: utf-8 -*-
"""解压后，在本目录执行 python -X utf8 run_all.py，不需要第三方依赖。"""
from pathlib import Path
from math import pi
import subprocess,sys
from auv import FINAL as w, trim,verify,drag,energy,stress,design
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
    for a,b in zip(balance(),(*trim(w),w['bg'],8.816104,w['xl'])):close(a,b)
    print('分段外形与独立切片积分一致。',M,V,B,ZB)
    print('名义前铅、后铅、BG、最小净隙、铅中心',balance())
    extras=[(1.25,220,0),(2.15,2040,0),(mass(.1)-mass(),1055,0),(4,1800,0)]
    assert balance(extras,False)[1]<0 and min(balance(extras))>0
    print('原布置联合试算',balance(extras,False)[:2])
    print('前移后联合试算',balance(extras))
    print('去流段长度比较：尾长、总重、名义后铅、联合后铅、单块厚度；负后铅无解。')
    for t in [650,655,660,665]:
        r=design(t=t)
        aft=trim(r)[1]-sum(m*(u-200)for m,u,_ in extras)/1595/(1-.425/11.34)
        print(t,r['M'],trim(r)[1],aft,aft*1e6/(2*11.34*100*90) if aft>0 else '无解')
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
    rem=7-2*pi*((238**2-214**2)*20-20**3/3)*2.81e-6-mx
    print('五孔净增、余下附件预算、目标站位、垂向位置',mx,rem,1055+mx*(1055-sx)/rem,-mx*zx/rem)
    print('名义几何检查',clearances())
    v=2.29
    common=[]
    for i in range(2000,3001):
        u=i/1000
        for a,b in zip(energy(u),check(u,'基准')):close(a,b)
        close(stress(u),check(u,'三项不利')[4])
        if min(check(u,k)[4] for k in SCENARIOS)>=200:common.append(i)
    assert common==list(range(2273,2303))
    assert check(2.25,'借用V3固定降效系数')[4]<200
    print('共同达标航速 kn',common[0]*.001,common[-1]*.001)
    for k in SCENARIOS:
        print('2.29 kn',k,check(v,k))
        assert check(v,k)[4]>200
    print('200km任务时间、工况D动力及控制平均功率上限、若控制为153W时的航程')
    h=200/(1.852*v)
    print(h,10549.44*.684/h,10419.2*.684/h,10419.2*.684/153*v*1.852)
    print('原方案采用普通300V级接头时不满足。修订要求为600V级，按两正两负动力接点核对。')
    assert 340.2>300 and 340.2<600
    assert 2760/257.985*.6<10
    print('完成静水、安装、规则壳体与五组航程复算。实物密封、接头、舵载、功耗须另验。')
if __name__=='__main__':main()
