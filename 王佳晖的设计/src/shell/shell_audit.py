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
provisions or assess joint loads, sealing, fatigue or manufacturing approval.
"""
from math import pi,sqrt,sin,sinh,cos,cosh,hypot,asin

p=1025*9.81*1000/1e6
density=2.81e-6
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

def holes(N=400,printout=False):
    # Two forward static glands, two aft rotating shafts, one propulsion cable.
    # The 56 mm boss diameter is measured in the YZ projection coaxially with
    # the through bore. Reinforcement is on the inside. No external pad.
    sx=sz=sm=0.
    for rho,z,k,sgn,st in [(80,0,2,-1,640),(hypot(72,128),-128,2,1,1470),(0,0,1,1,1470)]:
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

def clearances():
    # The wet face is measured at the hole axis; the inboard gland envelope is
    # 30 mm in diameter with at most 8 mm projection beyond inner sphere.
    # No cable bending volume is credited. The forward cable must exit laterally.
    d={'前套筒对湿区竖向':53-15,
       '前凸台对惯导纵向':441-(640-sqrt(226**2-72.5**2-28**2)),
       '前套筒对惯导纵向':441-(640-sqrt(226**2-72.5**2-15**2)+8),
       '后舵孔凸台对主控竖向':128-28-68,
       '后舵孔凸台对前置管理板纵向':1470+sqrt(226**2-(hypot(72,128)+28)**2)-585,
       '后中央套筒对主控纵向':1470+sqrt(226**2-15**2)-1626-8}
    assert min(d.values())>0
    return d

if __name__=='__main__':
    print('工作压差，拟参照试验压差 MPa',p,p*1.25)
    print('环肋区，许用外压次序为肋间、纵向补算、总体、弯压、截面惯性矩反算、半球')
    for label,L,Le in [('中环',788/6,1000),('端环边界假定',121,42+(788/6-42)/2),
                     ('端环用实际邻肋距',788/6,42+(788/6-42)/2),
                     ('端环单边带板灵敏度',788/6,(42+section()['Le'])/2)]:
        d=section(L,Le)
        print(label,'Le/I/Imin/总体波数/弯压波数',d['Le'],d['I'],d['Ireq'],d['n1'],d['n2'])
        print('许用工作外压 MPa',*[round(x,6) for x in d['Pa']])
        print('工作和试验压力下环肋计算应力 MPa',d['stresses'],d['trial'])
        print('n / Pn / Pt / 工作压力下应力 / 试验压力下应力')
        for row in d['levels']:print(*[round(i,6) for i in row])
        assert min(d['Pa'])>=p and d['trial']<350
    print('中环灵敏度分析（工作压力适用系数已计入，增大不圆度仅为数学扰动）')
    for label,x in [('基准',{}),('弹性模量扰动',dict(E=68000.)),('屈服强度扰动',dict(Y=320.)),('圆度扰动',dict(oval=.006)),('筒厚扰动',dict(t=16.))]:
        print(label,x, min(section(**x)['Pa']))
    sm,sx,sz=holes(800,True)
    assert max(abs(u-v)for u,v in zip((sm,sx,sz),holes(400)))<1e-6
    print('五孔净质量（凸台增量扣孔）/ s / Z',sm,sx,sz)
    print('名义避让下限 mm',clearances())
    print('结果仅适用于列出的简化模型，未替代穿舱件、局部接触、疲劳或实物验收。')
