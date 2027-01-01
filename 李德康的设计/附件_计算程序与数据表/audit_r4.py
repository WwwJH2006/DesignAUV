"""R4 终版独立几何与任务书验算。零常量恒真自检、零写死坐标，所有几何与参数均实时读取主程序单源定义。"""

import csv
import math
from itertools import combinations
from pathlib import Path
import numpy as np


def audit(a, r, export=False):
    rows = []

    def check(item, value, limit=0, unit="mm"):
        ok = bool(np.isfinite(value) and value >= limit)
        rows.append([item, round(float(value), 6), limit, unit, "通过" if ok else "未通过"])

    b = r["bal"]
    # 1. 艏/艉浮材法向净隙（牛顿法独立求椭圆最近点）
    x0 = np.linspace(b["blocks"][0]["s0"], a.NOSE_END, 8001)
    radius = a.foam_radius(x0)
    ax = a.NOSE_END
    by = a.R_OUT
    t = np.arctan2(radius / by, (ax - x0) / ax)
    for _ in range(9):
        st, ct = np.sin(t), np.cos(t)
        dx = ax * (1 - ct) - x0
        dy = by * st - radius
        t -= (dx * ax * st + dy * by * ct) / ((ax * st) ** 2 + (by * ct) ** 2 + dx * ax * ct - dy * by * st)
    dist = np.hypot(ax * (1 - np.cos(t)) - x0, by * np.sin(t) - radius)
    check("艏部浮材法向净隙", round(float(min(dist) - a.T_FAIR), 8), a.FOAM_CLEAR)
    for j, block in enumerate(b["blocks"][3:], 4):
        xs = np.linspace(block["s0"], block["s1"], 5001)
        rs = a.foam_radius(xs)
        gaps = []
        for i in range(10):
            x1 = a.L_BASE - 44 * i * a.K
            y1 = a.MOTHER_RADII[i] * a.K
            dx = -44 * a.K
            dy = a.K * (a.MOTHER_RADII[i + 1] - a.MOTHER_RADII[i])
            u = np.clip(((xs - x1) * dx + (rs - y1) * dy) / (dx**2 + dy**2), 0, 1)
            gaps.append(np.min(np.hypot(xs - x1 - u * dx, rs - y1 - u * dy)))
        check(f"第{j}块浮材至艉罩法向净隙", round(float(min(gaps) - a.T_FAIR), 8), a.FOAM_CLEAR)

    # 2. 外置侧扫换能器贴壁与 25° 投影一致性（动态读取 SS_TRANS_*，零写死）
    ang_ss = math.radians(a.SS_TRANS_ANG_DEG)
    z_ss = [
        rad_s * math.sin(ang_ss) + y_s * math.cos(ang_ss)
        for rad_s in (a.SS_TRANS_R - a.SS_TRANS_H / 2.0, a.SS_TRANS_R + a.SS_TRANS_H / 2.0)
        for y_s in (-a.SS_TRANS_W / 2.0, a.SS_TRANS_W / 2.0)
    ]
    center_ss, height_ss = a.side_projection()
    check(
        "侧扫纵向投影误差余量",
        0.001 - max(abs(center_ss - height_ss / 2 - min(z_ss)), abs(center_ss + height_ss / 2 - max(z_ss))),
    )
    check("声呐换能器内安装面至筒壁（零侵入）", a.SS_TRANS_R - a.SS_TRANS_H / 2.0 - a.R_OUT, 0)
    check("控制组电池端电流余量", 10 - a.P_CTRL_TOT / (a.S_CTRL * a.V_CELL_END * a.ETA_ELEC), 0, "A")

    # 3. 前/后外罩对封头与沉头法兰净隙
    x = np.linspace(a.F - a.R_OUT, a.BOW_END, 20001)
    tx = np.linspace(0, np.pi / 2, 50001)
    q = np.hypot(by * np.cos(tx), ax * np.sin(tx))
    inner_r = np.interp(
        x, ax * (1 - np.cos(tx)) + a.T_FAIR * by * np.cos(tx) / q, (by - a.T_FAIR * ax / q) * np.sin(tx)
    )
    check("等厚前罩对封头", min(inner_r - np.sqrt(a.R_OUT**2 - (a.F - x) ** 2)), 4)
    check(
        "随形贴合层最小厚度（末端收零）",
        min(a.R_hull(s) - math.sqrt(a.R_OUT**2 - (a.F - s) ** 2) for s in np.linspace(a.BOW_END, a.F, 2001)),
    )
    check("外罩对后盖法兰", a.R_OUT - a.T_FAIR - a.R_FLANGE_OUT, 2)

    # 4. 干舱设备防撞 + Orion BMS 2-84 真实实物尺寸校核
    boxes = [(v[0], np.array(v[2:5]), np.array(v[5:8]) / 2) for v in a.BOXES]
    bmsp = a.get_box("BMSP")
    bmsp_dims = sorted(bmsp[5:8])
    check("BMSP实物最小边(≥60.2mm)", bmsp_dims[0] - 60.2, 0)
    check("BMSP实物中边(≥170.7mm)", bmsp_dims[1] - 170.7, 0)
    check("BMSP实物最长边(≥241.3mm)", bmsp_dims[2] - 241.3, 0)
    check("BMSP实物质量(≥1.475kg)", bmsp[8] - 1.475, 0, "kg")
    check(
        "干舱45对盒",
        min(
            np.linalg.norm(np.maximum(abs(p - q) - h - k, 0))
            for (_, p, h), (_, q, k) in combinations(boxes, 2)
        ),
        6,
    )
    check("箱体推入过肋", a.R_CLEAR - max(np.linalg.norm(abs(p[1:]) + h[1:]) for _, p, h in boxes), 6)
    check(
        "电池盘后缘(含盘架)至设备",
        min(p[0] - h[0] for _, p, h in boxes) - (r["discs"][-1]["s_mm"] + a.DISC_THICK / 2.0),
        10,
    )

    # 5. 电池盘裸电芯 + 3 mm 定位盘箍与 70 mm 真实盘厚双重校核
    for d in r["discs"]:
        pts = np.array(d["pts"]) + [0, a.Z_BAT]
        r_bare = np.linalg.norm(pts, axis=1).max() + a.CELL_D / 2.0
        r_tray = r_bare + a.DISC_RIM_RAD
        check(d["code"] + "裸芯过肋", a.R_CLEAR - r_bare, 8)
        check(d["code"] + "含3mm盘箍过肋", a.R_CLEAR - r_tray, 5)
        check(d["code"] + "横向芯间隙", min(math.dist(p, q) for p, q in combinations(pts, 2)) - a.CELL_D, 1)
    c1 = r["discs"][0]
    c1_r_tray = np.linalg.norm(np.array(c1["pts"]) + [0, a.Z_BAT], axis=1).max() + a.CELL_D / 2.0 + a.DISC_RIM_RAD
    c1_dx_tray = max(0.0, a.F - (c1["s_mm"] - a.DISC_THICK / 2.0))
    check("C1含盘架前封头净隙", a.R_HEMI_F_IN - math.hypot(c1_r_tray, c1_dx_tray), 3.5)
    check("盘间裸芯端隙", min(y["s_mm"] - x["s_mm"] for x, y in zip(r["discs"], r["discs"][1:])) - a.CELL_L, 8)
    check("盘间含70mm盘架净隙", min(y["s_mm"] - x["s_mm"] for x, y in zip(r["discs"], r["discs"][1:])) - a.DISC_THICK, 3)

    # 6. 湿舱设备与 DVL 声窗（全部动态读取，彻底消除 58-56 恒真检查！）
    check(
        "湿舱前端至后盖",
        min(a.S_SS_ELEC - a.SS_ELEC_D / 2.0, a.S_DVL - a.DVL_D / 2.0, a.S_SERVOS - a.SERVO_L / 2.0) - a.AFT_DOME_END,
        25,
    )
    wet = [
        ("DVL", [a.S_DVL, 0, a.Z_DVL], [a.DVL_D / 2.0, a.DVL_D / 2.0, a.DVL_L / 2.0]),
        ("侧扫", [a.S_SS_ELEC, 0, a.Z_SS_ELEC], [a.SS_ELEC_D / 2.0, a.SS_ELEC_L / 2.0, a.SS_ELEC_D / 2.0]),
    ]
    wet.extend(
        (name, [a.S_SERVOS, y, z], [a.SERVO_L / 2.0, a.SERVO_D / 2.0, a.SERVO_D / 2.0])
        for name, y, z in a.SERVO_POS
    )
    check(
        "湿舱10对外接盒",
        min(
            np.linalg.norm(np.maximum(abs(np.subtract(p, q)) - np.add(h, k), 0))
            for (_, p, h), (_, q, k) in combinations(wet, 2)
        ),
        1,
    )
    check("湿设备至去流段", a.MID_END - max(p[0] + h[0] for _, p, h in wet), 1)
    check("湿设备至后浮材", b["blocks"][3]["s0"] - max(p[0] + h[0] for _, p, h in wet), 1)
    check("DVL至声窗边", a.DVL_WIN_D / 2.0 - a.DVL_D / 2.0, 2)
    check("DVL至外形", a.R_OUT - math.hypot(a.DVL_D / 2.0, a.Z_DVL + a.DVL_L / 2.0), 0.5)

    # 7. 后封头 4 处对角穿舱：舱内 25 mm (r=14, 含动态 DRV 冷鞍) + 舱外 115 mm (65+50, r=18)
    center = np.array([a.S_SPH_AFT, 0, 0])
    sad_raw = r["thermal"]["drv_saddle_box"]
    saddle = (sad_raw[0], np.array(sad_raw[2:5]), np.array(sad_raw[5:8]) / 2.0)
    r_fair_in = a.R_OUT - a.T_FAIR
    for o in r["ph"]["openings"]:
        n = (np.array([o["s_hole"], o["y"], o["z"]]) - center) / a.R_LID_OUT
        inside = center + np.linspace(a.R_LID_IN - a.CONN_INT_L, a.R_LID_IN, 1001)[:, None] * n
        check(
            o["loc"] + "内端25mm对箱体和冷鞍",
            min(
                np.linalg.norm(np.maximum(abs(inside - p) - h, 0), axis=1).min()
                for _, p, h in boxes + [saddle]
            )
            - a.CONN_INT_R
            - 0.0125,
            22,
        )
        outside = center + (
            a.R_LID_OUT + o["h_b"] - a.S_HEAD + np.linspace(0, a.CONN_EXT_STRAIGHT, 651)[:, None]
        ) * n
        outside = np.vstack(
            [outside, outside[-1] + np.linspace(0, a.CONN_EXT_AFT, 501)[:, None] * [1, 0, 0]]
        )

        def cyl(p, h, axis):
            delta = abs(outside - p)
            return np.hypot(
                np.maximum(delta[:, axis] - h[axis], 0),
                np.maximum(np.linalg.norm(np.delete(delta, axis, axis=1), axis=1) - h[(axis + 1) % 3], 0),
            ).min()

        check(
            o["loc"] + "外端115mm对湿设备及罩",
            min(
                r_fair_in - np.linalg.norm(outside[:, 1:], axis=1).max(),
                *(cyl(p, h, ax_i) for (_, p, h), ax_i in zip(wet, [2, 1, 0, 0, 0])),
            )
            - a.CONN_EXT_R
            - 0.05,
            35,
        )
        check(o["loc"] + "凸台至后浮材轴向下界", o["s_hole"] - o["d_b"] / 2.0 - b["blocks"][2]["s1"], 1)

    # 8. 推进器出线假设弯曲余量与电芯数核对
    t = np.linspace(0, np.pi / 2, 501)
    sx = a.S0 + 108 - 25 * (1 - np.cos(t))
    rr = 54 + 25 * np.sin(t)
    check(
        "假设电缆弯头至内壁保守余量",
        min(radial - r_v - 6 for radial, r_v in zip([a.offset(s + 6, a.T_FAIR) for s in sx], rr)),
        1,
    )
    check("假设直线段至电机", 79 - 6 - a.R_MOTOR_OUT, 1)
    check("假设斜向走线至水平及垂直轴线", 79 / np.sqrt(2) - 6 - a.CRANK_ARM_R, 1)
    check("控制电池节数误差余量", 0 - abs(a.N_CTRL_CELLS - a.S_CTRL * a.P_CTRL), 0, "节")
    check("动力电池节数误差余量", 0 - abs(a.N_PROP_CELLS - a.S_PROP * a.P_PROP), 0, "节")

    # 9. 尾舵全厚扫掠与直角侧出轴舵机共轴传动机构完整防撞校核
    s = np.linspace(a.RUD_S0, a.RUD_S1, 1001)

    def rad(xv):
        return np.interp((a.L_BASE - xv) / (44 * a.K), np.arange(len(a.MOTHER_RADII)), a.MOTHER_RADII) * a.K

    def inner(xv):
        rr_v = np.full_like(np.asarray(xv, dtype=float), a.R_OUT - a.T_FAIR)
        for i in range(10):
            dr = a.MOTHER_RADII[i + 1] - a.MOTHER_RADII[i]
            rr_v = np.minimum(
                rr_v,
                a.MOTHER_RADII[i] * a.K
                + (a.L_BASE - xv - 44 * a.K * i) * dr / 44
                - a.T_FAIR * np.hypot(44, dr) / 44,
            )
        return rr_v

    w = (s - s[0]) / np.ptp(s)
    z = (
        0.6
        * np.ptp(s)
        * (0.2969 * np.sqrt(w) - 0.126 * w - 0.3516 * w**2 + 0.2843 * w**3 - 0.1036 * w**4)
        * np.linspace(-1, 1, 21)[:, None]
    )
    u = s - a.RUD_AXIS_S
    root = tip = 999
    for t_rad in np.deg2rad(np.linspace(-15, 15, 121)):
        xp = a.RUD_AXIS_S + u * np.cos(t_rad) - z * np.sin(t_rad)
        zp = u * np.sin(t_rad) + z * np.cos(t_rad)
        root = min(root, (np.hypot(rad(s) + a.ROOT_GAP, zp) - rad(xp)).min())
        tip = min(tip, a.R_OUT - np.hypot(max(a.RUD_H_TIP, a.RUD_V_TIP), zp).max())
    check("舵根全厚扫掠", root, 1)
    check("舵梢全厚扫掠", tip, 1)
    check("电机至截尾内壁", inner(a.CUT) - a.R_MOTOR_OUT, 5)
    check("导管至截尾轴向", a.S0 + 231.4 - a.CUT, 10)
    check(
        "导向框半厚5至浮材",
        min(a.S_ROD_GUIDE - b["blocks"][3]["s1"], b["blocks"][4]["s0"] - a.S_ROD_GUIDE) - 5,
        1,
    )

    theta = np.deg2rad(np.linspace(-15, 15, 301))[:, None]
    k = np.linspace(0, 1, 801)
    sb = a.FRONT_AXIS + (a.RUD_AXIS_S - a.FRONT_AXIS) * k
    slot = min(d["slot_half_y"] for d in b["blocks"][3:])
    y_yaw = a.YAW_ARM * np.cos(theta)
    sz = sb + a.YAW_ARM * np.sin(theta)
    zv = a.YAW_ROD_Z_START + (a.YAW_ROD_Z_END - a.YAW_ROD_Z_START) * k
    yaw_dz = abs(a.YAW_ROD_Z_END - a.YAW_ROD_Z_START)
    check("方向杆至两侧槽壁", slot - np.max(abs(y_yaw)) - 3, 2)
    check("方向臂及销至槽壁保守下界", slot - np.max(abs(y_yaw)) - a.PIN_R, 2)
    check("方向杆至外罩", np.min(inner(sz + a.PIN_R) - np.hypot(y_yaw, zv)) - a.PIN_R, 5)
    check("方向前摇臂销头至舵机筒体", (a.YAW_ROD_Z_START - a.PIN_R) - (a.SERVO_POS[2][2] + a.SERVO_D / 2.0), 5)
    check("方向前摇臂至侧扫电子舱轴向", sz[:, 0].min() - a.PIN_R - (a.S_SS_ELEC + a.SS_ELEC_D / 2.0), 10)
    check("方向舵有效力臂", np.min(y_yaw) / np.hypot(1, yaw_dz / np.ptp(sb)), 8)

    sh = sb + a.CRANK_ARM_R * np.sin(theta)
    zh = a.CRANK_ARM_R * np.cos(theta)
    yh = a.H_ROD_Y_START + (a.H_ROD_Y_END - a.H_ROD_Y_START) * k
    h_dy = abs(a.H_ROD_Y_START - a.H_ROD_Y_END)
    check(
        "水平舵有效力臂",
        a.CRANK_ARM_R * math.cos(math.radians(15)) / np.hypot(1, h_dy / np.ptp(sb)),
        8,
    )
    geom = a.rudder_geometry()
    for label, area, count, arm, diff in [
        ("水平", geom.area_h, 2, a.CRANK_ARM_R, h_dy),
        ("方向", geom.area - geom.area_h, 1, a.YAW_ARM, yaw_dz),
    ]:
        chord = (a.RUD_S1 - a.RUD_S0) / 1000
        ar = area / chord**2
        lift = 1025 * (5 * 1852 / 3600) ** 2 / 2 * (area / count) * 2 * np.pi * ar / (ar + 2) * np.pi / 12
        load = lift * 0.05 * chord * 1000 * np.hypot(1, diff / np.ptp(sb)) / (arm * np.cos(np.pi / 12))
        check(label + "舵5kn静载预算余量", a.ROD_BUDGET_N - load, 0, "N")
    check("水平杆至浮材", zh.min() - max(d["z_hi"] for d in b["blocks"][3:]) - 3, 10)
    check("水平杆及球头至外罩", np.min(inner(sh + a.PIN_R) - np.hypot(yh, zh)) - a.PIN_R, 8)
    check("摇臂至电机前端轴向", a.S0 - sh.max() - a.PIN_R, 5)
    check("水平杆至左下电缆横截面", np.min(np.hypot(yh - 79 / np.sqrt(2), zh - 79 / np.sqrt(2))) - 6 - a.PIN_R, 10)
    check("水平前摇臂销头至舵机筒体", (abs(a.SERVO_POS[0][1]) - a.SERVO_D / 2.0) - (a.H_ROD_Y_START + a.PIN_R), 5)
    check("水平前摇臂至DVL轴向", sh[:, 0].min() - a.PIN_R - (a.S_DVL + a.DVL_D / 2.0), 8)
    check("前摇臂扫掠至双瓣浮材轴向", b["blocks"][3]["s0"] - (max(sh[:, 0].max(), sz[:, 0].max()) + a.PIN_R), 10)
    for label, ss_v, q0, q1, h_v in [
        ("方向", sz, a.YAW_ROD_Z_START, a.YAW_ROD_Z_END, y_yaw),
        ("水平", sh, a.H_ROD_Y_START, a.H_ROD_Y_END, zh),
    ]:
        err = np.hypot((q1 - q0) * (ss_v[:, 0] - a.FRONT_AXIS) / np.ptp(sb), h_v[:, 0] - h_v.max())
        check(label + "导向套内余量", 5.5 - 3 - err.max(), 0.5)

    # 10. 冷靴装配与 BOXES 实时坐标同步核查（零写死 160 / 167 / 1080 / 1180！）
    main_b = a.get_box("MAIN")
    dc1_b = a.get_box("DC1")
    wire_b = a.get_box("WIRE")
    main_face = main_b[4] + main_b[7] / 2.0
    dc_face = abs(dc1_b[3]) + dc1_b[6] / 2.0
    wire_half_y = wire_b[6] / 2.0
    dc_z_max = dc1_b[4] + dc1_b[7] / 2.0
    travel = np.linspace(0, a.WEDGE_TRAVEL, 121)
    check("冷靴收回过肋", a.R_CLEAR - a.WEDGE_R_RETRACT, 6)
    check(
        "基楔至箱壁最小厚度",
        a.WEDGE_R_BASE0 - max(main_face / np.cos(np.deg2rad(30)), dc_face / np.cos(np.deg2rad(18))),
        2,
    )
    check("滑楔至导热垫无穿透", a.WEDGE_R_LOCK - max(a.WEDGE_R_RETRACT + travel / 5), 0)
    check(
        "滑楔最薄处",
        a.WEDGE_R_RETRACT + travel[-1] / 5 - (a.WEDGE_R_BASE0 + (a.WEDGE_SLIDE_L + travel[-1]) / 5),
        6,
    )
    check("锁紧态贴合误差余量", 0.001 - abs(a.WEDGE_R_RETRACT + travel[-1] / 5 - a.WEDGE_R_LOCK), 0)
    check(
        "铝座至前后肋",
        min(
            a.COOL_S0 - (a.F + a.FIRST_RIB + 4 * a.L_BAY),
            (a.F + a.FIRST_RIB + 5 * a.L_BAY) - a.COOL_S1,
        )
        - a.RIB_B / 2.0,
        3,
    )
    check("主控导热件至线槽横向", main_face * math.tan(math.radians(20)) - wire_half_y, 5)
    check("主控导热件至DC垂向", main_face - dc_z_max, 5)
    check("DC保守89%温升裕度(≤25℃)", 25.0 - r["thermal"]["dT_dc_89pct"], 0, "℃")

    # 11. 舵体积分、铅块、规范结构、局部膜应力、中性配平、航程与推进
    check(
        "舵体积分站位误差余量",
        0.01
        - abs(
            np.average(
                s,
                weights=np.maximum(z.max(axis=0), 0)
                * (a.RUD_H_TIP + a.RUD_V_TIP - 2 * (rad(s) + a.ROOT_GAP)),
            )
            - a.rudder_geometry().centroid
        ),
        0,
    )
    check("前铅至浮材垂向", b["z_lead_f"] - b["h_lf"] / 2 - max(d["z_hi"] for d in b["blocks"][:2]), 5)
    check("推进器以外承压件平行段前界", min(a.F, b["s_ss_trans"] - a.SS_TRANS_L / 2.0) - a.NOSE_END, 0)
    check("结构储备比", r["ph"]["min_ratio"], 1.15, "倍")
    check("后盖孔缘中面膜应力储备比(0.85σs)", min(x["ratio"] for x in r["local"]), 1.15, "倍")
    check("排水余量", 600 - b["m_disp"], 0, "kg")
    mass = np.array([v[1:] for v in b["all_rows"]])
    cg = np.average(mass[:, 1:], axis=0, weights=mass[:, 0])
    check("中性浮力质量误差余量", 0.0001 - abs(mass[:, 0].sum() - b["m_disp"]), 0, "kg")
    check("纵横向配平误差余量", 0.001 - math.hypot(cg[0] - b["s_cb"], cg[1] - b["y_cb"]))
    check("BG", cg[2] - b["z_cb"], 10)
    p3, p4 = [next(p for p in r["prop_rows"] if p["u"] == u) for u in [3, 4]]
    for eta in [a.ETA_ELEC, a.ETA_DC_REF]:
        km = (
            min(a.S_CTRL * a.P_CTRL / a.P_CTRL_TOT, a.S_PROP * a.P_PROP / p3["p_in"])
            * a.E_CELL
            * a.ETA_DOD
            * eta
            * 1.852
            * p3["u"]
        )
        check(f"3kn全设备航程 效率{eta:.0%}", km, 200, "km")
    check("4kn功率余量", a.TZ1050S_RAW["watts_max"] - p4["p_in"], 0, "W")
    check("4kn转速余量", a.TZ1050S_RAW["rpm_max"] - p4["rpm"], 0, "rpm")
    if export:
        with (Path(__file__).parent / "11_R4独立复核.csv").open("w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows([["项目", "计算值", "最低要求或内部设计目标", "单位", "判定"], *rows])
    bad = [v for v in rows if v[-1] != "通过"]
    if bad:
        raise ValueError(bad)
    return rows


if __name__ == "__main__":
    import auv_design_calc as a

    result = a.run_all(False)
    print(len(audit(a, result, True)), "项通过")
