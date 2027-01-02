# -*- coding: utf-8 -*-
"""课程设计航程复算。只用标准库，航速 kn，主艇长度 mm，面积 m²。

按母型表和课程给定的舵翼、非流线附体公式独立计算。
只适用于 2～4 kn 直航、水平舵差动、外贴长方体换能器方案。
"""
from bisect import bisect_left
from math import acos, fsum, hypot, isfinite, log10, pi, sqrt

RHO = 1025.0
NU = 1.307e-6
MS_PER_KN = 0.5144
G0 = 9.80665
ETA = 0.81
CELL_WH = 3.7 * 2.2
MODEL_SPEEDS = tuple(1.0 + 0.5*i for i in range(9))
MODEL_DRAG = (3.72, 8.13, 14.20, 21.89, 31.21, 42.12, 54.64, 68.74, 84.42)

# 附件 3 印刷第 67 页图 2。各行依次为输入 W、2/3/4 kn 正推力估读值 kgf。
# 50 W 低端虚线分辨率较低，仅展示插值结果。电量预算至少按 100 W 计。
TZ1060 = (
    (50, 2.8, 2.4, 2.0),
    (100, 4.1, 3.5, 2.9),
    (150, 5.4, 4.6, 3.8),
    (200, 6.6, 5.6, 4.6),
    (250, 7.8, 6.6, 5.4),
    (300, 9.0, 7.5, 6.2),
    (400, 11.2, 9.4, 7.7),
    (500, 13.4, 11.2, 9.1),
    (600, 15.4, 12.9, 10.5),
    (800, 19.2, 16.0, 13.0),
    (1000, 22.7, 18.9, 15.4),
    (1200, 25.8, 21.4, 17.4),
    (1400, 28.5, 23.7, 19.2),
    (1600, 30.8, 25.6, 20.8),
    (1800, 32.7, 27.2, 22.1),
    (2000, 34.3, 28.5, 23.2),
    (2200, 35.4, 29.4, 24.0),
    (2300, 35.9, 29.8, 24.3),
)


def _interpolate(x, table, values):
    if not table[0] <= x <= table[-1]:
        raise ValueError(f'查表量 {x} 超出 [{table[0]}, {table[-1]}]，不外推')
    hi = bisect_left(table, x)
    if x == table[hi]:
        return values[hi]
    lo = hi - 1
    weight = (x-table[lo]) / (table[hi]-table[lo])
    return values[lo]*(1-weight) + weight*values[hi]


def _model_area():
    """母型湿面积。半椭球、圆柱和附件 2 的十段圆台，忽略截面端盖。"""
    a, r, mid = 0.210, 0.130, 1.690
    e = sqrt(1-(r/a)**2)
    nose = pi*r*(r + a*acos(r/a)/e)
    radii_mm = (130, 126.96261682243, 122.22429906542, 115.78504672897,
                107.15887850467, 96.58878504673, 84.19626168224,
                70.10280373832, 52.24299065421, 31.95327102804, 10.57009345794)
    tail = pi*1e-6*fsum((x+y)*hypot(44, x-y)
                        for x, y in zip(radii_mm, radii_mm[1:]))
    return nose + 2*pi*r*mid + tail


def _cf(v, length_m):
    return 0.075 / (log10(v*MS_PER_KN*length_m/NU)-2)**2


MODEL_AREA = _model_area()
MODEL_CR = tuple(2*force / (RHO*(v*MS_PER_KN)**2*MODEL_AREA) - _cf(v, 2.34)
                 for v, force in zip(MODEL_SPEEDS, MODEL_DRAG))


def point(v, T, S, support=0.0016, dp=10, cp=106, load=155, err=0, torque=2.0):
    """给定艇形与航速返回静水航程及中间量。

    T 为主艇长 mm，S 为主艇裸壳湿面积 m²，support 为四支座合计迎流投影 m²。
    dp / cp 为动力 81S 与控制 10S 各自的并数。load 是控制侧平均功率 W。
    err 为查图推力额外读数偏差 kgf，主算取 0。输入功率已经覆盖推进器损耗。
    小于 50 W 读点时，图表原功率记为 None。上界外或推力不足则拒绝给出航程。
    """
    if not 2 <= v <= 4:
        raise ValueError('推进器查图航速限于 2～4 kn')
    if not all(isfinite(x) and x > 0 for x in (T, S, dp, cp, load)):
        raise ValueError('主艇长度、湿面积、并数及控制功率须为正')
    if not (isfinite(support) and support >= 0 and isfinite(err)):
        raise ValueError('支座面积须非负，读图偏差须为有限数')

    u = MS_PER_KN*v
    q = 0.5*RHO*u*u
    vm = v*sqrt(2340/T)
    cr = _interpolate(vm, MODEL_SPEEDS, MODEL_CR)
    friction = q*S*_cf(v, T/1000)
    residual = q*S*cr
    hull = friction + residual

    chord, span, thick = 0.100, 0.150, 0.012
    re_cs = u*chord/NU
    cf_cs = 0.080 / (log10(re_cs)-2)**2
    k = thick/chord
    ct_cs = (2 + 8*k + 120*k**4.5)*cf_cs
    fins = 4*q*chord*span*ct_cs
    sonar = 2*q*0.046*0.032*1.05
    shoes = q*support*1.05
    # 每片独立有限翼，局部速度取航速 90%，AR=1.5，e=0.75，20% 附加裕量。
    qr=q*.9**2
    cl=abs(torque)/(2*.259*qr*chord*span)
    induced=1.2*2*qr*chord*span*cl**2/(pi*.75*1.5)
    resistance = hull + fins + sonar + shoes + induced

    # 按速度混合相邻两条曲线，再由正推力反查输入功率。
    column = 1 if v < 3 else 2
    fraction = v-(column+1)
    curve = tuple((1-fraction)*row[column] + fraction*row[column+1] for row in TZ1060)
    target = resistance/G0 + err
    if v == 4 and target > 23.4:
        raise ValueError('超过 4 kn、1880 r/min 转速图的保守推力上限 23.4 kgf')
    raw = None if target < curve[0] else _interpolate(
        target, curve, tuple(row[0] for row in TZ1060))
    watts = max(100.0, raw or 0.0)
    e_prop, e_ctl = 81*dp*CELL_WH*ETA, 10*cp*CELL_WH*ETA
    t_prop, t_ctl = e_prop/watts, e_ctl/load
    distance = min(t_prop, t_ctl)*v*1.852
    return {
        '航速': v, '母速': vm, '母型Cr': cr, '摩擦阻': friction, '剩余阻': residual,
        '裸阻': hull, '舵Re': re_cs, '舵Cf': cf_cs, '舵CT': ct_cs,
        '舵阻': fins, '声呐阻': sonar, '支座阻': shoes, '差动增阻': induced, '总阻': resistance,
        '查图推力': target, '图表原功率': raw, '按100W封底功率': watts,
        '动力可用电量': e_prop, '控制可用电量': e_ctl,
        '画册动力时长': e_prop/raw if raw else None, '画册航程': min(e_prop/raw,t_ctl)*v*1.852 if raw else None,
        '动力时长': t_prop, '控制时长': t_ctl, '航程': distance,
    }
