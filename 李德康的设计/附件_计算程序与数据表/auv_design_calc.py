"""R4 课程方案计算，单位 mm、kg、L。假设及未建模范围见报告。"""

from __future__ import annotations
import csv
import json
import math
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import numpy as np

OUT_DIR = Path(__file__).resolve().parent


def status(ok):
    return "通过" if ok else "不通过"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


BOW_END = 420.0
ROOT_GAP = 3.0

# ============================================================================
# 1. 内联原始数据源（母型试验、CCS 2018 规范曲线、昊野 TZ1050S 画册）
# ============================================================================
LM, DM = 2.34, 0.26
D_AUV = 0.50
K = D_AUV / DM  # 500 / 260 = 1.923076923
RHO_SW = 1.025  # kg/L (任务书规定 1025 kg/m³)
RHO_FOAM = 0.390  # kg/L (LD 1000: 390 kg/m³, 净浮力 635 kg/m³, 1000 MSW)
RHO_LEAD = 11.34  # kg/L
RHO_CFRP = 1.60  # kg/L (2.0 mm 碳纤维环氧流线外罩)
RHO_AL = 2.70  # kg/L (6061-T6 铝合金承力骨架与导热托架)
RHO_TI = 4.43e-6  # kg/mm³ (TC4 钛合金 4430 kg/m³)
NU = 1.307e-6  # m²/s (10℃ 海水运动黏度)
KN = 1.852 / 3.6  # 0.514444 m/s per kn
G = 9.80665
# 任务书表 1 & 附件 2 母型数据（x 间隔 44 mm）
MOTHER_TRIAL = [3.72, 8.13, 14.20, 21.89, 31.21, 42.12, 54.64, 68.74, 84.42]
MOTHER_RADII = [
    10.57009346,
    31.95327103,
    52.24299065,
    70.10280374,
    84.19626168,
    96.58878505,
    107.15887850,
    115.78504673,
    122.22429907,
    126.96261682,
    130.0,
]
MOTHER_SPEEDS = [1.0 + 0.5 * i for i in range(len(MOTHER_TRIAL))]
# 附件 3 第 45 页 TZ1050S 推进器正向实测曲线数字化（4 kgf 起，步长 2 kgf，p5 末点 23 kgf）
TZ1050S_RAW = {
    "rpm_max": 1750.0,
    "watts_max": 1800.0,
    "n3": [332.5, 353, 370, 385, 399, 412, 424, 436, 446, 456, 466.5, 475, 483.5, 491],
    "n5": [383, 401, 414, 428, 442, 453, 465, 476, 487, 496, 505],
    "p3": [215, 229, 243, 261, 277, 296, 316, 334, 356, 378, 402, 425, 448.5, 473],
    "p5": [237, 255, 276.5, 298.5, 322.5, 348, 373, 398, 423, 449, 462],
}
# CCS 2018 规范压力口径（1050 m 规范设计深度）
P_DESIGN = 1025.0 * G * 1050.0 / 1e6  # 设计外压 P = 10.554 MPa
P_CALC = 1.5 * P_DESIGN  # 规范计算压力 Pj = 1.5 P = 15.832 MPa
P_GLOB_LIM = 1.2 * P_CALC  # 整体失稳许用限值 1.2 Pj = 18.998 MPa
FY_TC4 = 825.0  # TC4 屈服强度 (MPa)
E_TC4 = 110000.0  # TC4 弹性模量 (MPa)
# CCS 2018 图 4.3.4.1 材料物理非线性修正系数 Cs 矢量控制点
_CCS_CUBES = [
    [(235.552, 87.655), (235.552, 87.655), (272.735, 121.466), (302.811, 208.042)],
    [(302.811, 208.042), (302.811, 208.042), (351.840, 338.676), (374.381, 360.704)],
    [(374.381, 360.704), (374.381, 360.704), (399.590, 408.537), (460.754, 431.239)],
]


def _lerp_pts(x: float, pts: list[tuple[float, float]]) -> float:
    for (s, u), (t, v) in zip(pts, pts[1:]):
        if s <= x <= t:
            return u + (v - u) * (x - s) / (t - s)
    raise ValueError(f"{x} out of range")


def interp_linear(xs: list[float], ys: list[float], x: float) -> float:
    """线性插值（禁止越界外推）。"""
    if not (xs[0] - 1e-9 <= x <= xs[-1] + 1e-9):
        raise ValueError(f"{x} 超出插值区间 [{xs[0]}, {xs[-1]}]")
    for i in range(1, len(xs)):
        if x <= xs[i] + 1e-9:
            return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return ys[-1]


@lru_cache(None)
def ccs_cs(ratio: float) -> float:
    x = 173.279 + (460.754 - 173.279) * ratio / 3.0
    if not (0.651 <= ratio <= 3.0):
        raise ValueError(f"Cs ratio out of range: {ratio}")
    seg = next(b for b in _CCS_CUBES if x <= b[-1][0])

    def bez(t: float, j: int) -> float:
        return sum(k * (1.0 - t) ** (3 - i) * (t**i) * seg[i][j] for i, k in enumerate([1, 3, 3, 1]))

    lo, hi = 0.0, 1.0
    for _ in range(36):
        mid = 0.5 * (lo + hi)
        if bez(mid, 0) < x:
            lo = mid
        else:
            hi = mid
    return (598.142 - bez(0.5 * (lo + hi), 1)) / (598.142 - 84.594)


def ccs_head_c(r: float) -> float:
    x = _lerp_pts(r, [(0.02, 325.96), (0.03, 357.31), (0.04, 380.81)])
    y = 409.434 - (x - 183.374) * (409.434 - 87.769) / (450.819 - 183.374)
    return _lerp_pts(y, [(182.45, 0.03), (213.70, 0.02), (266.24, 0.01)])


def ccs_cz(q: float) -> float:
    if 0.90 <= q <= 1.60:
        return 0.77
    if 0.70 <= q < 0.90:
        return 0.74
    raise ValueError(f"Cz ratio out of range: {q}")


def ccs_membrane(t_eff: float, head: bool = False, radius=250.0) -> float:
    ri = radius - t_eff
    rm = radius - 0.5 * t_eff
    if head:
        return P_DESIGN * (radius**3) * (2.0 + (ri / rm) ** 3) / (2.0 * (radius**3 - ri**3))
    return P_DESIGN * (radius**2) * (1.0 + (ri / rm) ** 2) / (radius**2 - ri**2)


def ccs_endcap(
    s_nom: float, d_corr: float = 0.3, e_mod: float = E_TC4, pen: float = 0.01, radius=250.0
) -> dict:
    s_eff = s_nom - d_corr
    r_m = radius - 0.5 * s_eff
    c_val = ccs_head_c(s_eff / r_m)
    low = 1e9
    best = None
    for j in range(-40, 41):
        cc = c_val * (1.0 + 0.05 * j / 40.0)
        pe = 0.84 * e_mod * cc * cc
        x = pe / (2.0 * cc * FY_TC4)
        p_cr = pe * (ccs_cs(x) - pen) * ccs_cz(x)
        if p_cr < low:
            low = p_cr
            best = (cc, x, pe, ccs_cs(x) - pen, ccs_cz(x))
    return dict(
        s=s_eff,
        Rs=r_m,
        C=c_val,
        CminP=best[0],
        xs=best[1],
        Pes=best[2],
        Css=best[3],
        Cz=best[4],
        Phead=low,
        Mhead=ccs_membrane(s_eff, head=True, radius=radius),
        Sh=P_CALC * r_m / (2.0 * s_eff),
    )


def tz1050s_match(speed_kn: float, target_n: float) -> dict:
    """昊野 TZ1050S 推进器 3–5 kn 正向实测特性同推力插值匹配。"""
    if not (3.0 <= speed_kn <= 5.0):
        raise ValueError(f"TZ1050S 正向曲线插值限 3–5 kn, 收到 {speed_kn}")

    def digitize(key: str):
        fac = (2500.0 / 416.7) if key[0] == "n" else (2400.0 / 395.0)
        px = TZ1050S_RAW[key]
        kg = list(range(4, 4 + 2 * len(px), 2))
        if key == "p5":
            kg[-1] -= 1
        return kg, [(x - 187.5) * fac for x in px]

    def curve(kind: str):
        a = digitize(kind + "3")
        b = digitize(kind + "5")
        if abs(speed_kn - 3.0) < 1e-9:
            return a
        if abs(speed_kn - 5.0) < 1e-9:
            return b
        h = (speed_kn - 3.0) / 2.0
        ts = [x for x in sorted(set(a[0] + b[0])) if x <= min(a[0][-1], b[0][-1])]
        return ts, [(1.0 - h) * interp_linear(*a, x) + h * interp_linear(*b, x) for x in ts]

    out = {}
    for kind, lim_key in [("n", "rpm_max"), ("p", "watts_max")]:
        ts, ax = curve(kind)
        kg_req = target_n / G
        out[kind] = interp_linear(ts, ax, kg_req) if ts[0] <= kg_req <= ts[-1] else None
        out["cap" + kind] = G * interp_linear(ax, ts, min(TZ1050S_RAW[lim_key], ax[-1]))
    out["cap"] = min(out["capn"], out["capp"])
    out["gap"] = out["cap"] - target_n
    out["ok"] = (out["gap"] >= 0.0) and (out["n"] is not None) and (out["p"] is not None)
    return out


# ============================================================================
# 2. 平台单源主尺度、耐压舱、外罩、骨架、舵系与双电池核心常量
# ============================================================================
L_BASE = 2520.0
CUT = L_BASE - 80.0  # 2440.0 mm (去流段截尾 80 mm)
S0 = CUT - 170.0  # 2270.0 mm (推进器与截尾段共用 170 mm)
L_PROP_FULL = 231.4 + 99.9 + 24.6  # 355.9 mm (TZ1050S 画册完整总长)
L_TOT = S0 + L_PROP_FULL  # 2625.9 mm
NOSE_END = 210.0 * K  # 403.846 mm
MID_END = L_BASE - 440.0 * K  # 1673.846 mm
T_FAIR = 2.0  # 2.0 mm CFRP 轻质流线外罩厚度
# TC4 六肋耐压舱几何（圆筒段本身即 Ø500 外部流线蒙皮，前后段由 2.0 mm CFRP 外罩平滑衔接）
F = 475.0
L_CYL = 760.0
A = F + L_CYL
R_OUT = 250.0
T_SHELL = 7.5
S_HEAD = 6.50
R_SHELL_IN = R_OUT - T_SHELL  # 242.5 mm
R_HEMI_F_IN = R_OUT - S_HEAD  # 243.5 mm
R_FLANGE_OUT = 246.0  # 后盖沉头法兰外径 R246 (+2.0 mm 径向净隙避让 2.0 mm 外罩内壁 R248!)
FLANGE_L_LID = 18.0
FLANGE_L_CYL = 20.0
S_SPH_AFT = A + FLANGE_L_LID
R_LID_OUT = 232.0
R_LID_IN = R_LID_OUT - S_HEAD  # 225.5 mm
AFT_DOME_END = S_SPH_AFT + R_LID_OUT
R_CLEAR = 215.0  # 过内环肋净径 Ø430 mm
RIB_H = 27.5
RIB_B = 11.0  # 6 肋 B=11.0 mm -> 整跨 l 与保守有效带板宽 l_e 双口径均 ≥ 1.158!
N_RIB = 6
L_EQ = L_CYL + 2.0 * 0.4 * R_OUT  # 960.0 mm
L_BAY = L_EQ / (N_RIB + 1)  # 137.143 mm
FIRST_RIB = (L_CYL - (N_RIB - 1) * L_BAY) / 2.0  # 37.143 mm
# 电池与电气参数（保持商定 综合可用率 81%口径；电压引自附件 4 第 6 页 0.2C 原图）
CELL_D = 18.3
CELL_L = 65.2
E_CELL = 3.7 * 2.2  # 8.14 Wh
M_CELL = 0.0455  # kg
ETA_DOD = 0.90
ETA_ELEC = 0.90
ETA_DC_REF = 0.89  # TEP 150-4815WI 规格书典型效率（用于保守核算稳压热损耗与降效航程敏感性）

P_CTRL_TASK = 60.0 + 10.0 + 40.0 + 20.0  # 130.0 W (任务书 4 项设备)
P_RUDDER_3CH = 12.0  # 12.0 W (3 台 1000 m 充油湿式舵机平均功耗)
P_CTRL_TOT = P_CTRL_TASK + P_RUDDER_3CH + 3.0  # 接触器保持及监测预算
DISC_PITCH = 74.0  # 放宽盘距 74.0 mm -> 裸芯端面净隙 8.80 mm，计及 70 mm 盘架总厚后实留 4.00 mm
DISC_THICK = 70.0  # 含双侧 2.0 mm FR-4 定位板、镍带母排与绝缘层的真实单盘轴向包络厚度
DISC_RIM_RAD = 3.0  # 电池盘外圈 FR-4 定位环与铝导热箍环相对最外圈裸电芯外壁的径向外扩量
FIREWALL_EXTRA = 12.0
V_CELL_FULL = 4.20
V_CELL_NOM = 3.70
V_CELL_80DOD = 3.62  # 0.2C @ 1760 mAh 原图读数
V_CELL_90DOD = 3.55  # 0.2C @ 1980 mAh 原图读数
V_CELL_END = 3.00  # 0.2C @ 2200 mAh 截止电压
S_CTRL, P_CTRL = 12, 69
S_PROP, P_PROP = 80, 20
V_PROP_MIN_HAOYE = 255.0  # 昊野 300V±15% 下限（设定为动力组 BMS 欠压停机点）
V_PROP_MAX_HAOYE = 345.0
DISC_SPECS = [
    ("C1", 264, 20.0, True),
    ("C2", 282, 20.0, True),
    ("C3", 282, 20.0, True),
    ("P1", 320, 20.0, False),
    ("P2", 320, 20.0, False),
    ("P3", 320, 20.0, False),
    ("P4", 320, 20.0, False),
    ("P5", 320, 20.0, False),
]
N_CTRL_CELLS = sum(d[1] for d in DISC_SPECS if d[3])  # 828
N_PROP_CELLS = sum(d[1] for d in DISC_SPECS if not d[3])  # 1600
TOTAL_CELLS = N_CTRL_CELLS + N_PROP_CELLS  # 2428
C1_S = 367.0
Z_BAT = 7.0  # 电池盘组下偏 7.0 mm 增稳（裸芯过肋 +8.07 mm、含 3 mm 盘箍过肋 +5.07 mm）
COOL_S0, COOL_S1 = 1080.0, 1180.0  # 肋间导热冷靴轴向布置区间（位于第 5、6 道环肋之间）
WEDGE_R_BASE0 = 187.0  # 基楔前端顶面半径
WEDGE_R_RETRACT = 209.0  # 滑楔收回态外缘半径（推入过肋余量 R_CLEAR - 209 = 6 mm）
WEDGE_R_LOCK = 215.0  # 滑楔锁紧态外缘半径（压紧 2 mm 导热垫）
WEDGE_PAD_T = 2.0  # 导热垫径向厚度（R215..R217）
WEDGE_SLIDE_L = 70.0  # 滑楔有效轴向接触长度
BLOCK3_S1 = 1398.0  # 第 3 块后半球上外环浮材终止站位
CONN_EXT_STRAIGHT = 65.0  # 穿舱外部法向直段（插座+插头+锁紧套+出线应力消除）
CONN_EXT_AFT = 50.0  # 穿舱外部向后折弯走线校验段（合计 115 mm 走廊）
CONN_EXT_R = 18.0  # 外部接插件及最小弯折包络半径
CONN_INT_L = 25.0  # 舱内锁紧螺母与高压压接端接伸入长度
CONN_INT_R = 14.0  # 舱内端接包络半径
# 10 件干舱设备（BMSP 按 Orion BMS 2-84 官方实测 241.3×170.7×60.2 mm、1.475 kg 保守取整为 171×242×61 mm、1.48 kg）
BOXES = [
    (
        "MAIN",
        "主控计算机(40W铝托架贴壁导热)",
        1144.0,
        0.0,
        60.0,
        400.0,
        200.0,
        200.0,
        15.00,
        "控/铝托架楔压贴壁",
    ),
    ("INS", "光纤惯导(20W上隔热台)", 1025.0, 0.0, -122.0, 150.0, 145.0, 147.0, 5.00, "弱电/隔热区"),
    ("DC1", "控制稳压支路A(48V转24V高效模块/TEP150包络)", 1130.0, -142.0, 42.0, 180.0, 50.0, 130.0, 1.00, "左铝桥楔压贴壁"),
    ("DC2", "控制稳压支路B(48V转24V高效模块/TEP150包络)", 1130.0, 142.0, 42.0, 180.0, 50.0, 130.0, 1.00, "右铝桥楔压贴壁"),
    ("WIRE", "底部主干线槽(强弱分格)", 1130.0, 0.0, 178.0, 340.0, 60.0, 20.0, 0.00, "走线通道"),
    ("BMSC", "控制组BMS(Orion Jr.2)", 1205.0, 20.0, -75.0, 185.0, 106.0, 42.0, 0.40, "低压监测"),
    ("DC12", "信号电源(TRACO TMR 6-2412)", 1205.0, -85.0, -85.0, 60.0, 40.0, 22.0, 0.08, "12V隔离"),
    ("BMSP", "动力组BMS(Orion BMS 2-84实物包络)", 1195.0, 0.0, -138.0, 171.0, 242.0, 61.0, 1.48, "高压监测"),
    ("CONT", "主接触器(TE EV200AAANA)", 1390.0, -45.0, 0.0, 80.0, 80.0, 95.0, 0.55, "高压分断"),
    (
        "DRV",
        "推进器驱动器(TZ1050S后盖曲面冷鞍)",
        1390.0,
        45.0,
        0.0,
        80.0,
        77.0,
        75.0,
        1.00,
        "直锁后半球曲面冷鞍",
    ),
]
# 湿舱设备单源尺寸与站位（全部严守于后平行中体段 s ∈ [1485.0, 1673.85] mm 内）
DVL_D, DVL_L, DVL_WIN_D = 112.0, 170.0, 116.0
SS_ELEC_D, SS_ELEC_L = 110.0, 134.0
SS_TRANS_L, SS_TRANS_W, SS_TRANS_H, SS_TRANS_ANG_DEG = 500.0, 46.0, 32.0, 25.0
SS_TRANS_R = R_OUT + SS_TRANS_H / 2.0  # 266.0 mm（换能器内安装面与 R250 耐压筒外壁设计贴合）
R_MOTOR_OUT = 47.0  # TZ1050S 前端电机筒半径 Ø94 / 2
S_DVL, Z_DVL = 1568.0, 158.0  # DVL Ø112×170 (s=1512..1624, R_outer=249.37<250, 开窗 Ø116 外罩声窗)
S_SS_ELEC, Z_SS_ELEC = 1568.0, -35.0  # 侧扫电子舱 Ø110×134 横置 (s=1513..1623)
SERVO_D, SERVO_L, SERVO_M = 58.0, 115.0, 1.20  # 1000 m 级集成直角侧出轴充油湿式舵机包络 Ø58×115 mm, 1.20 kg/台
S_SERVOS = 1602.0  # s ∈ [1544.5, 1659.5] < MID_END=1673.85 mm!
SERVO_POS = [
    ("左水平舵直角侧出轴充油舵机(Ø58×115,中体)", -142.0, 0.0),
    ("右水平舵直角侧出轴充油舵机(Ø58×115,中体)", 142.0, 0.0),
    ("方向舵直角侧出轴充油舵机(Ø58×115,中体)", 0.0, -162.0),
]
# 尾舵真实外露几何（后移并优化展弦比，4 片均严守 R_tip = 244.0 < 250.0 mm，3 kn 稳态抑滚偏角降至 ~±6.9°！）
RUD_S0, RUD_S1 = 2210.0, 2335.0  # 弦长 c = 125.0 mm (尾缘 2335 仍位于推进器导管截尾面 CUT=2440 之前 105 mm!)
RUD_AXIS_S = RUD_S0 + 0.25 * (RUD_S1 - RUD_S0)  # 2241.25 mm (0.25c 舵轴)
RUD_CHORD_M = (RUD_S1 - RUD_S0) / 1000.0
RUD_H_TIP = 244.0  # 2 片水平舵梢部 |Y| = 244.0 mm (< 250)
RUD_V_TIP = 244.0  # 2 片垂直舵梢部 |Z| = 244.0 mm (< 250)
S_ROD_GUIDE = 1920.0  # 去流段中段铝合金防挠导向隔框站位（将 Ø6 连杆悬跨减半至 ~295 mm）
CRANK_ARM_R = 25.0  # 水平舵绕Y轴，摇臂向下25 mm
# 直角侧出轴舵机后减速头中心位于 FRONT_AXIS = 1644.5 mm：
#   左右水平舵机沿内侧 Y 轴直接输出至 |Y| = 103 mm（距舵机筒内壁 |Y|=113 留 10 mm 轴伸、销头净隙 +6 mm）；
#   顶部方向舵机沿向下 Z 轴直接输出至 Z = -123 mm（距舵机筒底壁 Z=-133 留 10 mm 轴伸、销头净隙 +6 mm）。
H_ROD_Y_START, H_ROD_Y_END = 103.0, 82.0
YAW_ROD_Z_START, YAW_ROD_Z_END = -123.0, -100.0


def R_hull(s: float) -> float:
    if s <= 0.0 or s >= L_BASE:
        return 0.0
    if s < NOSE_END:
        return 250.0 * math.sqrt(max(0.0, 1.0 - (1.0 - s / NOSE_END) ** 2))
    j = (L_BASE - s) / (44.0 * K)
    if j >= 10.0:
        return 250.0
    idx = int(j)
    return K * (MOTHER_RADII[idx] + (j - idx) * (MOTHER_RADII[idx + 1] - MOTHER_RADII[idx]))


# 精确数值积分尾舵实际外露投影面积（与图 1 绘制几何 100% 同源）
FOAM_CLEAR = 1.0


def offset(s, d):
    """Return radius of the inward parallel surface. Tail segments meet at mitres."""
    x = np.asarray(s, dtype=float)
    if d < 0 or d >= R_OUT**2 / NOSE_END:
        raise ValueError("法向偏移超出曲率约束")
    rad = np.full_like(x, R_OUT - d)
    fore = x < NOSE_END
    if fore.any():
        t = np.arccos(1 - np.clip(x[fore] / NOSE_END, 0, 1))
        # Binary inversion of station on the normal-offset ellipse.
        lo = t * 0
        hi = t + 1.0e-12
        for _ in range(45):
            u = (lo + hi) * 0.5
            sn, cs = np.sin(u), np.cos(u)
            pos = NOSE_END * (1 - cs) + d * R_OUT * cs / np.hypot(R_OUT * cs, NOSE_END * sn)
            lo = np.where(pos < x[fore], u, lo)
            hi = np.where(pos < x[fore], hi, u)
        rad[fore] = np.where(
            x[fore] <= d, 0, sn * (R_OUT - d * NOSE_END / np.hypot(R_OUT * cs, NOSE_END * sn))
        )
    aft = x >= NOSE_END
    for i, (r0, r1) in enumerate(zip(MOTHER_RADII, MOTHER_RADII[1:])):
        slope = (r1 - r0) / 44
        rad[aft] = np.minimum(
            rad[aft], K * r0 + (L_BASE - x[aft] - i * 44 * K) * slope - d * math.hypot(1, slope)
        )
    return rad.item() if rad.ndim == 0 else rad


def side_projection():
    angle = math.radians(SS_TRANS_ANG_DEG)
    return SS_TRANS_R * math.sin(angle), SS_TRANS_H * math.sin(angle) + SS_TRANS_W * math.cos(angle)


def foam_radius(s):
    return offset(s, T_FAIR + FOAM_CLEAR)


YAW_ARM = 9.0
PIN_R = 4.0
FRONT_AXIS = S_SERVOS + SERVO_L / 2.0 - 15.0  # 1644.5 mm（集成直角减速头侧出轴线，与摇臂转轴共轴）
WEDGE_TRAVEL = 30.0
CONTACT_R = 0.0002  # 单个界面的面积比热阻假设 m² K/W


def foil_half(x):
    return (
        0.6
        * (RUD_S1 - RUD_S0)
        * (0.2969 * np.sqrt(x) - 0.126 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1036 * x**4)
    )


def rudder_geometry():
    from types import SimpleNamespace

    x = np.linspace(RUD_S0, RUD_S1, 1001)
    r = np.array([R_hull(t) for t in x]) + ROOT_GAP
    require(min(RUD_H_TIP, RUD_V_TIP) > r.max(), "舵根越过舵梢")
    ah = 2 * np.trapezoid(RUD_H_TIP - r, x) / 1e6
    av = 2 * np.trapezoid(RUD_V_TIP - r, x) / 1e6
    dv = 4 * foil_half((x - RUD_S0) / np.ptp(x)) * (RUD_H_TIP + RUD_V_TIP - 2 * r)
    return SimpleNamespace(
        x=x,
        r=r,
        avg=float(np.trapezoid(r, x) / np.ptp(x)),
        area_h=ah,
        area=ah + av,
        volume=np.trapezoid(dv, x) / 1e6,
        centroid=np.trapezoid(x * dv, x) / np.trapezoid(dv, x),
    )


# 课程初选的单杆静载预算，采购时必须用实测允许推力替代。
ROD_BUDGET_N = 60.0


def pitch_force(speed_kn=4):
    g = rudder_geometry()
    ar = 2 * (RUD_H_TIP - g.avg) / 1000 / RUD_CHORD_M
    angle = math.radians(15)
    cl = 2 * math.pi * angle / (1 + 2 / ar)
    moment = 0.5 * 1025 * (speed_kn * KN) ** 2 * (g.area_h / 2) * cl * 0.05 * RUD_CHORD_M
    lever = (
        CRANK_ARM_R
        * math.cos(angle)
        / math.hypot(1, (H_ROD_Y_START - H_ROD_Y_END) / (RUD_AXIS_S - FRONT_AXIS))
    )
    require(lever >= 8, "水平舵有效力臂不足8 mm")
    return moment, 1000 * moment / lever


def linkage():
    # 两端同相等臂，前摇臂直接装于直角侧出轴舵机的 Y/Z 输出轴上（共轴直驱，无需外置 90° 转向联轴器）。
    lim = math.radians(15)
    require(0 < YAW_ARM and YAW_ARM + PIN_R <= 15 - 2, "方向臂超出槽宽或无力臂")
    require(max(pitch_force(5)[1], yaw_force(5)[1]) <= ROD_BUDGET_N, "满舵杆力超出静载预算")
    dx_h = CRANK_ARM_R * math.sin(lim)
    dx_y = YAW_ARM * math.sin(lim)
    # 校核前摇臂在直角输出轴侧向工作平面内不碰舵机本体、侧扫电子舱、DVL 及双瓣浮材
    h_srv_clr = (abs(SERVO_POS[0][1]) - SERVO_D / 2.0) - (H_ROD_Y_START + PIN_R)
    yaw_srv_clr = (YAW_ROD_Z_START - PIN_R) - (SERVO_POS[2][2] + SERVO_D / 2.0)
    require(h_srv_clr >= 5.0 and yaw_srv_clr >= 5.0, f"前摇臂碰舵机本体: h={h_srv_clr:.2f}, yaw={yaw_srv_clr:.2f}")
    require(FRONT_AXIS - dx_h - PIN_R > S_DVL + DVL_D / 2.0, "水平前摇臂碰DVL")
    require(FRONT_AXIS - dx_h - PIN_R > S_SS_ELEC + SS_ELEC_D / 2.0, "水平前摇臂碰侧扫电子舱")
    require(FRONT_AXIS - dx_y - PIN_R > S_SS_ELEC + SS_ELEC_D / 2.0, "方向前摇臂碰侧扫电子舱")
    require(FRONT_AXIS + max(dx_h, dx_y) + PIN_R < MID_END, "前摇臂越出平行中体")
    rod = float(
        np.min(
            offset(np.linspace(FRONT_AXIS, RUD_AXIS_S, 501) + dx_h + PIN_R, T_FAIR)
            - PIN_R
            - np.hypot(np.linspace(H_ROD_Y_START, H_ROD_Y_END, 501), CRANK_ARM_R)
        )
    )
    crank = offset(RUD_AXIS_S + dx_h + PIN_R, T_FAIR) - PIN_R - math.hypot(H_ROD_Y_END, CRANK_ARM_R)
    motor = H_ROD_Y_END - R_MOTOR_OUT - PIN_R
    require(min(rod, crank, motor) > 8, "水平机构净隙")
    return rod, crank, motor


def yaw_force(speed_kn=4):
    g = rudder_geometry()
    span = (RUD_V_TIP - g.avg) / 1000
    ar = 2 * span / RUD_CHORD_M
    angle = math.radians(15)
    lift = 0.5 * 1025 * (speed_kn * KN) ** 2 * (g.area - g.area_h) * 2 * math.pi / (1 + 2 / ar) * angle
    moment = lift * 0.05 * RUD_CHORD_M
    lever = YAW_ARM * math.cos(angle) * math.cos(math.atan2(abs(YAW_ROD_Z_END - YAW_ROD_Z_START), RUD_AXIS_S - FRONT_AXIS))
    return moment, 1000 * moment / lever


def appendage_checks():
    geometry = rudder_geometry()
    _s_rud, _r_rud = geometry.x, geometry.r

    # 对任意厚度点，旋转后轴向位置不小于 slow，艇体半径单调递减。
    u = _s_rud - RUD_AXIS_S
    h = foil_half((_s_rud - RUD_S0) / (RUD_S1 - RUD_S0))
    t = math.radians(15)
    slow = RUD_AXIS_S + np.minimum(u, u * math.cos(t)) - abs(h) * math.sin(t)
    root = float(min(_r_rud - np.array([R_hull(s) for s in slow])))
    tip = R_OUT - math.hypot(max(RUD_H_TIP, RUD_V_TIP), max(abs(u)) * math.sin(t) + max(h))
    motor = offset(CUT, T_FAIR) - 47
    duct = S0 + 231.4 - CUT
    require(min(root, tip, motor, duct) > 0, "舵系或推进器包络越界")
    return dict(root_bound_mm=root, tip_bound_mm=tip, motor_mm=motor, duct_mm=duct)


require(RUD_H_TIP < 250.0 and RUD_V_TIP < 250.0, "RUD_H_TIP < 250.0 and RUD_V_TIP < 250.0")


# ============================================================================
# 3. 阻力估算（母型傅汝德换算 + 课件 §3.2.7.3 附体阻力）与主动抑滚水动力计算
# ============================================================================
def hull_surface_area(length_m: float, diameter_m: float = D_AUV) -> float:
    k_loc = diameter_m / DM
    mid = length_m - 0.65 * k_loc
    e_ell = math.sqrt(1.0 - (0.13 / 0.21) ** 2)
    nose = math.pi * (0.13**2) * (1.0 + (0.21 / 0.13) * math.asin(e_ell) / e_ell)
    tail = sum(
        math.pi * ((a + b) / 1000.0) * math.hypot(0.044, (b - a) / 1000.0)
        for a, b in zip(MOTHER_RADII, MOTHER_RADII[1:])
    )
    return nose * (k_loc**2) + math.pi * diameter_m * mid + tail * (k_loc**2)


def cf_ittc(re: float) -> float:
    return 0.075 / (math.log10(re) - 2.0) ** 2


def cf_form(re: float) -> float:
    return 0.08 / (math.log10(re) - 2.0) ** 2


SM_MOTHER = hull_surface_area(LM, DM)
MOTHER_CR = [
    r / (0.5 * 1025.0 * (u * KN) ** 2 * SM_MOTHER) - cf_ittc(u * KN * LM / NU)
    for u, r in zip(MOTHER_SPEEDS, MOTHER_TRIAL)
]
_dx_tail = 44.0 * K
_r0_t, _r1_t = MOTHER_RADII[0] * K, MOTHER_RADII[1] * K
_r_cut80 = _r0_t + (_r1_t - _r0_t) * (80.0 / _dx_tail)
S_TIP_CUT = math.pi * (_r0_t + _r_cut80) * math.hypot(80.0, _r_cut80 - _r0_t) / 1e6
S_FULL_AUV = hull_surface_area(L_BASE / 1000.0, D_AUV)
S_BARE_CUT = S_FULL_AUV - S_TIP_CUT


def compute_drag(u_kn: float) -> dict:
    L_cut_m = CUT / 1000.0
    vm = u_kn * math.sqrt(LM / L_cut_m)
    cr = interp_linear(MOTHER_SPEEDS, MOTHER_CR, vm)
    v = u_kn * KN
    re = v * L_cut_m / NU
    cf_s = cf_ittc(re)
    q = 0.5 * 1025.0 * v * v
    r_hull = q * S_BARE_CUT * (cf_s + cr)
    # 课件 §3.2.7.3 舵翼阻力（按数值积分实际外露面积）
    c_t_cs = (2.0 + 8.0 * 0.12 + 120.0 * (0.12**4.5)) * cf_form(v * RUD_CHORD_M / NU)
    r_rud = q * rudder_geometry().area * c_t_cs
    # 课件 §3.2.7.3 非流线型附体阻力：2 只 500×46×32 mm 外置侧扫换能器（C=1.05，电缆走低阻整流线槽）
    r_sonar = q * (2.0 * 0.046 * 0.032) * 1.05
    r_tot = r_hull + r_rud + r_sonar
    return dict(
        u=u_kn,
        v=v,
        vm=vm,
        re=re,
        cf_s=cf_s,
        cr=cr,
        r_hull=r_hull,
        r_rud=r_rud,
        r_sonar=r_sonar,
        r_tot=r_tot,
        pe=r_tot * v,
    )


def compute_roll_suppression(u_kn: float, p_in_w: float, rpm: float, m_disp: float, bg_mm: float) -> dict:
    """左右独立水平舵差动主动抑横滚水动力计算（NACA 0012，含艇壁镜像有效展弦比）。"""
    v = u_kn * KN
    q = 0.5 * 1025.0 * v * v
    omega = 2.0 * math.pi * rpm / 60.0
    q_prop = 0.88 * p_in_w / omega
    k_phi = m_disp * G * (bg_mm / 1000.0)
    phi_passive_deg = math.degrees(q_prop / k_phi)
    a_h1 = rudder_geometry().area_h / 2.0
    b_h = (RUD_H_TIP - rudder_geometry().avg) / 1000.0
    ar_eff = 2.0 * (b_h / RUD_CHORD_M)
    cl_alpha = 2.0 * math.pi / (1.0 + 2.0 / ar_eff)
    r_cp = (rudder_geometry().avg + 0.5 * (RUD_H_TIP - rudder_geometry().avg)) / 1000.0
    m_per_rad = 2.0 * q * a_h1 * cl_alpha * r_cp
    delta_zero_rad = q_prop / m_per_rad
    delta_zero_deg = math.degrees(delta_zero_rad)
    f_lift_each = q * a_h1 * cl_alpha * delta_zero_rad
    t_hinge_each = f_lift_each * (0.05 * RUD_CHORD_M)
    cl_each = cl_alpha * delta_zero_rad
    cd_i = (cl_each**2) / (math.pi * ar_eff * 0.85)
    dr_induced = 2.0 * q * a_h1 * cd_i
    return dict(
        u_kn=u_kn,
        q_prop_Nm=round(q_prop, 3),
        k_phi_Nm_rad=round(k_phi, 2),
        phi_passive_deg=round(phi_passive_deg, 2),
        ar_eff=round(ar_eff, 3),
        cl_alpha=round(cl_alpha, 3),
        r_cp_m=round(r_cp, 4),
        delta_zero_roll_deg=round(delta_zero_deg, 2),
        pitch_margin_to_15deg=round(15.0 - delta_zero_deg, 2),
        f_lift_each_N=round(f_lift_each, 2),
        t_hinge_each_Nm=round(t_hinge_each, 4),
        dr_induced_N=dr_induced,
    )


# ============================================================================
# 4. TC4 六肋耐压舱（从头几何积分质量/重心 + CCS 整跨宽 l 与保守有效带板宽 l_e 双口径校核）
# ============================================================================
def solve_pressure_hull() -> dict:
    # 前半球与 2.0 mm 进流段外罩内壁净隙校核
    stations = np.linspace(F - R_OUT, BOW_END, 4001)
    min_nose_fairing_clr = float(
        min(offset(stations, T_FAIR) - np.sqrt(np.maximum(0, R_OUT**2 - (F - stations) ** 2)))
    )
    require(min_nose_fairing_clr >= 4.0, f"Bow hemi vs fairing inner clr fail: {min_nose_fairing_clr:.2f}")
    d_corr = 0.30
    pen = 0.01
    t = T_SHELL - d_corr
    R = R_OUT - 0.5 * t
    b = RIB_B - 2.0 * d_corr
    h = RIB_H - d_corr
    F_rib = b * h
    span = max(L_BAY, FIRST_RIB + 100.0)
    u = 0.643 * span / math.sqrt(R * t)
    beta = span * t / F_rib
    Pe1 = E_TC4 * (t / R) ** 2 * 0.6 / (u - 0.37)
    Cs1 = ccs_cs(Pe1 * R / t / FY_TC4) - pen
    Pu = 0.85 * Cs1 * Pe1
    Pbay = 0.75 * Cs1 * Pe1
    # 双口径整体失稳：
    #   口径 1（保守有效带板宽 l_e = min(L_BAY, L_BAY * F1(theta), 1.56*sqrt(R*t))）作为主控校核
    #   口径 2（CCS 2018 §4.3.2.1 原文整跨肋距 l = L_BAY）同步列明对照
    theta = 0.6425 * L_BAY / math.sqrt(R * t)
    f1_red = (math.sinh(2.0 * theta) + math.sin(2.0 * theta)) / (
        2.0 * theta * (math.cosh(theta) ** 2 + math.cos(theta) ** 2)
    )
    l_eff = min(L_BAY, L_BAY * f1_red, 1.56 * math.sqrt(R * t))
    a_w = math.pi * R / L_EQ

    def eval_global(w_plate: float):
        i_rib = (
            w_plate * (t**3) / 12.0
            + b * (h**3) / 12.0
            + (w_plate * t * F_rib / (w_plate * t + F_rib)) * ((t + h) / 2.0) ** 2
        )
        pe2, nc = min(
            (
                E_TC4
                / (n * n - 1.0 + 0.5 * a_w * a_w)
                * (
                    (t / R) * (a_w**4) / ((a_w * a_w + n * n) ** 2)
                    + i_rib * ((n * n - 1.0) ** 2) / ((R**3) * L_BAY)
                ),
                n,
            )
            for n in range(2, 51)
        )
        cs2 = ccs_cs(pe2 * R / (t + F_rib / L_BAY) / FY_TC4) - pen
        return i_rib, pe2, nc, cs2, 0.83 * cs2 * pe2

    I_rib_le, Pe2_le, n_crit_le, Cs2_le, Pglobal_le = eval_global(l_eff)
    I_rib_l, Pe2_l, n_crit_l, Cs2_l, Pglobal_l = eval_global(L_BAY)
    end = ccs_endcap(S_HEAD, d_corr, E_TC4, pen)
    Z_s = P_CALC * R / t
    ccs_rows = [
        ("圆筒平均膜应力(按P=10.55MPa)", ccs_membrane(t), FY_TC4 * 2 / 3, (FY_TC4 * 2 / 3) / ccs_membrane(t)),
        ("封头平均膜应力(按P=10.55MPa)", end["Mhead"], FY_TC4 * 2 / 3, (FY_TC4 * 2 / 3) / end["Mhead"]),
        ("跨中环向应力(1.10·PjR/t)", 1.10 * Z_s, 0.85 * FY_TC4, (0.85 * FY_TC4) / (1.10 * Z_s)),
        ("肋处轴向应力(1.50·PjR/t)", 1.50 * Z_s, 1.15 * FY_TC4, (1.15 * FY_TC4) / (1.50 * Z_s)),
        ("环肋周向应力(0.75·PjR/t)", 0.75 * Z_s, 0.60 * FY_TC4, (0.60 * FY_TC4) / (0.75 * Z_s)),
        ("封头薄膜应力(PjR/(2s))", end["Sh"], 0.85 * FY_TC4, (0.85 * FY_TC4) / end["Sh"]),
        ("筒体初设压力 Pu (≥Pj=15.83)", Pu, P_CALC, Pu / P_CALC),
        ("肋间失稳压力 Pbay (≥Pj=15.83)", Pbay, P_CALC, Pbay / P_CALC),
        (
            f"整体失稳 Pglobal(保守带板le={l_eff:.1f}mm, ≥1.2Pj)",
            Pglobal_le,
            P_GLOB_LIM,
            Pglobal_le / P_GLOB_LIM,
        ),
        ("半球封头失稳 Phead (≥Pj=15.83)", end["Phead"], P_CALC, end["Phead"] / P_CALC),
    ]
    min_ratio = min(r[3] for r in ccs_rows)
    require(min_ratio >= 1.15, f"CCS min ratio fail: {min_ratio:.4f}")
    require(Pglobal_l / P_GLOB_LIM >= 1.15, "Pglobal_l / P_GLOB_LIM >= 1.15")
    # TC4 耐压舱质量与重心严格从当前几何逐项积分（彻底消除历史魔数！）
    v_cyl = math.pi * (R_OUT**2 - R_SHELL_IN**2) * L_CYL
    s_cyl = F + L_CYL / 2.0
    v_ribs = N_RIB * math.pi * (R_SHELL_IN**2 - R_CLEAR**2) * RIB_B
    s_ribs = F + L_CYL / 2.0
    v_fh = (2.0 * math.pi / 3.0) * (R_OUT**3 - R_HEMI_F_IN**3)
    s_fh = F - (3.0 / 8.0) * (R_OUT**4 - R_HEMI_F_IN**4) / (R_OUT**3 - R_HEMI_F_IN**3)
    v_fl_cyl = math.pi * (R_SHELL_IN**2 - R_CLEAR**2) * FLANGE_L_CYL
    s_fl_cyl = A - 0.5 * FLANGE_L_CYL
    v_fl_lid = math.pi * (R_FLANGE_OUT**2 - R_CLEAR**2) * FLANGE_L_LID
    s_fl_lid = A + 0.5 * FLANGE_L_LID
    v_rh = (2.0 * math.pi / 3.0) * (R_LID_OUT**3 - R_LID_IN**3)
    s_rh = S_SPH_AFT + (3.0 / 8.0) * (R_LID_OUT**4 - R_LID_IN**4) / (R_LID_OUT**3 - R_LID_IN**3)
    m_hw = 2.00  # 24×M8 钛螺栓、双道 O 形圈密封槽及环焊缝余量
    s_hw = A + 0.5 * FLANGE_L_LID
    tc4_parts = [
        ("圆筒壳(L760×T7.5)", v_cyl * RHO_TI, s_cyl),
        ("6道内环肋(B11.0×H27.5)", v_ribs * RHO_TI, s_ribs),
        ("前半球封头(R250×S6.5)", v_fh * RHO_TI, s_fh),
        ("筒端整体法兰环(L20)", v_fl_cyl * RHO_TI, s_fl_cyl),
        ("后盖R246沉头法兰(L18)", v_fl_lid * RHO_TI, s_fl_lid),
        ("后半球封头(R232×S6.5)", v_rh * RHO_TI, s_rh),
        ("紧固螺栓/密封圈/焊缝余量", m_hw, s_hw),
    ]
    m_tc4 = sum(p[1] for p in tc4_parts)
    s_tc4 = sum(p[1] * p[2] for p in tc4_parts) / m_tc4
    # 后盖外排水体积（沉头法兰 R246×18 + R232 半球）
    v_rear = (math.pi * (R_FLANGE_OUT**2) * FLANGE_L_LID + 2.0 * math.pi / 3.0 * (R_LID_OUT**3)) / 1e6
    s_rear = (
        (math.pi * (R_FLANGE_OUT**2) * FLANGE_L_LID) * (A + 0.5 * FLANGE_L_LID)
        + (2.0 * math.pi / 3.0 * (R_LID_OUT**3)) * (S_SPH_AFT + 3.0 * R_LID_OUT / 8.0)
    ) / (v_rear * 1e6)
    # 4 处后半球穿舱开孔（改布于对角空档走廊，彻底避开 DVL、侧扫电子舱与 3 台舵机！）
    # 注：TZ1050S 画册标配 MCBH8M 常规标准件仅 300V/5A/pin，因 80S 满电 336V 且额定电流 7.06–8.47A，
    # 动力穿舱口须选用 ≥600V 绝缘等级并按双针并联载流（或厂商高压灌封改型），并按 115 mm (r=18) 走廊留足空间。
    open_specs = [
        ("后半球对角(左上)", "后-侧扫声呐水密接插件", 16.0, 36.0, 14.0, -102.0, -103.0, 0.180),
        ("后半球对角(右上)", "后-DVL与3舵机水密接插件", 16.0, 36.0, 14.0, 102.0, -103.0, 0.180),
        ("后半球对角(左下)", "后-推进器高压动力穿舱(≥600V双针并联/配TZ1050S)", 20.0, 44.0, 15.0, -108.0, 101.0, 0.250),
        ("后半球对角(右下)", "后-充气检漏/泄压口", 16.0, 36.0, 14.0, 108.0, 101.0, 0.180),
    ]
    openings = []
    for loc, name, d_h, d_b, h_b, oy, oz, m_plug in open_specs:
        r_yz = math.hypot(oy, oz)
        s_hole = S_SPH_AFT + math.sqrt(R_LID_OUT**2 - r_yz**2)
        s_in = S_SPH_AFT + (s_hole - S_SPH_AFT) * R_LID_IN / R_LID_OUT
        reinf_ratio = ((d_b - d_h) * (h_b - S_HEAD)) / (d_h * S_HEAD)
        require(reinf_ratio >= 1.25, "reinf_ratio >= 1.25")
        m_boss = math.pi / 4.0 * (d_b**2 - d_h**2) * (h_b - S_HEAD) * RHO_TI
        openings.append(
            dict(
                loc=loc,
                name=name,
                d_h=d_h,
                d_b=d_b,
                h_b=h_b,
                boss_spec=f"Ø{d_b:.0f}×{h_b:.0f}",
                reinf_ratio=round(reinf_ratio, 3),
                s_hole=s_hole,
                s_in=s_in,
                y=oy,
                z=oz,
                m_boss=round(m_boss, 4),
                m_plug=m_plug,
            )
        )

    # 法向圆柱孔的一阶扣重；封闭件保留外排水边界
    for o in openings:
        dm = -math.pi * (o["d_h"] / 2) ** 2 * S_HEAD * RHO_TI
        k = 1 - S_HEAD / (2 * R_LID_OUT)
        tc4_parts.append(("扣孔" + o["loc"], dm, S_SPH_AFT + k * (o["s_hole"] - S_SPH_AFT)))
    m_tc4 = sum(p[1] for p in tc4_parts)
    s_tc4 = sum(p[1] * p[2] for p in tc4_parts) / m_tc4

    tot_open_mass = sum(o["m_boss"] + o["m_plug"] for o in openings)
    return dict(
        ccs_rows=ccs_rows,
        min_ratio=min_ratio,
        min_nose_fairing_clr=min_nose_fairing_clr,
        bay_ratio=Pbay / P_CALC,
        glob_ratio_le=Pglobal_le / P_GLOB_LIM,
        glob_ratio_l=Pglobal_l / P_GLOB_LIM,
        head_ratio=end["Phead"] / P_CALC,
        l_eff_mm=l_eff,
        I_rib_le=I_rib_le,
        I_rib_l=I_rib_l,
        Pe2_le=Pe2_le,
        Pe2_l=Pe2_l,
        Pglobal_le=Pglobal_le,
        Pglobal_l=Pglobal_l,
        u=u,
        beta=beta,
        n_crit_le=n_crit_le,
        n_crit_l=n_crit_l,
        tc4_parts=tc4_parts,
        m_tc4=m_tc4,
        s_tc4=s_tc4,
        v_rear=v_rear,
        s_rear=s_rear,
        openings=openings,
        tot_open_mass=tot_open_mass,
    )


# ============================================================================
# 5. 宽距电池盘 + 干舱三维防撞 + 穿舱 85 mm/25 mm 实体包络校验 + 真实三维串联热阻校核
# ============================================================================
def make_hex_disc(n_target: int, pitch: float, r_hole_min: float = 20.0):
    dy = pitch
    dz = pitch * math.sqrt(3.0) / 2.0
    groups: dict[tuple, list[tuple[float, float]]] = {}
    for j in range(-15, 16):
        z = j * dz
        off = 0.5 * dy if (j % 2 != 0) else 0.0
        for k in range(-15, 16):
            y = k * dy + off
            rr = math.hypot(y, z)
            if r_hole_min + CELL_D / 2.0 <= rr <= 207.0 - CELL_D / 2.0:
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
    require(len(pts) == n_target, "len(pts) == n_target")
    require(
        abs(np.mean([p[0] for p in pts])) < 1e-09 and abs(np.mean([p[1] for p in pts])) < 1e-09,
        "abs(np.mean([p[0] for p in pts])) < 1e-09 and abs(np.mean([p[1] for p in pts])) < 1e-09",
    )
    r_env = max(math.hypot(y, z) for y, z in pts) + CELL_D / 2.0
    hole_od = 2.0 * (min(math.hypot(y, z) for y, z in pts) - CELL_D / 2.0)
    return pts, r_env, hole_od


def get_box(code: str):
    for b in BOXES:
        if b[0] == code:
            return b
    raise ValueError(f"缺少干舱设备 {code}")


def verify_internal_layout_connectors_and_thermal(ph: dict):
    discs = []
    s_cur = C1_S
    require(DISC_THICK >= CELL_L and DISC_PITCH - DISC_THICK >= 3.0, "电池盘架轴向包络过紧")
    require(DISC_RIM_RAD >= 2.0, "电池盘箍径向外扩量不合法")
    for idx, (code, nc, pitch, is_ctrl) in enumerate(DISC_SPECS):
        if idx > 0:
            s_cur += DISC_PITCH + (FIREWALL_EXTRA if (DISC_SPECS[idx - 1][3] and not is_ctrl) else 0.0)
        pts, r_env, hole_od = make_hex_disc(nc, pitch)
        r_env_shifted = max(math.hypot(y, z + Z_BAT) for y, z in pts) + CELL_D / 2.0
        r_tray_shifted = r_env_shifted + DISC_RIM_RAD
        dx_f = max(0.0, F - (s_cur - CELL_L / 2.0))
        dx_f_tray = max(0.0, F - (s_cur - DISC_THICK / 2.0))
        dome_clr = R_HEMI_F_IN - math.hypot(r_env_shifted, dx_f)
        rib_clr = R_CLEAR - r_env_shifted
        tray_dome_clr = R_HEMI_F_IN - math.hypot(r_tray_shifted, dx_f_tray)
        tray_rib_clr = R_CLEAR - r_tray_shifted
        require(dome_clr >= 7.0 and rib_clr >= 8.0, f"{code} bare: dome={dome_clr:.2f}, rib={rib_clr:.2f}")
        require(
            tray_dome_clr >= 3.5 and tray_rib_clr >= 5.0,
            f"{code} tray+hoop: dome={tray_dome_clr:.2f}, rib={tray_rib_clr:.2f}",
        )
        discs.append(
            dict(
                code=code,
                n_cells=nc,
                pitch=pitch,
                gap_mm=round(pitch - CELL_D, 2),
                is_ctrl=is_ctrl,
                s_mm=s_cur,
                z_mm=Z_BAT,
                r_env=round(r_env, 2),
                r_env_shifted=round(r_env_shifted, 2),
                r_tray_shifted=round(r_tray_shifted, 2),
                rib_clr=round(rib_clr, 2),
                dome_clr=round(dome_clr, 2),
                tray_rib_clr=round(tray_rib_clr, 2),
                tray_dome_clr=round(tray_dome_clr, 2),
                hole_od=round(hole_od, 2),
                pts=pts,
            )
        )
    p_back = discs[-1]["s_mm"] + DISC_PITCH / 2.0
    p_back_tray = discs[-1]["s_mm"] + DISC_THICK / 2.0
    records = []
    for d in discs:
        records.append(
            {
                "代码": d["code"],
                "名称": f"电池盘{d['code']}({d['n_cells']}节,芯距{d['pitch']}mm,盘厚{DISC_THICK:.0f}/距{DISC_PITCH:.0f}mm)",
                "类型": "控制电池盘" if d["is_ctrl"] else "动力电池盘",
                "s_mm": d["s_mm"],
                "X_SNAME_mm": -d["s_mm"],
                "y_mm": 0.0,
                "z_mm": d["z_mm"],
                "最大包络半径_mm": f"{d['r_env_shifted']:.2f}(含箍{d['r_tray_shifted']:.2f})",
                "距内环肋净隙_mm": f"{d['rib_clr']:.2f}(含箍{d['tray_rib_clr']:.2f})",
                "距封头内壁净隙_mm": f"{d['dome_clr']:.2f}(含箍{d['tray_dome_clr']:.2f})",
                "分区与热管理": "44.4V低压区/3mm铝导热箍" if d["is_ctrl"] else "296.0V高压区/3mm铝导热箍",
                "状态": status(
                    d["rib_clr"] >= 8
                    and d["dome_clr"] >= 7
                    and d["tray_rib_clr"] >= 5
                    and d["tray_dome_clr"] >= 3.5
                ),
            }
        )
    min_pair = (1e9, "", "")
    for b1, b2 in combinations(BOXES, 2):
        sep = max(abs(b1[i] - b2[i]) - (b1[i + 3] + b2[i + 3]) / 2.0 for i in (2, 3, 4))
        if sep < min_pair[0]:
            min_pair = (sep, b1[0], b2[0])
    require(min_pair[0] >= 6.0, f"Box pair too close: {min_pair}")
    for code, name, sx, sy, sz, lx, ly, lz, m, zone in BOXES:
        bat_gap = (sx - lx / 2.0) - p_back
        bat_tray_gap = (sx - lx / 2.0) - p_back_tray
        require(bat_gap >= 10.0 and bat_tray_gap >= 10.0, f"{code} bat_gap={bat_gap:.1f}, tray={bat_tray_gap:.1f}")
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
                        min_dome_clr = min(min_dome_clr, R_LID_IN - math.hypot(rr, max(0.0, px - S_SPH_AFT)))
        require(min_rib_clr >= 6.0 or min_rib_clr > 100000000.0, f"{code} rib_clr={min_rib_clr:.2f}")
        require(min_dome_clr >= 12.0 or min_dome_clr > 100000000.0, f"{code} dome_clr={min_dome_clr:.2f}")
        records.append(
            {
                "代码": code,
                "名称": name,
                "类型": "干舱设备",
                "s_mm": sx,
                "X_SNAME_mm": -sx,
                "y_mm": sy,
                "z_mm": sz,
                "最大包络半径_mm": round(r_max, 2),
                "距内环肋净隙_mm": round(min_rib_clr, 2) if min_rib_clr < 1e8 else "艉盖腔内",
                "距封头内壁净隙_mm": round(min_dome_clr, 2) if min_dome_clr < 1e8 else "筒段内",
                "分区与热管理": zone,
                "状态": status(
                    min_rib_clr >= 6 and min_dome_clr >= 12 and bat_gap >= 10 and min_pair[0] >= 6
                ),
            }
        )
    # 先求散热组件（与 BOXES 坐标强绑定），获取 DRV 曲面铝鞍真实外接盒并纳入穿舱内端防撞校核！
    r_main, r_dc, r_drv, parts, drv_saddle_box = cooling()
    boxes_with_saddle = list(BOXES) + [drv_saddle_box]
    # 显式三维校核 4 处后封头穿舱件外部 115 mm (65+50, r=18) 插头/折弯走廊与舱内 25 mm (r=14) 端接包络
    conn_checks = []
    for o in ph["openings"]:
        oy, oz = o["y"], o["z"]
        s_h, s_in = o["s_hole"], o["s_in"]
        nx, ny, nz = (s_h - S_SPH_AFT) / R_LID_OUT, oy / R_LID_OUT, oz / R_LID_OUT
        h_out = o["h_b"] - S_HEAD
        # 外部 115 mm 路径：先沿法线伸出 65 mm（插座+插头+锁紧套+出线护套），再向后折弯延伸 50 mm，包络半径 18 mm
        pts_ext = [
            (s_h + (h_out + d) * nx, oy + (h_out + d) * ny, oz + (h_out + d) * nz)
            for d in np.linspace(0.0, CONN_EXT_STRAIGHT, 131)
        ]
        p_turn = pts_ext[-1]
        pts_ext += [(p_turn[0] + d, p_turn[1], p_turn[2]) for d in np.linspace(0.5, CONN_EXT_AFT, 100)]
        min_dvl, min_ss, min_srv, min_fair = 1e9, 1e9, 1e9, 1e9
        r_plug = CONN_EXT_R
        for px, py, pz in pts_ext:
            min_fair = min(min_fair, (R_OUT - T_FAIR) - (math.hypot(py, pz) + r_plug))
            min_dvl = min(
                min_dvl,
                math.hypot(
                    max(0.0, math.hypot(px - S_DVL, py) - DVL_D / 2.0),
                    max(0.0, (Z_DVL - DVL_L / 2.0) - pz, pz - (Z_DVL + DVL_L / 2.0)),
                )
                - r_plug,
            )
            min_ss = min(
                min_ss,
                math.hypot(
                    max(0.0, math.hypot(px - S_SS_ELEC, pz - Z_SS_ELEC) - SS_ELEC_D / 2.0),
                    max(0.0, abs(py) - SS_ELEC_L / 2.0),
                )
                - r_plug,
            )
            for _, sy_s, sz_s in SERVO_POS:
                min_srv = min(
                    min_srv,
                    math.hypot(
                        max(0.0, math.hypot(py - sy_s, pz - sz_s) - SERVO_D / 2.0),
                        max(0.0, (S_SERVOS - SERVO_L / 2.0) - px, px - (S_SERVOS + SERVO_L / 2.0)),
                    )
                    - r_plug,
                )
        min_ext = min(min_dvl, min_ss, min_srv, min_fair)
        require(min_ext >= 35.0, f"{o['name']} ext 115mm clr fail: {min_ext:.1f}")
        # 舱内 25 mm 路径（同时检查 10 件干舱箱体与 DRV 曲面铝冷鞍！）
        min_in, nearest_box = 1e9, ""
        for d in np.linspace(0.0, CONN_INT_L, 101):
            px, py, pz = s_in - d * nx, (R_LID_IN - d) * ny, (R_LID_IN - d) * nz
            for code, _, sx, sy, sz, lx, ly, lz, _, _ in boxes_with_saddle:
                dist = (
                    math.sqrt(
                        max(0.0, abs(px - sx) - lx / 2.0) ** 2
                        + max(0.0, abs(py - sy) - ly / 2.0) ** 2
                        + max(0.0, abs(pz - sz) - lz / 2.0) ** 2
                    )
                    - CONN_INT_R
                )
                if dist < min_in:
                    min_in, nearest_box = dist, code
        require(min_in >= 22.0, f"{o['name']} inner 25mm clr fail: {min_in:.1f} ({nearest_box})")
        o["ext_115mm_clr_mm"] = round(min_ext, 1)
        o["ext_dvl_clr_mm"] = round(min_dvl, 1)
        o["int_25mm_clr_mm"] = round(min_in, 1)
        o["int_nearest"] = nearest_box
        conn_checks.append(o)

    p_dc_each_90 = (P_CTRL_TOT / 2.0) * (1.0 / ETA_ELEC - 1.0)
    p_dc_each_89 = (P_CTRL_TOT / 2.0) * (1.0 / ETA_DC_REF - 1.0)
    thermal = dict(
        interface_m2K_W=CONTACT_R,
        R_main_K_W=round(r_main, 4),
        R_dc_K_W=round(r_dc, 4),
        R_drv_K_W=round(r_drv, 4),
        dT_main_40W=round(40.0 * r_main, 2),
        p_dc_loss_90pct_W=round(p_dc_each_90, 2),
        p_dc_loss_89pct_W=round(p_dc_each_89, 2),
        dT_dc_90pct=round(p_dc_each_90 * r_dc, 2),
        dT_dc_89pct=round(p_dc_each_89 * r_dc, 2),
        cooling_mass_kg=sum(p[1] for p in parts),
        drv_saddle_box=drv_saddle_box,
    )
    return discs, p_back, min_pair, records, conn_checks, thermal


def cooling():
    parts = []
    resist = []
    # 从 BOXES 实时读取箱体贴壁面与轴向覆盖范围，彻底消除冷却模型与箱体坐标脱钩
    main_b = get_box("MAIN")
    dc1_b = get_box("DC1")
    dc2_b = get_box("DC2")
    wire_b = get_box("WIRE")
    drv_b = get_box("DRV")
    require(
        abs(dc1_b[2] - dc2_b[2]) < 1e-6
        and abs(dc1_b[3] + dc2_b[3]) < 1e-6
        and abs(dc1_b[4] - dc2_b[4]) < 1e-6
        and dc1_b[5:8] == dc2_b[5:8],
        "DC1/DC2 对称性不一致",
    )
    main_face = main_b[4] + main_b[7] / 2.0  # MAIN 底面 Z
    dc_face = abs(dc1_b[3]) + dc1_b[6] / 2.0  # DC 外侧面 |Y|
    wire_half_y = wire_b[6] / 2.0
    dc_z_max = dc1_b[4] + dc1_b[7] / 2.0
    drv_rear = drv_b[2] + drv_b[5] / 2.0  # DRV 后端面 s
    require(
        main_b[2] - main_b[5] / 2.0 <= COOL_S0 < COOL_S1 <= main_b[2] + main_b[5] / 2.0,
        "MAIN 轴向未覆盖冷靴区",
    )
    require(
        dc1_b[2] - dc1_b[5] / 2.0 <= COOL_S0 < COOL_S1 <= dc1_b[2] + dc1_b[5] / 2.0,
        "DC 轴向未覆盖冷靴区",
    )
    require(
        F + FIRST_RIB + 4 * L_BAY + RIB_B / 2 < COOL_S0 < COOL_S1 < F + FIRST_RIB + 5 * L_BAY - RIB_B / 2,
        "冷靴跨肋",
    )
    require(
        abs(WEDGE_R_RETRACT + 0.2 * WEDGE_TRAVEL + WEDGE_PAD_T - (WEDGE_R_LOCK + WEDGE_PAD_T)) < 1e-8
        and R_CLEAR > WEDGE_R_RETRACT,
        "冷靴行程",
    )
    require(CONTACT_R >= 0, "界面热阻不得为负")
    for name, lo, hi, face in [("MAIN", 20, 30, main_face), ("DC", 8, 18, dc_face)]:
        ang = np.deg2rad(np.linspace(lo, hi, 501))
        r0 = face / np.cos(ang)
        require(
            (name == "MAIN" and min(face * np.tan(ang)) > wire_half_y and max(face * np.tan(ang)) < main_b[6] / 2.0)
            or (name == "DC" and min(face * np.tan(ang)) > dc1_b[4] - dc1_b[7] / 2.0 and max(face * np.tan(ang)) < dc_z_max),
            "冷靴接触面越界",
        )
        # 基楔固定于箱体，顶面从 WEDGE_R_BASE0 沿 1:5 斜面升至 WEDGE_R_BASE0+20。滑楔向后移动 WEDGE_TRAVEL，外缘升至 WEDGE_R_LOCK。
        require(max(r0) <= WEDGE_R_BASE0 - 2.0 and WEDGE_R_BASE0 + 0.2 * (COOL_S1 - COOL_S0) < WEDGE_R_RETRACT, "楔块退让不足")
        area = (WEDGE_SLIDE_L / 1000.0) * min(r0) / 1000.0 * (ang[-1] - ang[0])
        resist.append(
            ((R_SHELL_IN - min(r0) - WEDGE_PAD_T) / 1000 / 167 + WEDGE_PAD_T / 1000 / 3 + T_SHELL / 1000 / 6.7 + 1 / 1500 + 3 * CONTACT_R)
            / area
        )

        # 锁紧态取 COOL_S0..COOL_S0+WEDGE_TRAVEL 基楔单层，后段为基楔+滑楔；垫与座全长。
        def sector(label, x0, x1, inner, outer, density):
            xx = np.linspace(x0, x1, 121)
            ri = np.broadcast_to(inner, (len(xx), len(ang)))
            ro = np.broadcast_to(outer, (len(xx), len(ang)))

            def integral(f):
                return np.trapezoid(np.trapezoid(f, ang, axis=1), xx)

            dv = (ro**2 - ri**2) / 2
            vol = integral(dv)
            cx = integral(dv * xx[:, None]) / vol
            moment = (ro**3 - ri**3) / 3
            y, z = [integral(moment * f(ang)) / vol for f in (np.sin, np.cos)]
            if name == "DC":
                y, z = z, y
            for sign in (-1, 1):
                parts.append((name + label + str(sign), density * vol / 1e6, cx, sign * y, z))

        s_split = COOL_S0 + WEDGE_TRAVEL
        sector("基楔前段", COOL_S0, s_split, r0, np.linspace(WEDGE_R_BASE0, WEDGE_R_BASE0 + 0.2 * WEDGE_TRAVEL, 121)[:, None], 2.7)
        sector("双楔段", s_split, COOL_S1, r0, WEDGE_R_LOCK, 2.7)
        sector("导热垫", COOL_S0, COOL_S1, WEDGE_R_LOCK, WEDGE_R_LOCK + WEDGE_PAD_T, 2)
        sector("弧座", COOL_S0, COOL_S1, WEDGE_R_LOCK + WEDGE_PAD_T, R_SHELL_IN, 2.7)
    # DRV 后端面上的 70×70 曲面鞍，坐标严格跟随 DRV 实时位置，轴向留 2 mm 导热垫
    saddle_w = 70.0
    require(saddle_w <= drv_b[6] and saddle_w <= drv_b[7], "DRV冷鞍尺寸超出DRV后端面")
    y, z = np.meshgrid(
        np.linspace(drv_b[3] - saddle_w / 2.0 + 0.25, drv_b[3] + saddle_w / 2.0 - 0.25, 140),
        np.linspace(drv_b[4] - saddle_w / 2.0 + 0.25, drv_b[4] + saddle_w / 2.0 - 0.25, 140),
    )
    h = S_SPH_AFT + np.sqrt(R_LID_IN**2 - y * y - z * z) - drv_rear - 2.0
    require(h.min() > 0, "冷鞍侵入封头")
    saddle_s1 = drv_rear + float(h.max()) + 2.0
    drv_saddle_box = (
        "DRV_SADDLE",
        "DRV后盖曲面冷鞍",
        0.5 * (drv_rear + saddle_s1),
        drv_b[3],
        drv_b[4],
        saddle_s1 - drv_rear,
        saddle_w,
        saddle_w,
        0.0,
        "后盖散热鞍",
    )
    parts.extend(
        [
            (
                "DRV曲面铝鞍",
                2.7 * (saddle_w * saddle_w) * h.mean() / 1e6,
                drv_rear + (h * h).sum() / h.sum() / 2,
                (h * y).sum() / h.sum(),
                (h * z).sum() / h.sum(),
            ),
            ("DRV垫", 0.0196, drv_rear + 1.0 + h.mean(), drv_b[3], drv_b[4]),
            ("托架紧固与压紧件预算", 0.30, 0.5 * (COOL_S0 + COOL_S1), 0, 0),
        ]
    )
    return (
        resist[0] / 2,
        resist[1],
        (h.max() / 1000 / 167 + 0.002 / 3 + S_HEAD / 1000 / 6.7 + 1 / 1500 + 2 * CONTACT_R)
        / ((saddle_w / 1000.0) ** 2),
        parts,
        drv_saddle_box,
    )


# ============================================================================
# 6. 2.0 mm CFRP 流线外罩 + 6061-T6 承力骨架 + LD 1000 浮材 + 严格三维配平
# ============================================================================
def integrate_cfrp_fairing() -> dict:
    """精确积分 2.0 mm CFRP 进流段与后段流线外罩体积与重心（扣除 Ø116 DVL 声窗）。"""

    def shell_seg(s0: float, s1: float):
        ss = np.unique(
            np.r_[np.linspace(s0, s1, 32001), [z for z in (T_FAIR, NOSE_END, MID_END) if s0 < z < s1]]
        )
        dv = math.pi * (offset(ss, 0) ** 2 - offset(ss, T_FAIR) ** 2)
        vol = float(np.trapezoid(dv, ss) / 1e6)
        s_cg = float(np.trapezoid(dv * ss, ss) / np.trapezoid(dv, ss))
        return vol, s_cg

    v_bow, s_bow = shell_seg(0.0, BOW_END)
    # 420..475 为随形填平层，内面与前半球设计贴合，外面R250
    length = F - BOW_END
    v_cap = math.pi * length**3 / 3e6
    s_bow = (v_bow * s_bow + v_cap * (F - 0.75 * length)) / (v_cap + v_bow)
    v_bow += v_cap
    v_aft_raw, s_aft_raw = shell_seg(A, CUT)
    v_dvl_cut = math.pi * ((DVL_WIN_D / 2.0) ** 2) * T_FAIR / 1e6  # Ø116 mm 底部 DVL 声窗开口
    v_aft = v_aft_raw - v_dvl_cut
    s_aft = (v_aft_raw * s_aft_raw - v_dvl_cut * S_DVL) / v_aft
    # DVL 开口在艇底 Z ≈ +(R_OUT - T_FAIR/2) mm，轻微上移后罩 Z 重心
    z_aft = (-v_dvl_cut * (R_OUT - T_FAIR / 2.0)) / v_aft
    return dict(
        v_bow=v_bow,
        m_bow=v_bow * RHO_CFRP,
        s_bow=s_bow,
        z_bow=0.0,
        v_aft=v_aft,
        m_aft=v_aft * RHO_CFRP,
        s_aft=s_aft,
        z_aft=z_aft,
        v_tot=v_bow + v_aft,
        m_tot=(v_bow + v_aft) * RHO_CFRP,
    )


def integrate_ld1000_blocks(ph: dict) -> list[dict]:
    """按可用横截面积积分，排除封头、收口及连杆槽。"""
    require(FOAM_CLEAR >= 1, "浮材法向净隙不足")
    blocks = []

    def add_slice(name, s0, s1, z_lo, z_hi, r_in_fn, slot_half_y=0.0, note=""):
        ss = np.linspace(s0, s1, 1601)

        # 精确圆弓面积和一阶矩，先扣中心槽，再扣内球与剩余区域的交集。
        def section(rr):
            rr = np.asarray(rr)
            h = np.sqrt(np.maximum(0, rr**2 - slot_half_y**2))

            def primitive(z):
                z = np.clip(z, -h, h)
                y = np.sqrt(np.maximum(0, rr**2 - z * z))
                return (
                    z * y
                    + rr**2 * np.arcsin(np.clip(z / np.maximum(rr, 1e-12), -1, 1))
                    - 2 * slot_half_y * z,
                    -2 * y**3 / 3 - slot_half_y * z * z,
                )

            ah, mh = primitive(z_hi)
            al, ml = primitive(z_lo)
            return ah - al, mh - ml

        ro = foam_radius(ss)
        ri = np.minimum(ro, np.array([r_in_fn(float(s)) for s in ss]))
        ao, mo = section(ro)
        ai, mi = section(ri)
        areas = ao - ai
        z_moms = mo - mi
        arr_a = np.array(areas)
        arr_zm = np.array(z_moms)
        vol = float(np.trapezoid(arr_a, ss) / 1e6)
        s_cg = float(np.trapezoid(arr_a * ss, ss) / np.trapezoid(arr_a, ss)) if vol > 0 else 0.5 * (s0 + s1)
        z_cg = float(np.trapezoid(arr_zm, ss) / np.trapezoid(arr_a, ss)) if vol > 0 else 0.0
        blocks.append(
            dict(
                name=name,
                s0=s0,
                s1=s1,
                z_hi=z_hi,
                slot_half_y=slot_half_y,
                vol_L=vol,
                mass_kg=vol * RHO_FOAM,
                net_buoy_kg=vol * (RHO_SW - RHO_FOAM),
                s_mm=s_cg,
                z_mm=z_cg,
                note=note,
            )
        )

    add_slice(
        "艏尖段上部浮材(LD1000)",
        15.0,
        223.0,
        -250.0,
        155.0,
        lambda s: 0.0,
        0.0,
        "外罩内缩1mm,前半球前,z≤+155",
    )
    add_slice(
        "前半球上外环浮材(LD1000)",
        227.0,
        418.0,
        -250.0,
        145.0,
        lambda s: math.sqrt(max(0.0, 251.0**2 - (F - s) ** 2)) if abs(F - s) < 251.0 else 0.0,
        0.0,
        "进流段内贴合前半球,z≤+145",
    )
    min_conn_s = min(o["s_hole"] for o in ph["openings"])
    require(BLOCK3_S1 <= min_conn_s - 25.0, "BLOCK3_S1 <= min_conn_s - 25.0")
    add_slice(
        "后半球上外环浮材(LD1000)",
        1256.0,
        BLOCK3_S1,
        -R_OUT,
        0.0,
        lambda s: math.sqrt(max(0.0, (R_LID_OUT + 1.0) ** 2 - (s - S_SPH_AFT) ** 2))
        if abs(s - S_SPH_AFT) < R_LID_OUT + 1.0
        else 0.0,
        0.0,
        f"止于s{BLOCK3_S1:.0f},距最近穿舱孔+{min_conn_s - BLOCK3_S1:.1f}mm",
    )
    add_slice(
        "去流段前部双瓣浮材(LD1000,扣30mm槽)",
        1675.0,
        1910.0,
        -250.0,
        -30.0,
        lambda s: 0.0,
        15.0,
        "位于s1920导向隔框前,z≤-30,|Y|≥15",
    )
    add_slice(
        "去流段后部双瓣浮材(LD1000,扣30mm槽)",
        1930.0,
        2195.0,
        -250.0,
        -38.0,
        lambda s: 0.0,
        15.0,
        "位于导向框与0.25c舵轴之间,z≤-38,|Y|≥15",
    )
    return blocks


def solve_balance(ph: dict, discs: list[dict]) -> dict:
    fairing = integrate_cfrp_fairing()
    blocks = integrate_ld1000_blocks(ph)
    s_ctrl_cg = sum(d["s_mm"] * d["n_cells"] for d in discs if d["is_ctrl"]) / N_CTRL_CELLS
    s_prop_cg = sum(d["s_mm"] * d["n_cells"] for d in discs if not d["is_ctrl"]) / N_PROP_CELLS
    s_bat_all = (s_ctrl_cg * N_CTRL_CELLS + s_prop_cg * N_PROP_CELLS) / TOTAL_CELLS
    # 校核湿舱全在平行中体内 & DVL 完全内收 & 法兰外径避让外罩
    r_dvl_outer = math.hypot(DVL_D / 2.0, Z_DVL + DVL_L / 2.0)
    require(r_dvl_outer < R_OUT, "r_dvl_outer < R_OUT")
    require(
        S_DVL + DVL_D / 2.0 <= MID_END and S_SERVOS + SERVO_L / 2.0 <= MID_END,
        "S_DVL + DVL_D/2 <= MID_END and S_SERVOS + SERVO_L/2 <= MID_END",
    )
    require(S_DVL - DVL_D / 2.0 - AFT_DOME_END >= 25.0, "S_DVL - DVL_D/2 - AFT_DOME_END >= 25.0")
    require(R_OUT - T_FAIR - R_FLANGE_OUT >= 2.0, "R_OUT - T_FAIR - R_FLANGE_OUT >= 2.0")
    min_hrod_fair_clr, crank_outer_clr, crank_motor_clr = linkage()
    # 等质量分摊三路连杆及端件，按中位端点均值计质心与排水中心。
    rod_s = (FRONT_AXIS + RUD_AXIS_S) / 2
    rod_y = YAW_ARM / 3
    rod_z = (2 * CRANK_ARM_R + 0.5 * (YAW_ROD_Z_START + YAW_ROD_Z_END)) / 3
    # 主艇体精确排水体积与浮心（s=0..CUT）
    s_grid = np.linspace(0.0, CUT, 4001)
    r_grid = np.array([R_hull(float(x)) for x in s_grid])
    area_grid = math.pi * r_grid * r_grid
    v_hull_L = float(np.trapezoid(area_grid, s_grid) / 1e6)
    s_hull_cb = float(np.trapezoid(area_grid * s_grid, s_grid) / np.trapezoid(area_grid, s_grid))
    # 推进器真实排水量：严格采用画册第 45 页 0-1500m 实标（空中 8.0 kg, 水中 6.4 kg -> 净浮力 1.60 kg -> 排水 1.561 L！）
    s_ss_trans = 845.0  # 平行中体圆筒段下方
    v_trans_L = 2.0 * SS_TRANS_L * SS_TRANS_W * SS_TRANS_H / 1e6  # 1.4720 L
    v_rud_L = rudder_geometry().volume
    v_prop_tot_L = (8.0 - 6.4) / RHO_SW  # 1.5610 L (画册实测，无高估!)
    # 按推进器总长 355.9 mm 中 170 mm 伸入截尾段、185.9 mm 露出截尾面拆分内外排水（避免 170 mm 轴向重复计浮）
    v_prop_in_L = 0.850  # 截尾面内前段电机筒实占水
    v_prop_ext_L = v_prop_tot_L - v_prop_in_L  # 0.7110 L (截尾面外导流罩+桨叶+尾锥实占水)
    s_prop_in = S0 + 85.0  # 2355.0 mm
    s_prop_ext = CUT + 85.0  # 2525.0 mm
    s_prop_vol_cb = (v_prop_in_L * s_prop_in + v_prop_ext_L * s_prop_ext) / v_prop_tot_L
    s_thruster_cg = 0.65 * s_prop_in + 0.35 * s_prop_ext  # 2414.5 mm
    v_ext_L = v_trans_L + v_rud_L + v_prop_ext_L
    s_ext_cb = (
        v_trans_L * s_ss_trans + v_rud_L * (rudder_geometry().centroid) + v_prop_ext_L * s_prop_ext
    ) / v_ext_L
    v_disp_L = v_hull_L + v_ext_L
    m_disp = v_disp_L * RHO_SW
    s_cb = (v_hull_L * s_hull_cb + v_ext_L * s_ext_cb) / v_disp_L
    z_cb = (v_trans_L * (SS_TRANS_R * math.sin(math.radians(SS_TRANS_ANG_DEG)))) / v_disp_L
    y_cb = 0.0
    # 6061-T6 承力骨架（3 段明确结构传力路径，彻底消除悬空！）
    frame_items = [
        ("艏部承力肋架与铅块安装座(6061-T6)", 0.40, 260.0, 0.0, 60.0),
        ("后平行中体湿舱承力框(DVL/侧扫/3舵机架)", 1.00, 1575.0, 0.0, 20.0),
        ("去流段承力骨架(导向隔框+舵轴框+推力安装环)", 1.20, 2140.0, 0.0, 0.0),
    ]
    fixed_items = [
        (
            f"TC4六肋耐压舱总成(L{L_CYL:.0f}+B{RIB_B:.1f}+R246法兰,几何积分)",
            ph["m_tc4"],
            ph["s_tc4"],
            0.0,
            0.0,
        ),
        (
            f"控制电池裸芯({N_CTRL_CELLS}节_{S_CTRL}S{P_CTRL}P_44.4V,Z=+{Z_BAT:.0f})",
            N_CTRL_CELLS * M_CELL,
            s_ctrl_cg,
            0.0,
            Z_BAT,
        ),
        (
            f"动力电池裸芯({N_PROP_CELLS}节_{S_PROP}S{P_PROP}P_296.0V,Z=+{Z_BAT:.0f})",
            N_PROP_CELLS * M_CELL,
            s_prop_cg,
            0.0,
            Z_BAT,
        ),
        (f"电池盘架母排与铝导热环/隔热板(Z=+{Z_BAT:.0f})", 10.50, s_bat_all, 0.0, Z_BAT),
    ]
    for code, name, sx, sy, sz, lx, ly, lz, m, _ in BOXES:
        if m > 0:
            fixed_items.append((name, m, sx, sy, sz))
    fixed_items.extend(
        [
            *cooling()[3],
            ("舱内线束/预充熔断与接插件(2.5mm²)", 2.10, 840.0, 0.0, 0.0),
            (
                f"艏部CFRP外罩及随形收口(s=0–{F:.0f})",
                fairing["m_bow"],
                fairing["s_bow"],
                0.0,
                fairing["z_bow"],
            ),
            (
                f"后部2.0mm CFRP流线外罩(s={A:.0f}–{CUT:.0f},扣DVL窗)",
                fairing["m_aft"],
                fairing["s_aft"],
                0.0,
                fairing["z_aft"],
            ),
        ]
    )
    fixed_items.extend(frame_items)
    fixed_items.extend(
        [
            (f"侧扫电子舱(横置s={S_SS_ELEC:.0f},平行中体)", 2.60, S_SS_ELEC, 0.0, Z_SS_ELEC),
            (f"DVL(声窗s={S_DVL:.0f},Z={Z_DVL:.0f},平行中体)", 2.60, S_DVL, 0.0, Z_DVL),
            ("左右侧扫换能器(25°外置+低阻线槽)", 2.80, s_ss_trans, 0.0, (SS_TRANS_R * math.sin(math.radians(SS_TRANS_ANG_DEG)))),
        ]
    )
    for s_name, sy_s, sz_s in SERVO_POS:
        fixed_items.append((s_name, SERVO_M, S_SERVOS, sy_s, sz_s))
    fixed_items.extend(
        [
            ("去流段泡水不锈钢推拉连杆与摇臂组件", 0.95, rod_s, rod_y, rod_z),
            ("TZ1050S推进器(0–1500m,画册实标8.0kg)", 8.00, s_thruster_cg, 0.0, 0.0),
            ("十字尾舵片(4片NACA0012,c=125mm)", 0.82, rudder_geometry().centroid, 0.0, 0.0),
        ]
    )
    for o in ph["openings"]:
        fixed_items.append(
            (o["name"] + "(凸台+组件)", o["m_boss"] + o["m_plug"], o["s_hole"], o["y"], o["z"])
        )
        dm = -math.pi * (o["d_h"] / 2) ** 2 * S_HEAD * RHO_TI
        k = 1 - S_HEAD / (2 * R_LID_OUT)
        # 扣孔质量和纵矩已在TC4总成，横垂矩在总成行修正
        row = fixed_items[0]
        fixed_items[0] = (*row[:3], row[3] + dm * k * o["y"] / row[1], row[4] + dm * k * o["z"] / row[1])
    # 精确汇总全部实占水体积（用于精确回算自由透水腔排水量与三维配平）
    v_ph_cyl = math.pi * (R_OUT**2) * L_CYL / 1e6
    v_ph_f = (2.0 * math.pi / 3.0 * (R_OUT**3)) / 1e6
    v_ph_r = ph["v_rear"]
    v_ph_tot = v_ph_cyl + v_ph_f + v_ph_r
    s_ph_vol = (
        v_ph_cyl * (F + L_CYL / 2.0) + v_ph_f * (F - 3.0 * R_OUT / 8.0) + v_ph_r * ph["s_rear"]
    ) / v_ph_tot
    v_ss_elec = math.pi * ((SS_ELEC_D / 2.0) ** 2) * SS_ELEC_L / 1e6
    v_dvl = math.pi * ((DVL_D / 2.0) ** 2) * DVL_L / 1e6
    v_servo_each = math.pi * ((SERVO_D / 2.0) ** 2) * SERVO_L / 1e6
    v_servos = 3.0 * v_servo_each
    v_rods = 0.95 / 7.90
    v_frame_tot = sum(fr[1] / RHO_AL for fr in frame_items)
    s_frame_vol = sum((fr[1] / RHO_AL) * fr[2] for fr in frame_items) / v_frame_tot
    z_frame_vol = sum((fr[1] / RHO_AL) * fr[4] for fr in frame_items) / v_frame_tot
    v_open_tot = sum(o["m_boss"] / 4.43 + o["m_plug"] / 2.80 for o in ph["openings"])
    s_open_vol = (
        sum((o["m_boss"] / 4.43 + o["m_plug"] / 2.80) * o["s_hole"] for o in ph["openings"]) / v_open_tot
    )
    v_solid_no_foam_no_lead = (
        v_ph_tot
        + fairing["v_tot"]
        + v_frame_tot
        + v_ss_elec
        + v_dvl
        + v_servos
        + v_rods
        + v_open_tot
        + v_trans_L
        + v_rud_L
        + v_prop_tot_L
    )
    m_fixed = sum(it[1] for it in fixed_items)
    v_foam_tot = sum(b["vol_L"] for b in blocks)
    m_foam_tot = sum(b["mass_kg"] for b in blocks)
    buoy_avail = (v_solid_no_foam_no_lead + v_foam_tot) * RHO_SW
    net_buoy_to_trim = buoy_avail - (m_fixed + m_foam_tot)
    require(net_buoy_to_trim > 0.5, f"Insufficient buoyancy: net={net_buoy_to_trim:.2f} kg")
    m_lead_tot = net_buoy_to_trim / (1.0 - RHO_SW / RHO_LEAD)
    v_water_L = v_disp_L - (v_solid_no_foam_no_lead + v_foam_tot + m_lead_tot / RHO_LEAD)
    m_water = v_water_L * RHO_SW
    # 严格位于 2.0 mm 外罩内壁内的前/后龙骨铅块站位
    s_lead_f, y_lead_f, z_lead_f = 255.0, 42.0, 188.0
    s_lead_a, y_lead_a, z_lead_a = 1760.0, 48.0, 184.0
    ms_fixed = sum(it[1] * it[2] for it in fixed_items)
    ms_foam = sum(b["mass_kg"] * b["s_mm"] for b in blocks)
    vs_solid = (
        v_ph_tot * s_ph_vol
        + fairing["v_bow"] * fairing["s_bow"]
        + fairing["v_aft"] * fairing["s_aft"]
        + v_frame_tot * s_frame_vol
        + v_ss_elec * S_SS_ELEC
        + v_dvl * S_DVL
        + v_servos * S_SERVOS
        + v_rods * rod_s
        + v_open_tot * s_open_vol
        + v_trans_L * s_ss_trans
        + v_rud_L * rudder_geometry().centroid
        + v_prop_tot_L * s_prop_vol_cb
        + sum(b["vol_L"] * b["s_mm"] for b in blocks)
    )
    rhs_ms = RHO_SW * vs_solid - (ms_fixed + ms_foam)
    k_lead = 1.0 - RHO_SW / RHO_LEAD
    m_lead_a = (rhs_ms - m_lead_tot * k_lead * s_lead_f) / (k_lead * (s_lead_a - s_lead_f))
    m_lead_f = m_lead_tot - m_lead_a
    require(m_lead_f >= 0.3 and m_lead_a >= 0.3, f"Lead split fail: fwd={m_lead_f:.2f}, aft={m_lead_a:.2f}")
    # 横向严格归零
    my_fixed = sum(it[1] * it[3] for it in fixed_items)
    vy_solid = v_rods * rod_y + sum(
        (o["m_boss"] / 4.43 + o["m_plug"] / 2.80) * o["y"] for o in ph["openings"]
    )
    dm_lat = -(my_fixed - RHO_SW * vy_solid) / (k_lead * 2.0 * y_lead_a)
    m_lead_aL = m_lead_a / 2.0 - dm_lat
    m_lead_aR = m_lead_a / 2.0 + dm_lat
    require(m_lead_aL > 0.1 and m_lead_aR > 0.1, "m_lead_aL > 0.1 and m_lead_aR > 0.1")
    # 实体铅块 8 角点严格 3D 防越界校核（按外罩内壁 法向内偏2 mm 检核！）
    w_lf, h_lf = 40.0, 24.0
    l_lf = m_lead_f / 2 / RHO_LEAD * 1e6 / (w_lf * h_lf)
    min_lf_fair, min_lf_hemi = 1e9, 1e9
    for ds in (-l_lf / 2.0, l_lf / 2.0):
        for dy in (-w_lf / 2.0, w_lf / 2.0):
            for dz in (-h_lf / 2.0, h_lf / 2.0):
                ps, py, pz = s_lead_f + ds, y_lead_f + dy, z_lead_f + dz
                min_lf_fair = min(min_lf_fair, offset(ps, T_FAIR) - math.hypot(py, pz))
                min_lf_hemi = min(min_lf_hemi, math.sqrt((F - ps) ** 2 + py**2 + pz**2) - 250.0)
    require(
        min_lf_fair >= 5.0 and min_lf_hemi >= 5.0,
        f"Bow lead fail: fair={min_lf_fair:.2f}, hemi={min_lf_hemi:.2f}",
    )
    w_la, h_la = 50.0, 30.0
    l_la = max(m_lead_aL, m_lead_aR) / RHO_LEAD * 1e6 / (w_la * h_la)
    min_la_fair = 1e9
    for ds in (-l_la / 2.0, l_la / 2.0):
        for dy in (-w_la / 2.0, w_la / 2.0):
            for dz in (-h_la / 2.0, h_la / 2.0):
                ps, py, pz = s_lead_a + ds, y_lead_a + dy, z_lead_a + dz
                min_la_fair = min(min_la_fair, offset(ps, T_FAIR) - math.hypot(py, pz))
    require(min_la_fair >= 5.0, f"Aft lead fail: fair={min_la_fair:.2f}")
    # 精确回算罩内自由透水腔海水三维重心
    vs_lead = (m_lead_f * s_lead_f + m_lead_a * s_lead_a) / RHO_LEAD
    vy_lead = (m_lead_aL * (-y_lead_a) + m_lead_aR * y_lead_a) / RHO_LEAD
    vz_solid = (
        fairing["v_aft"] * fairing["z_aft"]
        + v_frame_tot * z_frame_vol
        + v_ss_elec * Z_SS_ELEC
        + v_dvl * Z_DVL
        + sum(v_servo_each * sz_s for _, _, sz_s in SERVO_POS)
        + v_rods * rod_z
        + sum((o["m_boss"] / 4.43 + o["m_plug"] / 2.80) * o["z"] for o in ph["openings"])
        + v_trans_L * (SS_TRANS_R * math.sin(math.radians(SS_TRANS_ANG_DEG)))
        + sum(b["vol_L"] * b["z_mm"] for b in blocks)
        + (m_lead_f * z_lead_f + m_lead_a * z_lead_a) / RHO_LEAD
    )
    s_water = (v_disp_L * s_cb - vs_solid - vs_lead) / v_water_L
    y_water = (v_disp_L * y_cb - vy_solid - vy_lead) / v_water_L
    z_water = (v_disp_L * z_cb - vz_solid) / v_water_L
    all_rows = list(fixed_items)
    for b in blocks:
        all_rows.append((b["name"], b["mass_kg"], b["s_mm"], 0.0, b["z_mm"]))
    all_rows.append(("前左配平铅(外罩内龙骨座)", m_lead_f / 2.0, s_lead_f, -y_lead_f, z_lead_f))
    all_rows.append(("前右配平铅(外罩内龙骨座)", m_lead_f / 2.0, s_lead_f, y_lead_f, z_lead_f))
    all_rows.append(("后左配平铅(外罩内横向微调)", m_lead_aL, s_lead_a, -y_lead_a, z_lead_a))
    all_rows.append(("后右配平铅(外罩内横向微调)", m_lead_aR, s_lead_a, y_lead_a, z_lead_a))
    m_dry_air = sum(r[1] for r in all_rows)
    all_rows.append(("外罩内自由透水腔海水(1025kg/m³,出水经排水孔排干)", m_water, s_water, y_water, z_water))
    m_tot = sum(r[1] for r in all_rows)
    s_cg = sum(r[1] * r[2] for r in all_rows) / m_tot
    y_cg = sum(r[1] * r[3] for r in all_rows) / m_tot
    z_cg = sum(r[1] * r[4] for r in all_rows) / m_tot
    bg = z_cg - z_cb
    require(abs(m_tot - m_disp) < 0.0001, "abs(m_tot - m_disp) < 0.0001")
    require(abs(s_cg - s_cb) < 0.001, "abs(s_cg - s_cb) < 0.001")
    require(abs(y_cg - y_cb) < 0.0001, "abs(y_cg - y_cb) < 0.0001")
    require(bg >= 10.0, f"BG {bg:.2f} < 10 mm")
    return dict(
        fairing=fairing,
        blocks=blocks,
        all_rows=all_rows,
        m_disp=m_disp,
        m_dry_air=m_dry_air,
        m_water=m_water,
        v_water_L=v_water_L,
        v_foam_tot=v_foam_tot,
        m_foam_tot=m_foam_tot,
        m_lead_f=m_lead_f,
        m_lead_a=m_lead_a,
        m_lead_aL=m_lead_aL,
        m_lead_aR=m_lead_aR,
        m_lead_tot=m_lead_tot,
        s_cg=s_cg,
        s_cb=s_cb,
        y_cg=y_cg,
        y_cb=y_cb,
        z_cg=z_cg,
        z_cb=z_cb,
        bg=bg,
        s_lead_f=s_lead_f,
        z_lead_f=z_lead_f,
        l_lf=l_lf,
        h_lf=h_lf,
        min_lf_fair=min_lf_fair,
        min_lf_hemi=min_lf_hemi,
        s_lead_a=s_lead_a,
        z_lead_a=z_lead_a,
        l_la=l_la,
        h_la=h_la,
        min_la_fair=min_la_fair,
        min_hrod_fair_clr=min_hrod_fair_clr,
        crank_outer_clr=crank_outer_clr,
        crank_motor_clr=crank_motor_clr,
        r_dvl_outer=r_dvl_outer,
        s_ss_trans=s_ss_trans,
        v_trans_L=v_trans_L,
        v_prop_tot_L=v_prop_tot_L,
        v_prop_in_L=v_prop_in_L,
        v_prop_ext_L=v_prop_ext_L,
        s_thruster_cg=s_thruster_cg,
    )


# ============================================================================
# 7. 全套工程图绘制（供独立复算与报告复用）
# ============================================================================
def plot_figures(
    ph, discs, bal, drag_rows, prop_rows, range_rows, out_dir: Path = OUT_DIR, academic: bool = False
):
    out_dir.mkdir(parents=True, exist_ok=True)
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon, Rectangle

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fnames = (
        [
            "fig1_general_arrangement.png",
            "fig2_drag_propulsion.png",
            "fig3_range_speed.png",
            "fig4_hull_battery.png",
        ]
        if academic
        else [
            "图1_总体布置与分站位横剖面图.png",
            "图2_阻力推进匹配与10A校核.png",
            "图3_航程速度曲线.png",
            "图4_耐压舱规范校核与电池盘截面.png",
        ]
    )
    dpi = 300 if academic else 220
    # --- 图 1：三联幅总布置图 ---
    fig, (ax1, ax_mid, ax2) = plt.subplots(
        1, 3, figsize=(20.6, 6.7), gridspec_kw={"width_ratios": [2.75, 1.0, 1.0]}
    )
    ss = np.linspace(0.0, CUT, 800)
    rr = np.array([R_hull(float(x)) for x in ss])
    ax1.plot(ss, rr, "k-", lw=2.1, label="艇体外轮廓(含2mm CFRP流线外罩)")
    ax1.plot(ss, -rr, "k-", lw=2.1)
    # 标示 2.0 mm CFRP 外罩内壁虚线（艏 [0..BOW_END] 与 艉 [A..CUT]）
    s_b = np.linspace(2.0, BOW_END, 200)
    r_bi = offset(s_b, T_FAIR)
    ax1.plot(s_b, r_bi, color="#555", ls=":", lw=0.9)
    cap = np.linspace(BOW_END, F, 101)
    for sign in [-1, 1]:
        ax1.fill_between(cap, sign * np.sqrt(R_OUT**2 - (cap - F) ** 2), sign * R_OUT, color="#248672")
    ax1.plot(s_b, -r_bi, color="#555", ls=":", lw=0.9)
    s_a = np.linspace(A, CUT, 300)
    r_ai = offset(s_a, T_FAIR)
    ax1.plot(s_a, r_ai, color="#555", ls=":", lw=0.9)
    ax1.plot(s_a, -r_ai, color="#555", ls=":", lw=0.9)
    ax1.axvline(NOSE_END, color="#888", ls=":", lw=1.0)
    ax1.axvline(MID_END, color="#888", ls=":", lw=1.0)
    ax1.text(
        NOSE_END / 2, -290, "进流段(403.8mm)\n2mm外罩+前半球+浮材", ha="center", fontsize=8.1, color="#444"
    )
    ax1.text(
        (NOSE_END + MID_END) / 2,
        -290,
        f"平行中体段({MID_END - NOSE_END:.1f}mm)\nTC4耐压舱+DVL+侧扫+3台Ø58×115充油舵机",
        ha="center",
        fontsize=8.2,
        color="#1b365d",
        fontweight="bold",
    )
    ax1.text(
        (MID_END + CUT) / 2,
        -290,
        f"去流段(截尾剩{CUT - MID_END:.1f}mm)\n2mm外罩+6061骨架+双瓣浮材+连杆",
        ha="center",
        fontsize=8.0,
        color="#444",
    )
    # 耐压舱筒段、6 道内环肋、前半球与 R246 沉头法兰后半球
    th_f = np.linspace(math.pi / 2, 3 * math.pi / 2, 120)
    ax1.plot(F + 250 * np.cos(th_f), 250 * np.sin(th_f), color="#1b365d", lw=2.1)
    ax1.plot([F, A], [250, 250], color="#1b365d", lw=2.1)
    ax1.plot([F, A], [-250, -250], color="#1b365d", lw=2.1)
    th_a = np.linspace(-math.pi / 2, math.pi / 2, 120)
    ax1.plot(S_SPH_AFT + R_LID_OUT * np.cos(th_a), R_LID_OUT * np.sin(th_a), color="#1b365d", lw=2.1)
    ax1.plot([A, S_SPH_AFT, S_SPH_AFT], [R_FLANGE_OUT, R_FLANGE_OUT, R_LID_OUT], color="#1b365d", lw=1.7)
    ax1.plot([A, S_SPH_AFT, S_SPH_AFT], [-R_FLANGE_OUT, -R_FLANGE_OUT, -R_LID_OUT], color="#1b365d", lw=1.7)
    for k_rib in range(N_RIB):
        sr = F + FIRST_RIB + k_rib * L_BAY
        ax1.plot([sr, sr], [-242.5, -215], color="#2c5aa0", lw=2.4)
        ax1.plot([sr, sr], [215, 242.5], color="#2c5aa0", lw=2.4)
    # 5 块 LD 1000 浮材（按3 mm法向偏移绘制）
    for b in bal["blocks"]:
        sb = np.linspace(b["s0"], b["s1"], 120)
        r_in_hull = foam_radius(sb)
        z_top = -r_in_hull
        z_bot = np.minimum(r_in_hull, b["z_hi"])
        if "前半球" in b["name"]:
            z_bot = np.minimum(
                z_bot,
                np.array(
                    [
                        (
                            -math.sqrt(max(0.0, 251.0**2 - (F - float(x)) ** 2))
                            if abs(F - float(x)) < 251.0
                            else b["z_hi"]
                        )
                        for x in sb
                    ]
                ),
            )
        elif "后半球" in b["name"]:
            z_bot = np.minimum(
                z_bot,
                np.array(
                    [
                        (
                            -math.sqrt(max(0.0, 233.0**2 - (float(x) - S_SPH_AFT) ** 2))
                            if abs(float(x) - S_SPH_AFT) < 233.0
                            else b["z_hi"]
                        )
                        for x in sb
                    ]
                ),
            )
        valid = z_bot > z_top
        require(
            np.all(np.abs(z_top[valid]) <= r_in_hull[valid] + 1e-06)
            and np.all(np.abs(z_bot[valid]) <= r_in_hull[valid] + 1e-06),
            "np.all(np.abs(z_top[valid]) <= r_in_hull[valid] + 1e-06) and np.all(np.abs(z_bot[valid]) <= r_in_hull[valid] + 1e-06)",
        )
        ls_b = "--" if b["slot_half_y"] > 0 else "-"
        al_b = 0.48 if b["slot_half_y"] > 0 else 0.66
        ax1.fill_between(
            sb,
            z_top,
            z_bot,
            where=valid,
            facecolor="#f4d87c",
            edgecolor="#a67c00",
            alpha=al_b,
            lw=0.85,
            ls=ls_b,
        )
    ax1.text(
        1770, -214, "LD1000双瓣浮材(|Y|≥15mm)", ha="center", fontsize=6.7, color="#735300", fontweight="bold"
    )
    # 8 盘电池（准确按 Z_BAT=+7.0 mm 绘制）
    for d in discs:
        col = "#4a7ebb" if d["is_ctrl"] else "#5f9e6e"
        ax1.add_patch(
            Rectangle(
                (d["s_mm"] - CELL_L / 2, d["z_mm"] - d["r_env"]),
                CELL_L,
                2 * d["r_env"],
                facecolor=col,
                edgecolor="#222",
                alpha=0.78,
                lw=0.75,
            )
        )
        ax1.text(
            d["s_mm"],
            d["z_mm"],
            d["code"],
            ha="center",
            va="center",
            fontsize=7.2,
            color="white",
            fontweight="bold",
        )
    # 干舱电子设备
    box_colors = {
        "MAIN": "#e8a55a",
        "INS": "#8c78b8",
        "BMSC": "#6fa3ad",
        "BMSP": "#d46a6a",
        "CONT": "#b83b3b",
        "DRV": "#d9822b",
    }
    for code, _, sx, sy, sz, lx, ly, lz, _, _ in BOXES:
        if code in box_colors:
            ax1.add_patch(
                Rectangle(
                    (sx - lx / 2, sz - lz / 2),
                    lx,
                    lz,
                    facecolor=box_colors[code],
                    edgecolor="#222",
                    alpha=0.85,
                    lw=0.85,
                )
            )
            if code == "CONT":
                ax1.text(
                    sx,
                    sz,
                    "CONT(左)\nDRV(右)",
                    ha="center",
                    va="center",
                    fontsize=6.4,
                    color="white",
                    fontweight="bold",
                )
            elif code != "DRV":
                ax1.text(sx, sz, code, ha="center", va="center", fontsize=7.2, fontweight="bold")
    # 4 处对角水密接插件标记（在纵投影 Z=-103/+101 处清晰标示）
    for o in ph["openings"]:
        ax1.plot(o["s_hole"], o["z"], "ks", ms=4.2)
    # 后平行中体湿舱：DVL、侧扫电子舱、3 台假设尺寸 Ø58×115 充油舵机
    ax1.add_patch(
        Rectangle((S_DVL - 56, Z_DVL - 85), 112, 170, facecolor="#88b878", edgecolor="#274e13", lw=1.05)
    )
    ax1.text(S_DVL, Z_DVL, "DVL\n(开窗)", ha="center", va="center", fontsize=7.2, fontweight="bold")
    ax1.add_patch(
        Rectangle(
            (S_SS_ELEC - 55, Z_SS_ELEC - 55), 110, 110, facecolor="#9bbbe8", edgecolor="#1c4587", lw=1.05
        )
    )
    ax1.text(S_SS_ELEC, Z_SS_ELEC, "侧扫\n电子", ha="center", va="center", fontsize=7.2, fontweight="bold")
    ax1.add_patch(
        Rectangle(
            (S_SERVOS - SERVO_L / 2, -162 - SERVO_D / 2),
            SERVO_L,
            SERVO_D,
            facecolor="#d97a26",
            edgecolor="#7e5109",
            lw=1.0,
        )
    )
    ax1.text(
        S_SERVOS,
        -162,
        "方向舵机\nØ58×115",
        ha="center",
        va="center",
        fontsize=6.2,
        color="white",
        fontweight="bold",
    )
    # 去流段中段铝合金防挠导向隔框 (s = 1920 mm)
    r_guide = offset(S_ROD_GUIDE, T_FAIR)
    ax1.plot([S_ROD_GUIDE, S_ROD_GUIDE], [-r_guide, r_guide], color="#444", lw=2.2, ls="-.")
    ax1.text(S_ROD_GUIDE + 15, 274, "导向隔框\ns=1920", ha="center", fontsize=6.8, color="#333")
    # 泡水不锈钢连杆（准确连接至 0.25c 舵轴 RUD_AXIS_S = 2241.25 mm）
    s_rod0, z_rod0 = FRONT_AXIS, YAW_ROD_Z_START
    s_rod1, z_rod1 = RUD_AXIS_S, YAW_ROD_Z_END
    z_rod_1800 = z_rod0 + (z_rod1 - z_rod0) * ((1800.0 - s_rod0) / (s_rod1 - s_rod0))
    ax1.plot(
        [s_rod0, s_rod1],
        [z_rod0, z_rod1],
        color="#6e4406",
        lw=1.9,
        ls="--",
        label="泡水连杆(过s1920导向框→0.25c舵轴)",
    )
    ax1.plot([s_rod0, s_rod1], [CRANK_ARM_R, CRANK_ARM_R], color="#6e4406", lw=1.9, ls="--")
    ax1.axvline(RUD_AXIS_S, ymin=0.14, ymax=0.86, color="#1b2631", ls=":", lw=0.85, alpha=0.6)
    # 垂直尾舵外露面（s = 2210..2335, tip = 244 mm）
    s_poly = np.linspace(RUD_S0, RUD_S1, 40)
    r_poly = np.array([R_hull(float(x)) for x in s_poly]) + ROOT_GAP
    ax1.add_patch(
        Polygon(
            list(zip(s_poly, -r_poly)) + [(RUD_S1, -RUD_V_TIP), (RUD_S0, -RUD_V_TIP)],
            closed=True,
            facecolor="#5d6d7e",
            edgecolor="#1b2631",
            alpha=0.88,
            lw=0.95,
        )
    )
    ax1.add_patch(
        Polygon(
            list(zip(s_poly, r_poly)) + [(RUD_S1, RUD_V_TIP), (RUD_S0, RUD_V_TIP)],
            closed=True,
            facecolor="#5d6d7e",
            edgecolor="#1b2631",
            alpha=0.88,
            lw=0.95,
        )
    )
    ax1.text(
        0.5 * (RUD_S0 + RUD_S1),
        -194,
        "十字尾舵\n(c125)",
        ha="center",
        va="center",
        fontsize=6.6,
        color="white",
        fontweight="bold",
    )
    # 侧扫两只在纵向重合，径向32、切向46。
    center, height = side_projection()
    ax1.add_patch(
        Rectangle(
            (bal["s_ss_trans"] - 250, center - height / 2),
            500,
            height,
            facecolor="#b87399",
            edgecolor="#4c1130",
            alpha=0.78,
            lw=0.95,
        )
    )
    ax1.text(
        bal["s_ss_trans"],
        center,
        "外置侧扫 (25°投影)",
        ha="center",
        va="center",
        fontsize=7.2,
        color="white",
        fontweight="bold",
    )
    for x, w, r in [(S0, 231.4, 47), (S0 + 231.4, 99.9, 121.75), (S0 + 331.3, 24.6, 25)]:
        ax1.add_patch(Rectangle((x, -r), w, 2 * r, facecolor="#a1a9b1", edgecolor="#333", alpha=0.82))
    ax1.text(
        S0 + L_PROP_FULL / 2,
        0,
        "TZ1050S\n推进器",
        ha="center",
        va="center",
        fontsize=7.8,
        color="white",
        fontweight="bold",
    )
    ax1.add_patch(
        Rectangle(
            (bal["s_lead_f"] - bal["l_lf"] / 2, bal["z_lead_f"] - bal["h_lf"] / 2),
            bal["l_lf"],
            bal["h_lf"],
            facecolor="#333",
            edgecolor="k",
        )
    )
    ax1.add_patch(
        Rectangle(
            (bal["s_lead_a"] - bal["l_la"] / 2, bal["z_lead_a"] - bal["h_la"] / 2),
            bal["l_la"],
            bal["h_la"],
            facecolor="#333",
            edgecolor="k",
        )
    )
    ax1.text(
        bal["s_lead_f"] - 10,
        282,
        f"前铅{bal['m_lead_f']:.2f}kg\n(内缩+{bal['min_lf_fair']:.1f}mm)",
        ha="center",
        fontsize=6.9,
    )
    ax1.text(
        bal["s_lead_a"] + 10,
        282,
        f"后铅{bal['m_lead_a']:.2f}kg\n(内缩+{bal['min_la_fair']:.1f}mm)",
        ha="center",
        fontsize=6.9,
    )
    ax1.plot(
        bal["s_cb"], bal["z_cb"], "bo", ms=5.8, label=f"浮心 CB (s={bal['s_cb']:.1f}, z={bal['z_cb']:.1f})"
    )
    ax1.plot(bal["s_cg"], bal["z_cg"], "r^", ms=5.8, label=f"重心 CG (BG=+{bal['bg']:.2f}mm, Y_G=0)")
    ax1.set_xlim(-30, L_TOT + 60)
    ax1.set_ylim(315, -325)
    ax1.set_xlabel("距艇艏轴向站位 s (mm)", fontsize=10)
    ax1.set_ylabel("SNAME 垂向坐标 Z (mm，向下为正)", fontsize=10)
    ax1.set_title(
        f"(a) 整艇纵剖面总布置（总长 {L_TOT:.1f} mm / 空气干重 {bal['m_dry_air']:.2f} kg / 排水 {bal['m_disp']:.2f} kg）",
        fontsize=10.4,
        fontweight="bold",
    )
    ax1.grid(True, ls="--", alpha=0.35)
    ax1.legend(loc="lower right", fontsize=7.4)
    # 中图：干舱电子区横剖面 (s = 1120–1195 mm)
    ax_mid.add_patch(Circle((0, 0), 250, fill=False, ec="#1b365d", lw=1.9))
    ax_mid.add_patch(Circle((0, 0), 242.5, fill=False, ec="#1b365d", ls="--", lw=0.85))
    ax_mid.add_patch(Circle((0, 0), 215, fill=False, ec="#2c5aa0", ls=":", lw=1.25))
    mid_colors = {
        "MAIN": "#e8a55a",
        "DC1": "#d9ead3",
        "DC2": "#d9ead3",
        "WIRE": "#cfe2f3",
        "BMSC": "#6fa3ad",
        "DC12": "#ead1dc",
        "BMSP": "#d46a6a",
    }
    for code, _, sx, sy, sz, lx, ly, lz, _, _ in BOXES:
        if code in mid_colors:
            ax_mid.add_patch(
                Rectangle(
                    (sy - ly / 2, sz - lz / 2),
                    ly,
                    lz,
                    facecolor=mid_colors[code],
                    edgecolor="#222",
                    alpha=0.88,
                    lw=0.85,
                )
            )
            ax_mid.text(sy, sz, code, ha="center", va="center", fontsize=7.0, fontweight="bold")
    ax_mid.text(0, 267, "可推入铝托架(R≤209)+楔形贴壁冷靴", ha="center", fontsize=6.4, color="#333")
    ax_mid.set_xlim(-275, 275)
    ax_mid.set_ylim(285, -275)
    ax_mid.set_aspect("equal")
    ax_mid.set_xlabel("Y (mm，右舷为正)", fontsize=9.5)
    ax_mid.set_ylabel("Z (mm，向下为正)", fontsize=9.5)
    ax_mid.set_title(
        "(b) 干舱电子区横剖面\n(s=1130–1205 mm，含过肋净径Ø430)", fontsize=9.2, fontweight="bold"
    )
    ax_mid.grid(True, ls="--", alpha=0.35)
    # 右图：后平行中体湿舱 (s=1560–1595) + 对角穿舱口投影 + 去流段双瓣浮材 (s=1800)
    ax2.add_patch(Circle((0, 0), 250, fill=False, ec="#1b365d", lw=1.9))
    ax2.add_patch(Circle((0, 0), 248, fill=False, ec="#555", ls="--", lw=0.85))
    r_1800 = foam_radius(1800.0)
    ax2.add_patch(Circle((0, 0), R_hull(1800.0), fill=False, ec="#a67c00", ls=":", lw=1.15))
    zs_c = np.linspace(-r_1800, -30.0, 100)
    ys_c = np.sqrt(np.maximum(0.0, r_1800**2 - zs_c**2))
    mask = ys_c > 15.0
    ax2.fill_betweenx(
        zs_c[mask], 15.0, ys_c[mask], facecolor="#f4d87c", edgecolor="#a67c00", alpha=0.52, lw=0.8
    )
    ax2.fill_betweenx(
        zs_c[mask], -ys_c[mask], -15.0, facecolor="#f4d87c", edgecolor="#a67c00", alpha=0.52, lw=0.8
    )
    ax2.text(118, -145, "双瓣浮材\n(s=1800)", ha="center", fontsize=6.4, color="#735300")
    ax2.add_patch(
        Rectangle((-56, Z_DVL - 85), 112, 170, facecolor="#88b878", edgecolor="#274e13", alpha=0.86)
    )
    ax2.text(
        0,
        Z_DVL,
        f"DVL(s={S_DVL:.0f})\nR={bal['r_dvl_outer']:.1f}<250",
        ha="center",
        va="center",
        fontsize=6.8,
        fontweight="bold",
    )
    ax2.add_patch(
        Rectangle((-67, Z_SS_ELEC - 55), 134, 110, facecolor="#9bbbe8", edgecolor="#1c4587", alpha=0.86)
    )
    ax2.text(
        0,
        Z_SS_ELEC,
        f"侧扫电子舱\n(s={S_SS_ELEC:.0f})",
        ha="center",
        va="center",
        fontsize=6.8,
        fontweight="bold",
    )
    for (_, sy_s, sz_s), lbl in zip(SERVO_POS, ["左水平\nØ58", "右水平\nØ58", "方向\nØ58"]):
        ax2.add_patch(
            Circle((sy_s, sz_s), SERVO_D / 2.0, facecolor="#d97a26", edgecolor="#7e5109", alpha=0.92)
        )
        ax2.text(sy_s, sz_s, lbl, ha="center", va="center", fontsize=6.2, color="white", fontweight="bold")
    # 标示 4 处对角水密接插件及其 115 mm (r=18) 高压插头走廊（清晰展示与 DVL/侧扫/舵机完全错开！）
    for o in ph["openings"]:
        ax2.add_patch(Circle((o["y"], o["z"]), CONN_EXT_R, fill=False, ec="#b22222", lw=1.2, ls="--"))
        ax2.plot(o["y"], o["z"], "r+", ms=5.5, mew=1.2)
    ax2.text(
        0, 267, "红虚圆：4处对角穿舱115mm走廊(r=18,不同站位投影)", ha="center", fontsize=6.1, color="#b22222"
    )
    ax2.add_patch(Circle((YAW_ARM, z_rod_1800), 3.0, facecolor="#6e4406", edgecolor="k", lw=0.75, zorder=6))
    ax2.annotate(
        f"Ø6杆(s=1800,Z={z_rod_1800:.1f})",
        (YAW_ARM, z_rod_1800),
        xytext=(-126, 20),
        textcoords="offset points",
        fontsize=5.8,
        color="#6e4406",
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color="#6e4406", lw=0.75),
    )
    ax2.set_xlim(-275, 275)
    ax2.set_ylim(285, -275)
    ax2.set_aspect("equal")
    ax2.set_xlabel("Y (mm，右舷为正)", fontsize=9.5)
    ax2.set_ylabel("Z (mm，向下为正)", fontsize=9.5)
    ax2.set_title(
        "(c) 湿舱(s=1568–1602)、对角接插件\n与双瓣浮材(s=1800)分站位剖面", fontsize=9.0, fontweight="bold"
    )
    ax2.grid(True, ls="--", alpha=0.35)
    plt.tight_layout()
    fig.savefig(out_dir / fnames[0], dpi=dpi)
    plt.close(fig)
    # --- 图 2：阻力分解与 TZ1050S 推进匹配 ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0))
    us = [r["u"] for r in drag_rows]
    ax1.plot(
        us, [r["r_tot"] for r in drag_rows], "o-", color="#b22222", lw=2.0, label="基础总阻力（含课件附体）"
    )
    ax1.plot(
        us,
        [r["r_hull"] for r in drag_rows],
        "s--",
        color="#225588",
        lw=1.6,
        label="裸艇体阻力（母型傅汝德换算）",
    )
    ax1.fill_between(
        us,
        [r["r_hull"] for r in drag_rows],
        [r["r_tot"] for r in drag_rows],
        color="#cc4444",
        alpha=0.14,
        label="附体阻力（4片尾舵+2侧扫）",
    )
    for u_pt, off in ((3.0, (-54, 10)), (4.0, (-66, 8))):
        r_pt = next(r for r in drag_rows if abs(r["u"] - u_pt) < 1e-6)
        ax1.annotate(
            f"{u_pt:.0f} kn: {r_pt['r_tot']:.2f} N",
            (u_pt, r_pt["r_tot"]),
            xytext=off,
            textcoords="offset points",
            fontsize=8.5,
            fontweight="bold",
            color="#800",
        )
    ax1.set_ylim(0, 195)
    ax1.set_xlabel("航速 V (kn)", fontsize=10)
    ax1.set_ylabel("直航阻力 R (N)", fontsize=10)
    ax1.set_title(
        f"(a) 直航阻力-航速曲线（{drag_rows[0]['u']:.4f}–{drag_rows[-1]['u']:.2f} kn 零外推）",
        fontsize=10.4,
        fontweight="bold",
    )
    ax1.grid(True, ls="--", alpha=0.35)
    ax1.legend(loc="upper left", fontsize=8.4)
    p_us = [r["u"] for r in prop_rows]
    p_ws = [r["p_in"] for r in prop_rows]
    ax2.plot(p_us, p_ws, "D-", color="#1b4f72", lw=2.0, label="TZ1050S 画册匹配输入功率（含持续抑滚）")
    ax2.axhline(1800.0, color="#b22222", ls="--", lw=1.35, label="额定 1800 W @ 255 V（7.06 A < 10 A）")
    for r in prop_rows:
        if abs(r["u"] - 3.0) < 1e-3:
            ax2.annotate(
                f"3.0 kn: {r['p_in']:.1f} W\n({r['rpm']:.0f} rpm)",
                (r["u"], r["p_in"]),
                xytext=(10, 14),
                textcoords="offset points",
                fontsize=8.4,
                fontweight="bold",
            )
        elif abs(r["u"] - 4.0) < 1e-3:
            ax2.annotate(
                f"4.0 kn: {r['p_in']:.1f} W\n({r['rpm']:.0f} rpm)",
                (r["u"], r["p_in"]),
                xytext=(-34, 16),
                textcoords="offset points",
                fontsize=8.4,
                fontweight="bold",
            )
        elif r["u"] > 4.5:
            ax2.annotate(
                f"{r['u']:.2f} kn: {r['p_in']:.1f} W\n({r['rpm']:.0f} rpm)",
                (r["u"], r["p_in"]),
                xytext=(-82, 14),
                textcoords="offset points",
                fontsize=8.4,
                fontweight="bold",
                color="#1b365d",
            )
    ax2.set_xlim(2.90, 5.25)
    ax2.set_ylim(0, 2050)
    ax2.set_xlabel("航速 V (kn)", fontsize=10)
    ax2.set_ylabel("推进器电功率 P (W)", fontsize=10)
    ax2.set_title("(b) TZ1050S 推进匹配与额定功率对比", fontsize=10.4, fontweight="bold")
    ax2.grid(True, ls="--", alpha=0.35)
    ax2.legend(loc="upper left", fontsize=8.2)
    plt.tight_layout()
    fig.savefig(out_dir / fnames[1], dpi=dpi)
    plt.close(fig)
    # --- 图 3：航程-航速匹配曲线 ---
    fig, ax = plt.subplots(figsize=(9.2, 4.9))
    sub = range_rows
    ru = [r["u"] for r in sub]
    ax.plot(
        ru,
        [r["s_ctrl_km"] for r in sub],
        "s--",
        color="#225588",
        lw=1.9,
        label=f"控制电池组 {S_CTRL}S{P_CTRL}P（{P_CTRL_TOT:g} W）",
    )
    ax.plot(
        ru,
        [r["s_prop_km"] for r in sub],
        "^--",
        color="#2e7d32",
        lw=1.9,
        label=f"动力电池组 {S_PROP}S{P_PROP}P（含持续抑滚增阻，81%）",
    )
    ax.plot(
        ru,
        [r["s_auv_km"] for r in sub],
        "o-",
        color="#b22222",
        lw=2.4,
        label="整艇有效航程 min(S_ctrl, S_prop)",
    )
    ax.axhline(200.0, color="#222", ls=":", lw=1.35, label="任务书 200 km 指标线")
    r3 = next(r for r in sub if abs(r["u"] - 3.0) < 1e-6)
    ax.annotate(
        f"巡航 3.0 kn：{r3['s_auv_km']:.2f} km\n（控 {r3['s_ctrl_km']:.2f} / 动 {r3['s_prop_km']:.2f} km）",
        (3.0, r3["s_auv_km"]),
        xytext=(16, 44),
        textcoords="offset points",
        fontsize=8.8,
        fontweight="bold",
        color="#800",
        arrowprops=dict(arrowstyle="->", color="#800"),
    )
    ax.set_xlabel("航速 V (kn)", fontsize=10)
    ax.set_ylabel("航程 S (km)", fontsize=10)
    ax.set_title(
        "双电池组航程-航速特性曲线（综合可用率 81%，含 3 通道舵机及持续抑滚增阻）",
        fontsize=10.4,
        fontweight="bold",
    )
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(loc="lower left", fontsize=8.4)
    plt.tight_layout()
    fig.savefig(out_dir / fnames[2], dpi=dpi)
    plt.close(fig)
    # --- 图 4：TC4 耐压舱 CCS 十项校核与 320 节动力电池盘 P1 截面 ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0), gridspec_kw={"width_ratios": [1.38, 1.0]})
    names = [r[0] for r in ph["ccs_rows"]]
    ratios = [r[3] for r in ph["ccs_rows"]]
    y_pos = np.arange(len(names))
    ax1.barh(y_pos, ratios, color="#3a7d5c", edgecolor="#1f4d36", lw=0.6, alpha=0.88)
    ax1.axvline(1.15, color="#b22222", ls="--", lw=1.4, label="安全储备比下限 1.15")
    for i, v in enumerate(ratios):
        ax1.text(v + 0.03, i, f"{v:.3f}", va="center", fontsize=8.2, fontweight="bold")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(names, fontsize=8.0)
    ax1.invert_yaxis()
    ax1.set_xlim(0, max(ratios) + 0.45)
    ax1.set_xlabel("安全储备比（许用值 / 计算值）", fontsize=10)
    ax1.set_title(
        f"(a) TC4 六肋耐压舱 CCS 十项校核（几何积分重 {ph['m_tc4']:.2f} kg）",
        fontsize=10.0,
        fontweight="bold",
    )
    ax1.grid(True, axis="x", ls="--", alpha=0.35)
    ax1.legend(loc="lower right", fontsize=8.2)
    p1 = next(d for d in discs if d["code"] == "P1")
    ax2.add_patch(Circle((0, 0), R_OUT, fill=False, ec="#1b365d", lw=1.9, label="壳体外径 Ø500 mm"))
    ax2.add_patch(Circle((0, 0), R_CLEAR, fill=False, ec="#c96b1f", ls="--", lw=1.5, label="内环肋净径 Ø430 mm"))
    ax2.add_patch(
        Circle(
            (0, Z_BAT),
            p1["r_env"] + DISC_RIM_RAD,
            fill=False,
            ec="#2c5aa0",
            ls="-.",
            lw=1.35,
            label=f"3 mm 盘架铝箍外缘 (过肋 +{p1['tray_rib_clr']:.2f} mm)",
        )
    )
    for y, z in p1["pts"]:
        ax2.add_patch(Circle((y, z + Z_BAT), CELL_D / 2.0, facecolor="#6aa84f", edgecolor="#1e4620", lw=0.45))
    ax2.set_xlim(-270, 270)
    ax2.set_ylim(270, -270)
    ax2.set_aspect("equal")
    ax2.set_title(
        f"(b) 动力电池盘 P1 截面（{p1['n_cells']} 节，芯距 20.0 mm）\n裸芯过肋 {p1['rib_clr']:.2f} mm / 含 3 mm 盘箍过肋 {p1['tray_rib_clr']:.2f} mm",
        fontsize=9.1,
        fontweight="bold",
    )
    ax2.set_xlabel("Y (mm)")
    ax2.set_ylabel("Z (mm)")
    ax2.legend(loc="lower right", fontsize=7.8)
    plt.tight_layout()
    fig.savefig(out_dir / fnames[3], dpi=dpi)
    plt.close(fig)
    import sys
    from details import plot_details, plot_motion

    mod = sys.modules[__name__]
    plot_motion(out_dir, dpi, mod, bal["blocks"][4]["s1"])
    plot_details(out_dir, dpi, ph, mod)


def write_csv(path: Path, headers: list[str], rows: list[list]):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


def run_all(write_outputs: bool = True, fig_dir: Path | None = None, academic_figs: bool = False) -> dict:
    ph = solve_pressure_hull()
    discs, p_back, min_pair, layout_recs, conn_checks, thermal = (
        verify_internal_layout_connectors_and_thermal(ph)
    )
    bal = solve_balance(ph, discs)
    require(0 < ETA_DOD <= 1 and 0 < ETA_ELEC <= 1 and P_CTRL_TOT > 0, "效率或负载不合法")
    # 阻力与推进匹配（全程持续零横倾抑滚收敛迭代联算，保持母型 1–5 kn 零外推）
    u_min_noext = max(1.0, 1.0 * math.sqrt((CUT / 1000.0) / LM) + 1e-4)
    u_max_noext = min(5.0, 5.0 * math.sqrt((CUT / 1000.0) / LM))
    drag_speeds = [round(u_min_noext, 4), 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, round(u_max_noext, 4)]
    drag_rows = [compute_drag(u) for u in drag_speeds]
    prop_speeds = [3.0, 3.5, 4.0, 4.5, round(u_max_noext, 4)]
    prop_rows = []
    for u in prop_speeds:
        d = next(r for r in drag_rows if abs(r["u"] - u) < 1e-6)
        m_base = tz1050s_match(u, d["r_tot"])
        dr_ind = 0.0
        roll_info = None
        for _ in range(30):
            m_cur = tz1050s_match(u, d["r_tot"] + dr_ind)
            require(m_cur["ok"], f"TZ1050S match failed at {u} kn")
            roll_info = compute_roll_suppression(u, m_cur["p"], m_cur["n"], bal["m_disp"], bal["bg"])
            if abs(roll_info["dr_induced_N"] - dr_ind) < 1e-6:
                dr_ind = roll_info["dr_induced_N"]
                m_cur = tz1050s_match(u, d["r_tot"] + dr_ind)
                roll_info = compute_roll_suppression(u, m_cur["p"], m_cur["n"], bal["m_disp"], bal["bg"])
                break
            dr_ind = roll_info["dr_induced_N"]
        else:
            raise ValueError(f"{u} kn 抑滚迭代未收敛")
        prop_rows.append(
            dict(
                u=u,
                r_base=d["r_tot"],
                dr_roll=dr_ind,
                r_tot=d["r_tot"] + dr_ind,
                p_base=m_base["p"],
                p_in=m_cur["p"],
                rpm_base=m_base["n"],
                rpm=m_cur["n"],
                roll=roll_info,
                i_255v=m_cur["p"] / V_PROP_MIN_HAOYE,
                i_284v=m_cur["p"] / (S_PROP * V_CELL_90DOD),
            )
        )
    e_ctrl_nom = N_CTRL_CELLS * E_CELL
    e_ctrl_use = e_ctrl_nom * (ETA_DOD * ETA_ELEC)
    e_prop_nom = N_PROP_CELLS * E_CELL
    e_prop_use = e_prop_nom * (ETA_DOD * ETA_ELEC)
    range_rows = []
    for r in prop_rows:
        t_ctrl_h = e_ctrl_use / P_CTRL_TOT
        t_prop_h = e_prop_use / r["p_in"]
        t_prop_base_h = e_prop_use / r["p_base"]
        v_kmh = r["u"] * 1.852
        s_ctrl = t_ctrl_h * v_kmh
        s_prop = t_prop_h * v_kmh
        s_prop_base = t_prop_base_h * v_kmh
        range_rows.append(
            dict(
                u=r["u"],
                p_prop_W=r["p_in"],
                p_prop_base_W=r["p_base"],
                p_ctrl_W=P_CTRL_TOT,
                t_ctrl_h=t_ctrl_h,
                t_prop_h=t_prop_h,
                s_ctrl_km=s_ctrl,
                s_prop_km=s_prop,
                s_prop_base_km=s_prop_base,
                s_auv_km=min(s_ctrl, s_prop),
            )
        )
    r3 = next(r for r in range_rows if abs(r["u"] - 3.0) < 1e-6)
    p3 = next(r for r in prop_rows if abs(r["u"] - 3.0) < 1e-6)
    p4 = next(r for r in prop_rows if abs(r["u"] - 4.0) < 1e-6)
    p_hi = prop_rows[-1]
    require(r3["s_auv_km"] >= 200.0, f"Coupled zero-roll range < 200 km: {r3['s_auv_km']:.2f}")
    require(
        p4["p_in"] <= 1800.0 and p_hi["p_in"] <= 1800.0 and (p_hi["rpm"] <= 1750.0),
        "p4['p_in'] <= 1800.0 and p_hi['p_in'] <= 1800.0 and (p_hi['rpm'] <= 1750.0)",
    )
    require(
        p3["roll"]["delta_zero_roll_deg"] <= 8.0, f"Roll angle too large: {p3['roll']['delta_zero_roll_deg']}"
    )
    # 同步用精确 3 kn / 4 kn 耦合功率回算 DRV 温升，保证热模型与推进功率 100% 闭环
    thermal["dT_drv_3kn"] = round((p3["p_in"] * 0.05) * thermal["R_drv_K_W"], 2)
    thermal["dT_drv_4kn"] = round((p4["p_in"] * 0.05) * thermal["R_drv_K_W"], 2)
    i_1800_255_raw = 1800.0 / V_PROP_MIN_HAOYE
    i_1800_255_esc = 1800.0 / (0.95 * V_PROP_MIN_HAOYE)
    i_2160_255_raw = 2160.0 / V_PROP_MIN_HAOYE
    i_2160_255_esc = 2160.0 / (0.95 * V_PROP_MIN_HAOYE)
    i_ctrl_ideal = P_CTRL_TOT / (S_CTRL * V_CELL_END)
    i_ctrl_36p0 = i_ctrl_ideal / ETA_ELEC
    require(i_2160_255_esc < 10.0 and i_ctrl_36p0 < 10.0, "i_2160_255_esc < 10.0 and i_ctrl_36p0 < 10.0")
    require(N_CTRL_CELLS == S_CTRL * P_CTRL and N_PROP_CELLS == S_PROP * P_PROP, "电芯数与串并联不符")
    require(bal["m_disp"] <= 600 and D_AUV == 0.5 and p4["rpm"] <= 1750 and p4["u"] >= 4, "任务书约束")
    require(
        S_PROP * V_CELL_FULL <= V_PROP_MAX_HAOYE and S_PROP * V_CELL_90DOD >= V_PROP_MIN_HAOYE, "电压范围"
    )
    require(abs(roll_info["dr_induced_N"] - dr_ind) < 1e-6, "抑滚未收敛")
    roll_3kn = p3["roll"]
    roll_4kn = p4["roll"]
    from local_shell import study

    heads = []
    for radius in [R_OUT, R_LID_OUT]:
        e = ccs_endcap(S_HEAD, radius=radius)
        ratio = min(FY_TC4 * 2 / 3 / e["Mhead"], e["Phead"] / P_CALC)
        require(ratio >= 1, "封头校核未通过")
        heads.append(dict(radius=radius, ratio=ratio, **e))
    local = study(ph, R_LID_OUT, S_HEAD, P_CALC, E_TC4, FY_TC4)
    summary = {
        "R4": dict(
            local=local,
            heads=heads,
            foam_s15_mm=foam_radius(15.0),
            skin_s15_mm=offset(15.0, T_FAIR),
            **appendage_checks(),
            yaw_arm_mm=YAW_ARM,
            yaw_force_4kn_N=yaw_force()[1],
            pitch_force_4kn_N=pitch_force()[1],
            rod_budget_N=ROD_BUDGET_N,
            rudder_centroid_mm=rudder_geometry().centroid,
            rudder_L=rudder_geometry().volume,
            cooling_kg=thermal["cooling_mass_kg"],
            bow_end=BOW_END,
        ),
        "dimensions": {
            "L_base_mm": L_BASE,
            "CUT_mm": CUT,
            "L_tot_mm": round(L_TOT, 1),
            "F_mm": F,
            "L_cyl_mm": L_CYL,
            "A_mm": A,
            "aft_hemi_end_mm": AFT_DOME_END,
            "mid_end_mm": round(MID_END, 2),
            "tail_full_mm": round(L_BASE - MID_END, 2),
            "tail_cut_mm": round(CUT - MID_END, 2),
            "fairing_t_mm": T_FAIR,
            "fairing_mass_kg": round(bal["fairing"]["m_tot"], 2),
            "frame_mass_kg": 2.60,
            "bow_hemi_fairing_min_clr_mm": round(ph["min_nose_fairing_clr"], 2),
            "flange_fairing_clr_mm": round((R_OUT - T_FAIR) - R_FLANGE_OUT, 2),
            "M_disp_kg": round(bal["m_disp"], 2),
            "M_dry_in_air_kg": round(bal["m_dry_air"], 2),
            "M_water_flood_kg": round(bal["m_water"], 2),
            "V_water_flood_L": round(bal["v_water_L"], 2),
            "v_trans_L": bal["v_trans_L"],
            "v_prop_tot_L": round(bal["v_prop_tot_L"], 3),
            "v_prop_in_L": round(bal["v_prop_in_L"], 3),
            "v_prop_ext_L": round(bal["v_prop_ext_L"], 3),
            "s_thruster_cg_mm": round(bal["s_thruster_cg"], 2),
            "dvl_z_mm": Z_DVL,
            "dvl_outer_r_mm": round(bal["r_dvl_outer"], 2),
            "s_bare_cut_m2": round(S_BARE_CUT, 4),
        },
        "pressure_hull": {
            "P_design_MPa": round(P_DESIGN, 3),
            "P_calc_MPa": round(P_CALC, 3),
            "P_glob_lim_MPa": round(P_GLOB_LIM, 3),
            "N_rib": N_RIB,
            "B_rib_mm": RIB_B,
            "T_shell_mm": T_SHELL,
            "S_head_mm": S_HEAD,
            "L_bay_mm": round(L_BAY, 2),
            "l_eff_mm": round(ph["l_eff_mm"], 2),
            "I_rib_le_mm4": round(ph["I_rib_le"], 1),
            "I_rib_l_mm4": round(ph["I_rib_l"], 1),
            "Pe2_le_MPa": round(ph["Pe2_le"], 2),
            "Pe2_l_MPa": round(ph["Pe2_l"], 2),
            "Pglobal_le_MPa": round(ph["Pglobal_le"], 2),
            "Pglobal_l_MPa": round(ph["Pglobal_l"], 2),
            "m_tc4_kg": round(ph["m_tc4"], 2),
            "s_tc4_mm": round(ph["s_tc4"], 2),
            "m_tc4_plus_4openings_kg": round(ph["m_tc4"] + ph["tot_open_mass"], 2),
            "min_ccs_ratio": round(ph["min_ratio"], 4),
            "bay_ratio": round(ph["bay_ratio"], 3),
            "glob_ratio_le": round(ph["glob_ratio_le"], 3),
            "glob_ratio_l": round(ph["glob_ratio_l"], 3),
            "head_ratio": round(ph["head_ratio"], 3),
        },
        "rudder_and_roll_suppression": {
            "architecture": "平行中体3台Ø58×115集成直角侧出轴充油湿式舵机 + 去流段双瓣浮材30mm通槽/导向隔框泡水连杆 + 十字尾舵",
            "servo_spec": f"Ø{SERVO_D:.0f}×{SERVO_L:.0f} mm 直角侧出轴, {SERVO_M:.2f} kg/台",
            "rudder_s0_mm": RUD_S0,
            "rudder_s1_mm": RUD_S1,
            "rudder_chord_mm": RUD_S1 - RUD_S0,
            "rudder_axis_025c_s_mm": RUD_AXIS_S,
            "rudder_h_tip_mm": RUD_H_TIP,
            "rudder_v_tip_mm": RUD_V_TIP,
            "rudder_exposed_area_mm2": round(rudder_geometry().area * 1e6, 1),
            "servo_s_mm": S_SERVOS,
            "servo_power_W": P_RUDDER_3CH,
            "pressure_vessels_in_tail": 0,
            "roll_3kn": roll_3kn,
            "roll_4kn": roll_4kn,
        },
        "interference_checks": {
            "block3_end_mm": BLOCK3_S1,
            "nearest_conn_s_mm": round(min(o["s_hole"] for o in ph["openings"]), 2),
            "block3_to_conn_axial_gap_mm": round(min(o["s_hole"] for o in ph["openings"]) - BLOCK3_S1, 2),
            "conn_ext_115mm_min_clr_mm": min(o["ext_115mm_clr_mm"] for o in conn_checks),
            "conn_ext_dvl_min_clr_mm": min(o["ext_dvl_clr_mm"] for o in conn_checks),
            "conn_int_25mm_min_clr_mm": min(o["int_25mm_clr_mm"] for o in conn_checks),
            "block4_5_center_slot_width_mm": 30.0,
            "rudder_rod_lateral_clr_mm": 15 - YAW_ARM - 3,
            "horiz_rod_fairing_min_clr_mm": round(bal["min_hrod_fair_clr"], 2),
            "crank_outer_fairing_clr_mm": round(bal["crank_outer_clr"], 2),
            "crank_motor_tube_clr_mm": round(bal["crank_motor_clr"], 2),
            "bow_lead_min_fairing_clr_mm": round(bal["min_lf_fair"], 2),
            "bow_lead_min_hemi_clr_mm": round(bal["min_lf_hemi"], 2),
            "aft_lead_min_fairing_clr_mm": round(bal["min_la_fair"], 2),
            "dvl_radial_clr_mm": round(R_OUT - bal["r_dvl_outer"], 2),
            "min_dry_box_pair_mm": round(min_pair[0], 2),
            "min_dry_box_pair_names": f"{min_pair[1]}-{min_pair[2]}",
            "min_disc_rib_clr_mm": min(d["rib_clr"] for d in discs),
            "min_disc_tray_rib_clr_mm": min(d["tray_rib_clr"] for d in discs),
            "min_disc_tray_dome_clr_mm": min(d["tray_dome_clr"] for d in discs),
            "disc_pitch_mm": DISC_PITCH,
            "disc_thick_mm": DISC_THICK,
            "disc_cell_end_gap_mm": round(DISC_PITCH - CELL_L, 2),
            "disc_tray_end_gap_mm": round(DISC_PITCH - DISC_THICK, 2),
        },
        "battery_and_electrical": {
            "ctrl_ideal_A": i_ctrl_ideal,
            "ctrl_battery_A": i_ctrl_36p0,
            "eta_total": (ETA_DOD * ETA_ELEC),
            "total_cells": TOTAL_CELLS,
            "ctrl_cfg": f"{S_CTRL}S{P_CTRL}P ({N_CTRL_CELLS}节: 264+282+282, 20.0mm距)",
            "ctrl_v_full_range_V": [round(S_CTRL * V_CELL_END, 1), round(S_CTRL * V_CELL_FULL, 1)],
            "ctrl_v_90dod_range_V": [round(S_CTRL * V_CELL_90DOD, 1), round(S_CTRL * V_CELL_FULL, 1)],
            "prop_cfg": f"{S_PROP}S{P_PROP}P ({N_PROP_CELLS}节: 5×320, 20.0mm距)",
            "prop_v_full_range_V": [round(S_PROP * V_CELL_END, 1), round(S_PROP * V_CELL_FULL, 1)],
            "prop_v_90dod_range_V": [round(S_PROP * V_CELL_90DOD, 1), round(S_PROP * V_CELL_FULL, 1)],
            "prop_bms_cutoff_V": V_PROP_MIN_HAOYE,
            "e_ctrl_nom_Wh": round(e_ctrl_nom, 2),
            "e_ctrl_use_Wh": round(e_ctrl_use, 2),
            "e_prop_nom_Wh": round(e_prop_nom, 2),
            "e_prop_use_Wh": round(e_prop_use, 2),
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
            "R3_base_N": round(p3["r_base"], 2),
            "R3_N": round(p3["r_tot"], 2),
            "P3_W": round(p3["p_in"], 2),
            "rpm3": round(p3["rpm"], 1),
            "R4_base_N": round(p4["r_base"], 2),
            "R4_N": round(p4["r_tot"], 2),
            "P4_W": round(p4["p_in"], 2),
            "rpm4": round(p4["rpm"], 1),
            "u_max_noext_kn": round(p_hi["u"], 3),
            "R_noext_N": round(p_hi["r_tot"], 2),
            "P_noext_W": round(p_hi["p_in"], 2),
            "rpm_noext": round(p_hi["rpm"], 1),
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
            "Y_G_mm": round(bal["y_cg"], 4),
            "BG_mm": round(bal["bg"], 2),
            "thermal_dT_C": thermal,
        },
    }
    import sys
    from audit_r4 import audit

    audit(
        sys.modules[__name__],
        dict(ph=ph, bal=bal, discs=discs, prop_rows=prop_rows, thermal=thermal, local=local),
        write_outputs,
    )
    if write_outputs:
        for name, rows in [("12_后盖孔缘局部计算_MPa", local), ("13_前后封头对比_mm_MPa", heads)]:
            write_csv(OUT_DIR / (name + ".csv"), list(rows[0]), [list(x.values()) for x in rows])
        write_csv(
            OUT_DIR / "01_总体主尺度与任务书指标对标.csv",
            ["项目", "R4设计数值", "任务书要求", "合规判定"],
            [
                ["外径 D (mm)", "500.0", "500 mm 回转体", status(D_AUV == 0.5 and 2 * R_OUT == 500)],
                [
                    "基准艇长 L_base (mm)",
                    f"{L_BASE:.1f}",
                    "保留母型艏艉线型、按附件5变长",
                    status(L_BASE > CUT),
                ],
                [
                    "截尾艇长 CUT (mm)",
                    f"{CUT:.1f}",
                    "去流段截尾 80 mm 嵌入推进器",
                    status(CUT == L_BASE - 80),
                ],
                [
                    "含推进器总长 L_tot (mm)",
                    f"{L_TOT:.1f}",
                    "推进器布于去流段艉部",
                    status(S0 > MID_END and L_TOT > CUT),
                ],
                ["工作深度 (m)", "1000 (CCS按1050m, Pj=15.83MPa)", "1000 m", status(ph["min_ratio"] >= 1.15)],
                [
                    "流线外罩与承力骨架",
                    f"2.0mm CFRP外罩({bal['fairing']['m_tot']:.2f}kg)+6061-T6骨架(2.60kg)",
                    "骨架按质量预算",
                    "待详设",
                ],
                [
                    "水下排水质量 (kg)",
                    f"{bal['m_disp']:.2f}",
                    "≤ 600 kg 且中性浮力",
                    status(
                        bal["m_disp"] <= 600
                        and abs(bal["m_disp"] - sum(v[1] for v in bal["all_rows"])) < 1e-4
                    ),
                ],
                ["空气中干重/排水后 (kg)", f"{bal['m_dry_air']:.2f}", "组间比选", "待比较"],
                [
                    "三维重浮心/稳心高 BG",
                    f"X_CG=X_CB=-{bal['s_cg']:.2f}mm, Y_G=0.000mm, BG=+{bal['bg']:.2f}mm",
                    "中性且正稳性",
                    status(bal["bg"] > 0),
                ],
                [
                    "转向与主动抑横滚舵系",
                    f"平行中体3台Ø58×115充油舵机+导向框连杆+c125尾舵(3kn抑滚±{roll_3kn['delta_zero_roll_deg']:.2f}°,俯仰余量+{roll_3kn['pitch_margin_to_15deg']:.2f}°)",
                    "去流段零承压件、充足机动余量",
                    status(roll_3kn["delta_zero_roll_deg"] <= 8),
                ],
                [
                    "巡航航速 / 3kn有效航程",
                    f"3.00 kn / {r3['s_auv_km']:.2f} km (控{r3['s_ctrl_km']:.2f}/动含抑滚{r3['s_prop_km']:.2f} km)",
                    "巡航2~3 kn, ≥200 km",
                    status(r3["s_auv_km"] >= 200),
                ],
                [
                    "最大航速达标校核",
                    f"4.00kn含抑滚{p4['p_in']:.1f}W({p4['rpm']:.0f}rpm); 零外推上端{p_hi['u']:.2f}kn为{p_hi['p_in']:.1f}W({p_hi['rpm']:.0f}rpm)",
                    "≥ 4 kn",
                    status(p4["p_in"] <= 1800 and p4["rpm"] <= 1750),
                ],
                [
                    "控制组参数(ICR18650)",
                    f"{S_CTRL}S{P_CTRL}P ({N_CTRL_CELLS}节) / 全压36.0–50.4V(90%DoD:42.6–50.4V) / 标称{e_ctrl_nom:.1f}Wh",
                    "双电池组参数齐全",
                    status(N_CTRL_CELLS == S_CTRL * P_CTRL),
                ],
                [
                    "动力组参数(ICR18650)",
                    f"{S_PROP}S{P_PROP}P ({N_PROP_CELLS}节) / 全压240–336V(90%DoD:284–336V,停机255V) / 标称{e_prop_nom:.1f}Wh",
                    "落入255–345V且≤10A",
                    status(
                        N_PROP_CELLS == S_PROP * P_PROP
                        and S_PROP * V_CELL_FULL <= 345
                        and S_PROP * V_CELL_90DOD >= 255
                    ),
                ],
                [
                    "控制组电池端电流 (A)",
                    f"36V 理想 {i_ctrl_ideal:.2f}A，计供电效率 {i_ctrl_36p0:.2f}A",
                    "≤ 10 A",
                    status(i_ctrl_36p0 < 10),
                ],
                [
                    "动力组线缆过流校核 (A)",
                    f"1800W@255V: {i_1800_255_raw:.2f}A(计95%驱动{i_1800_255_esc:.2f}A); 1.2×建议2160W: {i_2160_255_raw:.2f}A({i_2160_255_esc:.2f}A)",
                    "≤ 10 A",
                    status(i_2160_255_esc < 10),
                ],
            ],
        )
        write_csv(
            OUT_DIR / "02_TC4六肋耐压舱CCS十项校核.csv",
            ["校核项目", "计算值(MPa)", "许用值(MPa)", "安全储备比", "要求(≥1.15)"],
            [
                [r[0], round(r[1], 2), round(r[2], 2), round(r[3], 4), status(r[3] >= 1.15)]
                for r in ph["ccs_rows"]
            ]
            + [
                [
                    f"【对照】整体失稳 Pglobal(CCS整跨宽l={L_BAY:.1f}mm)",
                    round(ph["Pglobal_l"], 2),
                    round(P_GLOB_LIM, 2),
                    round(ph["glob_ratio_l"], 4),
                    status(ph["glob_ratio_l"] >= 1.15),
                ]
            ],
        )
        write_csv(
            OUT_DIR / "03_阻力航速曲线与课件附体分项.csv",
            [
                "航速_kn",
                "航速_m_s",
                "对应母型航速_kn",
                "雷诺数Re",
                "裸艇体阻力_N",
                "外露4尾舵阻力_N",
                "2只侧扫换能器阻力_N",
                "总阻力_N",
                "有效功率Pe_W",
            ],
            [
                [
                    round(r["u"], 4),
                    round(r["v"], 4),
                    round(r["vm"], 4),
                    f"{r['re']:.3e}",
                    round(r["r_hull"], 3),
                    round(r["r_rud"], 3),
                    round(r["r_sonar"], 3),
                    round(r["r_tot"], 3),
                    round(r["pe"], 2),
                ]
                for r in drag_rows
            ],
        )
        write_csv(
            OUT_DIR / "04_TZ1050S推进器画册匹配与10A校核.csv",
            [
                "航速_kn",
                "基础阻力_N",
                "持续抑滚诱导阻力_N",
                "含抑滚总阻力_N",
                "基础输入功率_W",
                "含抑滚输入功率_W",
                "含抑滚转速_rpm",
                "284V电流_A",
                "1800W@255V电流_A",
                "1.2x电源2160W@255V电流_A",
            ],
            [
                [
                    round(r["u"], 4),
                    round(r["r_base"], 2),
                    round(r["dr_roll"], 3),
                    round(r["r_tot"], 2),
                    round(r["p_base"], 2),
                    round(r["p_in"], 2),
                    round(r["rpm"], 1),
                    round(r["i_284v"], 2),
                    round(i_1800_255_raw, 2),
                    round(i_2160_255_raw, 2),
                ]
                for r in prop_rows
            ],
        )
        write_csv(
            OUT_DIR / "05_双电池81pct可用率与航程表.csv",
            [
                "航速_kn",
                "含抑滚推进功率_W",
                "控制总功率_W(130+12舵机+3辅助)",
                "控制续航_h",
                "动力续航_h(含抑滚)",
                "控制航程_km",
                "动力航程_km(含抑滚)",
                "动力航程_km(基础对照)",
                "整艇有效航程_km",
                "控制组电压范围_V",
                "动力组工作与停机电压_V",
            ],
            [
                [
                    round(r["u"], 4),
                    round(r["p_prop_W"], 2),
                    round(r["p_ctrl_W"], 1),
                    round(r["t_ctrl_h"], 2),
                    round(r["t_prop_h"], 2),
                    round(r["s_ctrl_km"], 2),
                    round(r["s_prop_km"], 2),
                    round(r["s_prop_base_km"], 2),
                    round(r["s_auv_km"], 2),
                    "36.0–50.4(90%DoD:42.6–50.4)",
                    "284–336(停机255V,全压240–336)",
                ]
                for r in range_rows
            ],
        )
        bal_csv_rows = [
            [r[0], round(r[1], 4), round(r[2], 2), round(-r[2], 2), round(r[3], 2), round(r[4], 2)]
            for r in bal["all_rows"]
        ]
        bal_csv_rows.extend(
            [
                ["【空气中干重(排水后)】", round(bal["m_dry_air"], 3), "-", "-", "-", "-"],
                [
                    "【总重力 G (含外罩内自由进水)】",
                    round(bal["m_disp"], 3),
                    round(bal["s_cg"], 2),
                    round(-bal["s_cg"], 2),
                    round(bal["y_cg"], 4),
                    round(bal["z_cg"], 2),
                ],
                [
                    "【总浮力 B (排水量)】",
                    round(bal["m_disp"], 3),
                    round(bal["s_cb"], 2),
                    round(-bal["s_cb"], 2),
                    round(bal["y_cb"], 4),
                    round(bal["z_cb"], 2),
                ],
                [
                    "【差值 G - B / BG】",
                    0.0,
                    0.0,
                    0.0,
                    round(bal["y_cg"] - bal["y_cb"], 4),
                    round(bal["bg"], 2),
                ],
            ]
        )
        write_csv(
            OUT_DIR / "06_三维重浮心与严格中性配平.csv",
            ["项目", "质量_kg", "s_距艏_mm", "X_SNAME_mm", "Y_SNAME_mm", "Z_SNAME_mm"],
            bal_csv_rows,
        )
        write_csv(
            OUT_DIR / "07_LD1000实体浮材分块表.csv",
            [
                "浮材分块",
                "起始s_mm",
                "终止s_mm",
                "中心避让槽半宽_mm",
                "体积_L",
                "干重_kg(390kg/m³)",
                "水中净浮力_kg(635kg/m³)",
                "重心s_mm",
                "重心Z_mm",
                "说明",
            ],
            [
                [
                    b["name"],
                    b["s0"],
                    b["s1"],
                    b["slot_half_y"],
                    round(b["vol_L"], 3),
                    round(b["mass_kg"], 3),
                    round(b["net_buoy_kg"], 3),
                    round(b["s_mm"], 2),
                    round(b["z_mm"], 2),
                    b["note"],
                ]
                for b in bal["blocks"]
            ],
        )
        write_csv(
            OUT_DIR / "08_舱内设备三维布局防撞与散热校核.csv",
            list(layout_recs[0].keys()),
            [list(r.values()) for r in layout_recs],
        )
        write_csv(
            OUT_DIR / "09_耐压舱4处穿舱开孔与MCBH8M净隙清单.csv",
            [
                "所在部位",
                "接插件名称",
                "开孔直径_mm",
                "补强凸台规格",
                "等面积补强比",
                "开孔s_mm",
                "Y_mm",
                "Z_mm",
                "总重_kg",
                "外部115mm最小净隙_mm",
                "距DVL最小净隙_mm",
                "舱内25mm最小净隙_mm",
            ],
            [
                [
                    o["loc"],
                    o["name"],
                    o["d_h"],
                    o["boss_spec"],
                    o["reinf_ratio"],
                    round(o["s_hole"], 2),
                    o["y"],
                    o["z"],
                    round(o["m_boss"] + o["m_plug"], 4),
                    o["ext_115mm_clr_mm"],
                    o["ext_dvl_clr_mm"],
                    o["int_25mm_clr_mm"],
                ]
                for o in conn_checks
            ],
        )
        write_csv(
            OUT_DIR / "10_TC4耐压舱从头几何质量重心分解表.csv",
            ["结构部件", "质量_kg", "重心s_mm", "X_SNAME_mm"],
            [[p[0], round(p[1], 4), round(p[2], 2), round(-p[2], 2)] for p in ph["tc4_parts"]]
            + [
                [
                    "【耐压舱壳体总成小计】",
                    round(ph["m_tc4"], 4),
                    round(ph["s_tc4"], 2),
                    round(-ph["s_tc4"], 2),
                ]
            ],
        )
        (OUT_DIR / "设计方案闭环汇总.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    if write_outputs or fig_dir is not None:
        plot_figures(
            ph,
            discs,
            bal,
            drag_rows,
            prop_rows,
            range_rows,
            out_dir=(fig_dir or OUT_DIR),
            academic=academic_figs,
        )
    return dict(
        ph=ph,
        discs=discs,
        bal=bal,
        drag_rows=drag_rows,
        prop_rows=prop_rows,
        range_rows=range_rows,
        summary=summary,
        conn_checks=conn_checks,
        thermal=thermal,
        local=local,
    )


if __name__ == "__main__":
    res = run_all(write_outputs=True, fig_dir=OUT_DIR.parent / "figures", academic_figs=True)
    s = res["summary"]
    print("R4 已建模项目校核通过，范围见报告")
    print(
        f"L_base={s['dimensions']['L_base_mm']} mm, CUT={s['dimensions']['CUT_mm']} mm, L_tot={s['dimensions']['L_tot_mm']} mm"
    )
    print(
        f"M_disp={s['dimensions']['M_disp_kg']} kg, M_dry_air={s['dimensions']['M_dry_in_air_kg']} kg (外罩{s['dimensions']['fairing_mass_kg']}kg + 骨架{s['dimensions']['frame_mass_kg']}kg)"
    )
    print(
        f"TC4(从头几何积分)={s['pressure_hull']['m_tc4_kg']} kg (s={s['pressure_hull']['s_tc4_mm']}mm), CCS双口径最小比={s['pressure_hull']['min_ccs_ratio']} (保守le={s['pressure_hull']['glob_ratio_le']}, 整跨l={s['pressure_hull']['glob_ratio_l']})"
    )
    print(
        f"3kn航程={s['battery_and_electrical']['range_auv_3kn_km']} km (控{s['battery_and_electrical']['range_ctrl_3kn_km']} / 动含抑滚{s['battery_and_electrical']['range_prop_3kn_coupled_km']} km)"
    )
    print(
        f"3kn抑滚偏角=±{s['rudder_and_roll_suppression']['roll_3kn']['delta_zero_roll_deg']}° (俯仰余量+{s['rudder_and_roll_suppression']['roll_3kn']['pitch_margin_to_15deg']}°), 4kn功率={s['propulsion']['P4_W']} W"
    )
    print(
        f"穿舱115mm(r=18)外部最小净隙=+{s['interference_checks']['conn_ext_115mm_min_clr_mm']} mm (距DVL +{s['interference_checks']['conn_ext_dvl_min_clr_mm']} mm), 舱内25mm净隙=+{s['interference_checks']['conn_int_25mm_min_clr_mm']} mm"
    )
    print(
        f"实算3D散热温升: MAIN={s['trim_and_layout']['thermal_dT_C']['dT_main_40W']}℃, DC(89%保守)={s['trim_and_layout']['thermal_dT_C']['dT_dc_89pct']}℃, DRV(3/4kn)={s['trim_and_layout']['thermal_dT_C']['dT_drv_3kn']}/{s['trim_and_layout']['thermal_dT_C']['dT_drv_4kn']}℃"
    )
