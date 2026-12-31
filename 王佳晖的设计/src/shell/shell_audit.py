# -*- coding: utf-8 -*-
"""Independent preliminary external-pressure check for the 500 x 830 mm cylinder.
Run: python -X utf8 shell_audit.py
Python 3.9+, standard library only. Coordinates and section sizes in mm,
pressure and stress in MPa. No import from the sizing program.
ABS Rules for Building and Classing Underwater Vehicles, Systems and
Hyperbaric Facilities, January 2025, 4/3.3-3.5, 5/11, 6/4, 6/8-11, 19/11.
The integral rings are treated by analogy to continuous welded flat bars.
The axial-yield expression uses the zero-angle limit of 6/10.7.2, since
the printed 6/9.5.2 adds terms with unlike dimensions.
The hole check is only an area screen. It does not implement the MVR nozzle
provisions. The closure checks below cover nominal geometry and static
loads only. Seal qualification, local stresses and fatigue require testing.
"""
from math import pi,sqrt,sin,sinh,cos,cosh,hypot,asin,radians

p=1025*9.81*1000/1e6
density=2.81e-6
FORE,AFT=628.,1458.
MID=(FORE+AFT)/2
ROT=radians(14)
def section(L=(830-42)/6,Le_max=1000.,E=71000.,Y=350.,nu=.33,
            t=17.,h=18.,w=42.,cap=11.,oval=.005):
    R=232+t/2
    Rtip=232-h
    Rs=232-h/2
    Le=min(1.5*sqrt(R*t),.75*L,Le_max)
    B=Le*t
    As=w*h
    rn=(B*R+As*Rs)/(B+As)
    c=rn-Rtip
    I=B*((R-rn)**2+t*t/12)+As*((Rs-rn)**2+h*h/12)
    Ireq=p*500*L*Rs**2/(3*E)
    A=As*R/Rs
    th=(3*(1-nu*nu))**.25*L/sqrt(R*t)
    half=th/2
    W=sinh(th)+sin(th)
    N=(cosh(th)-cos(th))/W
    H=(sinh(th)-sin(th))/W
    G=2*(sinh(half)*cos(half)+sin(half)*cosh(half))/W
    gamma=A*(1-nu/2)/(A+w*t+2*N*t*L/th)
    Pm=2.42*E*(t/(2*R))**2.5/(1-nu**2)**.75/(L/(2*R)-.45*sqrt(t/(2*R)))
    Py=Y*t/R/(1-gamma*G)
    assert Pm/Py>3
    Pc=Py*5/6
    Pl=(2*Y*t/R)/(1+sqrt(12/(1-nu**2))*gamma*H)
    Pyf=Y*t*Rtip/(R**2*(1-nu/2-gamma))
    lam=pi*R/(830+2*.4*250)
    levels=[]
    D=oval*R
    for n in range(2,101):
        j=n*n-1
        Pn=E*t/R*lam**4/((j+lam**2/2)*(n*n+lam**2)**2)+E*I*j/(L*R**3)
        def stress(P):return P*Y/Pyf+E*c*D*j/R**2*P/(Pn-P)
        lo,hi=0.,min(Pyf,Pn)
        for step in range(60):
            mid=(lo+hi)*.5
            if mid>=Pn or stress(mid)>Y:hi=mid
            else:lo=mid
        assert abs(stress(lo)-Y)<1e-6
        levels.append((n,Pn,lo,stress(p),stress(1.25*p)))
    n1,pn,*_=min(levels,key=lambda row:row[1])
    n2,_,pt,*_=min(levels,key=lambda row:row[2])
    Pys=2*Y*cap/250
    Pes=2*E*(cap/250)**2/sqrt(3*(1-nu**2))
    assert Pes>Pys
    Pcs=.7391*Pys/hypot(1,Pys/(.3*Pes))
    Pa=(.8*Pc,.67*Pl,.50*pn,.50*pt,3*E*I/(500*L*Rs**2),.67*Pcs)
    assert h/w<.30*sqrt(E/Y)
    return dict(I=I,Ireq=Ireq,n1=n1,n2=n2,Pa=Pa,Le=Le,
                stresses=max(r[3] for r in levels),trial=max(r[4] for r in levels),
                levels=levels[:5])

def bore_vol(r,a,ri,ro,N=400):
    # Integrate the part of a coaxial shell clipped by an axial hole of
    # radius a whose axis is offset by r from the hull axis.
    # At each radius-direction coordinate integrate analytically over
    # the orthogonal chord, and use midpoint quadrature over theta.
    V=M=Y=0.
    for j in range(N):
        ang=pi*(j+.5)/N
        y=a*cos(ang)
        H=a*sin(ang)
        u=r+y
        dy=H*pi/N
        area=0.
        for rad,sign in [(ro,1),(ri,-1)]:
            rr=sqrt(rad**2-u**2)
            area+=sign*(H*sqrt(rr**2-H**2)+rr*rr*asin(H/rr))
        V+=area*dy
        M+=H*(ro**2-ri**2)*dy
        Y+=area*u*dy
    return V,M,Y

def end_width(target=p):
    """反算单侧带板的最小有效轴向宽度，保持整体环肋、跨距和材料参数不变。"""
    pitch=(830-42)/6
    lo,hi=42.,42+(pitch-42)/2
    def capacity(width):
        return min(section(pitch,width)['Pa'])
    assert capacity(lo)<target<capacity(hi)
    for _ in range(32):
        trial=(lo+hi)/2
        if capacity(trial)<target:
            lo=trial
        else:
            hi=trial
    assert capacity(lo)<target<=capacity(hi)
    return hi

def holes(N=400,printout=False):
    # Two fore static glands, two static leads for wet servos, one propulsion lead.
    # The 56 mm boss diameter is measured in the YZ projection coaxially with
    # the through bore. Reinforcement is on the inside. No external pad.
    sx=sz=sm=0.
    for rho,z,k,sgn,st in [(80,0,2,-1,FORE),(hypot(72,128),-128,2,1,AFT),(0,0,1,1,AFT)]:
        v1,v2=bore_vol(rho,28,226,238,N),bore_vol(rho,9,226,250,N)
        v,m,y=[a-b for a,b in zip(v1,v2)]
        mass=v*density
        x=st+sgn*(m/v)
        zc=y/v/rho*z if rho else 0.
        sm+=mass*k
        sx+=mass*k*x
        sz+=mass*k*zc
        loss=18*(sqrt(249**2-(rho+9)**2)-sqrt(238**2-(rho+9)**2))
        gain=(56-18)*(238-226)
        assert gain>loss
        if printout:
            print('孔数 / 中心站位 / 损失上限 / 增加下限 / 面积比 / 每孔净增质量 / 净增站位 / Z')
            print(k,*[round(i,6) for i in (st+sgn*sqrt(250**2-rho**2),loss,gain,gain/loss,mass,x,zc)])
    return sm,sx/sm,sz/sm

def bayonet():
    """两端止口。u 从分缝朝各自封头取正，r 为到艇轴的距离。
    爪从完整的 42×18 端肋端面朝加厚口缘伸出，槽只开在口缘。
    许用外压计算不计爪的贡献，水下轴向压力全部计入金属承压肩。
    """
    def both(ri,ro,length,angle=30):
        return 2*density*pi*(ro**2-ri**2)*length*angle/30
    # 周向每 30° 一组。入口 ±6.5°，转槽 6.5° 至 20.5°，锁定爪占 8° 至 20°。
    assert 12*30==360 and 6<6.5<14-6<14+6<6.5+14<30-6.5
    # 爪颈和头部，入口和转槽，均按未倒圆的名义扇形体积计算。
    m_claw=both(214,220,6.10,12)+both(214,223,6,12)
    m_slot=both(214,223.5,13,13)+both(214,220.4,6,14)+both(214,223.5,7,14)
    m_seal=sum(both(r-1.6,r+1.6,1.86) for r in (226.5,231.))
    assert 214<220<220.4<223<223.5<224.9<228.1<229.4<232.6<234<246
    assert 6<6.10<12.10<13<20 and hypot(223.5,13)<238
    m_net=m_claw-m_slot-m_seal
    m_lip=2*pi*((238**2-214**2)*20-20**3/3)*density
    mh,sh,zh=holes(800)
    m_rem=7-m_lip-mh-m_net
    s_rem=MID+mh*(MID-sh)/m_rem
    z_rem=-mh*zh/m_rem
    assert m_rem>0 and abs((m_lip+m_net)*MID+mh*sh+m_rem*s_rem-7*MID)<1e-7
    assert abs(mh*zh+m_rem*z_rem)<1e-7
    # 外压面密封，名义轴隙 0.10。回弹力为双圈合计验收上限，需实测。
    squeeze=[1-(1.86+gap)/2.4 for gap in (0.,.1)]
    fill=pi*1.2**2/(3.2*1.86)
    # 正压、随盖惯性、密封回弹同时向外，加倍取设计力。仅计六爪均分。
    force=2*(.020*pi*250**2+40*3*9.81+15000)
    one=force/6
    b,h,e=40.,6.,6.
    assert b<214*radians(12) and 2<223-220.4
    neck=one/(b*h)*(1+6*e/h)
    contact=one/(b*2)
    shear=one/(b*h)
    bend=6*one*(223.5-220.4)/(b*h*h)
    vm=hypot(bend,sqrt(3)*shear)
    pressure=[(q,q*pi*250**2/1e6,q*250**2/(246**2-234**2)/.8) for q in (p,1.25*p)]
    assert max(neck,contact,vm,pressure[-1][-1])<350
    return dict(m_claw=m_claw,m_slot=m_slot,m_seal=m_seal,m_net=m_net,
                m_lip=m_lip,m_rem=m_rem,s_rem=s_rem,z_rem=z_rem,
                squeeze=squeeze,fill=fill,force=force,one=one,neck=neck,
                contact=contact,shear=shear,bend=bend,vm=vm,pressure=pressure)

def clearances():
    # 旋合前外缆断开，舱内设备在固定托架上。两端仅转封头及其穿舱短线。
    # 对惯导，仅套筒与 |Y|≤72.5 交叠的那部分才需检查纵向。
    nav=504-75
    front=lambda rad,proj,ang:nav-(FORE-sqrt(226**2-72.5**2-(80*sin(ang)+rad)**2)+proj)
    d={'前套筒对湿区竖向':53-15-80*sin(ROT),
       '前凸台对惯导纵向':front(28,0,0),
       '前套筒对惯导纵向':front(15,8,0),
       '旋转中前凸台对惯导纵向':front(28,0,ROT),
       '旋转中前套筒对惯导纵向':front(15,8,ROT),
       '旋转中后舵缆静孔凸台对主控竖向':128*cos(ROT)-72*sin(ROT)-28-68,
       '后舵缆静孔凸台对前置管理板纵向':AFT+sqrt(226**2-(hypot(72,128)+28)**2)-573,
       '后中央套筒对主控纵向':AFT+sqrt(226**2-15**2)-(1421+200)-8,
       '首盘前缘至分缝':633-FORE,
       '末盘后缘至主控':1421-200-(633+8*70+6*2+8),
       '盘缘至环肋及止口':214-204-5}
    assert min(d.values())>0
    return d

def jumpers():
    """装配扫掠包络。短线预接，断电，工装托住两盖，收进 13 后旋转 14°。
    前双线与后双舵缆各按半径3，后中央线按半径6，均为分芯软引线束。
    转盖段用 s,r 坐标。活动段两端导向，长 142，轴向投影 D=122～135。
    t=0～1，r=R+a sin²(πt)，相对锁紧方位角 θ(1+cosπt)/2。
    在 a=0 和 37 时分别用均方速度上界和两半段弦长下界夹住 142。
    由连续性存在等长曲线。弯曲半径和接头成型尺寸仍需选线确认。
    """
    # 前套筒向外侧出线，(429,92) 至 (471,148)，R25 切向转到 (491,158)。
    # 两段分别按弦端凸性与矩形外包络验算，转盖期间相对球心坐标不变。
    # 前弧段 r≥148，已越过前内凸台的最大投影半径 80+28。
    side=hypot(72,128)
    assert 491+122==613<633 and 1608-122==1486>AFT
    fore_shell=min(226-3-max(hypot(199,92),hypot(157,148)),238-3-hypot(157,158))
    fore_ins=92*cos(ROT)-3-72.5
    # 稳压器最前缘 485，直线段计 3 mm 后最远 474。弧段和活动段从两侧绕过。
    fore_box=148*cos(ROT)-3-129
    # 后中央线向上出线，(1676,12) 至 (1640,92)，R25 转向艏，继而到 1608。
    # 中央线与两个随盖静孔相差 Y=72，偏离自艇顶法线的角度始终不超过 14°。
    rc=92+25*(1-36/hypot(36,80))
    aft_shell=226-6-max(hypot(218,12),hypot(182,92),hypot(182,rc))
    aft_box=min(1640-6-1621,92*cos(ROT)-6-68)
    # 舵缆引线自套筒沿轴向至 1608，始终在主控上方。静孔内侧自带出线口。
    servo_box=128*cos(ROT)-72*sin(ROT)-3-68
    servo_shell=226-hypot(1623-AFT,side)-3
    # 活动段：首端随盖，末端固定。在任意插入量和角度下逐区间取保守上界。
    hoop=wall=1000.
    for R,rad,x in [(158,3,137),(rc,6,150),(side,3,150)]:
        assert hypot(135,R*ROT*pi/sqrt(8))<142<hypot(122,2*37)
        hoop=min(hoop,214-R-37-rad)
        for j in range(100):
            rmax=R+37*sin(pi*min(.5,(j+1)/100))**2
            xmax=max(x-122*j/100,0)
            wall=min(wall,226-hypot(xmax,rmax)-rad)
    # 后双边线与中线在任意截面的极角差≥atan(72/128)−14°。
    separation=side*sin(asin(72/side)-ROT)-6-3
    # 曲率 κ≤|C''|/|C'|²。极坐标的径向、切向二阶分量各取绝对值上界。
    # 导向段最小半径 25。活动段需选允许弯曲半径不超过下列界值的软引线。
    dt=ROT*pi/2
    dr=37*pi
    rr=158+37
    curv=hypot(2*pi*dr+rr*dt**2,2*dr*dt+rr*dt*pi)/122**2
    bend_floor=min(25,1/curv)
    d={'前短线对球内面':fore_shell,'前短线对惯导':fore_ins,
       '前短线对稳压器及管理板':fore_box,'后中央短线对球内面':aft_shell,
       '后中央短线对主控':aft_box,'后舵缆对主控':servo_box,
       '后舵缆对球内面':servo_shell,'活动段通环':hoop,
       '活动段对球内面':wall,'后中央线对两侧引线':separation,
       '软线中心路径弯曲半径下界':bend_floor}
    assert min(d.values())>0
    return d

if __name__=='__main__':
    print('工作压差，拟参照试验压差 MPa',p,p*1.25)
    print('环肋区，许用外压次序为肋间、纵向补算、总体、弯压、截面惯性矩反算、半球')
    for label,L,Le in [('中环',788/6,1000),
                     ('端环用实际邻肋距',788/6,42+(788/6-42)/2),
                     ('端环单边带板灵敏度',788/6,(42+section()['Le'])/2)]:
        d=section(L,Le)
        print(label,'Le/I/Imin/总体波数/弯压波数',d['Le'],d['I'],d['Ireq'],d['n1'],d['n2'])
        print('许用工作外压 MPa',*[round(x,6) for x in d['Pa']])
        print('工作和试验压力下环肋计算应力 MPa',d['stresses'],d['trial'])
        print('n / Pn / Pt / 工作压力下应力 / 试验压力下应力')
        for row in d['levels']:print(*[round(i,6) for i in row])
        assert min(d['Pa'])>=p and d['trial']<350
    print('整体端环单侧带板所需最小有效宽度 mm，1000m / 1050m',end_width(),end_width(1.05*p))
    print('中环灵敏度分析（工作压力适用系数已计入，增大不圆度仅为数学扰动）')
    for label,x in [('基准',{}),('弹性模量扰动',dict(E=68000.)),('屈服强度扰动',dict(Y=320.)),('圆度扰动',dict(oval=.006)),('筒厚扰动',dict(t=16.))]:
        print(label,x, min(section(**x)['Pa']))
    sm,sx,sz=holes(800,True)
    assert max(abs(u-v)for u,v in zip((sm,sx,sz),holes(400)))<1e-6
    print('五孔净质量（凸台增量扣孔）/ s / Z',sm,sx,sz)
    b=bayonet()
    print('两端口缘原值/加爪/扣入口转槽/扣密封槽/净变化 kg',b['m_lip'],b['m_claw'],b['m_slot'],b['m_seal'],b['m_net'])
    print('7 kg 内的其余附件 kg / s / Z',b['m_rem'],b['s_rem'],b['z_rem'])
    print('双圈坐肩/张开0.10时名义压缩率、坐肩填充率',*b['squeeze'],b['fill'])
    print('水面假定正压20kPa、40kg随盖质量、3g、回弹15kN、载荷系数2，六爪有效')
    print('总设计力/单爪力 N',b['force'],b['one'])
    print('颈拉弯/齿面承压/平均剪/承口弯曲/承口合成 MPa',b['neck'],b['contact'],b['shear'],b['bend'],b['vm'])
    print('仅金属肩承压，压差MPa / 单端力MN / 80%接触MPa',b['pressure'])
    print('名义避让下限 mm',clearances())
    print('装配活动引线预留包络下限 mm',jumpers())
    print('结果仅适用于列出的简化模型，未替代穿舱件、局部接触、疲劳或实物验收。')
