# -*- coding: utf-8 -*-
"""Φ500 环肋舱课程初算与独立复算。运行 python -X utf8 vessel.py。
长度和站位 mm，质量 kg，压差与应力 MPa。s 沿艏向艉增大，Z 向下。
缺省 s=0 为前分缝。strength(fore) 可传入相对艏尖的前分缝站位。
规则壳体采用报告所列 ABS 2025 第 6 节计算关系，纵向项按锥角趋零补算。
名义几何、静载和补强面积筛查不涵盖槽底或孔缘应力集中、疲劳及密封实测。
"""
from math import pi, sqrt, hypot, cos, sin, cosh, sinh, asin, radians, isclose
from pressure import calc

P = 1025*9.81*1000/1e6
KG_PER_MM3 = 2.81e-6
SPEC = dict(D=500, l=370, nspan=3, b=42, w=42, h=21, t0=14, s0=11,
            ca=1, fy=350, E=71000, v=.33, rho=2810, p=P)


def near(a, b, atol=1e-7):
    if not isclose(a, b, rel_tol=1e-10, abs_tol=atol):
        raise ArithmeticError((a, b, atol))


def _independent(width_limit, E=71000., fy=350., oval=.005, t=13., s=10.):
    """独立建立带板截面。以二分法逐阶解应力方程，周向波数 2～100。"""
    pitch = (370-42)/3
    R, Rs, Rtip = 236+t/2, 236-21/2, 215.
    nu = .33
    le = min(width_limit, 1.5*sqrt(R*t), .75*pitch)
    Aw, Ar = le*t, 42*21
    rn = (Aw*R + Ar*Rs)/(Aw+Ar)
    c = rn-Rtip
    inertia = Aw*((R-rn)**2 + t*t/12) + Ar*((Rs-rn)**2 + 21**2/12)
    requirement = P*500*pitch*Rs**2/(3*E)
    th = (3*(1-nu**2))**.25*pitch/sqrt(R*t)
    den = sinh(th)+sin(th)
    N,H = (cosh(th)-cos(th))/den, (sinh(th)-sin(th))/den
    Q = th/2
    G = 2*(sinh(Q)*cos(Q)+cosh(Q)*sin(Q))/den
    a = Ar*R/Rs
    gamma = a*(1-nu/2)/(a+42*t+2*N*t*pitch/th)
    Py = fy*t/R/(1-gamma*G)
    Pm = 2.42*E*(t/(2*R))**2.5/(1-nu**2)**.75/(pitch/(2*R)-.45*sqrt(t/(2*R)))
    assert Pm > 3*Py
    pc = 5*Py/6
    pl = 2*fy*t/R/(1+sqrt(12/(1-nu**2))*gamma*H)
    pyf = fy*t*Rtip/R**2/(1-nu/2-gamma)
    ratio = pi*R/(370+2*.4*250)
    values = []
    for n in range(2,101):
        k = n*n-1
        pn = E*t/R*ratio**4/((k+ratio**2/2)*(n*n+ratio**2)**2)
        pn += E*inertia*k/(pitch*R**3)
        def stress(q):
            return q*fy/pyf + E*c*(oval*R)*k/R**2*q/(pn-q)
        low, high = 0., min(pyf,pn)
        for _ in range(60):
            q = (low+high)/2
            if q>=pn or stress(q)>fy:
                high = q
            else:
                low = q
        near(stress(low),fy,1e-6)
        values.append((n,pn,low,stress(P),stress(1.25*P)))
    n1,pn,*_ = min(values,key=lambda v:v[1])
    n2,_,pt,*_ = min(values,key=lambda v:v[2])
    pys = 2*fy*s/250
    pes = 2*E*(s/250)**2/sqrt(3*(1-nu*nu))
    assert pes > pys
    pcs = .7391*pys/hypot(1,pys/(.3*pes))
    results = (.80*pc,.67*pl,.50*pn,.50*pt,
               3*E*inertia/(500*pitch*Rs**2),.67*pcs)
    return dict(Pa=results, I=inertia, Ireq=requirement, Le=le, n=n1, nt=n2,
                stress=max(v[3] for v in values), trial=max(v[4] for v in values),
                modes=values)


def _patch(rho, a, ri, ro, subdivisions):
    """球壳与轴向圆柱投影的交体积、轴向矩、径向矩。沿投影圆条带积分。"""
    assert rho+a < ri < ro
    volume = axial = radial = 0.
    for j in range(subdivisions):
        ang = pi*(j+.5)/subdivisions
        r = rho + a*cos(ang)
        h = a*sin(ang)
        dr = h*pi/subdivisions
        area = 0.
        for rad,sgn in [(ro,1),(ri,-1)]:
            q = sqrt(rad**2-r**2)
            area += sgn*(h*sqrt(q**2-h**2)+q*q*asin(h/q))
        volume += area*dr
        axial += (ro**2-ri**2)*h*dr
        radial += area*r*dr
    near(axial,.5*pi*a**2*(ro**2-ri**2),1e-4)
    return volume,axial,radial


def _holes(fore, n):
    # 每个凸台按 Φ56 投影局部内增厚 12，再开贯通 Φ18 孔。
    # 面积筛查用扣减后的外半径 249，质量按 250 名义半径积分。
    rows = []
    for label,number,y,z,direction,station in [
            ('F1/F2',2,80,0,-1,fore),
            ('R1/R2',2,131,-118,1,fore+370),
            ('R3',1,0,0,1,fore+370)]:
        r = hypot(y,z)
        assert r+28<214 and sqrt(227**2-(r+28)**2)>20
        add,cut = _patch(r,28,227,239,n),_patch(r,9,227,250,n)
        v,vm,vr = [x-y for x,y in zip(add,cut)]
        m = v*KG_PER_MM3
        s = station+direction*vm/v
        zc = vr/v*z/r if r else 0.
        edge = r+9
        loss = 18*(sqrt(249**2-edge**2)-sqrt(239**2-edge**2))
        gain = (56-18)*(239-227)
        assert 0<loss<gain and m>0
        rows.append(dict(label=label,count=number,abs_y=y,z=z,
                         s=station+direction*sqrt(250**2-r*r),
                         loss=loss,gain=gain,ratio=gain/loss,m=m,cg_s=s,cg_z=zc))
    assert min(2*80,2*130,hypot(131,118))>56
    total = sum(row['m']*row['count'] for row in rows)
    def centre(key):
        return sum(row['m']*row['count']*row[key] for row in rows)/total
    return dict(m_holes=total,s_holes=centre('cg_s'),z_holes=centre('cg_z'),holes=rows)


def _closure():
    """两端各十二个旋扣。压差向内由金属肩承担，向外锁紧力按六爪分担。"""
    def both(ri,ro,length,angle=30):
        return 2*pi*KG_PER_MM3*(ro**2-ri**2)*length*angle/30
    # 分缝向外伸出爪颈和爪头，端肋本身不切槽。两端加厚口缘长各 20。
    assert 6<6.5<14-6<14+6<6.5+14<30-6.5
    assert 214<215<220<220.4<223<223.5<224.9<228.1<229.4<232.6<234<246
    assert 6<6.10<12.10<13<20 and hypot(223.5,13)<239
    m_claw = both(214,220,6.1,12)+both(214,223,6,12)
    m_slot = both(214,223.5,13,13)+both(214,220.4,6,14)+both(214,223.5,7,14)
    m_seal = sum(both(r-1.6,r+1.6,1.86) for r in (226.5,231.))
    m_net = m_claw-m_slot-m_seal
    m_lip = 2*pi*((239**2-214**2)*20-20**3/3)*KG_PER_MM3
    squeeze = [1-(1.86+gap)/2.4 for gap in (0.,.1)]
    fill = pi*1.2**2/(3.2*1.86)
    assert 0<min(squeeze)<max(squeeze)<1 and 0<fill<1
    # 验收限值为 20 kPa 内正压、40 kg 随动质量、3g、双圈总回弹 15 kN。
    force = 2*(.020*pi*250**2+40*3*9.81+15000)
    one = force/6
    b,h,e = 40.,6.,6.
    assert b<214*radians(12) and 2<223-220.4
    neck = one/(b*h)*(1+6*e/h)
    # 端肋内半径 215。径向 214～215 的 1 mm 悬唇不计入根部净厚。
    root_h = 220-215
    root = one/(b*root_h)*(1+6*e/root_h)
    contact = one/(b*2)
    shear = one/(b*h)
    bend = 6*one*(223.5-220.4)/(b*h*h)
    vm = hypot(bend,sqrt(3)*shear)
    pressure = []
    for q in [P,1.05*P,1.25*P]:
        full = q*250**2/(246**2-234**2)
        pressure.append((q,q*pi*250**2/1e6,full,full/.8))
    assert max(neck,root,contact,vm,pressure[-1][-1])<350
    return dict(m_claw=m_claw,m_slot=m_slot,m_seal=m_seal,m_net=m_net,m_lip=m_lip,
                squeeze=squeeze,fill=fill,force=force,one=one,neck=neck,root=root,
                contact=contact,shear=shear,bend=bend,vm=vm,pressure=pressure)


def strength(fore=0.):
    """返回中环、端环、独立复算、密封座及开孔的计算值。fore 为前分缝站位。"""
    if not __debug__:
        raise RuntimeError('请用普通模式运行，保留全部断言。')
    mid = calc(**SPEC)
    end_width = min(mid['Le'],(mid['L']+42)/2)
    end = calc(**SPEC,Le_override=end_width)
    ref_mid = _independent(1e6)
    ref_end = _independent(end_width)
    for direct,ref in [(mid,ref_mid),(end,ref_end)]:
        for k in ['I','Ireq','Le','n','nt']:
            near(direct[k],ref[k])
        for p1,p2 in zip(direct['Pa'],ref['Pa']):
            near(p1,p2)
        for curve,reference in zip(direct['out'],ref['modes']):
            for x,y in zip(curve,reference[:3]):
                near(x,y)
        assert min(ref['Pa'])>P and direct['slender']<direct['smax']
        assert ref['trial']<350 and ref['I']>=ref['Ireq']
    # 以两种实际内半径分段求筒体金属体积，避免重复计入肋和外壁。
    m_body = pi*((250**2-236**2)*(370-4*42)+(250**2-215**2)*(4*42))
    m = KG_PER_MM3*(m_body+4*pi*(250**3-239**3)/3)
    near(m,mid['m'])
    near(m,end['m'])
    minpa = min(*mid['Pa'],*end['Pa'])
    near(P,mid['p'])
    assert minpa>11 and mid['rf']==215
    narrow_le = (42+mid['Le'])/2
    tests = [
        ('名义端环',end_width,{}),
        ('缩窄带板',narrow_le,{}),
        ('弹性模量 68 GPa',end_width,dict(E=68000.)),
        ('屈服强度 320 MPa',end_width,dict(fy=320.)),
        ('初始不圆度 0.006R',end_width,dict(oval=.006)),
        ('320 MPa 且 0.006R',end_width,dict(fy=320.,oval=.006)),
        ('筒体有效厚度 12 mm',end_width,dict(t=12.)),
        ('封头有效厚度 9 mm',end_width,dict(s=9.))]
    sensitivity = [(label,min(_independent(width,**opts)['Pa']))
                   for label,width,opts in tests]
    closure = _closure()
    detail = _holes(fore,800)
    coarse = _holes(fore,400)
    for name in ['m_holes','s_holes','z_holes']:
        near(coarse[name],detail[name],1e-6)
    mh,sh,zh = (detail[k] for k in ['m_holes','s_holes','z_holes'])
    ml,mn = closure['m_lip'],closure['m_net']
    rem = 7-ml-mn-mh
    centre = fore+185.
    assert rem>0
    # 余件目标重心，用于保持附件预算合成重心在舱心。夹具、接头和过渡圆角按实物复测。
    sr,zr = centre+(centre-sh)*mh/rem,-mh*zh/rem
    near((ml+mn)*centre+mh*sh+rem*sr,7*centre)
    near(mh*zh+rem*zr,0.)
    assert fore-250<sr<fore+620 and abs(zr)<250
    return dict(mid=mid,end=end,ref_mid=ref_mid,ref_end=ref_end,fore=fore,
                aft=fore+370,p=P,minpa=minpa,margin=minpa/P-1,narrow_le=narrow_le,
                sensitivity=sensitivity,m=m,m_total=m+7,m_rem=rem,s_rem=sr,z_rem=zr,
                **closure,**detail)


def main():
    d = strength()
    print('Φ500 × 370 环肋圆柱舱，前分缝为局部站位 0，后分缝为 370。')
    print('单位为 mm、MPa、kg。4 道 42×21 整体肋，筒壁 14，封头 11，两者均扣 1。')
    print('设计压差、最小许用工作外压、余量百分数',P,d['minpa'],100*d['margin'])
    print('中环及端环各项允许外压依次为肋间、纵向、总体、弯压、惯性矩、封头。')
    for name,tag in [('中环','mid'),('端环','end')]:
        sec,ref = d[tag],d['ref_'+tag]
        print(name,'肋距、有效宽、惯性矩、要求惯性矩',sec['L'],sec['Le'],sec['I'],sec['Ireq'])
        print('压力公式解',*sec['Pa'])
        print('独立验算（波数2～100，弯压二分解）',*ref['Pa'])
        print('总体与弯压控制波数、工作及1.25倍压差时环肋应力',ref['n'],ref['nt'],ref['stress'],ref['trial'])
    print('端环缩窄带板宽度',d['narrow_le'])
    for label,pa in d['sensitivity']:
        print(label,pa,'满足' if pa>=P else '低于工作压差')
    print('孔号、数量、孔心外表面站位、|Y|、Z、损失面积上限、补强面积下限、面积比、单孔金属净增')
    for h in d['holes']:
        print(*(h[k] for k in ['label','count','s','abs_y','z','loss','gain','ratio','m']))
    print('五孔净增质量及合成 s、Z',d['m_holes'],d['s_holes'],d['z_holes'])
    print('两端爪、转槽与入口、密封槽质量绝对值，爪槽合计净增',d['m_claw'],d['m_slot'],d['m_seal'],d['m_net'])
    print('规则金属、加厚口缘、余件、耐压舱总成',d['m'],d['m_lip'],d['m_rem'],d['m_total'])
    print('余件目标 s、Z',d['s_rem'],d['z_rem'])
    print('双圈压缩率（坐肩、轴隙0.1）、坐肩槽填充率',*d['squeeze'],d['fill'])
    print('水面防脱总设计载荷、单爪载荷 N',d['force'],d['one'])
    print('爪颈、根部、搭接承压、承口剪切、弯曲、折算应力',d['neck'],d['root'],d['contact'],d['shear'],d['bend'],d['vm'])
    print('压差、单端力 MN、满接触及80%接触平均承压')
    for row in d['pressure']:
        print(*row)
    print('本项为课程初算。封头锁合、局部应力和密封须按供货及试验数据另验。')


if __name__=='__main__':
    main()
