"""回归与反自欺测试，同时适用于 python -O。"""

import unittest
from unittest.mock import patch
import auv_design_calc as a


class Regression(unittest.TestCase):
    def test_zero_lever(self):
        with patch.object(a, "CRANK_ARM_R", 0):
            self.assertRaisesRegex(ValueError, "水平舵", a.run_all, False)

    def test_rod_load(self):
        with patch.object(a, "ROD_BUDGET_N", 8):
            self.assertRaisesRegex(ValueError, "杆力", a.linkage)

    def test_power(self):
        with patch.object(a, "P_CTRL_TOT", 151):
            self.assertRaisesRegex(ValueError, "89%", a.run_all, False)

    def test_skin(self):
        self.assertLess(a.offset(15, 2), a.R_hull(15) - 3)
        self.assertAlmostEqual(a.foam_radius(15), 59.91, places=2)

    def test_heads(self):
        v = a.run_all(False)["summary"]["R4"]
        self.assertLess(v["heads"][1]["Mhead"], v["heads"][0]["Mhead"])
        self.assertEqual(len(v["local"]), 9)
        ref = v["local"][1]
        self.assertLess(abs(ref["stress"] / ref["exact"] - 1), 0.001)
        self.assertAlmostEqual(ref["limit"], 0.85 * a.FY_TC4, places=2)

    def test_nominal(self):
        result = a.run_all(False)
        self.assertGreater(result["range_rows"][0]["s_auv_km"], 200)
        self.assertAlmostEqual(result["bal"]["m_disp"], 402.055, places=2)

    def test_old_fairing(self):
        with patch.object(a, "BOW_END", a.F):
            self.assertRaisesRegex(ValueError, "Bow hemi", a.solve_pressure_hull)

    def test_zero_root_gap(self):
        with patch.object(a, "ROOT_GAP", 0):
            self.assertRaisesRegex(ValueError, "舵系或推进器", a.run_all, False)

    def test_old_holes(self):
        ph = a.solve_pressure_hull()
        for o in ph["openings"]:
            o["z"] = -96 if o["z"] < 0 else 94
            dx = (a.R_LID_OUT**2 - o["y"] ** 2 - o["z"] ** 2) ** 0.5
            o.update(s_hole=a.S_SPH_AFT + dx, s_in=a.S_SPH_AFT + dx * a.R_LID_IN / a.R_LID_OUT)
        self.assertRaisesRegex(ValueError, "inner 25mm", a.verify_internal_layout_connectors_and_thermal, ph)

    def test_overload(self):
        with patch.object(a, "P_CTRL_TOT", 160):
            self.assertRaisesRegex(ValueError, "range", a.run_all, False)

    def test_dry_box_collision(self):
        with patch.object(a, "BOXES", a.BOXES + [a.BOXES[0]]):
            self.assertRaisesRegex(ValueError, "Box pair", a.run_all, False)

    def test_live_gap(self):
        with patch.object(a, "ROOT_GAP", 0):
            self.assertRaisesRegex(ValueError, "舵系或推进器", a.appendage_checks)
        g = a.rudder_geometry()
        with patch.object(a, "ROOT_GAP", 4):
            h = a.rudder_geometry()
            self.assertAlmostEqual(g.area - h.area, 0.0005)
            self.assertLess(h.volume, g.volume)
            self.assertNotEqual(g.centroid, h.centroid)

    def test_yaw_arms(self):
        for arm in [0, 25]:
            with patch.object(a, "YAW_ARM", arm):
                self.assertRaisesRegex(ValueError, "方向臂", a.linkage)

    def test_retraction(self):
        with patch.object(a, "WEDGE_TRAVEL", 24):
            self.assertRaisesRegex(ValueError, "冷靴行程", a.cooling)

    def test_interfaces(self):
        r = a.cooling()
        with patch.object(a, "CONTACT_R", 0):
            ideal = a.cooling()
            for i in range(3):
                self.assertGreater(r[i], ideal[i])

    def test_volume_moment(self):
        ph = a.solve_pressure_hull()
        discs = a.verify_internal_layout_connectors_and_thermal(ph)[0]
        g = a.rudder_geometry()
        orig = a.solve_balance(ph, discs)
        g.centroid += 10
        with patch.object(a, "rudder_geometry", return_value=g):
            changed = a.solve_balance(ph, discs)
        dm = (
            (a.RHO_SW * g.volume - 0.82)
            * 10
            / (1 - a.RHO_SW / a.RHO_LEAD)
            / (orig["s_lead_a"] - orig["s_lead_f"])
        )
        self.assertAlmostEqual(changed["m_lead_a"] - orig["m_lead_a"], dm, places=9)
        self.assertAlmostEqual(
            (changed["s_cb"] - orig["s_cb"]) * orig["m_disp"], a.RHO_SW * g.volume * 10, places=7
        )

    # --- 以下 7 项为新增防“自欺欺人”/防脱钩回归测试 ---
    def test_bmsp_old_z_collision_caught(self):
        bad_boxes = [
            (b[0], b[1], b[2], b[3], -148.0, *b[5:]) if b[0] == "BMSP" else b for b in a.BOXES
        ]
        with patch.object(a, "BOXES", bad_boxes):
            self.assertRaisesRegex(ValueError, "BMSP rib_clr", a.run_all, False)

    def test_tray_rim_envelope_caught(self):
        with patch.object(a, "DISC_RIM_RAD", 9.0):
            self.assertRaisesRegex(ValueError, "tray\\+hoop", a.run_all, False)

    def test_cooling_boxes_sync(self):
        shifted = [
            (b[0], b[1], b[2], b[3], b[4] + 5.0, *b[5:]) if b[0] == "MAIN" else b for b in a.BOXES
        ]
        with patch.object(a, "BOXES", shifted):
            self.assertRaisesRegex(ValueError, "楔块退让不足", a.cooling)

    def test_dvl_window_not_tautology(self):
        with patch.object(a, "DVL_WIN_D", 113.0):
            self.assertRaisesRegex(ValueError, "DVL至声窗边", a.run_all, False)

    def test_sonar_flush_not_tautology(self):
        with patch.object(a, "SS_TRANS_R", 260.0):
            self.assertRaisesRegex(ValueError, "声呐换能器内安装面至筒壁", a.run_all, False)

    def test_drv_saddle_checked_in_main(self):
        ph = a.solve_pressure_hull()
        # 把右下穿舱孔移近后盖中央 DRV_SADDLE (s=1430..1478, Y=10..80, Z=-35..+35)，并隔离外部走廊，专测主程序内端对冷鞍防撞
        for o in ph["openings"]:
            if o["y"] > 0 and o["z"] > 0:
                o["y"], o["z"] = 60.0, 50.0
                dx = (a.R_LID_OUT**2 - o["y"] ** 2 - o["z"] ** 2) ** 0.5
                o.update(s_hole=a.S_SPH_AFT + dx, s_in=a.S_SPH_AFT + dx * a.R_LID_IN / a.R_LID_OUT)
        with patch.object(a, "CONN_EXT_STRAIGHT", 0.0), patch.object(a, "CONN_EXT_AFT", 0.0):
            self.assertRaisesRegex(
                ValueError, "inner 25mm.*DRV_SADDLE", a.verify_internal_layout_connectors_and_thermal, ph
            )

    def test_dc_heat_scales_with_ctrl_power(self):
        ph = a.solve_pressure_hull()
        t0 = a.verify_internal_layout_connectors_and_thermal(ph)[5]
        with patch.object(a, "P_CTRL_TOT", 180.0):
            t1 = a.verify_internal_layout_connectors_and_thermal(ph)[5]
        self.assertGreater(t1["dT_dc_89pct"], t0["dT_dc_89pct"])
        self.assertGreater(t1["dT_dc_89pct"], t1["dT_dc_90pct"])


if __name__ == "__main__":
    unittest.main()
