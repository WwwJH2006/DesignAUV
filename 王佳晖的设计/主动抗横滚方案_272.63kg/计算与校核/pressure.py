from math import *
def calc(D=500,l=220,nspan=2,w=30,h=18,t0=17,s0=11,b=38,ca=1,fy=350,E=71000,v=.33,rho=2810,p=10.05525,L_override=None,Le_override=None,w_mid=None):
    ro=D/2
    ri=ro-t0
    rf=ri-h
    rs=ri-h/2
    t=t0-ca
    s=s0-ca
    R=ri+t/2
    L=(l-b)/nspan if L_override is None else L_override
    Lc=l+.8*ro
    Le=min(1.5*sqrt(R*t),0.75*L) if Le_override is None else Le_override
    As=w*h
    I=Le*t**3/12+w*h**3/12+(Le*t*As/(Le*t+As))*((t+h)/2)**2
    Ireq=p*D*L*rs**2/(3*E)
    Pr=I*3*E/(D*L*rs**2)
    c=(Le*t*R+As*rs)/(Le*t+As)-rf
    A=As*R/rs
    M=L/sqrt(R*t)
    theta=(3*(1-v*v))**.25*M
    Q=theta/2
    N=(cosh(theta)-cos(theta))/(sinh(theta)+sin(theta))
    G=2*(sinh(Q)*cos(Q)+cosh(Q)*sin(Q))/(sinh(theta)+sin(theta))
    H=(sinh(theta)-sin(theta))/(sinh(theta)+sin(theta))
    ga=A*(1-v/2)/(A+w*t+2*N*t*L/theta)
    F=ga*G
    Py=fy*t/R/(1-F)
    Pm=2.42*E*(t/(2*R))**2.5/(1-v*v)**.75/(L/(2*R)-.45*sqrt(t/(2*R)))
    Pc=Pm*.5 if Pm<=Py else Py*(1-Py/(2*Pm)) if Pm<=3*Py else 5*Py/6
    Pl=2*fy*t/R/(1+sqrt(12/(1-v*v))*ga*H)
    lam=pi*R/Lc
    d=.005*R
    Pyf=fy*t*rf/R**2/(1-v/2-ga)
    out=[]
    for n in range(2,31):
        A2=n*n-1
        A1=lam**4/((A2+lam**2/2)*(n*n+lam**2)**2)
        Pn=E*t/R*A1+E*I*A2/(L*R**3)
        k=E*c*d*A2/R**2
        # fy = pt*fy/Pyf+k*pt/(Pn-pt)
        u=Pyf+Pn+k*Pyf/fy
        pt=(u-sqrt(u*u-4*Pyf*Pn))/2
        out.append((n,Pn,pt))
    n,Pn,_=min(out,key=lambda a:a[1])
    nt,_,Pt=min(out,key=lambda a:a[2])
    Pys=2*fy*s/ro
    Pes=2/sqrt(3*(1-v*v))*E*(s/ro)**2
    Pcs=.7391*Pys/sqrt(1+(Pys/(.3*Pes))**2) if Pes>Pys else .2124*Pes
    Pa=[.80*Pc,.67*Pl,.5*Pn,.5*Pt,Pr,.67*Pcs]
    slender=h/w
    smax=.3*sqrt(E/fy)
    m_cyl=pi*(ro**2-ri**2)*l*rho*1e-9
    m_cap=4/3*pi*(ro**3-(ro-s0)**3)*rho*1e-9
    m_ribs=pi*(ri**2-rf**2)*(nspan-1)*(w if w_mid is None else w_mid)*rho*1e-9
    m_seats=pi*(ri**2-rf**2)*b*2*rho*1e-9
    m=m_cyl+m_cap+m_ribs+m_seats
    V=(pi*ro**2*l+4/3*pi*ro**3)*1e-6
    return locals()
