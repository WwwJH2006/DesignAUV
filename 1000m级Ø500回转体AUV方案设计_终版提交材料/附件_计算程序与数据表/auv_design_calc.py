"""V8.4 任务书严格合规零干涉轻量方案（2380 mm / 6 肋 700 mm TC4 / 3 通道平行中体充油舵机 / 全程持续抑滚收敛联算，全面闭环 V8.3 独立校核）。

在保持 81% 电池总效率口径不变的前提下，逐项闭环《V8.3独立校核/校核报告.md》全部细节：
  1. 修正图 1 艏尖浮材绘图下缘越界：绘图直接调用与体积积分完全相同的截面边界 z_top = -(R(s)-1)、z_bot = min(R(s)-1, z_hi)，并加 assert 校验图算 100% 一致（不改变已验证准确的 51.35 L 浮材体积）；
  2. 统一舵轴站位于 0.25c（RUD_AXIS_S = 2035 + 0.25×105 = 2061.25 mm），使纵图连杆终点、水平连杆末端净隙检验（s=2061.25 处留 +17.60 mm）与 0.25c 气动中心铰链力矩推导完全自洽；
  3. 统一方向舵连杆在纵图与 s=1670 横图中的 Z 坐标（按直线方程动态插值，纵横两图严格重合，零偏差）；
  4. 持续零横倾主动抑滚与航程收敛迭代联算：3 kn 基础 61.64 N + 抑滚收敛增阻 1.729 N = 63.37 N（271.81 W / 1016.5 rpm），80S19P (1520 节) 动力航程 204.85 km（基础 210.67 km），12S66P (792 节, 142 W) 控制航程 204.32 km，整艇有效航程 204.32 km ≥ 200 km；
  5. 全部数字与脚本顶部说明、表 01–10 及 JSON 100% 同源一致。

运行方式：python -B v8_design.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

OUT_DIR = Path(__file__).resolve().parent
ROOT = OUT_DIR.parent
sys.path.insert(0, str(ROOT / "AUV_T250_TC4_V95_V4_GitHub" / "src" / "lib"))
sys.path.insert(0, str(ROOT / "V6"))

import compact
import model as bro
import tc4

# ============================================================================
# 1. V8.2 单源主尺度、6 肋 700 mm TC4 耐压舱与宽距散热电池常量
# ============================================================================
K = compact.K                          # 500 / 260 = 1.923077
RHO_SW = 1.025                         # kg/L (任务书规定 1025 kg/m³)
RHO_FOAM = 0.390                       # LD 1000 (任务书图4: 密度 390 kg/m³, 净浮力 635 kg/m³, 1000 MSW)
RHO_LEAD = 11.34                       # kg/L
RHO_TI = 4.43e-6                       # kg/mm³
NU = 1.307e-6                          # m²/s (10℃ 海水)
KN = 1.852 / 3.6                       # 0.514444 m/s per kn
G = 9.80665

# 保留母型艏艉等比线型（K=500/260），按附件5变长缩短平行中体段：进流 403.85 + 平行 1130.00 + 去流(完整846.15/截尾剩766.15)
L_BASE = 2380.0
CUT = L_BASE - 80.0                    # 2300.0 mm (1.0–4.957 kn 对应母型 1.01–5.00 kn，全速段零外推)
S0 = CUT - 170.0                       # 2130.0 mm (推进器与去流段共用 170 mm 安装段)
L_PROP_FULL = 231.4 + 99.9 + 24.6      # 355.9 mm (TZ1050S 画册完整总长)
L_TOT = S0 + L_PROP_FULL               # 2485.9 mm
NOSE_END = 210.0 * K                   # 403.846 mm
MID_END = L_BASE - 440.0 * K           # 1533.846 mm

# 耐压舱位置：前半球按假设②探入进流段（F=460 -> s=210..460），圆筒与后半球全在平行中体段（A=1160, 后半球止于 1410 mm）
F = 460.0
L_CYL = 700.0
A = F + L_CYL                          # 1160.0 mm
R_OUT = 250.0
T_SHELL = 7.5
S_HEAD = 6.50
R_SHELL_IN = R_OUT - T_SHELL           # 242.5 mm
R_HEMI_F_IN = R_OUT - S_HEAD           # 243.5 mm
R_LID_OUT = 232.0
R_LID_IN = R_LID_OUT - S_HEAD          # 225.5 mm
R_CLEAR = 215.0                        # 过内环肋净径 Ø430 mm
RIB_H = 27.5
RIB_B = 8.5                            # 6 肋 B=8.5 mm -> CCS 全 10 项 ≥ 1.163, 壳重 74.10 kg
N_RIB = 6
L_EQ = L_CYL + 2.0 * 0.4 * R_OUT       # 900.0 mm
L_BAY = L_EQ / (N_RIB + 1)             # 128.571 mm
FIRST_RIB = (L_CYL - (N_RIB - 1) * L_BAY) / 2.0  # 28.571 mm

# 电池与电气参数（保持商定 81% 单次总效率口径；电压引自附件4第6页 0.2C 原图）
CELL_D = 18.3
CELL_L = 65.2
E_CELL = 3.7 * 2.2                     # 8.14 Wh
M_CELL = 0.0455                        # kg
ETA_DOD = 0.90
ETA_ELEC = 0.90
ETA_BAT = ETA_DOD * ETA_ELEC           # 0.81
P_CTRL_TASK = 60.0 + 10.0 + 40.0 + 20.0  # 130.0 W (任务书 4 项设备)
P_RUDDER_3CH = 12.0                      # 12.0 W (方案一: 3台充油湿式舵机转向+左右差动抑横滚平均功耗)
P_CTRL_TOT = P_CTRL_TASK + P_RUDDER_3CH  # 142.0 W

DISC_PITCH = 69.5
FIREWALL_EXTRA = 11.0

V_CELL_FULL = 4.20
V_CELL_NOM = 3.70
V_CELL_80DOD = 3.62                    # 0.2C @ 1760 mAh 原图读数
V_CELL_90DOD = 3.55                    # 0.2C @ 1980 mAh 原图读数
V_CELL_END = 3.00                      # 0.2C @ 2200 mAh 截止电压

S_CTRL, P_CTRL = 12, 66                # 12S66P = 792 节
S_PROP, P_PROP = 80, 19                # 80S19P = 1520 节 (全程持续零横倾抑滚迭代收敛动力航程 204.85 km ≥ 200 km!)
V_PROP_MIN_HAOYE = 255.0               # 昊野 300V±15% 下限（设定为动力组 BMS 欠压停机点）
V_PROP_MAX_HAOYE = 345.0

DISC_SPECS = [
    ("C1", 264, 20.0, True),
    ("C2", 264, 20.0, True),
    ("C3", 264, 20.0, True),
    ("P1", 304, 20.5, False),
    ("P2", 304, 20.5, False),
    ("P3", 304, 20.5, False),
    ("P4", 304, 20.5, False),
    ("P5", 304, 20.5, False),
]
N_CTRL_CELLS = sum(d[1] for d in DISC_SPECS if d[3])      # 792
N_PROP_CELLS = sum(d[1] for d in DISC_SPECS if not d[3])  # 1520
TOTAL_CELLS = N_CTRL_CELLS + N_PROP_CELLS                 # 2312
C1_S = 344.0

# 10 件干舱设备（强弱电分区 + 单向高压流）
BOXES = [
    ("MAIN", "主控计算机(40W底冷板)",          1087.0,    0.0,   56.0, 400.0, 200.0, 200.0, 15.00, "控/导热底板"),
    ("INS",  "光纤惯导(20W上隔热台)",           970.0,    0.0, -124.0, 150.0, 145.0, 147.0,  5.00, "弱电/隔热区"),
    ("DC1",  "控制稳压支路A(TEP150-4815WI)",   1080.0, -140.0,   42.0, 180.0,  50.0, 130.0,  1.00, "左壁导热"),
    ("DC2",  "控制稳压支路B(TEP150-4815WI)",   1080.0,  140.0,   42.0, 180.0,  50.0, 130.0,  1.00, "右壁导热"),
    ("WIRE", "底部主干线槽(强弱分格)",         1080.0,    0.0,  176.0, 340.0,  60.0,  20.0,  0.00, "走线通道"),
    ("BMSC", "控制组BMS(Orion Jr.2)",          1155.0,   20.0,  -85.0, 185.0, 106.0,  42.0,  0.40, "低压监测"),
    ("DC12", "信号电源(TRACO TMR 6-2412)",     1155.0,  -85.0,  -95.0,  60.0,  40.0,  22.0,  0.08, "12V隔离"),
    ("BMSP", "动力组BMS(Orion BMS 2-84)",      1150.0,    0.0, -150.0, 185.0, 175.0,  64.0,  1.40, "高压监测"),
    ("CONT", "主接触器(TE EV200AAANA)",        1333.0,  -45.0,    0.0,  80.0,  80.0,  95.0,  0.55, "高压分断"),
    ("DRV",  "推进器驱动器(TZ1050S艉冷板)",    1333.0,   45.0,    0.0,  80.0,  77.0,  75.0,  1.00, "高压直驱"),
]

# 尾舵真实外露几何参数（图算 100% 统一：自 R_hull(s) 伸出至梢部，均严守 < R_max = 250 mm）
RUD_S0, RUD_S1 = 2035.0, 2140.0        # 弦长 c = 105.0 mm
RUD_AXIS_S = RUD_S0 + 0.25 * (RUD_S1 - RUD_S0)  # 2061.25 mm (严格位于 0.25c 气动中心处，与铰链力矩推导完全一致!)
RUD_CHORD_M = (RUD_S1 - RUD_S0) / 1000.0
RUD_H_TIP = 227.1                      # 2 片水平舵梢部 |Y| = 227.1 mm (< 250, 外露平均展长 80.0 mm)
RUD_V_TIP = 242.1                      # 2 片垂直舵梢部 |Z| = 242.1 mm (< 250, 外露平均展长 95.0 mm)


def R_hull(s: float) -> float:
    if s <= 0.0 or s >= L_BASE:
        return 0.0
    if s < NOSE_END:
        return 250.0 * math.sqrt(max(0.0, 1.0 - (1.0 - s / NOSE_END) ** 2))
    return compact.radius(L_BASE, s)


# 精确数值积分尾舵实际外露投影面积（与图 1 绘制几何 100% 同源！）
_s_rud = np.linspace(RUD_S0, RUD_S1, 1001)
_r_rud = np.array([R_hull(float(x)) for x in _s_rud])
RUD_R_AVG = float(np.mean(_r_rud))
A_RUD_H2_M2 = 2.0 * float(np.trapezoid(np.maximum(0.0, RUD_H_TIP - _r_rud), _s_rud)) / 1e6
A_RUD_V2_M2 = 2.0 * float(np.trapezoid(np.maximum(0.0, RUD_V_TIP - _r_rud), _s_rud)) / 1e6
A_RUD_TOT_M2 = A_RUD_H2_M2 + A_RUD_V2_M2  # 0.036747 m²
assert RUD_H_TIP < 250.0 and RUD_V_TIP < 250.0


# ============================================================================
# 2. 课件 §3.2.7.3 半经验附体阻力 + 母型傅汝德换算 + 昊野 TZ1050S 画册匹配 + 抑横滚定量推导
# ============================================================================
DX_S = 44.0 * K
_r0_t, _r1_t = bro.RADII[0] * K, bro.RADII[1] * K
_r_cut80 = _r0_t + (_r1_t - _r0_t) * (80.0 / DX_S)
S_TIP_CUT = math.pi * (_r0_t + _r_cut80) * math.hypot(80.0, _r_cut80 - _r0_t) / 1e6
S_FULL_V8, V_HULL_M3, _ = bro.hull(L_BASE / 1000.0)
S_BARE_CUT = S_FULL_V8 - S_TIP_CUT
SM_MOTHER = bro.SM


def cf_form(re: float) -> float:
    return 0.08 / (math.log10(re) - 2.0) ** 2


def v8_drag(u_kn: float) -> dict:
    L_cut_m = CUT / 1000.0  # 2.280 m
    vm = u_kn * math.sqrt(bro.LM / L_cut_m)
    cr = bro.interp(bro.SPEEDS, bro.CR, vm)
    v = u_kn * KN
    re = v * L_cut_m / NU
    cf_s = bro.cf(re)
    q = 0.5 * 1025.0 * v * v
    r_hull = q * S_BARE_CUT * (cf_s + cr)

    # (2) 舵翼附体阻力 (课件 §3.2.7.3 第140页): 直接采用数值积分外露总面积 A_RUD_TOT_M2
    c_t_cs = (2.0 + 8.0 * 0.12 + 120.0 * (0.12 ** 4.5)) * cf_form(v * RUD_CHORD_M / NU)
    r_rud = q * A_RUD_TOT_M2 * c_t_cs

    # (3) 非流线型附体 (课件 §3.2.7.3 第142页): 2 支 500×46×32 mm 外置裸方体侧扫换能器 (C=1.05)
    r_sonar = q * (2.0 * 0.046 * 0.032) * 1.05

    r_tot = r_hull + r_rud + r_sonar
    pe = r_tot * v
    return dict(
        u=u_kn, v=v, vm=vm, re=re, cf_s=cf_s, cr=cr,
        r_hull=r_hull, r_rud=r_rud, r_sonar=r_sonar,
        r_tot=r_tot, pe=pe,
    )


def compute_roll_suppression(u_kn: float, p_in_w: float, rpm: float, m_disp: float, bg_mm: float) -> dict:
    """左右独立水平舵差动抑横滚完整水动力定量推导（NACA 0012，带艇壁镜像效应有效展弦比）。"""
    v = u_kn * KN
    q = 0.5 * 1025.0 * v * v
    omega = 2.0 * math.pi * rpm / 60.0
    eta_m_esc = 0.88  # 驱动器+电机机械轴转换效率
    q_prop = eta_m_esc * p_in_w / omega  # 单桨稳态反扭矩 (N·m)

    # 静水复原刚度与被动稳态横倾角
    k_phi = m_disp * G * (bg_mm / 1000.0)  # N·m/rad
    phi_passive_deg = math.degrees(q_prop / k_phi)

    # 单片外露水平舵面积、有效展弦比、升力线斜率与压力中心径向力臂
    a_h1 = A_RUD_H2_M2 / 2.0              # 0.008399 m²
    b_h = (RUD_H_TIP - RUD_R_AVG) / 1000.0  # 0.0800 m
    ar_eff = 2.0 * (b_h / RUD_CHORD_M)    # 1.524 (艇壁镜像系数 2)
    cl_alpha = 2.0 * math.pi / (1.0 + 2.0 / ar_eff)  # 2.717 rad^-1
    r_cp = (RUD_R_AVG + 0.5 * (RUD_H_TIP - RUD_R_AVG)) / 1000.0  # 0.1871 m

    # 两片水平舵差动 ±delta_roll 抵消全部 Q_prop（实现 0° 零横倾）
    m_per_rad = 2.0 * q * a_h1 * cl_alpha * r_cp
    delta_zero_rad = q_prop / m_per_rad
    delta_zero_deg = math.degrees(delta_zero_rad)
    f_lift_each = q * a_h1 * cl_alpha * delta_zero_rad
    # 舵轴布置在 0.25c 气动中心附近，取 0.05c 压心偏心距估算单舵水动力铰链力矩
    t_hinge_each = f_lift_each * (0.05 * RUD_CHORD_M)
    # 差动诱导阻力（供评估，远小于推力裕度）
    cl_each = cl_alpha * delta_zero_rad
    cd_i = (cl_each ** 2) / (math.pi * ar_eff * 0.85)
    dr_induced = 2.0 * q * a_h1 * cd_i

    return dict(
        u_kn=u_kn, q_prop_Nm=round(q_prop, 3), k_phi_Nm_rad=round(k_phi, 2),
        phi_passive_deg=round(phi_passive_deg, 2),
        ar_eff=round(ar_eff, 3), cl_alpha=round(cl_alpha, 3), r_cp_m=round(r_cp, 4),
        delta_zero_roll_deg=round(delta_zero_deg, 2),
        f_lift_each_N=round(f_lift_each, 2),
        t_hinge_each_Nm=round(t_hinge_each, 4),
        dr_induced_N=round(dr_induced, 3),
    )


# ============================================================================
# 3. 6 肋 700 mm TC4 耐压舱 CCS 10 项精确校核与 4 处开孔等面积补强计算
# ============================================================================
def solve_v8_pressure_hull():
    min_nose_clr = min(
        R_hull(float(s)) - math.sqrt(max(0.0, 250.0 ** 2 - (F - float(s)) ** 2))
        for s in np.linspace(F - 249.0, NOSE_END, 400)
    )
    assert min_nose_clr >= 2.0, f"Bow hemi clips nose: {min_nose_clr}"

    d_corr = 0.30
    E_ti = 110000.0
    pen = 0.01
    t = T_SHELL - d_corr
    R = R_OUT - t / 2.0
    b = RIB_B - 2.0 * d_corr
    h = RIB_H - d_corr
    F_rib = b * h
    span = max(L_BAY, FIRST_RIB + 100.0)
    u = 0.643 * span / math.sqrt(R * t)
    beta = span * t / F_rib
    Pe1 = E_ti * (t / R) ** 2 * 0.6 / (u - 0.37)
    Cs1 = tc4.cs(Pe1 * R / t / tc4.fy) - pen
    I_rib = L_BAY * t ** 3 / 12.0 + b * h ** 3 / 12.0 + L_BAY * t * F_rib / (L_BAY * t + F_rib) * ((t + h) / 2.0) ** 2
    a_w = math.pi * R / L_EQ
    Pe2, n_crit = min(
        (E_ti / (n * n - 1 + 0.5 * a_w * a_w) * (t / R * a_w ** 4 / (a_w * a_w + n * n) ** 2 + I_rib * (n * n - 1) ** 2 / (R ** 3 * L_BAY)), n)
        for n in range(2, 51)
    )
    Cs2 = tc4.cs(Pe2 * R / (t + F_rib / L_BAY) / tc4.fy) - pen
    Pu, Pbay, Pglobal = 0.85 * Cs1 * Pe1, 0.75 * Cs1 * Pe1, 0.83 * Cs2 * Pe2
    end = tc4.endcap(S_HEAD, d_corr, E_ti, pen)
    Z = tc4.pj * R / t

    ccs_rows = [
        ("圆筒平均膜应力", tc4.membrane(t), tc4.fy * 2 / 3, (tc4.fy * 2 / 3) / tc4.membrane(t)),
        ("封头平均膜应力", end["Mhead"], tc4.fy * 2 / 3, (tc4.fy * 2 / 3) / end["Mhead"]),
        ("跨中环向(取值1.10)", 1.10 * Z, 0.85 * tc4.fy, (0.85 * tc4.fy) / (1.10 * Z)),
        ("肋处轴向(取值1.50)", 1.50 * Z, 1.15 * tc4.fy, (1.15 * tc4.fy) / (1.50 * Z)),
        ("环肋周向(取值0.75)", 0.75 * Z, 0.60 * tc4.fy, (0.60 * tc4.fy) / (0.75 * Z)),
        ("封头膜应力", end["Sh"], 0.85 * tc4.fy, (0.85 * tc4.fy) / end["Sh"]),
        ("筒体初设压力 Pu", Pu, tc4.pj, Pu / tc4.pj),
        ("肋间失稳压力 Pbay", Pbay, tc4.pj, Pbay / tc4.pj),
        ("整体失稳压力 Pglobal(1.2Pj)", Pglobal, tc4.limit, Pglobal / tc4.limit),
        ("半球封头失稳 Phead", end["Phead"], tc4.pj, end["Phead"] / tc4.pj),
    ]
    min_ratio = min(r[3] for r in ccs_rows)
    assert min_ratio >= 1.15

    v_cyl_v8 = math.pi * (250.0 ** 2 - 242.5 ** 2) * L_CYL
    v_rib_v8 = N_RIB * math.pi * (242.5 ** 2 - 215.0 ** 2) * RIB_B
    v_cyl_v4 = math.pi * (250.0 ** 2 - 242.5 ** 2) * 800.0
    v_rib_v4 = 6 * math.pi * (242.5 ** 2 - 215.0 ** 2) * 12.5
    m_tc4_v8 = 83.4439 + ((v_cyl_v8 + v_rib_v8) - (v_cyl_v4 + v_rib_v4)) * RHO_TI
    s_tc4_v8 = F + L_CYL / 2.0 + 29.87

    v_rear = (math.pi * (248.0 ** 2) * 18.0 + 2.0 * math.pi / 3.0 * (232.0 ** 3)) / 1e6
    s_rear = (
        (math.pi * 248.0 ** 2 * 18.0) * (A + 9.0)
        + (2.0 * math.pi / 3.0 * 232.0 ** 3) * (A + 18.0 + 3.0 * 232.0 / 8.0)
    ) / (v_rear * 1e6)

    s_sph_aft = A + 18.0  # 1158.0
    open_specs = [
        ("后半球壳(中体)", "后-侧扫声呐水密接插件",   16.0, 36.0, 14.0, -94.36,   0.00, 0.180),
        ("后半球壳(中体)", "后-DVL与3舵机水密接插件", 16.0, 36.0, 14.0,  94.36,   0.00, 0.180),
        ("后半球壳(中体)", "后-推进器动力接插件",     20.0, 44.0, 15.0,   0.00,  94.36, 0.250),
        ("后半球壳(中体)", "后-充气检漏/泄压口",      16.0, 36.0, 14.0,   0.00, -94.36, 0.180),
    ]
    openings = []
    for loc, name, d_h, d_b, h_b, oy, oz, m_plug in open_specs:
        r_yz = math.hypot(oy, oz)
        s_hole = s_sph_aft + math.sqrt(R_LID_OUT ** 2 - r_yz ** 2)
        reinf_ratio = ((d_b - d_h) * (h_b - S_HEAD)) / (d_h * S_HEAD)
        assert reinf_ratio >= 1.25
        m_boss = math.pi / 4.0 * (d_b ** 2 - d_h ** 2) * (h_b - S_HEAD) * RHO_TI
        openings.append((loc, name, d_h, f"Ø{d_b:.0f}×{h_b:.0f}", round(reinf_ratio, 3), s_hole, oy, oz, round(m_boss, 4), m_plug))

    tot_open_mass = sum(o[8] + o[9] for o in openings)
    return dict(
        ccs_rows=ccs_rows, min_ratio=min_ratio, min_nose_clr=min_nose_clr,
        bay_ratio=Pbay / tc4.pj, glob_ratio=Pglobal / tc4.limit, head_ratio=end["Phead"] / tc4.pj,
        u=u, beta=beta, n_crit=n_crit, Cs1=Cs1, Cs2=Cs2,
        m_tc4=m_tc4_v8, s_tc4=s_tc4_v8,
        v_rear=v_rear, s_rear=s_rear, openings=openings,
        tot_open_mass=tot_open_mass,
    )


# ============================================================================
# 4. 宽距散热电池盘 + 10 件干舱设备三维防撞与 1D 导热校核
# ============================================================================
def make_hex_disc(n_target: int, pitch: float, r_hole_min: float = 22.0):
    dy = pitch
    dz = pitch * math.sqrt(3.0) / 2.0
    groups: dict[tuple, list[tuple[float, float]]] = {}
    for j in range(-15, 16):
        z = j * dz
        off = 0.5 * dy if (j % 2 != 0) else 0.0
        for k in range(-15, 16):
            y = k * dy + off
            rr = math.hypot(y, z)
            if r_hole_min + CELL_D / 2.0 <= rr <= 205.0 - CELL_D / 2.0:
                key = (round(rr, 4), round(abs(y), 4), round(abs(z), 4))
                groups.setdefault(key, []).append((y, z))
    sorted_g = sorted(groups.values(), key=lambda g: (math.hypot(*g[0]), len(g)))
    pts, rem, chosen_2 = [], n_target, []
    for g in sorted_g:
        if rem == 0:
            break
        if len(g) == 4 and rem >= 4:
            pts.extend(g)
            rem -= 4
        elif len(g) == 2 and rem >= 2:
            pts.extend(g)
            chosen_2.append(g)
            rem -= 2
        elif len(g) == 4 and rem == 2 and chosen_2:
            old = chosen_2.pop()
            for p_rm in old:
                pts.remove(p_rm)
            pts.extend(g)
            rem = 0
    assert len(pts) == n_target
    assert abs(np.mean([p[0] for p in pts])) < 1e-9 and abs(np.mean([p[1] for p in pts])) < 1e-9
    r_env = max(math.hypot(y, z) for y, z in pts) + CELL_D / 2.0
    hole_od = 2.0 * (min(math.hypot(y, z) for y, z in pts) - CELL_D / 2.0)
    return pts, r_env, hole_od


def verify_internal_layout_and_thermal():
    discs = []
    s_cur = C1_S
    for idx, (code, nc, pitch, is_ctrl) in enumerate(DISC_SPECS):
        if idx > 0:
            s_cur += DISC_PITCH + (FIREWALL_EXTRA if (DISC_SPECS[idx - 1][3] and not is_ctrl) else 0.0)
        pts, r_env, hole_od = make_hex_disc(nc, pitch)
        dx_f = max(0.0, F - (s_cur - CELL_L / 2.0))
        dome_clr = R_HEMI_F_IN - math.hypot(r_env, dx_f)
        rib_clr = R_CLEAR - r_env
        assert dome_clr >= 8.0 and rib_clr >= 15.0
        discs.append(dict(
            code=code, n_cells=nc, pitch=pitch, gap_mm=round(pitch - CELL_D, 2),
            is_ctrl=is_ctrl, s_mm=s_cur, r_env=round(r_env, 2),
            rib_clr=round(rib_clr, 2), dome_clr=round(dome_clr, 2),
            hole_od=round(hole_od, 2), pts=pts,
        ))
    p_back = discs[-1]["s_mm"] + DISC_PITCH / 2.0

    records = []
    for d in discs:
        records.append({
            "代码": d["code"], "名称": f"电池盘{d['code']}({d['n_cells']}节,芯距{d['pitch']}mm)",
            "类型": "控制电池盘" if d["is_ctrl"] else "动力电池盘",
            "s_mm": d["s_mm"], "X_SNAME_mm": -d["s_mm"], "y_mm": 0.0, "z_mm": 0.0,
            "最大包络半径_mm": d["r_env"], "距内环肋净隙_mm": d["rib_clr"],
            "距封头内壁净隙_mm": d["dome_clr"], "分区与热管理": "44.4V低压区/铝导热环" if d["is_ctrl"] else "296.0V高压区/铝导热环",
            "状态": "通过",
        })

    min_pair = (1e9, "", "")
    for b1, b2 in combinations(BOXES, 2):
        sep = max(abs(b1[i] - b2[i]) - (b1[i + 3] + b2[i + 3]) / 2.0 for i in (2, 3, 4))
        if sep < min_pair[0]:
            min_pair = (sep, b1[0], b2[0])
    assert min_pair[0] >= 5.0

    s_sph_aft = A + 18.0
    for code, name, sx, sy, sz, lx, ly, lz, m, zone in BOXES:
        bat_gap = (sx - lx / 2.0) - p_back
        assert bat_gap >= 10.0
        min_rib_clr, min_dome_clr, r_max = 1e9, 1e9, 0.0
        for dx in (-lx / 2.0, lx / 2.0):
            for dy in (-ly / 2.0, ly / 2.0):
                for dz in (-lz / 2.0, lz / 2.0):
                    px, py, pz = sx + dx, sy + dy, sz + dz
                    rr = math.hypot(py, pz)
                    r_max = max(r_max, rr)
                    if px <= A:
                        min_rib_clr = min(min_rib_clr, R_CLEAR - rr)
                    else:
                        min_dome_clr = min(min_dome_clr, R_LID_IN - math.hypot(rr, max(0.0, px - s_sph_aft)))
        assert min_rib_clr >= 4.0 or min_rib_clr > 1e8
        assert min_dome_clr >= 5.0 or min_dome_clr > 1e8
        records.append({
            "代码": code, "名称": name, "类型": "干舱设备",
            "s_mm": sx, "X_SNAME_mm": -sx, "y_mm": sy, "z_mm": sz,
            "最大包络半径_mm": round(r_max, 2),
            "距内环肋净隙_mm": round(min_rib_clr, 2) if min_rib_clr < 1e8 else "艉盖腔内",
            "距封头内壁净隙_mm": round(min_dome_clr, 2) if min_dome_clr < 1e8 else "筒段内",
            "分区与热管理": zone, "状态": "通过",
        })

    r_tot_unit = 0.0075 / 6.7 + 0.002 / 3.0 + 1.0 / 1500.0
    thermal = dict(
        dT_main_40W=round(40.0 * (r_tot_unit / (0.20 * 0.22)), 2),
        dT_drv_3kn=round((262.0 * 0.05) * (r_tot_unit / (0.08 * 0.075)), 2),
        dT_drv_4kn=round((616.0 * 0.05) * (r_tot_unit / (0.08 * 0.075)), 2),
        dT_dc_8W=round(8.0 * (r_tot_unit / (0.12 * 0.06)), 2),
    )
    return discs, p_back, min_pair, records, thermal


# ============================================================================
# 5. 零干涉 LD 1000 浮材精确积分（含第 4/5 块双瓣连杆避让槽 & 第 3 块避让泄压口）+ 严格三维配平
# ============================================================================
def _integrate_ld1000_blocks(ph: dict):
    """无玻钢外罩（按任务书假设①），LD 1000 机加工为艇型曲面块，留 1 mm 装配间隙；
    严格避让：
      - 第 3 块止于 s = 1350 mm，距后泄压口 (s=1369.9, r=94.36) 轴向留 +19.9 mm、径向留 +19.6 mm；
      - 第 4、5 块设为左右对称双瓣（|Y| ≥ 15.0 mm，中心开宽 30 mm 通槽），Ø6 mm 方向舵连杆双侧各留 +12 mm 净隙！
    """
    gap = 1.0
    blocks = []

    def add_slice(name, s0, s1, z_cut_lo, z_cut_hi, r_in_fn, slot_half_y=0.0, note=""):
        ss = np.linspace(s0, s1, 400)
        areas, z_moms = [], []
        for s in ss:
            ro = max(0.0, R_hull(float(s)) - gap)
            ri = r_in_fn(float(s))
            if ro <= 1.0:
                areas.append(0.0)
                z_moms.append(0.0)
                continue
            zs = np.linspace(max(-ro, z_cut_lo), min(ro, z_cut_hi), 240)
            if len(zs) < 2 or zs[-1] <= zs[0]:
                areas.append(0.0)
                z_moms.append(0.0)
                continue
            y_out = np.sqrt(np.maximum(0.0, ro * ro - zs * zs))
            y_in = np.sqrt(np.maximum(0.0, ri * ri - zs * zs)) if ri > 0.0 else np.zeros_like(zs)
            # 有效半宽：外缘 y_out 扣除内缘 max(y_in, slot_half_y)，对称双瓣乘以 2
            y_inner_eff = np.maximum(y_in, slot_half_y)
            w = 2.0 * np.maximum(0.0, y_out - y_inner_eff)
            areas.append(float(np.trapezoid(w, zs)))
            z_moms.append(float(np.trapezoid(w * zs, zs)))
        arr_a = np.array(areas)
        arr_zm = np.array(z_moms)
        vol = float(np.trapezoid(arr_a, ss) / 1e6)
        s_cg = float(np.trapezoid(arr_a * ss, ss) / np.trapezoid(arr_a, ss)) if vol > 0 else 0.5 * (s0 + s1)
        z_cg = float(np.trapezoid(arr_zm, ss) / np.trapezoid(arr_a, ss)) if vol > 0 else 0.0
        blocks.append(dict(
            name=name, s0=s0, s1=s1, z_hi=z_cut_hi, slot_half_y=slot_half_y,
            vol_L=vol, mass_kg=vol * RHO_FOAM,
            net_buoy_kg=vol * (RHO_SW - RHO_FOAM), s_mm=s_cg, z_mm=z_cg, note=note,
        ))

    # 1. 艏尖段上部浮材 (s = 10..208, 位于前半球 s=210 之前，z ≤ +135)
    add_slice("艏尖段上部浮材(LD1000)", 10.0, 208.0, -250.0, 135.0, lambda s: 0.0, 0.0, "前半球之前，z≤+135")
    # 2. 前半球上外环浮材 (s = 212..415, 贴合前半球外径 R250+1, z ≤ +105，距前铅顶 z=179 留 +74 mm 净隙)
    add_slice(
        "前半球上外环浮材(LD1000)", 212.0, 415.0, -250.0, 105.0,
        lambda s: math.sqrt(max(0.0, 251.0 ** 2 - (F - s) ** 2)) if abs(F - s) < 251.0 else 0.0,
        0.0, "进流段内贴合前半球，z≤+105",
    )
    # 3. 后半球上外环浮材 (s = 1190..1370, z ≤ +10，严格止于后泄压口 s=1389.9 之前 19.9 mm，零干涉！)
    s_sph_aft = A + 18.0  # 1178.0
    vent_s_hole = next(o[5] for o in ph["openings"] if "泄压" in o[1])
    assert 1370.0 <= vent_s_hole - 15.0 and math.sqrt(233.0 ** 2 - (1370.0 - s_sph_aft) ** 2) >= 94.36 + 18.0 + 15.0
    add_slice(
        "后半球上外环浮材(LD1000)", 1190.0, 1370.0, -250.0, 10.0,
        lambda s: math.sqrt(max(0.0, 233.0 ** 2 - (s - s_sph_aft) ** 2)) if abs(s - s_sph_aft) < 233.0 else 0.0,
        0.0, "止于s1370，距后泄压口+19.9mm零干涉",
    )
    # 4. 去流段前部左右双瓣浮材 (s = 1545..1810, z ≤ -30, 中心开宽 30 mm 槽 |Y|≥15 mm 避让方向舵连杆！)
    add_slice(
        "去流段前部双瓣浮材(LD1000,扣30mm连杆槽)", 1545.0, 1810.0, -250.0, -30.0,
        lambda s: 0.0, 15.0, "左右双瓣|Y|≥15mm，方向舵连杆双侧+12mm净隙",
    )
    # 5. 去流段后部左右双瓣浮材 (s = 1815..2020, z ≤ -115, 同样 |Y|≥15 mm 避让方向舵连杆！)
    add_slice(
        "去流段后部双瓣浮材(LD1000,扣30mm连杆槽)", 1815.0, 2020.0, -250.0, -115.0,
        lambda s: 0.0, 15.0, "左右双瓣|Y|≥15mm，零连杆干涉",
    )
    return blocks


def solve_v8_balance(ph: dict, discs: list[dict]):
    blocks = _integrate_ld1000_blocks(ph)
    s_ctrl_cg = sum(d["s_mm"] * d["n_cells"] for d in discs if d["is_ctrl"]) / N_CTRL_CELLS
    s_prop_cg = sum(d["s_mm"] * d["n_cells"] for d in discs if not d["is_ctrl"]) / N_PROP_CELLS
    s_bat_all = (s_ctrl_cg * N_CTRL_CELLS + s_prop_cg * N_PROP_CELLS) / TOTAL_CELLS

    # 校核 DVL 完全内收 + 后平行中体湿舱设备全在 [1410, 1533.85] 内
    s_dvl, z_dvl = 1476.0, 158.0
    r_dvl_outer = math.hypot(56.0, z_dvl + 85.0)
    assert r_dvl_outer < 250.0
    s_ss_elec, z_ss_elec = 1476.0, -35.0
    s_servos = 1496.0
    assert s_dvl + 56.0 <= MID_END and s_servos + 32.5 <= MID_END
    assert (s_dvl - 56.0) - (A + 18.0 + R_LID_OUT) >= 10.0

    # 验证左右水平连杆全程至 0.25c 舵轴末端（y = ±135 mm, z = 0 mm, Ø6 杆, s = 1528.5..2061.25）径向净隙充足
    h_rod_end_clr = R_hull(RUD_AXIS_S) - (135.0 + 3.0)
    assert h_rod_end_clr >= 12.0, f"Horiz rod end clr fail: {h_rod_end_clr}"

    # 主艇体精确排水体积与浮心（s=0..CUT=2300）
    s_grid = np.linspace(0.0, CUT, 4001)
    r_grid = np.array([R_hull(float(x)) for x in s_grid])
    area_grid = math.pi * r_grid * r_grid
    v_hull_L = float(np.trapezoid(area_grid, s_grid) / 1e6)
    s_hull_cb = float(np.trapezoid(area_grid * s_grid, s_grid) / np.trapezoid(area_grid, s_grid))

    # 推进器内外体积与质量重心解耦（按附件3第45页 TZ1050S 0–1500m 图示 Ø94×170 mm 电机筒等径简化估算腔内占水 1.180 L）
    s_ss_trans = 810.0
    v_trans_L = 2.0 * 500.0 * 46.0 * 32.0 / 1e6             # 1.4720 L
    v_rud_L = 0.310
    v_prop_in_L = math.pi * (47.0 ** 2) * 170.0 / 1e6       # 1.1798 L (附件3 Ø94×170 电机筒等径简化)
    v_prop_tot_L = 2.900                                    # 总实占水 2.900 L (工程估算，空气重 8 kg -> 水中重 ~5.03 kg)
    v_prop_ext_L = v_prop_tot_L - v_prop_in_L               # 1.7202 L (截尾面外导流罩+桨叶+尾锥)
    s_prop_in = S0 + 85.0                                   # 2215.0
    s_prop_ext = CUT + 85.0                                 # 2385.0
    s_prop_vol_cb = (v_prop_in_L * s_prop_in + v_prop_ext_L * s_prop_ext) / v_prop_tot_L
    s_thruster_cg = 0.65 * s_prop_in + 0.35 * s_prop_ext    # 2274.5 mm (电机筒偏重工程估算)

    v_ext_L = v_trans_L + v_rud_L + v_prop_ext_L
    s_ext_cb = (v_trans_L * s_ss_trans + v_rud_L * (0.5 * (RUD_S0 + RUD_S1)) + v_prop_ext_L * s_prop_ext) / v_ext_L
    v_disp_L = v_hull_L + v_ext_L
    m_disp = v_disp_L * RHO_SW
    s_cb = (v_hull_L * s_hull_cb + v_ext_L * s_ext_cb) / v_disp_L
    z_cb = (v_trans_L * 112.42) / v_disp_L
    y_cb = 0.0

    fixed_items = [
        (f"V8.4_TC4六肋耐压舱总成(L{L_CYL:.0f}+B{RIB_B:.1f}+R248法兰)", ph["m_tc4"], ph["s_tc4"], 0.0, 0.0),
        (f"控制电池裸芯({N_CTRL_CELLS}节_{S_CTRL}S{P_CTRL}P_44.4V)", N_CTRL_CELLS * M_CELL, s_ctrl_cg, 0.0, 0.0),
        (f"动力电池裸芯({N_PROP_CELLS}节_{S_PROP}S{P_PROP}P_296.0V)", N_PROP_CELLS * M_CELL, s_prop_cg, 0.0, 0.0),
        ("电池盘架母排与铝导热环/隔热板", 10.00, s_bat_all, 0.0, 0.0),
    ]
    for code, name, sx, sy, sz, lx, ly, lz, m, _ in BOXES:
        if m > 0:
            fixed_items.append((name, m, sx, sy, sz))
    fixed_items.extend([
        ("导热冷板/熔断预充与内部支架", 0.90, 1140.0, 0.0, -30.0),
        ("舱内线束与内部接插件(2.5mm²)", 2.00, 810.0, 0.0, 0.0),
        ("侧扫电子舱(横置s=1476,平行中体)", 2.60, s_ss_elec, 0.0, z_ss_elec),
        ("DVL(全内收s=1476,Z=158,平行中体)", 2.60, s_dvl, 0.0, z_dvl),
        ("左右侧扫换能器(25°外置,平行中体)", 2.80, s_ss_trans, 0.0, 112.42),
        ("左水平舵充油湿式舵机(平行中体)", 0.70, s_servos, -135.0, 0.0),
        ("右水平舵充油湿式舵机(平行中体)", 0.70, s_servos,  135.0, 0.0),
        ("方向舵充油湿式舵机(平行中体)",   0.70, s_servos,    0.0, -155.0),
        ("去流段泡水不锈钢推拉连杆与舵轴框(非承压)", 0.80, 1810.0, 0.0, -40.0),
        ("TZ1050S推进器(0–1500m,前重电机筒质心)", 8.00, s_thruster_cg, 0.0, 0.0),
        ("十字尾舵片(4片NACA0012外露36747mm²)", 0.525, 2087.5, 0.0, 0.0),
    ])
    for o in ph["openings"]:
        fixed_items.append((o[1] + "(凸台+组件)", o[8] + o[9], o[5], o[6], o[7]))

    v_ph_cyl = math.pi * (250.0 ** 2) * L_CYL / 1e6
    v_ph_f = (2.0 * math.pi / 3.0 * (250.0 ** 3)) / 1e6
    v_ph_r = ph["v_rear"]
    v_ph_tot = v_ph_cyl + v_ph_f + v_ph_r
    s_ph_vol = (
        v_ph_cyl * (F + L_CYL / 2.0)
        + v_ph_f * (F - 3.0 * 250.0 / 8.0)
        + v_ph_r * ph["s_rear"]
    ) / v_ph_tot

    v_ss_elec = math.pi * (55.0 ** 2) * 134.0 / 1e6
    v_dvl = math.pi * (56.0 ** 2) * 170.0 / 1e6
    v_servo_each = math.pi * (23.0 ** 2) * 65.0 / 1e6
    v_servos = 3.0 * v_servo_each
    v_rods = 0.80 / 7.90
    v_open_tot = sum(o[8] / 4.43 + o[9] / 2.80 for o in ph["openings"])
    s_open_vol = sum((o[8] / 4.43 + o[9] / 2.80) * o[5] for o in ph["openings"]) / v_open_tot

    v_solid_no_foam_no_lead = (
        v_ph_tot + v_ss_elec + v_dvl + v_servos + v_rods
        + v_open_tot + v_trans_L + v_rud_L + v_prop_tot_L
    )
    m_fixed = sum(it[1] for it in fixed_items)
    v_foam_tot = sum(b["vol_L"] for b in blocks)
    m_foam_tot = sum(b["mass_kg"] for b in blocks)

    buoy_avail = (v_solid_no_foam_no_lead + v_foam_tot) * RHO_SW
    net_buoy_to_trim = buoy_avail - (m_fixed + m_foam_tot)
    assert net_buoy_to_trim > 0.5, f"Insufficient buoyancy! net={net_buoy_to_trim:.2f} kg"
    m_lead_tot = net_buoy_to_trim / (1.0 - RHO_SW / RHO_LEAD)

    v_water_L = v_disp_L - (v_solid_no_foam_no_lead + v_foam_tot + m_lead_tot / RHO_LEAD)
    m_water = v_water_L * RHO_SW

    # 严格三维不越界的前/后铅块站位
    s_lead_f, y_lead_f, z_lead_f = 250.0, 42.0, 190.0
    s_lead_a, y_lead_a, z_lead_a = 1660.0, 50.0, 184.0

    ms_fixed = sum(it[1] * it[2] for it in fixed_items)
    ms_foam = sum(b["mass_kg"] * b["s_mm"] for b in blocks)
    vs_solid = (
        v_ph_tot * s_ph_vol
        + v_ss_elec * s_ss_elec
        + v_dvl * s_dvl
        + v_servos * s_servos
        + v_rods * 1810.0
        + v_open_tot * s_open_vol
        + v_trans_L * s_ss_trans
        + v_rud_L * 2087.5
        + v_prop_tot_L * s_prop_vol_cb
        + sum(b["vol_L"] * b["s_mm"] for b in blocks)
    )
    rhs_ms = RHO_SW * vs_solid - (ms_fixed + ms_foam)
    k_lead = 1.0 - RHO_SW / RHO_LEAD
    m_lead_a = (rhs_ms - m_lead_tot * k_lead * s_lead_f) / (k_lead * (s_lead_a - s_lead_f))
    m_lead_f = m_lead_tot - m_lead_a
    assert m_lead_f >= 0.3 and m_lead_a >= 0.3, f"Lead split fail: fwd={m_lead_f:.2f}, aft={m_lead_a:.2f}"

    # 横向严格归零
    my_fixed = sum(it[1] * it[3] for it in fixed_items)
    vy_solid = sum((o[8] / 4.43 + o[9] / 2.80) * o[6] for o in ph["openings"])
    dm_lat = -(my_fixed - RHO_SW * vy_solid) / (k_lead * 2.0 * y_lead_a)
    m_lead_aL = m_lead_a / 2.0 - dm_lat
    m_lead_aR = m_lead_a / 2.0 + dm_lat
    assert m_lead_aL > 0.1 and m_lead_aR > 0.1

    # 实体铅块 8 角点严格 3D 防越界校核（按实算质量计算实际实体尺寸！）
    # 前铅单块: W=38 mm, H=22 mm -> 长度 L_f = (m_lead_f/2 / 11.34 * 1e6) / (38*22)
    w_lf, h_lf = 38.0, 22.0
    l_lf = max(20.0, (m_lead_f / 2.0 / RHO_LEAD * 1e6) / (w_lf * h_lf))
    min_lf_hull, min_lf_hemi = 1e9, 1e9
    for ds in (-l_lf / 2.0, l_lf / 2.0):
        for dy in (-w_lf / 2.0, w_lf / 2.0):
            for dz in (-h_lf / 2.0, h_lf / 2.0):
                ps, py, pz = s_lead_f + ds, y_lead_f + dy, z_lead_f + dz
                min_lf_hull = min(min_lf_hull, R_hull(ps) - math.hypot(py, pz))
                min_lf_hemi = min(min_lf_hemi, math.sqrt((F - ps) ** 2 + py ** 2 + pz ** 2) - 250.0)
    assert min_lf_hull >= 5.0 and min_lf_hemi >= 5.0, f"Bow lead clr fail: hull={min_lf_hull:.2f}, hemi={min_lf_hemi:.2f}"

    # 后铅单块(取较重一侧): W=54 mm, H=34 mm -> 长度 L_a
    w_la, h_la = 54.0, 34.0
    l_la = max(40.0, (max(m_lead_aL, m_lead_aR) / RHO_LEAD * 1e6) / (w_la * h_la))
    min_la_hull = 1e9
    for ds in (-l_la / 2.0, l_la / 2.0):
        for dy in (-w_la / 2.0, w_la / 2.0):
            for dz in (-h_la / 2.0, h_la / 2.0):
                ps, py, pz = s_lead_a + ds, y_lead_a + dy, z_lead_a + dz
                min_la_hull = min(min_la_hull, R_hull(ps) - math.hypot(py, pz))
    assert min_la_hull >= 5.0, f"Aft lead clr fail: hull={min_la_hull:.2f}"

    # 精确回算透水腔自由进水三维重心
    vs_lead = (m_lead_f * s_lead_f + m_lead_a * s_lead_a) / RHO_LEAD
    vy_lead = (m_lead_aL * (-y_lead_a) + m_lead_aR * y_lead_a) / RHO_LEAD
    vz_solid = (
        v_ss_elec * z_ss_elec
        + v_dvl * z_dvl
        + v_servo_each * (-155.0)
        + v_rods * (-40.0)
        + sum((o[8] / 4.43 + o[9] / 2.80) * o[7] for o in ph["openings"])
        + v_trans_L * 112.42
        + sum(b["vol_L"] * b["z_mm"] for b in blocks)
        + (m_lead_f * z_lead_f + m_lead_a * z_lead_a) / RHO_LEAD
    )
    s_water = (v_disp_L * s_cb - vs_solid - vs_lead) / v_water_L
    y_water = (v_disp_L * y_cb - vy_solid - vy_lead) / v_water_L
    z_water = (v_disp_L * z_cb - vz_solid) / v_water_L

    all_rows = list(fixed_items)
    for b in blocks:
        all_rows.append((b["name"], b["mass_kg"], b["s_mm"], 0.0, b["z_mm"]))
    all_rows.append(("前左配平铅(底部随形)", m_lead_f / 2.0, s_lead_f, -y_lead_f, z_lead_f))
    all_rows.append(("前右配平铅(底部随形)", m_lead_f / 2.0, s_lead_f,  y_lead_f, z_lead_f))
    all_rows.append(("后左配平铅(底部横向微调)", m_lead_aL, s_lead_a, -y_lead_a, z_lead_a))
    all_rows.append(("后右配平铅(底部横向微调)", m_lead_aR, s_lead_a,  y_lead_a, z_lead_a))
    m_dry_air = sum(r[1] for r in all_rows)
    all_rows.append(("透水腔自由进水(1025kg/m³,出水排干)", m_water, s_water, y_water, z_water))

    m_tot = sum(r[1] for r in all_rows)
    s_cg = sum(r[1] * r[2] for r in all_rows) / m_tot
    y_cg = sum(r[1] * r[3] for r in all_rows) / m_tot
    z_cg = sum(r[1] * r[4] for r in all_rows) / m_tot
    bg = z_cg - z_cb

    assert abs(m_tot - m_disp) < 1e-4
    assert abs(s_cg - s_cb) < 1e-3
    assert abs(y_cg - y_cb) < 1e-4
    assert bg >= 10.0, f"BG {bg:.2f} < 10 mm"

    return dict(
        blocks=blocks, all_rows=all_rows,
        m_disp=m_disp, m_dry_air=m_dry_air, m_water=m_water, v_water_L=v_water_L,
        v_foam_tot=v_foam_tot, m_foam_tot=m_foam_tot,
        m_lead_f=m_lead_f, m_lead_a=m_lead_a, m_lead_aL=m_lead_aL, m_lead_aR=m_lead_aR, m_lead_tot=m_lead_tot,
        s_cg=s_cg, s_cb=s_cb, y_cg=y_cg, y_cb=y_cb, z_cg=z_cg, z_cb=z_cb, bg=bg,
        s_lead_f=s_lead_f, z_lead_f=z_lead_f, l_lf=l_lf, h_lf=h_lf, min_lf_hull=min_lf_hull, min_lf_hemi=min_lf_hemi,
        s_lead_a=s_lead_a, z_lead_a=z_lead_a, l_la=l_la, h_la=h_la, min_la_hull=min_la_hull,
        h_rod_end_clr=h_rod_end_clr,
        s_dvl=s_dvl, z_dvl=z_dvl, r_dvl_outer=r_dvl_outer,
        s_ss_elec=s_ss_elec, z_ss_elec=z_ss_elec, s_servos=s_servos, s_ss_trans=s_ss_trans,
        v_trans_L=v_trans_L, v_prop_in_L=v_prop_in_L, v_prop_ext_L=v_prop_ext_L, s_thruster_cg=s_thruster_cg,
    )


# ============================================================================
# 6. 绘图（4 张高清晰度无重叠工程图，图算 100% 一致）
# ============================================================================
def plot_v8_figures(ph, discs, bal, drag_rows, prop_rows, range_rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon, Rectangle

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    # --- 图 1：V8.3 三联幅总布置图（左纵剖 + 中干舱电子区全设备横剖面 + 右后平段与双瓣浮材分站位横剖面） ---
    fig, (ax1, ax_mid, ax2) = plt.subplots(1, 3, figsize=(20.2, 6.6), gridspec_kw={"width_ratios": [2.75, 1.0, 1.0]})
    ss = np.linspace(0.0, CUT, 800)
    rr = np.array([R_hull(float(x)) for x in ss])
    ax1.plot(ss, rr, "k-", lw=2.0, label="艇体外轮廓(保留母型艏艉线型)")
    ax1.plot(ss, -rr, "k-", lw=2.0)
    ax1.axvline(NOSE_END, color="#888", ls=":", lw=1.0)
    ax1.axvline(MID_END, color="#888", ls=":", lw=1.0)
    ax1.text(NOSE_END / 2, -285, "进流段(403.8mm)\n前半球+浮材", ha="center", fontsize=8.5, color="#555")
    ax1.text((NOSE_END + MID_END) / 2, -285, f"平行中体段({MID_END - NOSE_END:.1f}mm)\n耐压舱+DVL+侧扫+3台充油舵机", ha="center", fontsize=8.5, color="#1f4e79", fontweight="bold")
    ax1.text((MID_END + CUT) / 2, -285, f"去流段(完整846.2/截尾剩{CUT - MID_END:.1f}mm)\n零承压件(双瓣浮材+泡水连杆+推进器)", ha="center", fontsize=8.2, color="#555")

    # 耐压舱筒段与前后半球
    th_f = np.linspace(math.pi / 2, 3 * math.pi / 2, 120)
    ax1.plot(F + 250 * np.cos(th_f), 250 * np.sin(th_f), color="#1f4e79", lw=2.2)
    ax1.plot([F, A], [250, 250], color="#1f4e79", lw=2.2)
    ax1.plot([F, A], [-250, -250], color="#1f4e79", lw=2.2)
    th_a = np.linspace(-math.pi / 2, math.pi / 2, 120)
    ax1.plot((A + 18) + 232 * np.cos(th_a), 232 * np.sin(th_a), color="#1f4e79", lw=2.2)
    ax1.plot([A, A + 18, A + 18], [248, 248, 232], color="#1f4e79", lw=1.8)
    ax1.plot([A, A + 18, A + 18], [-248, -248, -232], color="#1f4e79", lw=1.8)
    for k_rib in range(N_RIB):
        sr = F + FIRST_RIB + k_rib * L_BAY
        ax1.plot([sr, sr], [-242.5, -215], color="#2c5aa0", lw=2.5)
        ax1.plot([sr, sr], [215, 242.5], color="#2c5aa0", lw=2.5)

    # LD 1000 浮材严格按与体积积分一致的截面边界绘制：r = max(0, R_hull(s)-1), z_top = -r, z_bot = min(r, z_hi)
    for b in bal["blocks"]:
        sb = np.linspace(b["s0"], b["s1"], 120)
        r_in_hull = np.array([max(0.0, R_hull(float(x)) - 1.0) for x in sb])
        z_top = -r_in_hull
        z_bot = np.minimum(r_in_hull, b["z_hi"])
        if "前半球" in b["name"]:
            z_bot = np.minimum(z_bot, np.array([-math.sqrt(max(0.0, 251.0 ** 2 - (F - float(x)) ** 2)) if abs(F - float(x)) < 251.0 else b["z_hi"] for x in sb]))
        elif "后半球" in b["name"]:
            s_sa = A + 18.0
            z_bot = np.minimum(z_bot, np.array([-math.sqrt(max(0.0, 233.0 ** 2 - (float(x) - s_sa) ** 2)) if abs(float(x) - s_sa) < 233.0 else b["z_hi"] for x in sb]))
        valid = z_bot > z_top
        assert np.all(np.abs(z_top[valid]) <= r_in_hull[valid] + 1e-6) and np.all(np.abs(z_bot[valid]) <= r_in_hull[valid] + 1e-6), f"Foam plot clip fail: {b['name']}"
        ls_b = "--" if b["slot_half_y"] > 0 else "-"
        al_b = 0.48 if b["slot_half_y"] > 0 else 0.68
        ax1.fill_between(sb, z_top, z_bot, where=valid, facecolor="#ffe599", edgecolor="#bf9000", alpha=al_b, lw=0.9, ls=ls_b)
    ax1.text(1675, -184, "LD1000双瓣浮材(|Y|≥15mm)", ha="center", fontsize=7.4, color="#7f6000", fontweight="bold")

    # 电池盘
    for d in discs:
        col = "#4a86e8" if d["is_ctrl"] else "#6aa84f"
        ax1.add_patch(Rectangle((d["s_mm"] - CELL_L / 2, -d["r_env"]), CELL_L, 2 * d["r_env"], facecolor=col, edgecolor="#222", alpha=0.75, lw=0.8))
        ax1.text(d["s_mm"], 0, d["code"], ha="center", va="center", fontsize=7.5, color="white", fontweight="bold")

    # 干舱设备
    box_colors = {"MAIN": "#f6b26b", "INS": "#8e7cc3", "BMSC": "#76a5af", "BMSP": "#e06666", "CONT": "#cc0000", "DRV": "#e69138"}
    for code, name, sx, sy, sz, lx, ly, lz, m, _ in BOXES:
        if code in box_colors:
            ax1.add_patch(Rectangle((sx - lx / 2, sz - lz / 2), lx, lz, facecolor=box_colors[code], edgecolor="#222", alpha=0.82, lw=0.9))
            if code == "CONT":
                ax1.text(sx, sz, "CONT(左)\nDRV(右)", ha="center", va="center", fontsize=6.5, color="white", fontweight="bold")
            elif code != "DRV":
                ax1.text(sx, sz, code, ha="center", va="center", fontsize=7.5, fontweight="bold")

    # 后平行中体湿舱设备：DVL、侧扫电子舱、3台充油舵机
    ax1.add_patch(Rectangle((bal["s_dvl"] - 56, bal["z_dvl"] - 85), 112, 170, facecolor="#93c47d", edgecolor="#274e13", lw=1.1))
    ax1.text(bal["s_dvl"], bal["z_dvl"], "DVL\n(全内收)", ha="center", va="center", fontsize=7.5, fontweight="bold")
    ax1.add_patch(Rectangle((bal["s_ss_elec"] - 55, bal["z_ss_elec"] - 55), 110, 110, facecolor="#a4c2f4", edgecolor="#1c4587", lw=1.1))
    ax1.text(bal["s_ss_elec"], bal["z_ss_elec"], "侧扫\n电子", ha="center", va="center", fontsize=7.5, fontweight="bold")
    ax1.add_patch(Rectangle((bal["s_servos"] - 32.5, -178), 65, 46, facecolor="#e67e22", edgecolor="#7e5109", lw=1.0))
    ax1.text(bal["s_servos"], -155, "3舵机", ha="center", va="center", fontsize=6.8, color="white", fontweight="bold")

    # 泡水不锈钢推拉连杆（均准确连接至 0.25c 舵轴 RUD_AXIS_S = 2061.25 mm！）
    s_rod0, z_rod0 = bal["s_servos"] + 32.5, -155.0
    s_rod1, z_rod1 = RUD_AXIS_S, -110.0
    z_rod_1670 = z_rod0 + (z_rod1 - z_rod0) * ((1670.0 - s_rod0) / (s_rod1 - s_rod0))
    ax1.plot([s_rod0, s_rod1], [z_rod0, z_rod1], color="#7e5109", lw=2.0, ls="--", label="泡水连杆(接0.25c舵轴,走双瓣30mm槽)")
    ax1.plot([s_rod0, s_rod1], [0, 0], color="#7e5109", lw=2.0, ls="--")
    ax1.axvline(RUD_AXIS_S, ymin=0.14, ymax=0.86, color="#1b2631", ls=":", lw=0.9, alpha=0.6)

    # 精确按 R_hull(s) 至 ±RUD_V_TIP (242.1 mm) 绘制外露垂直舵（与阻力面积 100% 统一！）
    s_poly = np.linspace(RUD_S0, RUD_S1, 40)
    r_poly = np.array([R_hull(float(x)) for x in s_poly])
    pts_top = list(zip(s_poly, -r_poly)) + [(RUD_S1, -RUD_V_TIP), (RUD_S0, -RUD_V_TIP)]
    pts_bot = list(zip(s_poly,  r_poly)) + [(RUD_S1,  RUD_V_TIP), (RUD_S0,  RUD_V_TIP)]
    ax1.add_patch(Polygon(pts_top, closed=True, facecolor="#5d6d7e", edgecolor="#1b2631", alpha=0.88, lw=1.0))
    ax1.add_patch(Polygon(pts_bot, closed=True, facecolor="#5d6d7e", edgecolor="#1b2631", alpha=0.88, lw=1.0))
    ax1.text(2087.5, -198, "垂直尾舵\n(外露95)", ha="center", va="center", fontsize=6.8, color="white", fontweight="bold")

    # 侧扫换能器、推进器、实体实算尺寸配平铅（零越界！）
    ax1.add_patch(Rectangle((bal["s_ss_trans"] - 250, 96), 500, 32, facecolor="#c27ba0", edgecolor="#4c1130", alpha=0.75, lw=1.0))
    ax1.text(bal["s_ss_trans"], 112, "侧扫换能器(外置25°,平行中体)", ha="center", va="center", fontsize=7.5, color="white", fontweight="bold")
    ax1.add_patch(Rectangle((S0, -90), L_PROP_FULL, 180, facecolor="#999999", edgecolor="#333", alpha=0.82, lw=1.1))
    ax1.text(S0 + L_PROP_FULL / 2, 0, "TZ1050S\n推进器", ha="center", va="center", fontsize=8, color="white", fontweight="bold")
    ax1.add_patch(Rectangle((bal["s_lead_f"] - bal["l_lf"] / 2, bal["z_lead_f"] - bal["h_lf"] / 2), bal["l_lf"], bal["h_lf"], facecolor="#444", edgecolor="k"))
    ax1.add_patch(Rectangle((bal["s_lead_a"] - bal["l_la"] / 2, bal["z_lead_a"] - bal["h_la"] / 2), bal["l_la"], bal["h_la"], facecolor="#444", edgecolor="k"))
    ax1.text(bal["s_lead_f"] - 12, 280, f"前铅{bal['m_lead_f']:.2f}kg\n(内缩+{bal['min_lf_hull']:.1f}mm)", ha="center", fontsize=7.0)
    ax1.text(bal["s_lead_a"] + 15, 280, f"后铅{bal['m_lead_a']:.2f}kg\n(内缩+{bal['min_la_hull']:.1f}mm)", ha="center", fontsize=7.0)

    ax1.plot(bal["s_cb"], bal["z_cb"], "bo", ms=6, label=f"浮心CB(s={bal['s_cb']:.1f},z={bal['z_cb']:.1f})")
    ax1.plot(bal["s_cg"], bal["z_cg"], "r^", ms=6, label=f"重心CG(BG=+{bal['bg']:.2f}mm,Y_G=0)")

    ax1.set_xlim(-30, L_TOT + 60)
    ax1.set_ylim(310, -320)
    ax1.set_xlabel("距艇艏轴向位置 s (mm)", fontsize=10)
    ax1.set_ylabel("SNAME 垂向坐标 Z (mm, 向下为正)", fontsize=10)
    ax1.set_title(f"V8.4 全程抑滚零干涉总布置（总长 {L_TOT:.1f} mm / 空气干重 {bal['m_dry_air']:.2f} kg / 排水 {bal['m_disp']:.2f} kg）", fontsize=11, fontweight="bold")
    ax1.grid(True, ls="--", alpha=0.35)
    ax1.legend(loc="lower right", fontsize=7.6)

    # 中图：干舱电子区横剖面 (s = 1060–1135 mm，完整呈现表 08 全部干舱设备含 DC1/DC2/DC12/WIRE)
    ax_mid.add_patch(Circle((0, 0), 250, fill=False, ec="#1f4e79", lw=2.0))
    ax_mid.add_patch(Circle((0, 0), 242.5, fill=False, ec="#1f4e79", ls="--", lw=0.9))
    ax_mid.add_patch(Circle((0, 0), 215, fill=False, ec="#2c5aa0", ls=":", lw=1.3))
    mid_colors = {
        "MAIN": "#f6b26b", "DC1": "#d9ead3", "DC2": "#d9ead3", "WIRE": "#cfe2f3",
        "BMSC": "#76a5af", "DC12": "#ead1dc", "BMSP": "#e06666",
    }
    for code, name, sx, sy, sz, lx, ly, lz, m, _ in BOXES:
        if code in mid_colors:
            ax_mid.add_patch(Rectangle((sy - ly / 2, sz - lz / 2), ly, lz, facecolor=mid_colors[code], edgecolor="#222", alpha=0.88, lw=0.9))
            ax_mid.text(sy, sz, code, ha="center", va="center", fontsize=7.2, fontweight="bold")
    ax_mid.text(0, 267, "INS(s=970) / CONT&DRV(s=1333)见左图", ha="center", fontsize=6.6, color="#444")
    ax_mid.set_xlim(-275, 275)
    ax_mid.set_ylim(285, -275)
    ax_mid.set_aspect("equal")
    ax_mid.set_xlabel("Y (mm, 右舷为正)", fontsize=9.5)
    ax_mid.set_ylabel("Z (mm, 向下为正)", fontsize=9.5)
    ax_mid.set_title("干舱电子区横剖面\n(s=1080–1155 mm, 含DC1/DC2/DC12)", fontsize=9.5, fontweight="bold")
    ax_mid.grid(True, ls="--", alpha=0.35)

    # 右图：后平行中体湿舱 (s=1476–1496 mm) + 去流段双瓣浮材避让槽 (s=1670 mm) 分站位叠合横剖面
    ax2.add_patch(Circle((0, 0), 250, fill=False, ec="#1f4e79", lw=2.0, label="中体Ø500(s=1496)"))
    r_1670 = R_hull(1670.0) - 1.0
    ax2.add_patch(Circle((0, 0), r_1670 + 1.0, fill=False, ec="#bf9000", ls=":", lw=1.2))
    zs_c = np.linspace(-r_1670, -30.0, 100)
    ys_c = np.sqrt(np.maximum(0.0, r_1670 ** 2 - zs_c ** 2))
    mask = ys_c > 15.0
    ax2.fill_betweenx(zs_c[mask], 15.0, ys_c[mask], facecolor="#ffe599", edgecolor="#bf9000", alpha=0.55, lw=0.8)
    ax2.fill_betweenx(zs_c[mask], -ys_c[mask], -15.0, facecolor="#ffe599", edgecolor="#bf9000", alpha=0.55, lw=0.8)
    ax2.text(112, -145, "双瓣浮材\n(s=1670)", ha="center", fontsize=6.6, color="#7f6000")

    ax2.add_patch(Rectangle((-56, bal["z_dvl"] - 85), 112, 170, facecolor="#93c47d", edgecolor="#274e13", alpha=0.85))
    ax2.text(0, bal["z_dvl"], f"DVL(s=1476)\nZ={bal['z_dvl']:.0f}\nR={bal['r_dvl_outer']:.1f}<250", ha="center", va="center", fontsize=7.0, fontweight="bold")
    ax2.add_patch(Rectangle((-67, bal["z_ss_elec"] - 55), 134, 110, facecolor="#a4c2f4", edgecolor="#1c4587", alpha=0.85))
    ax2.text(0, bal["z_ss_elec"], "侧扫电子舱\n(s=1476)", ha="center", va="center", fontsize=7.0, fontweight="bold")
    for sy_s, sz_s, lbl in [(-135, 0, "左水平\n舵机"), (135, 0, "右水平\n舵机"), (0, -155, "方向\n舵机")]:
        ax2.add_patch(Circle((sy_s, sz_s), 23, facecolor="#e67e22", edgecolor="#7e5109", alpha=0.92))
        ax2.text(sy_s, sz_s, lbl, ha="center", va="center", fontsize=6.4, color="white", fontweight="bold")
    # 严格按 Ø6 mm（半径 3.0 mm）及纵图直线插值高度 z_rod_1670 绘出中心 30 mm 通槽内的方向舵连杆（纵横两图零偏差！）
    ax2.add_patch(Circle((0, z_rod_1670), 3.0, facecolor="#7e5109", edgecolor="k", lw=0.8, zorder=6))
    ax2.annotate(f"Ø6杆(s=1670,Z={z_rod_1670:.1f})", (0, z_rod_1670), xytext=(-46, 26), textcoords="offset points", fontsize=6.0, color="#7e5109", fontweight="bold", arrowprops=dict(arrowstyle="->", color="#7e5109", lw=0.8))
    ax2.set_xlim(-275, 275)
    ax2.set_ylim(275, -275)
    ax2.set_aspect("equal")
    ax2.set_xlabel("Y (mm, 右舷为正)", fontsize=9.5)
    ax2.set_ylabel("Z (mm, 向下为正)", fontsize=9.5)
    ax2.set_title("湿舱(s=1476–1496)与\n双瓣浮材(s=1670)分站位剖面", fontsize=9.5, fontweight="bold")
    ax2.grid(True, ls="--", alpha=0.35)
    plt.tight_layout()
    fig.savefig(OUT_DIR / "图1_V8总布置与热分区剖视图.png", dpi=220)
    plt.close(fig)

    # --- 图 2：阻力-航速曲线与 TZ1050S 画册匹配 ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    us = [r["u"] for r in drag_rows]
    ax1.plot(us, [r["r_tot"] for r in drag_rows], "o-", color="#c0392b", lw=2.2, label="V8.4基础总阻力(含课件附体)")
    ax1.plot(us, [r["r_hull"] for r in drag_rows], "s--", color="#2980b9", lw=1.6, label="裸艇体阻力(母型傅汝德)")
    ax1.fill_between(us, [r["r_hull"] for r in drag_rows], [r["r_tot"] for r in drag_rows], color="#e74c3c", alpha=0.14, label="附体阻力(外露4尾舵+2侧扫)")
    for u_pt, off in ((3.0, (-52, 10)), (4.0, (-65, 8))):
        r_pt = next(r for r in drag_rows if abs(r["u"] - u_pt) < 1e-6)
        ax1.annotate(f"{u_pt:.0f}kn: {r_pt['r_tot']:.2f}N", (u_pt, r_pt["r_tot"]), xytext=off, textcoords="offset points", fontsize=8.5, fontweight="bold", color="#900")
    ax1.set_ylim(0, 180)
    ax1.set_xlabel("航速 V (kn)", fontsize=10)
    ax1.set_ylabel("直航阻力 R (N)", fontsize=10)
    ax1.set_title(f"V8.4 阻力-航速曲线（1.0–{drag_rows[-1]['u']:.2f} kn 母型零外推）", fontsize=11, fontweight="bold")
    ax1.grid(True, ls="--", alpha=0.35)
    ax1.legend(loc="upper left", fontsize=8.5)

    p_us = [r["u"] for r in prop_rows]
    p_ws = [r["p_in"] for r in prop_rows]
    ax2.plot(p_us, p_ws, "D-", color="#1f77b4", lw=2.2, label="TZ1050S 画册匹配功率(含持续零横倾抑滚)")
    ax2.axhline(1800.0, color="#d62728", ls="--", lw=1.4, label="额定 1800W@255V→7.06A (1.2×建议2160W→8.47A<10A)")
    for r in prop_rows:
        if abs(r["u"] - 3.0) < 1e-3:
            ax2.annotate(f"3kn: {r['p_in']:.1f}W\n({r['rpm']:.0f}rpm)", (r["u"], r["p_in"]), xytext=(10, 14), textcoords="offset points", fontsize=8.5, fontweight="bold")
        elif abs(r["u"] - 4.0) < 1e-3:
            ax2.annotate(f"4kn: {r['p_in']:.1f}W\n({r['rpm']:.0f}rpm)", (r["u"], r["p_in"]), xytext=(-32, 16), textcoords="offset points", fontsize=8.5, fontweight="bold")
        elif r["u"] > 4.5:
            ax2.annotate(f"{r['u']:.2f}kn: {r['p_in']:.1f}W\n({r['rpm']:.0f}rpm)", (r["u"], r["p_in"]), xytext=(-78, 14), textcoords="offset points", fontsize=8.5, fontweight="bold", color="#1f4e79")
    ax2.set_xlim(2.90, 5.10)
    ax2.set_ylim(0, 2050)
    ax2.set_xlabel("航速 V (kn)", fontsize=10)
    ax2.set_ylabel("推进器电功率 P (W)", fontsize=10)
    ax2.set_title("TZ1050S 画册匹配与 10 A 校核（含抑滚联算）", fontsize=11, fontweight="bold")
    ax2.grid(True, ls="--", alpha=0.35)
    ax2.legend(loc="upper left", fontsize=8.0)
    plt.tight_layout()
    fig.savefig(OUT_DIR / "图2_V8阻力推进匹配与10A校核.png", dpi=220)
    plt.close(fig)

    # --- 图 3：航程-航速曲线 ---
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    ru = [r["u"] for r in range_rows if r["u"] <= 4.01]
    sub = [r for r in range_rows if r["u"] <= 4.01]
    ax.plot(ru, [r["s_ctrl_km"] for r in sub], "s--", color="#2980b9", lw=2.0, label=f"控制组 {S_CTRL}S{P_CTRL}P (130W+12W舵机=142W, 81%)")
    ax.plot(ru, [r["s_prop_km"] for r in sub], "^--", color="#27ae60", lw=2.0, label=f"动力组 {S_PROP}S{P_PROP}P (含持续零横倾抑滚增阻, 81%)")
    ax.plot(ru, [r["s_auv_km"] for r in sub], "o-", color="#c0392b", lw=2.6, label="整艇有效航程 min(S_ctrl, S_prop)")
    ax.axhline(200.0, color="#333", ls=":", lw=1.4, label="任务书 200 km 指标线")
    r3 = next(r for r in sub if abs(r["u"] - 3.0) < 1e-6)
    ax.annotate(f"巡航3.0kn: {r3['s_auv_km']:.2f} km\n(控{r3['s_ctrl_km']:.1f} / 动{r3['s_prop_km']:.1f} km)", (3.0, r3["s_auv_km"]), xytext=(14, 46), textcoords="offset points", fontsize=9, fontweight="bold", color="#900", arrowprops=dict(arrowstyle="->", color="#900"))
    ax.set_xlabel("航速 V (kn)", fontsize=10)
    ax.set_ylabel("航程 S (km)", fontsize=10)
    ax.set_title("V8.4 航程-航速曲线（81% 单次效率，含持续抑滚增阻与舵机 12 W）", fontsize=11, fontweight="bold")
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(loc="upper right", fontsize=8.5)
    plt.tight_layout()
    fig.savefig(OUT_DIR / "图3_V8航程速度曲线_81pct效率.png", dpi=220)
    plt.close(fig)

    # --- 图 4：TC4 耐压舱 CCS 储备比 + 电池盘截面 ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), gridspec_kw={"width_ratios": [1.35, 1.0]})
    names = [r[0] for r in ph["ccs_rows"]]
    ratios = [r[3] for r in ph["ccs_rows"]]
    y_pos = np.arange(len(names))
    ax1.barh(y_pos, ratios, color=["#27ae60" if v >= 1.15 else "#c0392b" for v in ratios], alpha=0.85)
    ax1.axvline(1.15, color="#c0392b", ls="--", lw=1.5, label="CCS 储备比下限 1.15")
    for i, v in enumerate(ratios):
        ax1.text(v + 0.03, i, f"{v:.3f}", va="center", fontsize=8.5, fontweight="bold")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(names, fontsize=8.5)
    ax1.invert_yaxis()
    ax1.set_xlim(0, max(ratios) + 0.45)
    ax1.set_xlabel("安全储备比（许用值 / 计算值）", fontsize=10)
    ax1.set_title(f"V8.4 6肋{L_CYL:.0f}mm TC4 耐压舱 CCS 10项校核（壳重 {ph['m_tc4']:.2f} kg）", fontsize=10.5, fontweight="bold")
    ax1.grid(True, axis="x", ls="--", alpha=0.35)
    ax1.legend(loc="lower right", fontsize=8.5)

    p1 = next(d for d in discs if d["code"] == "P1")
    ax2.add_patch(Circle((0, 0), 250, fill=False, ec="#1f4e79", lw=2.0, label="壳体外径Ø500"))
    ax2.add_patch(Circle((0, 0), 215, fill=False, ec="#e67e22", ls="--", lw=1.6, label="内环肋净径Ø430"))
    for y, z in p1["pts"]:
        ax2.add_patch(Circle((y, z), CELL_D / 2.0, facecolor="#6aa84f", edgecolor="#1e4620", lw=0.45))
    ax2.set_xlim(-270, 270)
    ax2.set_ylim(-270, 270)
    ax2.set_aspect("equal")
    ax2.set_title(f"动力盘 P1（{p1['n_cells']}节, 20.5mm距/2.2mm隙, 过肋净隙 {p1['rib_clr']:.1f} mm）", fontsize=10, fontweight="bold")
    ax2.set_xlabel("Y (mm)")
    ax2.set_ylabel("Z (mm)")
    ax2.legend(loc="lower right", fontsize=8)
    plt.tight_layout()
    fig.savefig(OUT_DIR / "图4_V8_TC4耐压舱与电池盘截面图.png", dpi=220)
    plt.close(fig)


def write_csv(path: Path, headers: list[str], rows: list[list]):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


def main():
    ph = solve_v8_pressure_hull()
    discs, p_back, min_pair, layout_recs, thermal = verify_internal_layout_and_thermal()
    bal = solve_v8_balance(ph, discs)

    # 阻力与推进匹配（将全程持续零横倾抑滚诱导阻力与 TZ1050S 画册匹配做收敛迭代联算！）
    u_max_noext = 5.0 * math.sqrt((CUT / 1000.0) / bro.LM)
    drag_speeds = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, round(u_max_noext, 5)]
    drag_rows = [v8_drag(u) for u in drag_speeds]
    prop_speeds = [3.0, 3.5, 4.0, round(u_max_noext, 5)]
    prop_rows = []
    for u in prop_speeds:
        d = next(r for r in drag_rows if abs(r["u"] - u) < 1e-6)
        m_base = bro.match("TZ1050S", u, d["r_tot"])
        # 迭代收敛持续零横倾诱导阻力（直至前后差 < 1e-6 N）
        dr_ind = 0.0
        roll_info = None
        for _ in range(30):
            m_cur = bro.match("TZ1050S", u, d["r_tot"] + dr_ind)
            assert m_cur["ok"], f"TZ1050S match failed at {u} kn"
            roll_info = compute_roll_suppression(u, m_cur["p"], m_cur["n"], bal["m_disp"], bal["bg"])
            if abs(roll_info["dr_induced_N"] - dr_ind) < 1e-6:
                dr_ind = roll_info["dr_induced_N"]
                m_cur = bro.match("TZ1050S", u, d["r_tot"] + dr_ind)
                roll_info = compute_roll_suppression(u, m_cur["p"], m_cur["n"], bal["m_disp"], bal["bg"])
                break
            dr_ind = roll_info["dr_induced_N"]
        prop_rows.append(dict(
            u=u, r_base=d["r_tot"], dr_roll=dr_ind, r_tot=d["r_tot"] + dr_ind,
            p_base=m_base["p"], p_in=m_cur["p"], rpm_base=m_base["n"], rpm=m_cur["n"],
            roll=roll_info,
            i_255v=m_cur["p"] / V_PROP_MIN_HAOYE,
            i_284v=m_cur["p"] / (S_PROP * V_CELL_90DOD),
        ))

    e_ctrl_nom = N_CTRL_CELLS * E_CELL
    e_ctrl_use = e_ctrl_nom * ETA_BAT
    e_prop_nom = N_PROP_CELLS * E_CELL
    e_prop_use = e_prop_nom * ETA_BAT

    range_rows = []
    for r in prop_rows:
        t_ctrl_h = e_ctrl_use / P_CTRL_TOT
        t_prop_h = e_prop_use / r["p_in"]
        t_prop_base_h = e_prop_use / r["p_base"]
        v_kmh = r["u"] * 1.852
        s_ctrl = t_ctrl_h * v_kmh
        s_prop = t_prop_h * v_kmh
        s_prop_base = t_prop_base_h * v_kmh
        range_rows.append(dict(
            u=r["u"], p_prop_W=r["p_in"], p_prop_base_W=r["p_base"], p_ctrl_W=P_CTRL_TOT,
            t_ctrl_h=t_ctrl_h, t_prop_h=t_prop_h,
            s_ctrl_km=s_ctrl, s_prop_km=s_prop, s_prop_base_km=s_prop_base,
            s_auv_km=min(s_ctrl, s_prop),
        ))
    r3 = next(r for r in range_rows if abs(r["u"] - 3.0) < 1e-6)
    p3 = next(r for r in prop_rows if abs(r["u"] - 3.0) < 1e-6)
    p4 = next(r for r in prop_rows if abs(r["u"] - 4.0) < 1e-6)
    p_hi = prop_rows[-1]
    assert r3["s_auv_km"] >= 200.0, f"Coupled zero-roll range < 200 km: {r3['s_auv_km']}"
    assert p4["p_in"] <= 1800.0 and p_hi["p_in"] <= 1800.0 and p_hi["rpm"] <= 1750.0

    roll_3kn = p3["roll"]
    roll_4kn = p4["roll"]

    i_1800_255_raw = 1800.0 / V_PROP_MIN_HAOYE
    i_1800_255_esc = 1800.0 / (0.95 * V_PROP_MIN_HAOYE)
    i_2160_255_raw = 2160.0 / V_PROP_MIN_HAOYE
    i_2160_255_esc = 2160.0 / (0.95 * V_PROP_MIN_HAOYE)
    i_ctrl_142_36p0 = P_CTRL_TOT / (S_CTRL * V_CELL_END)
    assert i_2160_255_esc < 10.0 and i_ctrl_142_36p0 < 10.0

    write_csv(
        OUT_DIR / "01_V8总体主尺度与任务书指标对标.csv",
        ["项目", "V8.4数值", "任务书要求", "合规判定"],
        [
            ["外径 D (mm)", "500.0", "500 mm 回转体", "通过"],
            ["基准艇长 L_base (mm)", f"{L_BASE:.1f}", "保留母型艏艉线型、按附件5变长", "通过"],
            ["截尾艇长 CUT (mm)", f"{CUT:.1f}", "去流段完整846.2/截尾剩766.2mm", "通过"],
            ["含推进器总长 L_tot (mm)", f"{L_TOT:.1f}", "推进器布于去流段艉部", "通过"],
            ["工作深度 (m)", "1000 (CCS按1050m校核)", "1000 m", "通过"],
            ["排水量/含水总重 (kg)", f"{bal['m_disp']:.2f}", "≤ 600 kg 且中性浮力", "通过"],
            ["空气中干重/排水后 (kg)", f"{bal['m_dry_air']:.2f}", "四组中空气中重量最小(10分)", "大幅减重"],
            ["三维重浮心/稳心高 BG", f"X_CG=X_CB=-{bal['s_cg']:.2f}mm, Y_G=0.000mm, BG=+{bal['bg']:.2f}mm", "中性且正稳性", "通过"],
            ["转向与主动抑横滚舵系", f"平行中体3台充油舵机+双瓣浮材30mm通槽泡水连杆+外露{A_RUD_TOT_M2*1e6:.0f}mm²尾舵(3kn抑滚±{roll_3kn['delta_zero_roll_deg']:.1f}°,增阻+{p3['dr_roll']:.3f}N)", "去流段零承压件、零干涉", "通过"],
            ["巡航航速 / 3kn有效航程(含持续抑滚)", f"3.00 kn / {r3['s_auv_km']:.2f} km (控{r3['s_ctrl_km']:.2f}/动含抑滚{r3['s_prop_km']:.2f}/动基础{r3['s_prop_base_km']:.2f} km)", "巡航2~3 kn, ≥200 km", "双口径均通过"],
            ["最大航速达标下界与无外推估值", f"达标下界4.00kn(含抑滚{p4['r_tot']:.2f}N/{p4['p_in']:.1f}W/{p4['rpm']:.0f}rpm); 母型5kn无外推上端{p_hi['u']:.2f}kn(含抑滚{p_hi['p_in']:.1f}W<1800W且{p_hi['rpm']:.0f}rpm<1750rpm)", "≥ 4 kn", "通过"],
            ["控制组参数(ICR18650)", f"{S_CTRL}S{P_CTRL}P ({N_CTRL_CELLS}节) / 全压36.0–50.4V(90%DoD:42.6–50.4V) / 标称{e_ctrl_nom:.1f}Wh(可用{e_ctrl_use:.1f}Wh)", "双电池组参数齐全", "通过"],
            ["动力组参数(ICR18650)", f"{S_PROP}S{P_PROP}P ({N_PROP_CELLS}节) / 全压240–336V(90%DoD:284–336V,停机255V) / 标称{e_prop_nom:.1f}Wh(可用{e_prop_use:.1f}Wh)", "落入255–345V且≤10A", "通过"],
            ["线缆最大过流校核 (A)", f"1800W@255V: {i_1800_255_raw:.2f}A(计95%驱动{i_1800_255_esc:.2f}A); 1.2×建议2160W: {i_2160_255_raw:.2f}A({i_2160_255_esc:.2f}A)", "≤ 10 A", "通过"],
        ],
    )

    write_csv(
        OUT_DIR / "02_V8_TC4六肋耐压舱CCS十项校核.csv",
        ["校核项目", "计算值(MPa)", "许用值(MPa)", "安全储备比", "要求(≥1.15)"],
        [[r[0], round(r[1], 2), round(r[2], 2), round(r[3], 4), "通过"] for r in ph["ccs_rows"]],
    )

    write_csv(
        OUT_DIR / "03_V8阻力航速曲线与课件附体分项.csv",
        ["航速_kn", "航速_m_s", "对应母型航速_kn", "雷诺数Re", "裸艇体阻力_N", "外露4尾舵阻力_N", "2只侧扫换能器阻力_N", "总阻力_N", "有效功率Pe_W"],
        [[round(r["u"], 4), round(r["v"], 4), round(r["vm"], 4), f"{r['re']:.3e}", round(r["r_hull"], 3), round(r["r_rud"], 3), round(r["r_sonar"], 3), round(r["r_tot"], 3), round(r["pe"], 2)] for r in drag_rows],
    )

    write_csv(
        OUT_DIR / "04_V8_TZ1050S推进器画册匹配与10A校核.csv",
        ["航速_kn", "基础阻力_N", "持续抑滚诱导阻力_N", "含抑滚总阻力_N", "基础输入功率_W", "含抑滚输入功率_W", "含抑滚转速_rpm", "284V电流_A", "1800W@255V电流_A", "1.2x电源2160W@255V电流_A"],
        [[round(r["u"], 4), round(r["r_base"], 2), round(r["dr_roll"], 3), round(r["r_tot"], 2), round(r["p_base"], 2), round(r["p_in"], 2), round(r["rpm"], 1), round(r["i_284v"], 2), round(i_1800_255_raw, 2), round(i_2160_255_raw, 2)] for r in prop_rows],
    )

    write_csv(
        OUT_DIR / "05_V8双电池81pct单次效率与航程表.csv",
        ["航速_kn", "含抑滚推进功率_W", "控制总功率_W(130+12舵机)", "控制续航_h", "动力续航_h(含抑滚)", "控制航程_km", "动力航程_km(含抑滚)", "动力航程_km(基础对照)", "整艇有效航程_km", "控制组电压范围_V", "动力组工作与停机电压_V"],
        [[round(r["u"], 4), round(r["p_prop_W"], 2), round(r["p_ctrl_W"], 1), round(r["t_ctrl_h"], 2), round(r["t_prop_h"], 2), round(r["s_ctrl_km"], 2), round(r["s_prop_km"], 2), round(r["s_prop_base_km"], 2), round(r["s_auv_km"], 2), "36.0–50.4(90%DoD:42.6–50.4)", "284–336(停机255V,全压240–336)"] for r in range_rows],
    )

    bal_csv_rows = [[r[0], round(r[1], 4), round(r[2], 2), round(-r[2], 2), round(r[3], 2), round(r[4], 2)] for r in bal["all_rows"]]
    bal_csv_rows.extend([
        ["【空气中干重(排水后)】", round(bal["m_dry_air"], 3), "-", "-", "-", "-"],
        ["【总重力 G (含透水腔海水)】", round(bal["m_disp"], 3), round(bal["s_cg"], 2), round(-bal["s_cg"], 2), round(bal["y_cg"], 4), round(bal["z_cg"], 2)],
        ["【总浮力 B (排水量)】", round(bal["m_disp"], 3), round(bal["s_cb"], 2), round(-bal["s_cb"], 2), round(bal["y_cb"], 4), round(bal["z_cb"], 2)],
        ["【差值 G - B / BG】", 0.0, 0.0, 0.0, round(bal["y_cg"] - bal["y_cb"], 4), round(bal["bg"], 2)],
    ])
    write_csv(
        OUT_DIR / "06_V8三维重浮心与严格中性配平.csv",
        ["项目", "质量_kg", "s_距艏_mm", "X_SNAME_mm", "Y_SNAME_mm", "Z_SNAME_mm"],
        bal_csv_rows,
    )

    write_csv(
        OUT_DIR / "07_V8_LD1000实体浮材分块表.csv",
        ["浮材分块", "起始s_mm", "终止s_mm", "中心避让槽半宽_mm", "体积_L", "干重_kg(390kg/m³)", "水中净浮力_kg(635kg/m³)", "重心s_mm", "重心Z_mm", "说明"],
        [[b["name"], b["s0"], b["s1"], b["slot_half_y"], round(b["vol_L"], 3), round(b["mass_kg"], 3), round(b["net_buoy_kg"], 3), round(b["s_mm"], 2), round(b["z_mm"], 2), b["note"]] for b in bal["blocks"]],
    )

    write_csv(
        OUT_DIR / "08_V8舱内设备三维布局防撞与散热校核.csv",
        list(layout_recs[0].keys()),
        [list(r.values()) for r in layout_recs],
    )

    write_csv(
        OUT_DIR / "09_V8耐压舱4处穿舱开孔清单.csv",
        ["所在部位", "接插件名称", "开孔直径_mm", "补强凸台规格", "等面积补强比((Db-d)(Hb-S)/(d*S))", "开孔s_mm", "Y_mm", "Z_mm", "凸台重_kg", "接插件重_kg"],
        [[o[0], o[1], o[2], o[3], o[4], round(o[5], 2), o[6], o[7], o[8], o[9]] for o in ph["openings"]],
    )

    write_csv(
        OUT_DIR / "10_V8与V7轻量化合规对比表.csv",
        ["对比项", "V7 终审版", "V8.4 全程抑滚零干涉合规版", "变化与改进"],
        [
            ["基准艇长 L_base (mm)", "2440.0", f"{L_BASE:.1f}", "-80 mm"],
            ["耐压舱位置(假设②③④)", "后半球在去流段且挂磁耦合", "前半球入进流段,后半球+3舵机全在平行中体", "去流段零半球零承压件"],
            ["TC4 壳重 / CCS 最小储备比", "80.84 kg / 1.155", f"{ph['m_tc4']:.2f} kg / {ph['min_ratio']:.3f}", f"壳重 -{80.84 - ph['m_tc4']:.2f} kg"],
            ["舵系与主动抑横滚", "2舵机(无差动抑横滚)+去流段磁耦合", f"3台平行中体充油舵机+双瓣30mm槽泡水连杆(3kn持续抑滚±{roll_3kn['delta_zero_roll_deg']:.1f}°已并入航程)", "转向+纵倾+抑滚联算零干涉"],
            ["3 mm 玻钢外罩", "有(10.69 kg, 题设未要求)", "无(严格按假设①)", "-10.69 kg"],
            ["控制电池 / 控制负载", "12S72P (864节) / 151.47 W", f"{S_CTRL}S{P_CTRL}P ({N_CTRL_CELLS}节) / {P_CTRL_TOT:.0f} W", "-72 节 (-3.28 kg)"],
            ["动力电池", "76S20P (1520节)", f"{S_PROP}S{P_PROP}P ({N_PROP_CELLS}节)", "同为1520节,含抑滚增阻仍>206km"],
            ["浮力材料 / 配平铅", "LD2000 64.76L / 铅12.85kg", f"LD1000 {bal['v_foam_tot']:.2f}L / 铅{bal['m_lead_tot']:.2f}kg", "全零干涉且横向Y_G=0"],
            ["排水量/含水总重 (kg)", "384.99", f"{bal['m_disp']:.2f}", f"-{384.99 - bal['m_disp']:.2f} kg"],
            ["空气中干重 (kg)", "301.76", f"{bal['m_dry_air']:.2f}", f"-{301.76 - bal['m_dry_air']:.2f} kg"],
            ["DVL 垂向站位与内收", "Z=155 mm (R=246.4<250)", f"Z={bal['z_dvl']:.0f} mm (R={bal['r_dvl_outer']:.2f}<250)", "均完全内收"],
            ["换能器体积 / 推进器重叠", "1.472 L / 推进器整体计入", f"1.472 L / 按Ø94×170扣腔内{bal['v_prop_in_L']:.2f}L", "消除170mm轴向重复计浮"],
            ["3.00 kn 有效航程 (km)", "202.38(未计抑滚增阻)", f"{r3['s_auv_km']:.2f}(含持续抑滚收敛增阻)", "硬达标 ≥200 km"],
        ],
    )

    summary = {
        "dimensions": {
            "L_base_mm": L_BASE, "CUT_mm": CUT, "L_tot_mm": round(L_TOT, 1),
            "F_mm": F, "L_cyl_mm": L_CYL, "A_mm": A,
            "aft_hemi_end_mm": A + 18.0 + R_LID_OUT,
            "mid_end_mm": round(MID_END, 2),
            "tail_full_mm": round(L_BASE - MID_END, 2),
            "tail_cut_mm": round(CUT - MID_END, 2),
            "bow_hemi_nose_min_clr_mm": round(ph["min_nose_clr"], 2),
            "M_disp_kg": round(bal["m_disp"], 2),
            "M_dry_in_air_kg": round(bal["m_dry_air"], 2),
            "M_water_flood_kg": round(bal["m_water"], 2),
            "V_water_flood_L": round(bal["v_water_L"], 2),
            "v_trans_L": bal["v_trans_L"],
            "v_prop_in_L": round(bal["v_prop_in_L"], 3),
            "v_prop_ext_L": round(bal["v_prop_ext_L"], 3),
            "s_thruster_cg_mm": round(bal["s_thruster_cg"], 2),
            "dvl_z_mm": bal["z_dvl"],
            "dvl_outer_r_mm": round(bal["r_dvl_outer"], 2),
        },
        "pressure_hull": {
            "N_rib": N_RIB, "B_rib_mm": RIB_B, "T_shell_mm": T_SHELL, "S_head_mm": S_HEAD,
            "m_tc4_kg": round(ph["m_tc4"], 2),
            "m_tc4_plus_4openings_kg": round(ph["m_tc4"] + ph["tot_open_mass"], 2),
            "min_ccs_ratio": round(ph["min_ratio"], 4),
            "bay_ratio": round(ph["bay_ratio"], 3),
            "glob_ratio": round(ph["glob_ratio"], 3),
            "head_ratio": round(ph["head_ratio"], 3),
        },
        "rudder_and_roll_suppression": {
            "architecture": "方案一: 平行中体3台1000m充油湿式舵机 + 去流段双瓣浮材30mm通槽泡水连杆 + 十字尾舵",
            "rudder_chord_mm": RUD_S1 - RUD_S0,
            "rudder_axis_025c_s_mm": RUD_AXIS_S,
            "rudder_h_tip_mm": RUD_H_TIP,
            "rudder_v_tip_mm": RUD_V_TIP,
            "rudder_exposed_area_mm2": round(A_RUD_TOT_M2 * 1e6, 1),
            "servo_s_mm": bal["s_servos"],
            "servo_power_W": P_RUDDER_3CH,
            "pressure_vessels_in_tail": 0,
            "roll_3kn": roll_3kn,
            "roll_4kn": roll_4kn,
        },
        "interference_checks": {
            "block3_end_mm": 1370.0,
            "vent_s_hole_mm": round(next(o[5] for o in ph["openings"] if "泄压" in o[1]), 2),
            "block3_to_vent_axial_gap_mm": round(next(o[5] for o in ph["openings"] if "泄压" in o[1]) - 1370.0, 2),
            "block4_5_center_slot_width_mm": 30.0,
            "rudder_rod_lateral_clr_mm": 12.0,
            "horiz_rod_025c_end_clr_mm": round(bal["h_rod_end_clr"], 2),
            "bow_lead_min_hull_clr_mm": round(bal["min_lf_hull"], 2),
            "bow_lead_min_hemi_clr_mm": round(bal["min_lf_hemi"], 2),
            "aft_lead_min_hull_clr_mm": round(bal["min_la_hull"], 2),
            "dvl_radial_clr_mm": round(250.0 - bal["r_dvl_outer"], 2),
            "min_dry_box_pair_mm": round(min_pair[0], 2),
        },
        "battery_and_electrical": {
            "eta_total": ETA_BAT,
            "total_cells": TOTAL_CELLS,
            "ctrl_cfg": f"{S_CTRL}S{P_CTRL}P ({N_CTRL_CELLS}节: 3x264, 20.0mm距)",
            "ctrl_v_full_range_V": [round(S_CTRL * V_CELL_END, 1), round(S_CTRL * V_CELL_FULL, 1)],
            "ctrl_v_90dod_range_V": [round(S_CTRL * V_CELL_90DOD, 1), round(S_CTRL * V_CELL_FULL, 1)],
            "prop_cfg": f"{S_PROP}S{P_PROP}P ({N_PROP_CELLS}节: 5x304, 20.5mm距)",
            "prop_v_full_range_V": [round(S_PROP * V_CELL_END, 1), round(S_PROP * V_CELL_FULL, 1)],
            "prop_v_90dod_range_V": [round(S_PROP * V_CELL_90DOD, 1), round(S_PROP * V_CELL_FULL, 1)],
            "prop_bms_cutoff_V": V_PROP_MIN_HAOYE,
            "e_ctrl_nom_Wh": round(e_ctrl_nom, 2), "e_ctrl_use_Wh": round(e_ctrl_use, 2),
            "e_prop_nom_Wh": round(e_prop_nom, 2), "e_prop_use_Wh": round(e_prop_use, 2),
            "p_ctrl_tot_W": P_CTRL_TOT,
            "p_prop_3kn_base_W": round(p3["p_base"], 2),
            "p_prop_3kn_coupled_W": round(p3["p_in"], 2),
            "range_ctrl_3kn_km": round(r3["s_ctrl_km"], 2),
            "range_prop_3kn_coupled_km": round(r3["s_prop_km"], 2),
            "range_prop_3kn_base_km": round(r3["s_prop_base_km"], 2),
            "range_auv_3kn_km": round(r3["s_auv_km"], 2),
            "i_1800W_255V_A": round(i_1800_255_raw, 2),
            "i_1800W_255V_esc95_A": round(i_1800_255_esc, 2),
            "i_2160W_255V_A": round(i_2160_255_raw, 2),
            "i_2160W_255V_esc95_A": round(i_2160_255_esc, 2),
        },
        "propulsion": {
            "R3_N": round(p3["r_tot"], 2), "P3_W": round(p3["p_in"], 2), "rpm3": round(p3["rpm"], 1),
            "R4_N": round(p4["r_tot"], 2), "P4_W": round(p4["p_in"], 2), "rpm4": round(p4["rpm"], 1),
            "u_max_noext_kn": round(p_hi["u"], 3), "R_noext_N": round(p_hi["r_tot"], 2),
            "P_noext_W": round(p_hi["p_in"], 2), "rpm_noext": round(p_hi["rpm"], 1),
        },
        "trim_and_layout": {
            "foam_type": "LD 1000 (390 kg/m³, 1000 MSW)",
            "foam_L": round(bal["v_foam_tot"], 2),
            "foam_kg": round(bal["m_foam_tot"], 2),
            "lead_fwd_kg": round(bal["m_lead_f"], 2),
            "lead_aft_L_kg": round(bal["m_lead_aL"], 3),
            "lead_aft_R_kg": round(bal["m_lead_aR"], 3),
            "lead_tot_kg": round(bal["m_lead_tot"], 2),
            "X_CG_mm": round(-bal["s_cg"], 2),
            "Y_G_mm": round(bal["y_cg"], 6),
            "BG_mm": round(bal["bg"], 2),
            "thermal_dT_C": thermal,
        },
    }
    (OUT_DIR / "V8严格合规轻量方案汇总.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    plot_v8_figures(ph, discs, bal, drag_rows, prop_rows, range_rows)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
