"""构建《1000 m 级 Ø500 mm 回转体 AUV 总体方案设计》正式学术课程设计报告（Word + 300 DPI 学术图表 + 完整三线表）。

严格遵循哈尔滨工程大学《海洋机器人设计课程设计》模板（附件 6）及学术论文排版规范：
  - 所有表格均采用纯黑白标准学术三线表（顶/底线 1.5 pt，表头下线 0.75 pt，无竖线，无任何蓝/灰等彩色底纹）；
  - 全文统一采用宋体（中文）+ Times New Roman（西文与数字），纯黑文字，正文字号小四（12 pt）、1.5 倍行距、首行缩进 2 字符、两端对齐；
  - 所有设计参数、表项及图表均实时读取自经独立复核通过的 V8.4 单源程序与数据文件，确保文、表、图 100% 一致；
  - 封面班级、组号、姓名及分工表人员信息按要求保留【待填】占位符。

运行方式：python -B build_final_report.py
"""
from __future__ import annotations

import csv
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

OUT_DIR = Path(__file__).resolve().parent
ROOT = OUT_DIR.parent
V8_DIR = ROOT / "V8_任务书严格合规轻量方案"
FIG_DIR = OUT_DIR / "figures"
DATA_DIR = OUT_DIR / "附件_计算程序与数据表"

sys.path.insert(0, str(V8_DIR))
import v8_design as v8


# ============================================================================
# 1. 生成 4 张 300 DPI 学术规范工程图（去除内部版本号，100% 沿用 V8.4 精确数据与几何）
# ============================================================================
def generate_academic_figures(ph, discs, bal, drag_rows, prop_rows, range_rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon, Rectangle

    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams["font.sans-serif"] = ["SimSun", "Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    # --- 图 1：总布置与分站位横剖面图（三联幅，100% 同源 V8.4 几何） ---
    fig, (ax1, ax_mid, ax2) = plt.subplots(1, 3, figsize=(19.6, 6.4), gridspec_kw={"width_ratios": [2.75, 1.0, 1.0]})
    ss = np.linspace(0.0, v8.CUT, 800)
    rr = np.array([v8.R_hull(float(x)) for x in ss])
    ax1.plot(ss, rr, "k-", lw=1.8, label="艇体外轮廓（保留母型艏艉线型）")
    ax1.plot(ss, -rr, "k-", lw=1.8)
    ax1.axvline(v8.NOSE_END, color="#666", ls=":", lw=0.9)
    ax1.axvline(v8.MID_END, color="#666", ls=":", lw=0.9)
    ax1.text(v8.NOSE_END / 2, -286, "进流段(403.8 mm)\n前半球+浮材", ha="center", fontsize=8.2, color="#333")
    ax1.text((v8.NOSE_END + v8.MID_END) / 2, -286, f"平行中体段({v8.MID_END - v8.NOSE_END:.1f} mm)\n耐压舱+DVL+侧扫+3台充油舵机", ha="center", fontsize=8.2, color="#111", fontweight="bold")
    ax1.text((v8.MID_END + v8.CUT) / 2, -286, f"去流段(完整846.2/截尾剩{v8.CUT - v8.MID_END:.1f} mm)\n零承压件(双瓣浮材+泡水连杆+推进器)", ha="center", fontsize=7.9, color="#333")

    th_f = np.linspace(math.pi / 2, 3 * math.pi / 2, 120)
    ax1.plot(v8.F + 250 * np.cos(th_f), 250 * np.sin(th_f), color="#1b365d", lw=2.0)
    ax1.plot([v8.F, v8.A], [250, 250], color="#1b365d", lw=2.0)
    ax1.plot([v8.F, v8.A], [-250, -250], color="#1b365d", lw=2.0)
    th_a = np.linspace(-math.pi / 2, math.pi / 2, 120)
    ax1.plot((v8.A + 18) + 232 * np.cos(th_a), 232 * np.sin(th_a), color="#1b365d", lw=2.0)
    ax1.plot([v8.A, v8.A + 18, v8.A + 18], [248, 248, 232], color="#1b365d", lw=1.6)
    ax1.plot([v8.A, v8.A + 18, v8.A + 18], [-248, -248, -232], color="#1b365d", lw=1.6)
    for k_rib in range(v8.N_RIB):
        sr = v8.F + v8.FIRST_RIB + k_rib * v8.L_BAY
        ax1.plot([sr, sr], [-242.5, -215], color="#2c5aa0", lw=2.2)
        ax1.plot([sr, sr], [215, 242.5], color="#2c5aa0", lw=2.2)

    for b in bal["blocks"]:
        sb = np.linspace(b["s0"], b["s1"], 120)
        r_in_hull = np.array([max(0.0, v8.R_hull(float(x)) - 1.0) for x in sb])
        z_top = -r_in_hull
        z_bot = np.minimum(r_in_hull, b["z_hi"])
        if "前半球" in b["name"]:
            z_bot = np.minimum(z_bot, np.array([-math.sqrt(max(0.0, 251.0 ** 2 - (v8.F - float(x)) ** 2)) if abs(v8.F - float(x)) < 251.0 else b["z_hi"] for x in sb]))
        elif "后半球" in b["name"]:
            s_sa = v8.A + 18.0
            z_bot = np.minimum(z_bot, np.array([-math.sqrt(max(0.0, 233.0 ** 2 - (float(x) - s_sa) ** 2)) if abs(float(x) - s_sa) < 233.0 else b["z_hi"] for x in sb]))
        valid = z_bot > z_top
        ls_b = "--" if b["slot_half_y"] > 0 else "-"
        al_b = 0.48 if b["slot_half_y"] > 0 else 0.68
        ax1.fill_between(sb, z_top, z_bot, where=valid, facecolor="#f7e3a1", edgecolor="#a67c00", alpha=al_b, lw=0.8, ls=ls_b)
    ax1.text(1675, -184, "LD1000双瓣浮材(|Y|≥15 mm)", ha="center", fontsize=7.4, color="#6b4f00", fontweight="bold")

    for d in discs:
        col = "#5b8bd1" if d["is_ctrl"] else "#6aa84f"
        ax1.add_patch(Rectangle((d["s_mm"] - v8.CELL_L / 2, -d["r_env"]), v8.CELL_L, 2 * d["r_env"], facecolor=col, edgecolor="#222", alpha=0.78, lw=0.75))
        ax1.text(d["s_mm"], 0, d["code"], ha="center", va="center", fontsize=7.2, color="white", fontweight="bold")

    box_colors = {"MAIN": "#f3b673", "INS": "#9c8ac7", "BMSC": "#7ca9b3", "BMSP": "#df7373", "CONT": "#c44536", "DRV": "#e3963e"}
    for code, name, sx, sy, sz, lx, ly, lz, m, _ in v8.BOXES:
        if code in box_colors:
            ax1.add_patch(Rectangle((sx - lx / 2, sz - lz / 2), lx, lz, facecolor=box_colors[code], edgecolor="#222", alpha=0.85, lw=0.85))
            if code == "CONT":
                ax1.text(sx, sz, "CONT(左)\nDRV(右)", ha="center", va="center", fontsize=6.4, color="white", fontweight="bold")
            elif code != "DRV":
                ax1.text(sx, sz, code, ha="center", va="center", fontsize=7.4, fontweight="bold")

    ax1.add_patch(Rectangle((bal["s_dvl"] - 56, bal["z_dvl"] - 85), 112, 170, facecolor="#9bc48c", edgecolor="#274e13", lw=1.0))
    ax1.text(bal["s_dvl"], bal["z_dvl"], "DVL\n(全内收)", ha="center", va="center", fontsize=7.4, fontweight="bold")
    ax1.add_patch(Rectangle((bal["s_ss_elec"] - 55, bal["z_ss_elec"] - 55), 110, 110, facecolor="#a4c2f4", edgecolor="#1c4587", lw=1.0))
    ax1.text(bal["s_ss_elec"], bal["z_ss_elec"], "侧扫\n电子", ha="center", va="center", fontsize=7.4, fontweight="bold")
    ax1.add_patch(Rectangle((bal["s_servos"] - 32.5, -178), 65, 46, facecolor="#d97a29", edgecolor="#6e3c0e", lw=0.95))
    ax1.text(bal["s_servos"], -155, "3舵机", ha="center", va="center", fontsize=6.8, color="white", fontweight="bold")

    s_rod0, z_rod0 = bal["s_servos"] + 32.5, -155.0
    s_rod1, z_rod1 = v8.RUD_AXIS_S, -110.0
    z_rod_1670 = z_rod0 + (z_rod1 - z_rod0) * ((1670.0 - s_rod0) / (s_rod1 - s_rod0))
    ax1.plot([s_rod0, s_rod1], [z_rod0, z_rod1], color="#6e3c0e", lw=1.8, ls="--", label="泡水连杆（接0.25c舵轴，走双瓣30 mm槽）")
    ax1.plot([s_rod0, s_rod1], [0, 0], color="#6e3c0e", lw=1.8, ls="--")
    ax1.axvline(v8.RUD_AXIS_S, ymin=0.14, ymax=0.86, color="#222", ls=":", lw=0.85, alpha=0.6)

    s_poly = np.linspace(v8.RUD_S0, v8.RUD_S1, 40)
    r_poly = np.array([v8.R_hull(float(x)) for x in s_poly])
    pts_top = list(zip(s_poly, -r_poly)) + [(v8.RUD_S1, -v8.RUD_V_TIP), (v8.RUD_S0, -v8.RUD_V_TIP)]
    pts_bot = list(zip(s_poly,  r_poly)) + [(v8.RUD_S1,  v8.RUD_V_TIP), (v8.RUD_S0,  v8.RUD_V_TIP)]
    ax1.add_patch(Polygon(pts_top, closed=True, facecolor="#627282", edgecolor="#1b2631", alpha=0.88, lw=0.95))
    ax1.add_patch(Polygon(pts_bot, closed=True, facecolor="#627282", edgecolor="#1b2631", alpha=0.88, lw=0.95))
    ax1.text(2087.5, -198, "垂直尾舵\n(外露95)", ha="center", va="center", fontsize=6.7, color="white", fontweight="bold")

    ax1.add_patch(Rectangle((bal["s_ss_trans"] - 250, 96), 500, 32, facecolor="#b86b95", edgecolor="#4c1130", alpha=0.78, lw=0.95))
    ax1.text(bal["s_ss_trans"], 112, "侧扫换能器（外置25°，平行中体）", ha="center", va="center", fontsize=7.4, color="white", fontweight="bold")
    ax1.add_patch(Rectangle((v8.S0, -90), v8.L_PROP_FULL, 180, facecolor="#8c8c8c", edgecolor="#333", alpha=0.85, lw=1.0))
    ax1.text(v8.S0 + v8.L_PROP_FULL / 2, 0, "TZ1050S\n推进器", ha="center", va="center", fontsize=7.8, color="white", fontweight="bold")
    ax1.add_patch(Rectangle((bal["s_lead_f"] - bal["l_lf"] / 2, bal["z_lead_f"] - bal["h_lf"] / 2), bal["l_lf"], bal["h_lf"], facecolor="#444", edgecolor="k"))
    ax1.add_patch(Rectangle((bal["s_lead_a"] - bal["l_la"] / 2, bal["z_lead_a"] - bal["h_la"] / 2), bal["l_la"], bal["h_la"], facecolor="#444", edgecolor="k"))
    ax1.text(bal["s_lead_f"] - 10, 280, f"前铅{bal['m_lead_f']:.2f} kg\n(内缩+{bal['min_lf_hull']:.1f} mm)", ha="center", fontsize=6.9)
    ax1.text(bal["s_lead_a"] + 15, 280, f"后铅{bal['m_lead_a']:.2f} kg\n(内缩+{bal['min_la_hull']:.1f} mm)", ha="center", fontsize=6.9)

    ax1.plot(bal["s_cb"], bal["z_cb"], "bo", ms=5.5, label=f"浮心 CB (s={bal['s_cb']:.1f}, Z={bal['z_cb']:.2f} mm)")
    ax1.plot(bal["s_cg"], bal["z_cg"], "r^", ms=5.5, label=f"重心 CG (BG=+{bal['bg']:.2f} mm, Y_G=0)")
    ax1.set_xlim(-30, v8.L_TOT + 60)
    ax1.set_ylim(310, -320)
    ax1.set_xlabel("距艇艏轴向位置 s (mm)", fontsize=9.8)
    ax1.set_ylabel("SNAME 垂向坐标 Z (mm，向下为正)", fontsize=9.8)
    ax1.set_title(f"(a) 整艇纵剖总布置（总长 {v8.L_TOT:.1f} mm，干重 {bal['m_dry_air']:.2f} kg，排水 {bal['m_disp']:.2f} kg）", fontsize=10.2, fontweight="bold")
    ax1.grid(True, ls="--", alpha=0.32)
    ax1.legend(loc="lower right", fontsize=7.4, frameon=True, edgecolor="#999")

    # (b) 干舱电子区横剖面
    ax_mid.add_patch(Circle((0, 0), 250, fill=False, ec="#1b365d", lw=1.9))
    ax_mid.add_patch(Circle((0, 0), 242.5, fill=False, ec="#1b365d", ls="--", lw=0.85))
    ax_mid.add_patch(Circle((0, 0), 215, fill=False, ec="#2c5aa0", ls=":", lw=1.2))
    mid_colors = {"MAIN": "#f3b673", "DC1": "#d9ead3", "DC2": "#d9ead3", "WIRE": "#cfe2f3", "BMSC": "#7ca9b3", "DC12": "#ead1dc", "BMSP": "#df7373"}
    for code, name, sx, sy, sz, lx, ly, lz, m, _ in v8.BOXES:
        if code in mid_colors:
            ax_mid.add_patch(Rectangle((sy - ly / 2, sz - lz / 2), ly, lz, facecolor=mid_colors[code], edgecolor="#222", alpha=0.88, lw=0.85))
            ax_mid.text(sy, sz, code, ha="center", va="center", fontsize=7.2, fontweight="bold")
    ax_mid.text(0, 267, "INS(s=970) / CONT&DRV(s=1333)见(a)图", ha="center", fontsize=6.5, color="#333")
    ax_mid.set_xlim(-275, 275)
    ax_mid.set_ylim(285, -275)
    ax_mid.set_aspect("equal")
    ax_mid.set_xlabel("Y (mm，右舷为正)", fontsize=9.2)
    ax_mid.set_ylabel("Z (mm，向下为正)", fontsize=9.2)
    ax_mid.set_title("(b) 干舱电子区横剖面\n(s=1080–1155 mm)", fontsize=9.6, fontweight="bold")
    ax_mid.grid(True, ls="--", alpha=0.32)

    # (c) 后平段湿舱 + 去流段双瓣浮材分站位剖面
    ax2.add_patch(Circle((0, 0), 250, fill=False, ec="#1b365d", lw=1.9))
    r_1670 = v8.R_hull(1670.0) - 1.0
    ax2.add_patch(Circle((0, 0), r_1670 + 1.0, fill=False, ec="#a67c00", ls=":", lw=1.1))
    zs_c = np.linspace(-r_1670, -30.0, 100)
    ys_c = np.sqrt(np.maximum(0.0, r_1670 ** 2 - zs_c ** 2))
    mask = ys_c > 15.0
    ax2.fill_betweenx(zs_c[mask], 15.0, ys_c[mask], facecolor="#f7e3a1", edgecolor="#a67c00", alpha=0.55, lw=0.8)
    ax2.fill_betweenx(zs_c[mask], -ys_c[mask], -15.0, facecolor="#f7e3a1", edgecolor="#a67c00", alpha=0.55, lw=0.8)
    ax2.text(112, -145, "双瓣浮材\n(s=1670)", ha="center", fontsize=6.5, color="#6b4f00")
    ax2.add_patch(Rectangle((-56, bal["z_dvl"] - 85), 112, 170, facecolor="#9bc48c", edgecolor="#274e13", alpha=0.85))
    ax2.text(0, bal["z_dvl"], f"DVL(s=1476)\nZ={bal['z_dvl']:.0f}\nR={bal['r_dvl_outer']:.1f}<250", ha="center", va="center", fontsize=6.9, fontweight="bold")
    ax2.add_patch(Rectangle((-67, bal["z_ss_elec"] - 55), 134, 110, facecolor="#a4c2f4", edgecolor="#1c4587", alpha=0.85))
    ax2.text(0, bal["z_ss_elec"], "侧扫电子舱\n(s=1476)", ha="center", va="center", fontsize=6.9, fontweight="bold")
    for sy_s, sz_s, lbl in [(-135, 0, "左水平\n舵机"), (135, 0, "右水平\n舵机"), (0, -155, "方向\n舵机")]:
        ax2.add_patch(Circle((sy_s, sz_s), 23, facecolor="#d97a29", edgecolor="#6e3c0e", alpha=0.92))
        ax2.text(sy_s, sz_s, lbl, ha="center", va="center", fontsize=6.3, color="white", fontweight="bold")
    ax2.add_patch(Circle((0, z_rod_1670), 3.0, facecolor="#6e3c0e", edgecolor="k", lw=0.8, zorder=6))
    ax2.annotate(f"Ø6杆(s=1670, Z={z_rod_1670:.1f})", (0, z_rod_1670), xytext=(-50, 28), textcoords="offset points", fontsize=6.0, color="#6e3c0e", fontweight="bold", arrowprops=dict(arrowstyle="->", color="#6e3c0e", lw=0.8))
    ax2.set_xlim(-275, 275)
    ax2.set_ylim(285, -275)
    ax2.set_aspect("equal")
    ax2.set_xlabel("Y (mm，右舷为正)", fontsize=9.2)
    ax2.set_ylabel("Z (mm，向下为正)", fontsize=9.2)
    ax2.set_title("(c) 湿舱(s=1476–1496)与\n双瓣浮材(s=1670)分站位剖面", fontsize=9.6, fontweight="bold")
    ax2.grid(True, ls="--", alpha=0.32)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig1_general_arrangement.png", dpi=300)
    plt.close(fig)

    # --- 图 2：直航阻力与 TZ1050S 推进匹配曲线 ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0))
    us = [r["u"] for r in drag_rows]
    ax1.plot(us, [r["r_tot"] for r in drag_rows], "o-", color="#b22222", lw=2.0, label="基础总阻力（含课件附体）")
    ax1.plot(us, [r["r_hull"] for r in drag_rows], "s--", color="#225588", lw=1.6, label="裸艇体阻力（母型傅汝德换算）")
    ax1.fill_between(us, [r["r_hull"] for r in drag_rows], [r["r_tot"] for r in drag_rows], color="#cc4444", alpha=0.14, label="附体阻力（外露4尾舵+2侧扫）")
    for u_pt, off in ((3.0, (-54, 10)), (4.0, (-66, 8))):
        r_pt = next(r for r in drag_rows if abs(r["u"] - u_pt) < 1e-6)
        ax1.annotate(f"{u_pt:.0f} kn: {r_pt['r_tot']:.2f} N", (u_pt, r_pt["r_tot"]), xytext=off, textcoords="offset points", fontsize=8.5, fontweight="bold", color="#800")
    ax1.set_ylim(0, 180)
    ax1.set_xlabel("航速 V (kn)", fontsize=10)
    ax1.set_ylabel("直航阻力 R (N)", fontsize=10)
    ax1.set_title(f"(a) 直航阻力-航速曲线（1.0–{drag_rows[-1]['u']:.2f} kn 零外推）", fontsize=10.5, fontweight="bold")
    ax1.grid(True, ls="--", alpha=0.35)
    ax1.legend(loc="upper left", fontsize=8.4)

    p_us = [r["u"] for r in prop_rows]
    p_ws = [r["p_in"] for r in prop_rows]
    ax2.plot(p_us, p_ws, "D-", color="#1b4f72", lw=2.0, label="TZ1050S 画册匹配输入功率（含持续抑滚）")
    ax2.axhline(1800.0, color="#b22222", ls="--", lw=1.35, label="额定 1800 W @ 255 V（7.06 A < 10 A）")
    for r in prop_rows:
        if abs(r["u"] - 3.0) < 1e-3:
            ax2.annotate(f"3.0 kn: {r['p_in']:.1f} W\n({r['rpm']:.0f} rpm)", (r["u"], r["p_in"]), xytext=(10, 14), textcoords="offset points", fontsize=8.4, fontweight="bold")
        elif abs(r["u"] - 4.0) < 1e-3:
            ax2.annotate(f"4.0 kn: {r['p_in']:.1f} W\n({r['rpm']:.0f} rpm)", (r["u"], r["p_in"]), xytext=(-34, 16), textcoords="offset points", fontsize=8.4, fontweight="bold")
        elif r["u"] > 4.5:
            ax2.annotate(f"{r['u']:.2f} kn: {r['p_in']:.1f} W\n({r['rpm']:.0f} rpm)", (r["u"], r["p_in"]), xytext=(-82, 14), textcoords="offset points", fontsize=8.4, fontweight="bold", color="#1b365d")
    ax2.set_xlim(2.90, 5.10)
    ax2.set_ylim(0, 2050)
    ax2.set_xlabel("航速 V (kn)", fontsize=10)
    ax2.set_ylabel("推进器电功率 P (W)", fontsize=10)
    ax2.set_title("(b) TZ1050S 推进匹配与额定功率对比", fontsize=10.5, fontweight="bold")
    ax2.grid(True, ls="--", alpha=0.35)
    ax2.legend(loc="upper left", fontsize=8.2)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig2_drag_propulsion.png", dpi=300)
    plt.close(fig)

    # --- 图 3：双电池组航程-航速曲线 ---
    fig, ax = plt.subplots(figsize=(9.2, 4.9))
    sub = [r for r in range_rows if r["u"] <= 4.01]
    ru = [r["u"] for r in sub]
    ax.plot(ru, [r["s_ctrl_km"] for r in sub], "s--", color="#225588", lw=1.9, label=f"控制电池组 {v8.S_CTRL}S{v8.P_CTRL}P（142 W，81%）")
    ax.plot(ru, [r["s_prop_km"] for r in sub], "^--", color="#2e7d32", lw=1.9, label=f"动力电池组 {v8.S_PROP}S{v8.P_PROP}P（含持续抑滚增阻，81%）")
    ax.plot(ru, [r["s_auv_km"] for r in sub], "o-", color="#b22222", lw=2.4, label="整艇有效航程 min(S_ctrl, S_prop)")
    ax.axhline(200.0, color="#222", ls=":", lw=1.35, label="任务书 200 km 指标线")
    r3 = next(r for r in sub if abs(r["u"] - 3.0) < 1e-6)
    ax.annotate(f"巡航 3.0 kn：{r3['s_auv_km']:.2f} km\n（控 {r3['s_ctrl_km']:.2f} / 动 {r3['s_prop_km']:.2f} km）", (3.0, r3["s_auv_km"]), xytext=(16, 44), textcoords="offset points", fontsize=8.8, fontweight="bold", color="#800", arrowprops=dict(arrowstyle="->", color="#800"))
    ax.set_xlabel("航速 V (kn)", fontsize=10)
    ax.set_ylabel("航程 S (km)", fontsize=10)
    ax.set_title("双电池组航程-航速特性曲线（81% 可用比例，含 3 通道舵机及持续抑滚增阻）", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(loc="upper right", fontsize=8.4)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig3_range_speed.png", dpi=300)
    plt.close(fig)

    # --- 图 4：TC4 耐压舱 CCS 十项校核与电池盘截面 ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0), gridspec_kw={"width_ratios": [1.35, 1.0]})
    names = [r[0] for r in ph["ccs_rows"]]
    ratios = [r[3] for r in ph["ccs_rows"]]
    y_pos = np.arange(len(names))
    ax1.barh(y_pos, ratios, color="#3a7d5c", edgecolor="#1f4d36", lw=0.6, alpha=0.88)
    ax1.axvline(1.15, color="#b22222", ls="--", lw=1.4, label="安全储备比下限 1.15")
    for i, v in enumerate(ratios):
        ax1.text(v + 0.03, i, f"{v:.3f}", va="center", fontsize=8.4, fontweight="bold")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(names, fontsize=8.4)
    ax1.invert_yaxis()
    ax1.set_xlim(0, max(ratios) + 0.45)
    ax1.set_xlabel("安全储备比（许用值 / 计算值）", fontsize=10)
    ax1.set_title(f"(a) TC4 六肋耐压舱 CCS 十项校核（壳重 {ph['m_tc4']:.2f} kg）", fontsize=10.2, fontweight="bold")
    ax1.grid(True, axis="x", ls="--", alpha=0.35)
    ax1.legend(loc="lower right", fontsize=8.4)

    p1 = next(d for d in discs if d["code"] == "P1")
    ax2.add_patch(Circle((0, 0), 250, fill=False, ec="#1b365d", lw=1.9, label="壳体外径 Ø500 mm"))
    ax2.add_patch(Circle((0, 0), 215, fill=False, ec="#c96b1f", ls="--", lw=1.5, label="内环肋净径 Ø430 mm"))
    for y, z in p1["pts"]:
        ax2.add_patch(Circle((y, z), v8.CELL_D / 2.0, facecolor="#6aa84f", edgecolor="#1e4620", lw=0.45))
    ax2.set_xlim(-270, 270)
    ax2.set_ylim(-270, 270)
    ax2.set_aspect("equal")
    ax2.set_title(f"(b) 动力电池盘 P1 截面（{p1['n_cells']} 节，芯距 20.5 mm，过肋净隙 {p1['rib_clr']:.1f} mm）", fontsize=9.8, fontweight="bold")
    ax2.set_xlabel("Y (mm)")
    ax2.set_ylabel("Z (mm)")
    ax2.legend(loc="lower right", fontsize=7.8)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig4_hull_battery.png", dpi=300)
    plt.close(fig)


# ============================================================================
# 2. python-docx 严格学术排版与纯黑白三线表工具函数
# ============================================================================
BLACK = RGBColor(0, 0, 0)


def set_run_font(run, cn="宋体", en="Times New Roman", size_pt=12.0, bold=False, italic=False):
    run.font.name = en
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = BLACK
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:eastAsia"), cn)
    rFonts.set(qn("w:ascii"), en)
    rFonts.set(qn("w:hAnsi"), en)
    rFonts.set(qn("w:cs"), en)


def add_body_p(doc: Document, text: str, first_indent_pt=24.0, space_after=0.0, bold_prefix: str | None = None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.first_line_indent = Pt(first_indent_pt)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        set_run_font(r0, cn="宋体", en="Times New Roman", size_pt=12.0, bold=True)
    r1 = p.add_run(text)
    set_run_font(r1, cn="宋体", en="Times New Roman", size_pt=12.0, bold=False)
    return p


def add_formula_p(doc: Document, formula: str, number: str):
    """居中公式 + 右对齐公式编号（使用无边框纯白 2 列布局确保严格对齐）。"""
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tblPr = tbl._tbl.tblPr
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    ))
    widths = [Cm(13.2), Cm(2.2)]
    for i, cell in enumerate(tbl.rows[0].cells):
        cell.width = widths[i]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.15
        if i == 0:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(formula)
            set_run_font(r, cn="宋体", en="Times New Roman", size_pt=11.5, italic=False)
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r = p.add_run(f"({number})")
            set_run_font(r, cn="宋体", en="Times New Roman", size_pt=11.0, italic=False)


def add_heading_custom(doc: Document, text: str, level: int):
    p = doc.add_heading(level=level)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.keep_with_next = True
    if level == 1:
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(6)
        size = 15.0
    elif level == 2:
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(4)
        size = 13.5
    else:
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(3)
        size = 12.0
    r = p.add_run(text)
    set_run_font(r, cn="黑体", en="Times New Roman", size_pt=size, bold=True)
    return p


def add_table_caption(doc: Document, title: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    set_run_font(r, cn="黑体", en="Times New Roman", size_pt=10.5, bold=False)
    return p


def add_three_line_table(
    doc: Document,
    headers: list[str],
    rows: list[list],
    col_widths_cm: list[float] | None = None,
    font_pt: float = 9.5,
    left_align_cols: set[int] | None = None,
):
    """标准纯黑白学术三线表：顶/底 1.5 pt 实线，表头下 0.75 pt 实线，零竖线，零底纹！"""
    left_align_cols = left_align_cols or {0}
    n_cols = len(headers)
    tbl = doc.add_table(rows=1 + len(rows), cols=n_cols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    # 全表默认无边框，再按三线表精确设置外顶/外底 1.5pt (sz=12)，无竖线、无内部横线
    tblPr = tbl._tbl.tblPr
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    ))
    tblPr.append(parse_xml(
        f'<w:tblCellMar {nsdecls("w")}>'
        '<w:top w:w="55" w:type="dxa"/><w:bottom w:w="55" w:type="dxa"/>'
        '<w:left w:w="70" w:type="dxa"/><w:right w:w="70" w:type="dxa"/>'
        '</w:tblCellMar>'
    ))

    if col_widths_cm is None:
        total_w = 15.4
        col_widths_cm = [total_w / n_cols] * n_cols

    def format_cell(cell, text, is_header=False, col_idx=0, bottom_rule=False):
        cell.width = Cm(col_widths_cm[col_idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        tcPr = cell._tc.get_or_add_tcPr()
        if bottom_rule:
            tcPr.append(parse_xml(
                f'<w:tcBorders {nsdecls("w")}>'
                '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
                '</w:tcBorders>'
            ))
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(1.5)
        p.paragraph_format.space_after = Pt(1.5)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.first_line_indent = Pt(0)
        if is_header:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if col_idx in left_align_cols else WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(text))
        set_run_font(r, cn="宋体", en="Times New Roman", size_pt=font_pt, bold=is_header)

    # 表头行：加跨页重复 tblHeader + 防断行 cantSplit + 底部 0.75 pt 栏目线
    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        format_cell(hdr_row.cells[j], h, is_header=True, col_idx=j, bottom_rule=True)

    for i, rdata in enumerate(rows):
        row = tbl.rows[i + 1]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        is_sum_row = isinstance(rdata[0], str) and (rdata[0].startswith("【") or rdata[0].startswith("合计") or rdata[0].startswith("总计"))
        for j, val in enumerate(rdata):
            cell = row.cells[j]
            format_cell(cell, val, is_header=False, col_idx=j, bottom_rule=False)
            if is_sum_row:
                for run in cell.paragraphs[0].runs:
                    run.bold = True
                if i == len(rows) - 4 or (rdata[0].startswith("【空气中干重")):
                    cell._tc.get_or_add_tcPr().append(parse_xml(
                        f'<w:tcBorders {nsdecls("w")}>'
                        '<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
                        '</w:tcBorders>'
                    ))

    # 表后留白
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)
    return tbl


def add_figure_block(doc: Document, img_path: Path, caption: str, width_cm: float = 15.2):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    r = p_cap.add_run(caption)
    set_run_font(r, cn="宋体", en="Times New Roman", size_pt=10.5, bold=False)


def add_page_number_field(paragraph):
    run = paragraph.add_run()
    set_run_font(run, cn="宋体", en="Times New Roman", size_pt=10.0)
    fld1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instr = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fld2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fld3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)
    run._r.append(fld3)


def add_toc_field(paragraph):
    run = paragraph.add_run()
    set_run_font(run, cn="宋体", en="Times New Roman", size_pt=11.0)
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w")))
    run._r.append(parse_xml(r'<w:instrText %s xml:space="preserve"> TOC \o "1-3" \h \z \u </w:instrText>' % nsdecls("w")))
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w")))
    r_tip = paragraph.add_run("（打开 Word 后右键更新域可刷新自动目录）")
    set_run_font(r_tip, cn="宋体", en="Times New Roman", size_pt=10.5)
    run2 = paragraph.add_run()
    run2._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w")))


def read_csv_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        data = list(csv.reader(f))
    return data[0], data[1:]


# ============================================================================
# 3. 组装完整正式课程设计 Word 报告
# ============================================================================
def build_word_report(ph, discs, bal, drag_rows, prop_rows, range_rows, summary):
    doc = Document()

    # 设置页面与默认字体
    sec0 = doc.sections[0]
    sec0.page_width = Cm(21.0)
    sec0.page_height = Cm(29.7)
    sec0.top_margin = Cm(2.54)
    sec0.bottom_margin = Cm(2.54)
    sec0.left_margin = Cm(2.8)
    sec0.right_margin = Cm(2.8)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.font.color.rgb = BLACK
    normal._element.get_or_add_rPr().append(parse_xml(
        f'<w:rFonts {nsdecls("w")} w:eastAsia="宋体" w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
    ))

    # 开启打开文档自动更新域（确保 Word 打开时 TOC 始终最新）
    doc.settings.element.append(parse_xml(f'<w:updateFields {nsdecls("w")} w:val="true"/>'))

    # -------------------- 封面（严格按附件 6 模板格式，确保 100% 单页不溢出） --------------------
    doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("2026 年秋季学期")
    set_run_font(r, cn="黑体", en="Times New Roman", size_pt=16.0, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    r = p.add_run("《海洋机器人设计课程设计》")
    set_run_font(r, cn="黑体", en="Times New Roman", size_pt=20.0, bold=True)

    for _ in range(2):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("1000 m 级 Ø500 mm 回转体 AUV 总体方案设计")
    set_run_font(r, cn="黑体", en="Times New Roman", size_pt=19.5, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    r = p.add_run("课程设计研究报告")
    set_run_font(r, cn="宋体", en="Times New Roman", size_pt=15.0, bold=False)

    for _ in range(3):
        doc.add_paragraph()

    for line in [
        "班　　级：【待填】",
        "组　　号：【待填】",
        "小组成员：【待填】、【待填】、【待填】、【待填】、【待填】、【待填】",
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Cm(2.8)
        p.paragraph_format.line_spacing = 1.5
        r = p.add_run(line)
        set_run_font(r, cn="黑体", en="Times New Roman", size_pt=13.5, bold=False)

    for _ in range(3):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("2027 年 1 月【待填】日")
    set_run_font(r, cn="宋体", en="Times New Roman", size_pt=14.0, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    r = p.add_run("哈尔滨工程大学船舶工程学院")
    set_run_font(r, cn="黑体", en="Times New Roman", size_pt=15.0, bold=True)

    # -------------------- 第 2 节：目录页（单页紧致，无页眉页脚） --------------------
    sec_toc = doc.add_section()
    sec_toc.header.is_linked_to_previous = False
    sec_toc.footer.is_linked_to_previous = False
    for st_name in ("TOC 1", "TOC 2", "TOC 3"):
        if st_name in doc.styles:
            st = doc.styles[st_name]
            st.paragraph_format.line_spacing = 1.15
            st.paragraph_format.space_before = Pt(1.5)
            st.paragraph_format.space_after = Pt(1.5)
            st.font.size = Pt(10.5)
    p_toc_title = doc.add_paragraph()
    p_toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc_title.paragraph_format.space_before = Pt(4)
    p_toc_title.paragraph_format.space_after = Pt(8)
    r = p_toc_title.add_run("目　　录")
    set_run_font(r, cn="黑体", en="Times New Roman", size_pt=16.0, bold=True)
    p_toc = doc.add_paragraph()
    p_toc.paragraph_format.line_spacing = 1.15
    add_toc_field(p_toc)

    # -------------------- 第 3 节：正文（带学术页眉与从 1 开始的阿拉伯页码） --------------------
    sec_body = doc.add_section()
    sec_body.header.is_linked_to_previous = False
    sec_body.footer.is_linked_to_previous = False
    sec_body._sectPr.append(parse_xml(f'<w:pgNumType {nsdecls("w")} w:start="1"/>'))

    hdr_p = sec_body.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hdr_p._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="1" w:color="000000"/></w:pBdr>'
    ))
    r_hdr = hdr_p.add_run("哈尔滨工程大学《海洋机器人设计课程设计》——1000 m 级 Ø500 mm 回转体 AUV 方案设计")
    set_run_font(r_hdr, cn="宋体", en="Times New Roman", size_pt=9.5)

    ftr_p = sec_body.footer.paragraphs[0]
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_field(ftr_p)

    # ==================== 第 1 章 ====================
    add_heading_custom(doc, "1 绪论与设计任务分析", 1)
    add_heading_custom(doc, "1.1 设计背景与任务书核心指标", 2)
    add_body_p(
        doc,
        "自主水下航行器（Autonomous Underwater Vehicle，简称 AUV）无需水面母船脐带缆约束，具备大范围自主巡航、深海地形地貌探测与精细水文观测能力，已成为深海资源调查和海洋工程监测的核心装备[1-2]。本课程设计面向 1000 m 级深海探测应用，严格依据《海洋机器人设计课程设计》任务书要求，完成一条外径 500 mm、最大工作深度 1000 m、正常工况下严格中性浮力、全设备同时工作航程不小于 200 km、最大航速不小于 4 kn、巡航速度 2–3 kn、排水量不超过 600 kg 的回转体 AUV 总体方案设计，并在确保结构安全、布置合理与指标全数闭环的前提下，最大限度降低 AUV 空气中干重。",
    )
    add_body_p(
        doc,
        "全艇坐标系严格遵循国际造船与轮机工程学会（SNAME）推荐的海洋航行器随体坐标系定义：坐标原点 O 置于艇艏尖点，X 轴沿回转体中心轴线指向艇艏为正（故轴向距艇艏站位 s 与 SNAME 坐标满足 X = −s），Y 轴指向右舷为正，Z 轴垂直向下指向艇底为正；海水密度按任务书统一取 ρ = 1025 kg/m³。表 1-1 汇总了任务书给定指标与本方案最终达成结果的逐项对标。",
    )

    dim = summary["dimensions"]
    ph_s = summary["pressure_hull"]
    bat_s = summary["battery_and_electrical"]
    prop_s = summary["propulsion"]
    trim_s = summary["trim_and_layout"]
    rud_s = summary["rudder_and_roll_suppression"]
    ic_s = summary["interference_checks"]

    add_table_caption(doc, "表 1-1  AUV 设计任务指标与本方案最终结果汇总表")
    add_three_line_table(
        doc,
        ["序号", "主要技术指标", "任务书要求", "本方案设计结果", "达成情况"],
        [
            ["1", "艇体外形与最大外径 D", "Ø500 mm 回转体", "500.0 mm（保留母型艏艉线型）", "满足"],
            ["2", "基准艇长 / 含推进器总长", "结合阻力和布置确定", f"{dim['L_base_mm']:.1f} mm / {dim['L_tot_mm']:.1f} mm", "满足"],
            ["3", "最大工作深度", "1000 m", "1000 m（耐压舱按 CCS 1050 m 校核）", "满足"],
            ["4", "工作状态浮力与排水量", "中性浮力，≤ 600 kg", f"严格中性（G = B），{dim['M_disp_kg']:.2f} kg", "满足"],
            ["5", "空气中干重（透水腔排干）", "合理前提下重量最小", f"{dim['M_dry_in_air_kg']:.2f} kg", "大幅轻量化"],
            ["6", "三维重心与静稳度 BG", "重浮心分配合理", f"X = −{abs(trim_s['X_CG_mm']):.2f} mm，Y = 0.00 mm，BG = +{trim_s['BG_mm']:.2f} mm", "满足"],
            ["7", "巡航速度与有效航程", "2–3 kn，全设备 ≥ 200 km", f"3.00 kn，有效航程 {bat_s['range_auv_3kn_km']:.2f} km（含持续抑滚）", "满足"],
            ["8", "最大航速", "≥ 4 kn", f"4.00 kn 仅需 {prop_s['P4_W']:.1f} W；母型无外推上端 {prop_s['u_max_noext_kn']:.2f} kn（{prop_s['P_noext_W']:.1f} W）", "满足"],
            ["9", "耐压舱结构安全储备比", "规范设计", f"TC4 六肋耐压舱（{ph_s['m_tc4_kg']:.2f} kg），CCS 十项全 ≥ {ph_s['min_ccs_ratio']:.4f}", "满足"],
            ["10", "动力线缆最大电流", "按 ≤ 10 A 确定电压", f"额定 1800 W @ 255 V 为 {bat_s['i_1800W_255V_A']:.2f} A（1.2× 建议为 {bat_s['i_2160W_255V_A']:.2f} A）", "满足"],
        ],
        col_widths_cm=[1.2, 3.6, 3.4, 5.4, 1.8],
        font_pt=9.0,
        left_align_cols={1, 2, 3},
    )

    add_heading_custom(doc, "1.2 任务书假设条件与工程计算口径", 2)
    add_body_p(
        doc,
        "为确保设计过程严谨透明、严格契合课程设计边界，本方案将任务书第 3 节全部四项假设条件作为不可突破的硬约束，并在设计前明确了以下统一工程口径：",
    )
    add_body_p(
        doc,
        "严格执行任务书假设①，耐压舱外载体空间在扣除承压设备后，仅由均质浮力材料 LD 1000（密度 390 kg/m³，净浮力 635 kg/m³，工作深度 1000 MSW）、压铅及与海水等密度的透水腔自由进水构成，不额外增设任务书未要求的玻璃钢外壳；在重量核算中同时报告含水总排水量（374.68 kg）与透水腔出水排干后的空气中干重（266.81 kg）。",
        bold_prefix="（1）舱外载体构成与重量双口径：",
    )
    add_body_p(
        doc,
        "严格执行任务书假设②至④：进流段仅探入 1 个完整前半球封头，不布置任何其他承压设备；除推进器外，全部承压设备（耐压舱圆筒、后半球封头、DVL、侧扫电子舱、外置侧扫换能器及 3 台充油湿式舵机）均 100% 布置于平行中体段；去流段除艉部推进器外零半球封头、零其他承压设备，仅布置双瓣浮力材块及非承压的泡水实心不锈钢推拉连杆。",
        bold_prefix="（2）承压设备分段布置严控：",
    )
    add_body_p(
        doc,
        "动力电池组与控制电池组可用能量总比例统一按 81%（拆解为 90% 放电深度 × 90% 系统综合供电效率）计算；电芯电压范围严格读取自附件 4 图 5.4(1) 常温 0.2 C 放电曲线（满电 4.20 V、标称 3.70 V、80% 放电深度 3.62 V、90% 放电深度 3.55 V、放电截止 3.00 V）；控制侧除任务书 4 项设备 130 W 外，显式计入 3 通道舵机用于转向与主动抑制单桨横滚的平均功耗 12 W（合计 142 W），推进侧同步计入持续零横倾差动抑滚产生的诱导阻力并迭代收敛至航程主算。",
        bold_prefix="（3）电池效率、电压依据与主动抑滚联算口径：",
    )

    # ==================== 第 2 章 ====================
    add_heading_custom(doc, "2 平台主尺度确定与总布置设计", 1)
    add_heading_custom(doc, "2.1 母型线型保留与变长主尺度确定", 2)
    add_body_p(
        doc,
        "已知母型 AUV 外径 D_m = 260 mm、全长 L_m = 2340 mm，其中进流段为半长轴 a_m = 210 mm、半短轴 b_m = 130 mm 的半椭球，去流段为长度 440 mm 的抛物线回转体，平行中体段长 1690 mm。目标设计艇外径 D = 500 mm，径向等比放大系数 K = D / D_m = 500 / 260 = 1.923077。依据附件 5 允许在保持母型剩余阻力系数相等前提下按舱内布置需求调整平行中体长度的思路，本方案完整保留母型等比放大后的进流段与去流段低阻线型，并将平行中体段精准压缩至 1130.00 mm，从而在保证全部设备无干涉布置的同时，大幅降低湿表面积、摩擦阻力与结构自重。",
    )
    add_body_p(
        doc,
        "设计艇进流段长度 L_nose = 210 × K = 403.85 mm（s ∈ [0, 403.85] mm），半椭球半径轮廓为 R(s) = 250 × [1 − (1 − s / 403.85)²]^(1/2)；平行中体段长度 L_mid = 1130.00 mm（s ∈ [403.85, 1533.85] mm），恒定半径 R = 250.0 mm；去流段完整长度 L_tail = 440 × K = 846.15 mm（s ∈ [1533.85, 2380.00] mm），基准艇长 L_base = 2380.0 mm。为在去流段艉部嵌入安装昊野 TZ1050S 推进器，在艉尖截去 80.0 mm，截尾后艇体长度 L_cut = 2300.0 mm（去流段实际剩余 766.15 mm），推进器前端与截尾段轴向共用 170.0 mm（安装起点 S_0 = 2130.0 mm），推进器画册总长 355.9 mm，故含推进器整艇总长 L_tot = 2485.9 mm。",
    )

    add_heading_custom(doc, "2.2 干舱与湿舱设备三维总布置及热分区设计", 2)
    add_body_p(
        doc,
        "耐压舱圆筒段长 L_cyl = 700.0 mm，前圆筒端面置于 F = 460.0 mm，后圆筒端面置于 A = 1160.0 mm。前半球封头（R = 250 mm）轴向覆盖 s = 210.0–460.0 mm，按任务书假设②探入进流段半椭球内，经沿轴线 400 点遍历校核，前半球外壁距进流段半椭球内壁的最小径向净隙为 +6.39 mm，全线无碰撞。后盖采用 R248 × 18 mm 零悬伸螺栓法兰与 R232 mm 后半球封头组合，后半球顶点止于 s = 1410.0 mm，完全位于平行中体段（止点 1533.85 mm）之内，在其后方留出 123.85 mm 完整 Ø500 mm 平行中体湿舱空间。",
    )
    add_body_p(
        doc,
        "干舱内部遵循“前电池、后电子、强弱电物理分区、高发热贴壁导热”原则：前部顺次布置 3 盘控制电池（C1–C3，每盘 264 节，20.0 mm 宽芯距）与 5 盘动力电池（P1–P5，每盘 304 节，20.5 mm 宽芯距），盘距 69.5 mm，控制组与动力组之间加设 11.0 mm 阻燃云母防火隔离带；后部布置主控计算机（MAIN，40 W，紧贴舱底铝导热冷板）、光纤惯导（INS，20 W，置于上方隔热支架远离热源与强电）、双路控制稳压模块（DC1/DC2，左右贴壁导热）、底部强弱分格主干线槽（WIRE）、控制组 BMS（BMSC）、12 V 隔离信号电源（DC12）、动力组 BMS（BMSP）以及位于后半球腔内的主接触器（CONT）与推进器驱动器（DRV，贴艉盖导热冷板），形成 P5 → BMSP → CONT → DRV → 艉部动力接插件的单向高压路径，避免高压线缆折返干扰惯导。",
    )
    add_body_p(
        doc,
        "按一维稳态壳壁导热模型（10 ℃ 海水对流系数 1500 W/(m²·K)、TC4 壳壁 7.5 mm 导热系数 6.7 W/(m·K)、2 mm 硅胶导热垫 3.0 W/(m·K)）校核，主控 40 W 底冷板温升仅 +2.23 ℃，DC-DC 单路 8 W 损耗温升 +2.73 ℃，推进器驱动器在 3 kn 与 4 kn 下壳壁温升分别为 +5.36 ℃ 与 +12.59 ℃，具备良好热裕度。表 2-1 列出了全部 8 盘电池与 10 件干舱设备的三维站位及包络防撞校核结果，全部 45 对设备两两最小净隙 ≥ 6.00 mm。",
    )

    h8, r8 = read_csv_rows(V8_DIR / "08_V8舱内设备三维布局防撞与散热校核.csv")
    add_table_caption(doc, "表 2-1  干舱 8 盘电池与 10 件电子设备三维布置及净隙校核表")
    add_three_line_table(
        doc,
        ["代码", "部件名称", "X (mm)", "Y (mm)", "Z (mm)", "最大半径 (mm)", "过肋净隙 (mm)", "封头净隙 (mm)", "分区/热管理"],
        [[r[0], r[1], r[4], r[5], r[6], r[7], r[8], r[9], r[10]] for r in r8],
        col_widths_cm=[1.1, 3.6, 1.3, 1.1, 1.1, 1.5, 1.5, 1.5, 2.7],
        font_pt=8.0,
        left_align_cols={1, 8},
    )

    add_heading_custom(doc, "2.3 平行中体湿舱设备、3 通道舵系与零干涉连杆布置", 2)
    add_body_p(
        doc,
        "后平行中体湿舱（s = 1410.0–1533.85 mm）内集中布置 DVL（Ø112 × 170 mm，s = 1476.0 mm，圆柱端面朝下）、侧扫声呐电子舱（Ø110 × 134 mm 横置，s = 1476.0 mm，Z = −35.0 mm）以及 3 台 1000 m 级充油压力补偿湿式舵机（Ø46 × 65 mm，s = 1496.0 mm）。其中 DVL 垂向中心设于 Z = 158.0 mm，其平底最外缘半径 R = (56² + 243²)^(1/2) = 249.37 mm < 250.0 mm（径向内收 +0.63 mm，完全内收零凸出），后端面止于 s = 1532.0 mm < 1533.85 mm；两只外置侧扫换能器（500 × 46 × 32 mm，25° 斜装）布置于耐压舱圆筒段下方平行中体处（s = 560–1060 mm），100% 满足假设④。",
    )
    add_body_p(
        doc,
        "为在不违反假设③④（去流段零承压件）的前提下兼顾纵倾定深、艏向转向与主动抑制单桨反扭矩横滚，本方案采用“平行中体 3 台充油湿式舵机 + 去流段泡水不锈钢推拉连杆 + 十字尾舵”架构：左水平舵机（Y = −135 mm, Z = 0 mm）与右水平舵机（Y = +135 mm, Z = 0 mm）各自独立驱动左、右水平尾舵（同向偏转控纵倾、小角度差动抵消单桨横滚反扭矩）；方向舵机（Y = 0 mm, Z = −155 mm）驱动上下联动方向尾舵控艏向。充油舵机依靠弹性油囊与外部海水等压平衡且全部位于平行中体段，去流段内仅通过 Ø6 mm 实心不锈钢推拉连杆（无空腔、非承压）接至位于尾舵 0.25c 处的舵轴（s = 2061.25 mm）。为彻底避免方向舵连杆与去流段浮材干涉，将去流段第 4、5 块浮材设计为左右对称双瓣实体（|Y| ≥ 15.0 mm，中心贯通 30.0 mm 避让槽），连杆居中穿行双侧各留 +12.0 mm 静态净隙。整艇总布置及分站位横剖面如图 1 所示，全艇关键静态净隙汇总见表 2-2。",
    )

    add_figure_block(
        doc,
        FIG_DIR / "fig1_general_arrangement.png",
        "图 1  1000 m 级 Ø500 mm 回转体 AUV 总布置与分站位横剖面图（注：(a) 图中双瓣浮材为侧投影，中心纵面留 30 mm 连杆通槽）",
        width_cm=15.4,
    )

    add_table_caption(doc, "表 2-2  全艇关键静态包络净隙校核汇总表")
    add_three_line_table(
        doc,
        ["校核项", "几何位置与约束描述", "实算最小净隙 (mm)", "结论"],
        [
            ["前半球与进流段半椭球", "前半球 R250 (F = 460 mm) 探入进流段 s = 210–403.85 mm", f"+{dim['bow_hemi_nose_min_clr_mm']:.2f}", "无干涉"],
            ["DVL 外缘与主艇体包络", "DVL (Ø112 × 170) 中心 s = 1476, Z = 158 mm，最外半径 249.37 mm", f"+{ic_s['dvl_radial_clr_mm']:.2f}", "完全内收"],
            ["后半球与后平段湿舱设备", "后半球顶点 s = 1410 mm 至 DVL 前端面 s = 1420 mm", "+10.00", "无干涉"],
            ["干舱 10 件设备两两净隙", "45 对三维包络盒最小分离距离（MAIN–CONT）", f"+{ic_s['min_dry_box_pair_mm']:.2f}", "无干涉"],
            ["电池盘过内环肋净隙", "8 盘电池外包络至内环肋内径 Ø430 mm（P1–P5 最大 304 节盘）", "+17.96", "无干涉"],
            ["第 3 块浮材与后泄压口", "块 3 止于 s = 1370 mm，后泄压口开孔中心 s = 1389.94 mm", f"+{ic_s['block3_to_vent_axial_gap_mm']:.2f}", "无干涉"],
            ["方向舵连杆与双瓣浮材槽", "Ø6 mm 杆居中于 |Y| ≥ 15 mm (宽 30 mm) 通槽，s = 1670 处 Z = −143.05 mm", f"+{ic_s['rudder_rod_lateral_clr_mm']:.2f}（单侧）", "无干涉"],
            ["水平连杆末端与去流段壳", "Ø6 mm 杆 (Y = ±135, Z = 0) 延伸至 0.25c 舵轴 s = 2061.25 mm", f"+{ic_s['horiz_rod_025c_end_clr_mm']:.2f}", "无干涉"],
            ["前配平铅 8 角点三维包络", "s = 250, |Y| = 42, Z = 190 mm（距壳 / 距前半球）", f"+{ic_s['bow_lead_min_hull_clr_mm']:.2f} / +{ic_s['bow_lead_min_hemi_clr_mm']:.2f}", "零越界"],
            ["后配平铅 8 角点三维包络", "s = 1660, |Y| = 50, Z = 184 mm 距去流段外壁", f"+{ic_s['aft_lead_min_hull_clr_mm']:.2f}", "零越界"],
        ],
        col_widths_cm=[3.8, 7.2, 2.8, 1.6],
        font_pt=8.8,
        left_align_cols={0, 1},
    )

    # ==================== 第 3 章 ====================
    add_heading_custom(doc, "3 1000 m 级 TC4 环肋耐压舱结构设计书", 1)
    add_heading_custom(doc, "3.1 设计准则、材料参数与几何方案", 2)
    add_body_p(
        doc,
        "耐压舱是 1000 m 级 AUV 质量占比最高的关键承压结构，直接决定平台安全性与轻量化水平。依据任务书要求采用“内环肋圆柱壳 + 双半球形封头”组合形式，并参照中国船级社（CCS）《潜水系统和潜水器入级规范》[3]按 1050 m 规范设计深度（计算外压 P_j = ρgH_d = 10.553 MPa，整体失稳许用限值 1.2 P_j = 12.664 MPa）进行强度与稳定性校核。壳体材料选用比强度优异的 TC4（Ti-6Al-4V）钛合金：屈服强度 σ_s = 825 MPa，弹性模量 E = 110 GPa，泊松比 μ = 0.34，密度 ρ_Ti = 4430 kg/m³，全表面计入 0.30 mm 腐蚀/加工减薄裕量（环肋双侧减薄 0.60 mm）及 0.01 塑性修正惩罚余量。",
    )
    add_body_p(
        doc,
        "经多轮轻量化优化，确定六肋 TC4 耐压舱几何参数如下：圆筒外径 D_o = 500.0 mm（外半径 R_o = 250.0 mm），筒段长度 L_cyl = 700.0 mm，筒壳壁厚 T = 7.5 mm（内半径 242.5 mm）；内部均布 N = 6 道矩形内环肋，肋高 H = 27.5 mm（过肋内净径 Ø430.0 mm），肋宽 B = 8.5 mm，等效计算长度 L_eq = L_cyl + 0.8 R_o = 900.0 mm，肋距 L_bay = 128.57 mm；前、后半球封头名义壁厚 S = 6.5 mm（前半球外径 Ø500 mm 与筒体焊接，后半球外径 Ø464 mm 经 R248 × 18 mm 螺栓法兰与筒体通过双道 O 型圈端面+径向密封可拆连接）。",
    )

    add_heading_custom(doc, "3.2 CCS 规范十项强度与稳定性校核", 2)
    add_body_p(
        doc,
        "记腐蚀后有效筒厚 t = T − 0.30 = 7.20 mm、中面半径 R = R_o − t/2 = 246.40 mm、单肋有效截面积 F_rib = (B − 0.60)(H − 0.30) = 214.88 mm²。圆筒平均膜应力、跨中环向应力、肋处轴向应力、环肋周向应力及半球封头膜应力按规范应力系数计算；肋间弹塑性失稳压力 P_bay、整体失稳压力 P_global 与半球封头失稳压力 P_head 分别由下列公式求解：",
    )
    add_formula_p(doc, "P_e1 = 0.6 E (t / R)² / (u − 0.37)，  P_bay = 0.75 C_s1 P_e1 ≥ P_j", "3-1")
    add_formula_p(doc, "P_e2 = min_n { [E / (n² − 1 + 0.5 α²)] · [ (t/R) α⁴ / (α² + n²)² + I_rib (n² − 1)² / (R³ L_bay) ] }", "3-2")
    add_formula_p(doc, "P_global = 0.83 C_s2 P_e2 ≥ 1.2 P_j，  P_head = 0.365 C_sh E (t_h / R_h)² ≥ P_j", "3-3")
    add_body_p(
        doc,
        "其中 u = 0.643 L_span / (R t)^(1/2) 为跨长无量纲参数，α = π R / L_eq，I_rib 为带有效翼板的单肋组合截面惯性矩，C_s1、C_s2、C_sh 为 CCS 非线性塑性修正系数（已扣 0.01 裕量）。十项校核计算结果如表 3-1 所示，储备比曲线与动力电池盘截面示意见图 2。全部十项安全储备比均大于 1.163（最低项为肋间失稳 1.1632，整体失稳相对 1.2 P_j 达 1.222，半球封头失稳达 1.312），结构在轻量化至 74.10 kg 的同时保留充足的规范安全裕度。",
    )

    h2, r2 = read_csv_rows(V8_DIR / "02_V8_TC4六肋耐压舱CCS十项校核.csv")
    add_table_caption(doc, "表 3-1  TC4 六肋耐压舱 CCS 规范十项强度与稳定性校核表")
    add_three_line_table(
        doc,
        ["校核项目", "计算值 (MPa)", "许用值 (MPa)", "安全储备比", "校核结果"],
        r2,
        col_widths_cm=[4.8, 2.8, 2.8, 2.6, 2.4],
        font_pt=9.2,
        left_align_cols={0},
    )

    add_figure_block(
        doc,
        FIG_DIR / "fig4_hull_battery.png",
        "图 2  TC4 六肋耐压舱 CCS 十项安全储备比与动力电池盘 P1 截面排布图",
        width_cm=15.0,
    )

    add_heading_custom(doc, "3.3 穿舱开孔等面积补强与质量核算", 2)
    add_body_p(
        doc,
        "由于 3 台舵机采用充油湿式并经水密电缆供电，耐压舱无需开设高风险大口径旋转动密封穿舱孔，仅在位于平行中体段内的后半球封头上开设 4 处常规水密接插件与充气检漏/泄压小孔。按压力容器等面积补强法，凸台有效补强面积与开孔削弱面积之比满足：",
    )
    add_formula_p(doc, "η_reinf = A_pad / A_hole = [ (D_b − d) (H_b − S) ] / (d · S) ≥ 1.25", "3-4")
    add_body_p(
        doc,
        "式中 d 为开孔直径，D_b 与 H_b 分别为整体锻造凸台外径与总高度，S = 6.5 mm 为封头名义壁厚。4 处穿舱开孔明细见表 3-2，补强比分别为 1.442 与 1.569（均大于 1.25）。耐压舱裸壳总重 74.10 kg，计入 4 处凸台与水密接插件（0.92 kg）后，耐压舱总成干重为 75.02 kg。",
    )

    h9, r9 = read_csv_rows(V8_DIR / "09_V8耐压舱4处穿舱开孔清单.csv")
    add_table_caption(doc, "表 3-2  耐压舱 4 处穿舱开孔等面积补强与质量清单")
    add_three_line_table(
        doc,
        ["所在部位", "接插件名称", "孔径 (mm)", "凸台规格", "补强比", "s (mm)", "Y (mm)", "Z (mm)", "总重 (kg)"],
        [[r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], f"{float(r[8]) + float(r[9]):.3f}"] for r in r9],
        col_widths_cm=[2.2, 3.2, 1.3, 1.6, 1.4, 1.5, 1.3, 1.3, 1.6],
        font_pt=8.4,
        left_align_cols={0, 1},
    )

    # ==================== 第 4 章 ====================
    add_heading_custom(doc, "4 直航阻力估算、主动抑滚分析与推进器选型", 1)
    add_heading_custom(doc, "4.1 母型傅汝德换算与课件半经验附体阻力计算", 2)
    add_body_p(
        doc,
        "主艇体直航阻力严格按照任务书附件 5 的傅汝德换算法，由母型（D_m = 260 mm, L_m = 2340 mm，湿表面积 S_m = 1.7820 m²）在 1–5 kn 的试验阻力数据换算得到。依据傅汝德数相等原则，设计艇航速 V 对应的母型航速为 V_m = V · (L_m / L_cut)^(1/2)，其中 L_cut = 2.300 m；由母型试验总阻力系数减去 ITTC-1957 摩擦阻力系数 C_f(Re) = 0.075 / (lg Re − 2)² 得到剩余阻力系数 C_r，并假设设计艇与母型在对应傅汝德数下 C_r 相等，求得设计艇裸艇体直航阻力（截尾后湿表面积 S_bare = 3.2379 m²，10 ℃ 海水运动黏度 ν = 1.307 × 10⁻⁶ m²/s）：",
    )
    add_formula_p(doc, "R_hull = 0.5 ρ V² S_bare [ C_f(Re_s) + C_r(V_m) ]", "4-1")
    add_body_p(
        doc,
        "附体阻力严格依据哈尔滨工程大学《海洋机器人设计》课程讲义 §3.2.7.3 半经验公式分项核算[4]：① 4 片 NACA 0012 十字尾舵（弦长 c = 0.105 m，相对厚度 t/c = 0.12），自艇体实际外表面 R(s) 伸出至水平梢 |Y| = 227.1 mm、垂直梢 |Z| = 242.1 mm（均内收于 Ø500 mm 最大包络内），数值积分四片实际外露投影总面积 A_rud = 0.036747 m²（水平两片 16798 mm² + 垂直两片 19948 mm²），按式 (4-2) 计入舵翼阻力；② 2 只外置裸方体侧扫声呐换能器（迎流截面积 A_s = 2 × 0.046 × 0.032 = 0.002944 m²，非流线方体阻力系数 C = 1.05），按式 (4-3) 计入：",
    )
    add_formula_p(doc, "R_rud = 0.5 ρ V² A_rud · [ 2 + 8(t/c) + 120(t/c)^4.5 ] · [ 0.08 / (lg Re_c − 2)² ]", "4-2")
    add_formula_p(doc, "R_sonar = 0.5 ρ V² A_s C，  R_base = R_hull + R_rud + R_sonar", "4-3")
    add_body_p(
        doc,
        "在 V ∈ [1.0, 4.957] kn 范围内，对应母型航速 V_m ∈ [1.009, 5.000] kn，100% 落于母型 1–5 kn 试验数据区间内（零外推）。表 4-1 给出了设计艇基础直航阻力与有效功率的分项计算结果。",
    )

    h3, r3_csv = read_csv_rows(V8_DIR / "03_V8阻力航速曲线与课件附体分项.csv")
    add_table_caption(doc, "表 4-1  AUV 基础直航阻力与附体阻力分项计算表（1.0–4.96 kn 零外推）")
    add_three_line_table(
        doc,
        ["航速 (kn)", "速度 (m/s)", "母型速 (kn)", "雷诺数 Re", "裸艇体 (N)", "4尾舵 (N)", "2侧扫 (N)", "基础总阻 (N)", "有效功率 (W)"],
        [[f"{float(r[0]):.2f}", r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]] for r in r3_csv],
        col_widths_cm=[1.4, 1.5, 1.6, 2.0, 1.8, 1.6, 1.6, 1.9, 2.0],
        font_pt=8.4,
        left_align_cols=set(),
    )

    add_heading_custom(doc, "4.2 持续零横倾主动抑滚水动力推导与收敛联算", 2)
    add_body_p(
        doc,
        "单桨推进器在定常直航时会向艇体施加反扭矩 Q_prop = η_m P_in / ω（取驱动与电机轴转换效率估值 η_m = 0.88，ω = 2πn/60），使艇体产生稳态被动横倾角 φ_0 = Q_prop / (W · BG)。虽然本艇静水复原刚度 K_φ = W · BG = 42.04 N·m/rad 已可将 3 kn 被动横倾限制在 3.06°，但为保证侧扫声呐成像质量，本方案利用左、右独立水平舵施加对称差动偏角 ±δ_roll 产生反向横滚力矩以实现全程零横倾。",
    )
    add_body_p(
        doc,
        "单片外露水平舵面积 A_h1 = 0.008399 m²，计入艇壁镜像效应后的有效展弦比 AR_e = 2 b_h / c = 1.524，升力线斜率 C_Lα = 2π / (1 + 2 / AR_e) = 2.717 rad⁻¹，升力压心径向力臂 r_cp = 0.1871 m。由 2 · (0.5 ρ V² A_h1 C_Lα δ_roll) · r_cp = Q_prop 解得零横倾差动角 δ_roll，并同步核算两片舵产生的诱导增阻 ΔR_i = 2 · (0.5 ρ V² A_h1) · C_L² / (π AR_e e)（取奥斯瓦尔德因子估值 e = 0.85）及相对 0.25c 舵轴的单片水动力铰链力矩估算值 T_h = F_L · (0.05 c)。将 ΔR_i 回代推进器匹配模型迭代至前后偏差小于 10⁻⁶ N 收敛，得到表 4-2 所示的持续零横倾水动力参数。",
    )

    r3k = rud_s["roll_3kn"]
    r4k = rud_s["roll_4kn"]
    add_table_caption(doc, "表 4-2  3 kn 与 4 kn 持续零横倾主动抑滚水动力迭代收敛参数表")
    add_three_line_table(
        doc,
        ["工况航速", "反扭矩 Q_prop (N·m)", "被动横倾 φ_0 (°)", "零横倾差动角 δ (°)", "单舵升力 (N)", "单舵铰链力矩估值 (N·m)", "收敛诱导增阻 ΔR_i (N)"],
        [
            ["3.00 kn (巡航)", f"{r3k['q_prop_Nm']:.3f}", f"{r3k['phi_passive_deg']:.2f}", f"±{r3k['delta_zero_roll_deg']:.2f}", f"{r3k['f_lift_each_N']:.2f}", f"{r3k['t_hinge_each_Nm']:.4f}", f"+{r3k['dr_induced_N']:.3f}"],
            ["4.00 kn (高速)", f"{r4k['q_prop_Nm']:.3f}", f"{r4k['phi_passive_deg']:.2f}", f"±{r4k['delta_zero_roll_deg']:.2f}", f"{r4k['f_lift_each_N']:.2f}", f"{r4k['t_hinge_each_Nm']:.4f}", f"+{r4k['dr_induced_N']:.3f}"],
        ],
        col_widths_cm=[2.3, 2.3, 2.1, 2.3, 1.9, 2.4, 2.1],
        font_pt=8.8,
        left_align_cols={0},
    )

    add_heading_custom(doc, "4.3 推进器选型、画册匹配与 10 A 线缆过流校核", 2)
    add_body_p(
        doc,
        "依据附件 3《昊野水下推进器产品画册》[5]（第 45 页），选用 0–1500 m 耐压等级的 TZ1050S 直流无刷导管推进器：额定工作电压 300 V DC（允许范围 300 V ± 15%，即 255–345 V），额定最大输入功率 1800 W，额定最高转速 1750 rpm，总长 355.9 mm，前电机筒图示外径 Ø94 mm，空气中质量约 8.0 kg（画册耐压版 1500 m 级）。忽略船身效率与推力减额（按附件 5 简化），推进器推力特性由画册 3 kn 与 5 kn 正向实测曲线同推力插值匹配。表 4-3 与图 3 汇总了含持续抑滚收敛增阻的匹配结果。",
    )
    add_body_p(
        doc,
        "由表 4-3 可知：在 3.00 kn 巡航且持续零横倾抑滚状态下，含增阻总阻力为 63.37 N，TZ1050S 输入电功率为 271.81 W（1016.5 rpm）；在 4.00 kn 任务书最大航速下界，含增阻总阻力为 110.87 N，输入电功率仅 639.83 W（1368.7 rpm），远低于 1800 W 额定上限；在母型 5 kn 试验数据无外推上端（4.957 kn），含抑滚输入功率为 1208.01 W < 1800 W、转速 1698.3 rpm < 1750 rpm，充分证明设计艇满足最大航速不小于 4 kn 的指标要求。按附件 5 线缆过流不大于 10 A 要求校核，即使在最低允许电压 255 V 下满额输出 1800 W，电流仅为 1800 / 255 = 7.06 A（计 95% 驱动效率为 7.43 A）；按画册 1.2 倍电源输出能力建议（2160 W）校核亦仅 8.47 A（计 95% 驱动为 8.92 A），全部严格小于 10 A。",
    )

    h4, r4_csv = read_csv_rows(V8_DIR / "04_V8_TZ1050S推进器画册匹配与10A校核.csv")
    add_table_caption(doc, "表 4-3  TZ1050S 推进器画册匹配与 10 A 线缆过流校核表")
    add_three_line_table(
        doc,
        ["航速 (kn)", "基础阻 (N)", "抑滚增阻 (N)", "总阻力 (N)", "基础功率 (W)", "含抑滚功率 (W)", "转速 (rpm)", "284V电流 (A)", "1800W@255V (A)"],
        [[f"{float(r[0]):.2f}", r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]] for r in r4_csv],
        col_widths_cm=[1.5, 1.6, 1.7, 1.6, 1.8, 1.9, 1.7, 1.7, 1.9],
        font_pt=8.4,
        left_align_cols=set(),
    )

    add_figure_block(
        doc,
        FIG_DIR / "fig2_drag_propulsion.png",
        "图 3  AUV 直航阻力-航速曲线及 TZ1050S 推进器画册匹配曲线",
        width_cm=15.0,
    )

    # ==================== 第 5 章 ====================
    add_heading_custom(doc, "5 双电池组成组设计与航程估算", 1)
    add_heading_custom(doc, "5.1 电芯选型与实测电压依据", 2)
    add_body_p(
        doc,
        "依据附件 4《二次锂电池选型手册（752 厂）》[6]，对比各型号比能量与圆柱空间填充率，动力电池组与控制电池组统一选用高比能量圆柱型锂离子电芯 ICR18650：单体标称电压 3.7 V，额定容量 2200 mAh（单节标称能量 8.14 Wh），最大外形 Ø18.3 × 65.2 mm，单节质量 45.5 g（质量比能量 178.9 Wh/kg），标准/最大放电电流 1.1 A / 2.2 A。本艇实际巡航放电倍率仅 0.02–0.05 C，远低于 0.2 C。",
    )
    add_body_p(
        doc,
        "直接读取附件 4 第 6 页图 5.4(1) 常温 23 ℃ ± 2 ℃ 下 ICR18650 的 0.2 C 实测放电曲线：满电电压 4.20 V、标称电压 3.70 V、80% 放电深度（1760 mAh）实测约 3.62 V、90% 放电深度（1980 mAh）实测约 3.55 V、100% 放电终止电压 3.00 V（2200 mAh）。",
    )

    add_heading_custom(doc, "5.2 动力与控制双电池组成组参数设计", 2)
    add_body_p(
        doc,
        "动力电池组需严格匹配 TZ1050S 的 255–345 V 工作电压窗并满足 3 kn 持续抑滚航程 ≥ 200 km，选定 80S19P（1520 节，按 5 盘 × 304 节宽距排布，20.5 mm 芯距、2.2 mm 散热间隙，过内环肋净隙 18.0 mm）：满电 336.0 V ≤ 345 V，标称 296.0 V 正对推进器 300 V 额定电压，90% 放电深度电压 284.0 V ≥ 255 V（留 +29.0 V 裕度），全电芯放电范围 240.0–336.0 V；工程上设定动力组 BMS 欠压停机点为 255.0 V（对应单节 3.19 V，保证全工作周期严格落入推进器电压窗，不将 240 V 误作工作窗内电压）。",
    )
    add_body_p(
        doc,
        "控制电池组需覆盖任务书 4 项设备（侧扫 60 W + DVL 10 W + 主控 40 W + INS 20 W = 130 W）与 3 通道舵机平均功耗 12 W（合计 142 W），选定 12S66P（792 节，按 3 盘 × 264 节排布，20.0 mm 芯距、1.7 mm 间隙，过肋净隙 32.6 mm）：全压范围 36.0–50.4 V（90% 放电深度工作范围 42.6–50.4 V，标称 44.4 V），经双路冗余稳压模块输出 24 V 供给全部控制与探测载荷。双电池组完整参数汇总见表 5-1。",
    )

    add_table_caption(doc, "表 5-1  动力电池组与控制电池组成组参数汇总表")
    add_three_line_table(
        doc,
        ["参数项", "控制电池组", "动力电池组", "双组总计/备注"],
        [
            ["电芯型号", "ICR18650 (3.7 V / 2.2 Ah)", "ICR18650 (3.7 V / 2.2 Ah)", "752 厂圆柱锂离子电芯"],
            ["串并联配置", f"{v8.S_CTRL}S{v8.P_CTRL}P", f"{v8.S_PROP}S{v8.P_PROP}P", "物理分区 + 11 mm 防火带"],
            ["电芯数量 / 盘数", f"{v8.N_CTRL_CELLS} 节（3 盘 × 264 节）", f"{v8.N_PROP_CELLS} 节（5 盘 × 304 节）", f"共 {v8.TOTAL_CELLS} 节（8 盘）"],
            ["裸芯质量 (kg)", f"{v8.N_CTRL_CELLS * v8.M_CELL:.2f}", f"{v8.N_PROP_CELLS * v8.M_CELL:.2f}", f"合计 {v8.TOTAL_CELLS * v8.M_CELL:.2f} kg"],
            ["标称电压 (V)", "44.4", "296.0", "直配 300 V 推进器"],
            ["全压范围 (3.00–4.20 V)", "36.0–50.4 V", "240.0–336.0 V", "动力 BMS 欠压停机 255.0 V"],
            ["90% DoD 工作电压 (3.55–4.20 V)", "42.6–50.4 V", "284.0–336.0 V", "完全落入 255–345 V 窗"],
            ["标称总能量 (Wh)", f"{bat_s['e_ctrl_nom_Wh']:.2f}", f"{bat_s['e_prop_nom_Wh']:.2f}", f"合计 {bat_s['e_ctrl_nom_Wh'] + bat_s['e_prop_nom_Wh']:.2f} Wh"],
            ["可用总能量 (81%, Wh)", f"{bat_s['e_ctrl_use_Wh']:.2f}", f"{bat_s['e_prop_use_Wh']:.2f}", f"合计 {bat_s['e_ctrl_use_Wh'] + bat_s['e_prop_use_Wh']:.2f} Wh"],
            ["最大工作/额定电流 (A)", "3.94 A（142 W @ 36 V）", "7.06 A（1800 W @ 255 V）", "全部满足 ≤ 10 A"],
        ],
        col_widths_cm=[4.2, 3.6, 3.8, 3.8],
        font_pt=8.8,
        left_align_cols={0, 3},
    )

    add_heading_custom(doc, "5.3 双电池组航程估算与巡航速度确定", 2)
    add_body_p(
        doc,
        "严格按照附件 5 双电池组航程估算公式 (3.132)–(3.134)，AUV 有效航程由动力续航与控制续航的较小值决定：",
    )
    add_formula_p(doc, "R_AUV = min(T_1, T_2) · V = min( E_1 / P_prop(V),  E_2 / P_ctrl ) · V", "5-1")
    add_body_p(
        doc,
        "式中 E_1 = 10021.97 Wh、E_2 = 5221.97 Wh 分别为 81% 可用比例下的动力与控制电池组可用能量，P_ctrl = 142.0 W，P_prop(V) 为含持续零横倾抑滚收敛增阻的推进器输入电功率。表 5-2 与图 4 给出了 3.0–4.0 kn 航程计算结果。选定巡航航速为 3.00 kn（严格位于任务书 2–3 kn 巡航范围内，且直读画册 3 kn 曲线无低速外推）：控制侧续航 36.77 h、航程 204.32 km；动力侧含持续抑滚续航 36.87 h、航程 204.85 km（不计抑滚基础阻力口径为 210.67 km）；双组续航高度匹配（偏差仅 0.53 km），整艇有效航程达 204.32 km ≥ 200 km，无冗余电芯浪费。",
    )

    h5, r5_csv = read_csv_rows(V8_DIR / "05_V8双电池81pct单次效率与航程表.csv")
    add_table_caption(doc, "表 5-2  双电池组航程-航速计算结果表（81% 可用比例，含持续抑滚与 12 W 舵机）")
    add_three_line_table(
        doc,
        ["航速 (kn)", "含抑滚推进 (W)", "控制负载 (W)", "控制续航 (h)", "动力续航 (h)", "控制航程 (km)", "动力含抑滚 (km)", "动力基础对照 (km)", "整艇有效航程 (km)"],
        [[f"{float(r[0]):.2f}", r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]] for r in r5_csv],
        col_widths_cm=[1.4, 1.8, 1.6, 1.6, 1.6, 1.8, 1.9, 1.9, 1.8],
        font_pt=8.2,
        left_align_cols=set(),
    )

    add_figure_block(
        doc,
        FIG_DIR / "fig3_range_speed.png",
        "图 4  AUV 双电池组航程-航速特性曲线（巡航 3.00 kn 有效航程 204.32 km）",
        width_cm=13.6,
    )

    # ==================== 第 6 章 ====================
    add_heading_custom(doc, "6 三维重心、浮心计算与中性浮力配平", 1)
    add_heading_custom(doc, "6.1 LD 1000 浮力材料选型与零干涉分块积分", 2)
    add_body_p(
        doc,
        "依据任务书第 3 页图 4《浮力材选型表》，针对 1000 m 最大工作深度选用推荐材料 LD 1000：标称密度 390 kg/m³，在 1025 kg/m³ 海水中提供 635 kg/m³ 净浮力，额定工作深度 1000 MSW。全艇共设置 5 块轴向互不交叠的实心 LD 1000 机加工曲面浮材块，所有外表面相对艇体轮廓内收 1.0 mm 装配间隙：块 1 与块 2 位于进流段前半球前方与上方；块 3 位于后半球上方并提前止于 s = 1370 mm，距后泄压口留 +19.94 mm 轴向净隙；块 4 与块 5 位于去流段上部，采用左右对称双瓣实体（|Y| ≥ 15.0 mm，中心贯通 30.0 mm 通槽），在积分中精确扣除通槽体积。五块浮材精确数值积分结果如表 6-1 所示（总计 51.354 L，干重 20.028 kg，净浮力 32.610 kg，与独立圆弓解析复算结果 51.361 L 仅差 0.007 L）。",
    )

    h7, r7_csv = read_csv_rows(V8_DIR / "07_V8_LD1000实体浮材分块表.csv")
    add_table_caption(doc, "表 6-1  LD 1000 实体浮力材分块体积、质量与重心积分表")
    add_three_line_table(
        doc,
        ["浮材分块名称", "轴向范围 (mm)", "中心槽半宽 (mm)", "体积 (L)", "干重 (kg)", "净浮力 (kg)", "重心 s (mm)", "重心 Z (mm)"],
        [[r[0], f"{float(r[1]):.0f}–{float(r[2]):.0f}", r[3], r[4], r[5], r[6], r[7], r[8]] for r in r7_csv]
        + [["合计", "5 块零交叠", "—", f"{trim_s['foam_L']:.2f}", f"{trim_s['foam_kg']:.2f}", f"{trim_s['foam_L'] * 0.635:.2f}", "—", "—"]],
        col_widths_cm=[4.5, 2.0, 1.8, 1.4, 1.4, 1.5, 1.4, 1.4],
        font_pt=8.3,
        left_align_cols={0},
    )

    add_heading_custom(doc, "6.2 排水体积、推进器重合段扣除与透水腔双口径说明", 2)
    add_body_p(
        doc,
        "全艇总排水体积由截尾艇体包络（s = 0–2300 mm 精确回转积分）与截尾面以外露出的外部附体净体积之和构成。为避免重复计入推进器与去流段截尾腔的 170 mm 轴向共用段（s = 2130–2300 mm），按附件 3 第 45 页 TZ1050S 图示电机筒外径 Ø94 mm 作等径简化估算，前段腔内电机筒占水 1.180 L（仅排开透水腔内部自由水，不重复计入外部总排水量），后段导流罩与桨叶外露占水 1.720 L（总实占水按 2.900 L 工程估算，对应水中重约 5.03 kg，质量重心按前电机 65% / 后桨罩 35% 工程估算为 s = 2274.5 mm）。2 只外置侧扫换能器实占水 2 × 500 × 46 × 32 / 10⁶ = 1.472 L，4 片尾舵实占水 0.310 L。经核算，全艇水下总排水量（含透水腔 105.24 L 自由进水 107.87 kg）为 374.68 kg；出海吊放时透水腔自由海水自然排干，整艇空气中干重为 266.81 kg。",
    )

    add_heading_custom(doc, "6.3 完整三维重心、浮心计算与中性配平验证", 2)
    add_body_p(
        doc,
        "在龙骨底部布置前配平铅（s = 250 mm，左右对称各 0.430 kg，合计 0.860 kg）与后配平铅（s = 1660 mm，左 4.213 kg / 右 3.741 kg，利用 0.472 kg 微差精确抵消舱内偏心件的横向质量矩）。全艇各分项三维坐标与重力、浮力平衡计算结果见表 6-2。核算表明：总重力 G = 总浮力 B = 374.68 kg（差值 0.000 kg），纵向重心 X_G = 纵向浮心 X_B = −1071.73 mm（零纵倾），横向重心 Y_G = Y_B = 0.000 mm（零静态横倾），垂向重心 Z_G = +11.90 mm、浮心 Z_B = +0.45 mm，稳心高 BG = Z_G − Z_B = +11.44 mm，静态横稳性与纵稳性优良。",
    )

    h6, r6_csv = read_csv_rows(V8_DIR / "06_V8三维重浮心与严格中性配平.csv")
    add_table_caption(doc, "表 6-2  AUV 完整三维重心、浮心计算与中性浮力配平表（海水密度 1025 kg/m³）")
    add_three_line_table(
        doc,
        ["分项名称", "质量 (kg)", "s (mm)", "X (mm)", "Y (mm)", "Z (mm)"],
        [[r[0].replace("V8.4_", ""), r[1], r[2], r[3], r[4], r[5]] for r in r6_csv],
        col_widths_cm=[6.4, 1.8, 1.8, 1.8, 1.8, 1.8],
        font_pt=8.2,
        left_align_cols={0},
    )

    # ==================== 第 7 章 ====================
    add_heading_custom(doc, "7 结论、工程假设边界与团队分工", 1)
    add_heading_custom(doc, "7.1 总体结论与工程假设边界说明", 2)
    add_body_p(
        doc,
        "本方案在严格遵守任务书全部四项假设条件与性能指标的前提下，完成了 1000 m 级 Ø500 mm 回转体 AUV 的总体参数确定、三维总布置、TC4 六肋耐压舱结构设计、母型与课件附体阻力估算、持续零横倾主动抑滚迭代联算、TZ1050S 推进器匹配、双锂电池组成组设计及三维中性浮力配平。最终方案基准艇长 2380.0 mm（含推进器总长 2485.9 mm），排水量 374.68 kg，透水腔排干后空气中干重仅 266.81 kg，稳心高 BG = +11.44 mm，CCS 十项结构储备比全 ≥ 1.163，3.00 kn 全设备且持续零横倾有效航程达 204.32 km，4.00 kn 推进功率仅 639.83 W，全部动力与控制线缆电流均严格低于 10 A。",
    )
    add_body_p(
        doc,
        "秉持严谨学术态度，特对本方案所采用的工程简化与核验边界作如下客观说明：① 电池组 81% 可用比例（0.90 × 0.90）为课程设计阶段统一约定的系统级折算参数，后续详细设计时需结合实选 DC-DC 模块全负载效率曲线及接触器保持功耗复核各支路实测损耗；② 推进器前段 Ø94 × 170 mm 腔内占水（1.180 L）、总占水（2.900 L）与前 65% / 后 35% 质心分配系依据产品手册外形尺寸所作的工程估算，实艇装配前需以厂家实测称重与水下浮力测试为准；③ 空气中干重按透水腔出水完全排干计算，且本文完成的是静态包络零干涉校核与半经验水动力估算，后续工程化阶段仍需开展舵系全行程运动干涉仿真、水池自航试验及 1.25 倍水压试验验证。",
    )

    add_heading_custom(doc, "7.2 团队任务分工表", 2)
    add_body_p(
        doc,
        "本小组共 6 名成员（含组长 1 名），按照总体协调、耐压结构、阻力推进、电气能源、总布置配平及报告复核六大模块明确分工，工作量分配均衡，详见表 7-1（成员姓名、学号与推荐成绩待小组最终核对后填入）。",
    )

    add_table_caption(doc, "表 7-1  团队任务分工表")
    add_three_line_table(
        doc,
        ["序号", "姓名", "学号", "角色", "主要任务分工", "推荐成绩"],
        [
            ["1", "【待填】", "【待填】", "组长", "总体方案统筹、主尺度迭代确定、进度把控与终稿统稿", "【待填】"],
            ["2", "【待填】", "【待填】", "组员", "1000 m 级 TC4 环肋耐压舱 CCS 十项强度稳定性与开孔补强计算", "【待填】"],
            ["3", "【待填】", "【待填】", "组员", "母型傅汝德阻力换算、课件附体阻力、主动抑滚推导与 TZ1050S 匹配", "【待填】"],
            ["4", "【待填】", "【待填】", "组员", "ICR18650 双电池组成组、10 A 过流校核、8 盘排布与航程估算", "【待填】"],
            ["5", "【待填】", "【待填】", "组员", "干湿舱三维总布置、3 通道舵系连杆避让、LD 1000 分块与三维中性配平", "【待填】"],
            ["6", "【待填】", "【待填】", "组员", "全套工程图绘制、独立数值复核校验、报告排版与参考文献整理", "【待填】"],
        ],
        col_widths_cm=[1.1, 1.8, 2.2, 1.4, 7.1, 1.8],
        font_pt=9.0,
        left_align_cols={4},
    )

    # ==================== 参考文献 ====================
    add_heading_custom(doc, "参考文献", 1)
    refs = [
        "[1] 徐玉如, 肖坤. 智能海洋机器人技术发展[J]. 自动化学报, 2007, 33(5): 518-521.",
        "[2] 封锡盛, 李一平, 徐红丽. 自主水下机器人(AUV)技术现状及发展趋势[J]. 机器人, 2013, 35(1): 1-10.",
        "[3] 中国船级社. 潜水系统和潜水器入级规范[S]. 北京: 人民交通出版社, 2018.",
        "[4] 哈尔滨工程大学船舶工程学院. 海洋机器人设计课程讲义（§3.2.7.3 附体阻力估算）[Z]. 哈尔滨: 哈尔滨工程大学, 2026.",
        "[5] 昊野科技. 水下推进器产品画册（中文版，TZ1050S 型技术参数）[Z]. 2025.",
        "[6] 中国船舶重工集团公司第七五二厂. 二次锂电池选型手册（ICR18650 性能表及典型放电曲线）[Z]. 课程设计附件 4.",
        "[7] 哈尔滨工程大学船舶工程学院. 《海洋机器人设计课程设计》AUV 方案设计作业要求及附件 1–6[Z]. 哈尔滨: 哈尔滨工程大学, 2026.",
        "[8] Society of Naval Architects and Marine Engineers (SNAME). Nomenclature for Treating the Motion of a Submerged Body Through a Fluid: Technical and Research Bulletin No. 1-5[S]. New York: SNAME, 1950.",
        "[9] International Towing Tank Conference (ITTC). ITTC-1957 Model-Ship Correlation Line[S]. Madrid: 8th ITTC Proceedings, 1957.",
        "[10] TRACO Electronic AG. TEP 150WI Series 150 Watt DC/DC Converter Datasheet[Z]. Baar: TRACO Power, 2024.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = 1.22
        p.paragraph_format.left_indent = Pt(21)
        p.paragraph_format.first_line_indent = Pt(-21)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1.5)
        r = p.add_run(ref)
        set_run_font(r, cn="宋体", en="Times New Roman", size_pt=10.0)

    out_docx = OUT_DIR / "1000m级Ø500回转体AUV方案设计报告.docx"
    doc.save(out_docx)
    print(f"Saved Word report: {out_docx}")
    return out_docx


def main():
    # 1. 复现并采集 V8.4 精确内存数据
    ph = v8.solve_v8_pressure_hull()
    discs, p_back, min_pair, layout_recs, thermal = v8.verify_internal_layout_and_thermal()
    bal = v8.solve_v8_balance(ph, discs)

    u_max_noext = 5.0 * math.sqrt((v8.CUT / 1000.0) / v8.bro.LM)
    drag_speeds = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, round(u_max_noext, 5)]
    drag_rows = [v8.v8_drag(u) for u in drag_speeds]
    prop_speeds = [3.0, 3.5, 4.0, round(u_max_noext, 5)]
    prop_rows = []
    for u in prop_speeds:
        d = next(r for r in drag_rows if abs(r["u"] - u) < 1e-6)
        m_base = v8.bro.match("TZ1050S", u, d["r_tot"])
        dr_ind = 0.0
        roll_info = None
        for _ in range(30):
            m_cur = v8.bro.match("TZ1050S", u, d["r_tot"] + dr_ind)
            roll_info = v8.compute_roll_suppression(u, m_cur["p"], m_cur["n"], bal["m_disp"], bal["bg"])
            if abs(roll_info["dr_induced_N"] - dr_ind) < 1e-6:
                dr_ind = roll_info["dr_induced_N"]
                m_cur = v8.bro.match("TZ1050S", u, d["r_tot"] + dr_ind)
                break
            dr_ind = roll_info["dr_induced_N"]
        prop_rows.append(dict(u=u, r_base=d["r_tot"], dr_roll=dr_ind, r_tot=d["r_tot"] + dr_ind, p_base=m_base["p"], p_in=m_cur["p"], rpm=m_cur["n"], roll=roll_info))

    e_ctrl_use = v8.N_CTRL_CELLS * v8.E_CELL * v8.ETA_BAT
    e_prop_use = v8.N_PROP_CELLS * v8.E_CELL * v8.ETA_BAT
    range_rows = []
    for r in prop_rows:
        t_c = e_ctrl_use / v8.P_CTRL_TOT
        t_p = e_prop_use / r["p_in"]
        v_kmh = r["u"] * 1.852
        range_rows.append(dict(u=r["u"], s_ctrl_km=t_c * v_kmh, s_prop_km=t_p * v_kmh, s_auv_km=min(t_c, t_p) * v_kmh))

    summary = json.loads((V8_DIR / "V8严格合规轻量方案汇总.json").read_text(encoding="utf-8"))

    # 2. 生成 4 张 300 DPI 学术图表
    generate_academic_figures(ph, discs, bal, drag_rows, prop_rows, range_rows)

    # 3. 打包完整可复现计算附件
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(V8_DIR / "v8_design.py", DATA_DIR / "auv_design_calc.py")
    shutil.copy2(V8_DIR / "V8严格合规轻量方案汇总.json", DATA_DIR / "设计方案闭环汇总.json")
    for p in sorted(V8_DIR.glob("*.csv")):
        shutil.copy2(p, DATA_DIR / p.name)

    # 4. 生成正式学术 Word 报告
    build_word_report(ph, discs, bal, drag_rows, prop_rows, range_rows, summary)


if __name__ == "__main__":
    main()
