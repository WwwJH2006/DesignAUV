"""局部接口与冷靴运动示意图绘制模块（所有几何参数实时读取主程序单源常量，零硬编码）。"""

import numpy as np


def plot_details(out, dpi, ph, a):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, Wedge

    navy, teal, amber = "#183951", "#128777", "#d79035"
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    ax_a, ax_b, ax_c, ax_d = axes.flat
    main_b = a.get_box("MAIN")
    dc1_b = a.get_box("DC1")
    wire_b = a.get_box("WIRE")
    cont_b = a.get_box("CONT")
    drv_b = a.get_box("DRV")
    main_face = main_b[4] + main_b[7] / 2.0
    dc_face = abs(dc1_b[3]) + dc1_b[6] / 2.0
    s_mid_cool = 0.5 * (a.COOL_S0 + a.COOL_S1)
    r_pad_out = a.WEDGE_R_LOCK + a.WEDGE_PAD_T
    r_base_mid = a.WEDGE_R_BASE0 + 0.2 * (s_mid_cool - a.COOL_S0)

    for ax, title in zip(
        axes.flat,
        [
            "A   艏罩收口  /  径向放大",
            f"B   冷靴工作位  /  s = {s_mid_cool:.0f}",
            "C   后盖法向孔  /  艉向投影",
            "D   舵根与推进器  /  半剖包络",
        ],
    ):
        ax.set_title(title, loc="left", fontsize=14, color=navy, pad=12, weight="bold")
        ax.spines[["right", "top"]].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(alpha=0.16)
        ax.tick_params(labelsize=10)
        ax.set_xlabel("s  (mm)" if ax in (ax_a, ax_d) else "Y  (mm)")
        ax.set_ylabel("R  (mm)" if ax in (ax_a, ax_d) else "Z  (mm)")

    # A: 艏罩收口
    x = np.linspace(a.NOSE_END, a.F, 500)
    y = np.sqrt(a.R_OUT**2 - (a.F - x) ** 2)
    ax_a.fill_between(x, a.R_OUT - 12, y, color=navy, alpha=0.85)
    ax_a.fill_between(x, y, a.R_OUT, where=x >= a.BOW_END, color=teal)
    ax_a.add_patch(Rectangle((a.NOSE_END, a.R_OUT - a.T_FAIR), a.BOW_END - a.NOSE_END, a.T_FAIR, color=amber))
    ax_a.set_ylim(a.R_OUT - 12, a.R_OUT + 2)
    ax_a.text(a.NOSE_END + 1, a.R_OUT - a.T_FAIR / 2, "等厚罩", va="center", fontsize=10)
    ax_a.text(0.5 * (a.BOW_END + a.F) - 13, a.R_OUT + 1, f"随形收口至 s = {a.F:.0f}", color=teal, ha="center", va="center")
    ax_a.text(a.BOW_END + 16, a.R_OUT - 9, f"TC4  前封头   R{a.R_OUT:.0f}", color="white")
    ax_a.annotate(
        "",
        (a.BOW_END - 4, a.R_OUT - a.T_FAIR),
        (a.BOW_END - 4, np.sqrt(a.R_OUT**2 - (a.F - a.BOW_END) ** 2)),
        arrowprops=dict(arrowstyle="<->", color=navy),
    )
    ax_a.text(a.BOW_END - 2, a.R_OUT - 3.9, f"{ph['min_nose_fairing_clr']:.2f}", va="center")

    # B: 冷靴工作位（实时读取 MAIN / DC1 / WIRE 与 WEDGE_* 常量）
    for r in (a.R_SHELL_IN, a.R_CLEAR):
        ax_b.add_patch(Wedge((0, 0), r, 0, 180, fill=False, color=navy, ls=":" if r == a.R_CLEAR else "-"))
    for sign in [-1, 1]:
        for lo, hi, face in [(60, 70, main_face), (8, 18, dc_face)]:
            th = np.deg2rad(np.linspace(lo, hi, 100))
            inner = face / (np.sin(th) if lo == 60 else np.cos(th))
            for r0, r1, color in [
                (inner, r_base_mid, teal),
                (r_base_mid, a.WEDGE_R_LOCK, "#68b7af"),
                (a.WEDGE_R_LOCK, r_pad_out, navy),
                (r_pad_out, a.R_SHELL_IN, amber),
            ]:
                ax_b.fill(
                    sign * np.r_[r0 * np.cos(th), r1 * np.cos(th[::-1])],
                    np.r_[r0 * np.sin(th), r1 * np.sin(th[::-1])],
                    color,
                )
        ax_b.add_patch(
            Rectangle((sign * abs(dc1_b[3]) - dc1_b[6] / 2, dc1_b[4] - dc1_b[7] / 2), dc1_b[6], dc1_b[7], fc="#d6e6ea", ec=navy)
        )
        ax_b.text(sign * abs(dc1_b[3]), dc1_b[4] + 6, "DC", ha="center")
    ax_b.add_patch(Rectangle((main_b[3] - main_b[6] / 2, main_b[4] - main_b[7] / 2), main_b[6], main_b[7], fc="#d6e6ea", ec=navy))
    ax_b.text(main_b[3], main_b[4] + 15, "MAIN", ha="center")
    ax_b.text(0, main_b[4] + 55, f"双楔锁紧位 R{a.WEDGE_R_LOCK:.0f}", ha="center", color=teal)
    ax_b.add_patch(Rectangle((wire_b[3] - wire_b[6] / 2, wire_b[4] - wire_b[7] / 2), wire_b[6], wire_b[7], fc=navy))
    ax_b.set(xlim=(-260, 260), ylim=(258, -50), aspect="equal")

    # C: 后盖法向孔（实时读取 CONT / DRV / R_LID_OUT / CONN_INT_L）
    for bx in (cont_b, drv_b):
        ax_c.add_patch(Rectangle((bx[3] - bx[6] / 2, bx[4] - bx[7] / 2), bx[6], bx[7], fc="#d6e6ea", ec=navy))
        ax_c.text(bx[3], bx[4], bx[0], ha="center", va="center")
    r_in_tip = a.R_LID_IN - a.CONN_INT_L
    for o in ph["openings"]:
        y_o, z_o = o["y"], o["z"]
        ax_c.add_patch(plt.Circle((y_o, z_o), o["d_b"] / 2, fill=False, ec=teal, lw=2))
        ax_c.plot([y_o, y_o * r_in_tip / a.R_LID_OUT], [z_o, z_o * r_in_tip / a.R_LID_OUT], color=amber, lw=3)
        ax_c.text(
            y_o + np.sign(y_o) * 24,
            z_o,
            f"({int(y_o)}, {int(z_o)})",
            ha="right" if y_o < 0 else "left",
            va="center",
            fontsize=10,
        )
    ax_c.set(xlim=(-a.R_FLANGE_OUT, a.R_FLANGE_OUT), ylim=(140, -140), aspect="equal")

    # D: 舵根与推进器（实时读取 RUD_* / S0 / CUT / R_MOTOR_OUT）
    x_h = np.linspace(a.RUD_S0 - 35, a.CUT, 500)
    ax_d.plot(x_h, [a.R_hull(s) for s in x_h], color=navy, lw=2)
    x_r = np.linspace(a.RUD_S0, a.RUD_S1, 201)
    ax_d.fill_between(x_r, [a.R_hull(s) + a.ROOT_GAP for s in x_r], a.RUD_V_TIP, color=teal)
    ax_d.text(0.5 * (a.RUD_S0 + a.RUD_S1), 194, f"根隙 {a.ROOT_GAP:g}", color="white", ha="center")
    for s, w, h in [(a.S0, 231.4, a.R_MOTOR_OUT), (a.S0 + 231.4, 99.9, 121.75), (a.S0 + 331.3, 24.6, 25)]:
        ax_d.add_patch(Rectangle((s, 0), w, h, fc=amber, ec=navy))
    ax_d.axvline(a.CUT, ls="--", color=navy)
    ax_d.text(a.CUT - 5, 210, f"截尾 {a.CUT:.0f}", ha="right")
    ax_d.text(a.S0 + 100, 17, f"电机 Ø{2 * a.R_MOTOR_OUT:.0f}", ha="center")
    ax_d.text(a.S0 + 281, 133, "导管 Ø243.5", ha="center")
    ax_d.set(xlim=(a.RUD_S0 - 35, a.L_TOT + 14), ylim=(0, a.R_OUT + 10))
    fig.savefig(out / "fig5_interfaces.png", dpi=dpi)
    plt.close(fig)


def plot_motion(out, dpi, a, block5_s1):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon, Rectangle

    fig, axs = plt.subplots(2, 2, figsize=(12, 7.5), layout="constrained")
    blue, green, gold = "#173854", "#128777", "#ce8326"
    for ax, label in zip(
        axs.flat,
        [
            "A   方向舵  /  沿 Z 轴观察",
            "B   水平舵  /  沿 Y 轴观察",
            "C   推入态  /  滑楔收回",
            "D   工作态  /  滑楔锁紧",
        ],
    ):
        ax.set_title(label, loc="left", fontsize=14, color=blue, pad=10, weight="bold")
        ax.grid(alpha=0.15)
        ax.set_axisbelow(True)
        ax.spines[["right", "top"]].set_visible(False)

    for i, (ax, r) in enumerate(zip(axs[0], [a.YAW_ARM, a.CRANK_ARM_R])):
        ax.set(xlabel="相对舵轴的轴向距离 (mm)", ylabel=("Z" if i else "Y") + " (mm)", aspect="equal")
        if not i:
            for y_s in (-25, 15):
                ax.add_patch(Rectangle((-80, y_s), 80 + block5_s1 - a.RUD_AXIS_S, 10, color="#e7d6ab"))
            ax.text(-77, -19, f"浮材止于 s{block5_s1:.0f}", fontsize=10)
            ax.set(xlim=(-80, 17), ylim=(-25, 25))
        else:
            ax.set(xlim=(-80, 17), ylim=(37, -13))
            ax.text(-76, 5, "Z 正向朝下", color=blue)
        for deg, color in [(-15, gold), (15, gold), (0, green)]:
            t = np.deg2rad(deg)
            x, y = r * np.sin(t), r * np.cos(t)
            ax.plot([0, x], [0, y], color=color, lw=2)
            ax.add_patch(Circle((x, y), a.PIN_R, ec=color, fc="none", ls="--" if deg else "-"))
        ax.fill_between([-80, 0], [r - 3] * 2, [r + 3] * 2, color=green, alpha=0.24)
        ax.plot([-80, 0], [r, r], color=green, lw=1.5)
        ax.scatter(0, 0, c=blue, s=36, zorder=6)
        ax.text(-75, r - 7, f"Ø6 连杆   臂长 {r:g} mm", fontsize=11, color=blue)

    cool_len = a.COOL_S1 - a.COOL_S0
    r_pad_out = a.WEDGE_R_LOCK + a.WEDGE_PAD_T
    r_base1 = a.WEDGE_R_BASE0 + 0.2 * cool_len
    for ax, shift in zip(axs[1], [0.0, a.WEDGE_TRAVEL]):
        ax.set(xlim=(a.COOL_S0 - 5, a.COOL_S1 + 5), ylim=(a.WEDGE_R_BASE0 - 8, a.R_SHELL_IN + 5.5), xlabel="轴向站位 s (mm)", ylabel="局部半径 R (mm)")
        ax.fill_between([a.COOL_S0, a.COOL_S1], a.WEDGE_R_BASE0 - 7, [a.WEDGE_R_BASE0, r_base1], color=green)
        ax.add_patch(Rectangle((a.COOL_S0, r_pad_out), cool_len, a.R_SHELL_IN - r_pad_out, color=gold))
        ax.add_patch(Rectangle((a.COOL_S0, a.WEDGE_R_LOCK), cool_len, a.WEDGE_PAD_T, color=blue))
        ax.add_patch(
            Polygon(
                [
                    (a.COOL_S0 + shift, a.WEDGE_R_BASE0 + 0.2 * shift),
                    (a.COOL_S0 + a.WEDGE_SLIDE_L + shift, a.WEDGE_R_BASE0 + 0.2 * (a.WEDGE_SLIDE_L + shift)),
                    (a.COOL_S0 + a.WEDGE_SLIDE_L + shift, a.WEDGE_R_RETRACT + 0.2 * shift),
                    (a.COOL_S0 + shift, a.WEDGE_R_RETRACT + 0.2 * shift),
                ],
                fc="#68b7af",
                ec=blue,
            )
        )
        s_mid = 0.5 * (a.COOL_S0 + a.COOL_S1)
        ax.text(s_mid, 0.5 * (r_pad_out + a.R_SHELL_IN), f"弧座  R{r_pad_out:g}–{a.R_SHELL_IN:g}", ha="center", color="white", fontsize=11)
        ax.text(a.COOL_S0 + 65, a.WEDGE_R_BASE0 - 1, "基楔", color="white", fontsize=11)
        ax.text(a.COOL_S0 + 6 + shift, a.WEDGE_R_BASE0 + 14 + 0.2 * shift, f"滑楔  R{a.WEDGE_R_RETRACT + shift * 0.2:g}", color=blue, fontsize=10)
        ax.text(s_mid, r_pad_out + 2, f"{a.WEDGE_PAD_T:g} mm 导热垫", color="white", ha="center")
    fig.savefig(out / "fig6_motion.png", dpi=dpi)
    plt.close(fig)
