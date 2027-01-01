"""构建《1000 m 级 Ø500 mm 回转体 AUV 总体方案设计》正式学术课程设计报告（Word + 300 DPI 学术图表 + 完整三线表）。

严格遵循哈尔滨工程大学《海洋机器人设计课程设计》模板（附件 6）及学术论文排版规范：
  - 100% 自包含、零外部目录依赖：直接调用本仓库 `附件_计算程序与数据表/auv_design_calc.py` 实时计算并生成图表与表格；
  - 所有表格均采用纯黑白标准学术三线表（顶/底线 1.5 pt，表头下线 0.75 pt，无竖线，无任何蓝/灰等彩色底纹）；
  - 全文统一采用宋体（中文）+ Times New Roman（西文与数字），纯黑文字，正文字号小四（12 pt）、1.5 倍行距、首行缩进 2 字符、两端对齐；
  - 封面班级、组号、姓名及分工表人员信息按要求保留【待填】占位符。

运行方式：python -B build_final_report.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

OUT_DIR = Path(__file__).resolve().parent
FIG_DIR = OUT_DIR / "figures"
DATA_DIR = OUT_DIR / "附件_计算程序与数据表"

sys.path.insert(0, str(DATA_DIR))
import auv_design_calc as calc


# ============================================================================
# 1. python-docx 严格学术排版与纯黑白三线表工具函数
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
        '<w:top w:w="52" w:type="dxa"/><w:bottom w:w="52" w:type="dxa"/>'
        '<w:left w:w="65" w:type="dxa"/><w:right w:w="65" w:type="dxa"/>'
        '</w:tblCellMar>'
    ))

    if col_widths_cm is None:
        col_widths_cm = [15.4 / n_cols] * n_cols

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

    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        format_cell(hdr_row.cells[j], h, is_header=True, col_idx=j, bottom_rule=True)

    for i, rdata in enumerate(rows):
        row = tbl.rows[i + 1]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        is_sum_row = isinstance(rdata[0], str) and (
            rdata[0].startswith("【") or rdata[0].startswith("合计") or rdata[0].startswith("总计")
        )
        for j, val in enumerate(rdata):
            cell = row.cells[j]
            format_cell(cell, val, is_header=False, col_idx=j, bottom_rule=False)
            if is_sum_row:
                for run in cell.paragraphs[0].runs:
                    run.bold = True
                if rdata[0].startswith("【空气中干重") or rdata[0].startswith("【耐压舱壳体") or rdata[0].startswith("【对照】"):
                    cell._tc.get_or_add_tcPr().append(parse_xml(
                        f'<w:tcBorders {nsdecls("w")}>'
                        '<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
                        '</w:tcBorders>'
                    ))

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
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w")))
    run._r.append(parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w")))
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w")))
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w")))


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
# 2. 组装完整正式课程设计 Word 报告
# ============================================================================
def build_word_report(res: dict) -> Path:
    summary = res["summary"]
    dim = summary["dimensions"]
    ph_s = summary["pressure_hull"]
    bat_s = summary["battery_and_electrical"]
    prop_s = summary["propulsion"]
    trim_s = summary["trim_and_layout"]
    rud_s = summary["rudder_and_roll_suppression"]
    ic_s = summary["interference_checks"]
    th_s = trim_s["thermal_dT_C"]
    revision=summary['R4']
    _,checks=read_csv_rows(DATA_DIR/'11_R4独立复核.csv')
    val={row[0]:float(row[1]) for row in checks}


    doc = Document()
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
    doc.settings.element.append(parse_xml(f'<w:updateFields {nsdecls("w")} w:val="true"/>'))

    # -------------------- 第 1 页：封面（严格按附件 6 模板，单页无溢出） --------------------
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

    # -------------------- 第 2 页：自动目录 --------------------
    sec_toc = doc.add_section()
    sec_toc.header.is_linked_to_previous = False
    sec_toc.footer.is_linked_to_previous = False
    p_toc_title = doc.add_paragraph()
    p_toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc_title.paragraph_format.space_before = Pt(4)
    p_toc_title.paragraph_format.space_after = Pt(8)
    r = p_toc_title.add_run("目　　录")
    set_run_font(r, cn="黑体", en="Times New Roman", size_pt=16.0, bold=True)
    p_toc = doc.add_paragraph()
    p_toc.paragraph_format.line_spacing = 1.15
    for key in ("TOC 1","TOC 2","TOC 3"):
        st=doc.styles[key] if key in doc.styles else doc.styles.add_style(key,1)
        st.paragraph_format.space_before=Pt(0)
        st.paragraph_format.space_after=Pt(0)
        st.paragraph_format.line_spacing=Pt(20)
        st.font.size=Pt(10.5)
    add_toc_field(p_toc)

    # -------------------- 第 3 页起：正文（页码自 1 起始） --------------------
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
        "自主水下航行器（Autonomous Underwater Vehicle，简称 AUV）无需水面母船脐带缆约束，具备大范围自主巡航、深海地形地貌探测与精细水文观测能力，已成为深海资源调查与海洋工程监测的核心装备[1-2]。本课程设计面向 1000 m 级深海探测应用，严格依据《海洋机器人设计课程设计》任务书要求，完成一条外径 500 mm、最大工作深度 1000 m、正常工况严格中性浮力、全设备同时工作航程不小于 200 km、最大航速不小于 4 kn、巡航速度 2–3 kn、排水量不超过 600 kg 的回转体 AUV 总体方案设计，以计算结果和设备包络为依据，比较排水量、航程与装配净隙。",
    )
    add_body_p(
        doc,
        "全艇坐标系严格遵循国际造船与轮机工程学会（SNAME）推荐的海洋航行器随体坐标系定义：坐标原点 O 置于艇艏尖点，X 轴沿回转体中心轴线指向艇艏为正（轴向距艇艏站位 s 与 SNAME 坐标满足 X = −s），Y 轴指向右舷为正，Z 轴垂直向下指向艇底为正；海水密度统一取 ρ = 1025 kg/m³。表 1-1 汇总了任务书给定指标与本方案最终达成结果的逐项对标。",
    )

    add_table_caption(doc, "表 1-1  AUV 设计任务指标与本方案最终结果汇总表")
    add_three_line_table(
        doc,
        ["序号", "主要技术指标", "任务书要求", "本方案设计结果", "达成情况"],
        [
            ["1", "艇体外形与最大外径 D", "Ø500 mm 回转体", "500.0 mm（含 2.0 mm CFRP 连续流线外罩）", "满足"],
            ["2", "基准艇长 / 含推进器总长", "结合阻力和布置确定", f"{dim['L_base_mm']:.1f} mm / {dim['L_tot_mm']:.1f} mm", "满足"],
            ["3", "最大工作深度", "1000 m", f"1000 m（CCS 按 1050 m，Pj = {ph_s['P_calc_MPa']:.2f} MPa）", "满足"],
            ["4", "工作状态浮力与排水量", "中性浮力，≤ 600 kg", f"严格中性（G = B），{dim['M_disp_kg']:.2f} kg", "满足"],
            ["5", "空气中干重（排水后）", "合理前提下重量最小", f"{dim['M_dry_in_air_kg']:.2f} kg（含外罩 {dim['fairing_mass_kg']:.2f} kg + 骨架 {dim['frame_mass_kg']:.2f} kg）", "待组间比较"],
            ["6", "三维重心与静稳度 BG", "重浮心分配合理", f"X = −{abs(trim_s['X_CG_mm']):.2f} mm，Y = 0.00 mm，BG = +{trim_s['BG_mm']:.2f} mm", "满足"],
            ["7", "巡航速度与有效航程", "2–3 kn，全设备 ≥ 200 km", f"3.00 kn，有效航程 {bat_s['range_auv_3kn_km']:.2f} km（含持续抑滚）", "满足"],
            ["8", "最大航速", "≥ 4 kn", f"4.00 kn 仅需 {prop_s['P4_W']:.1f} W；零外推 5.00 kn 为 {prop_s['P_noext_W']:.1f} W", "满足"],
            ["9", "耐压舱结构安全储备比", "规范设计", f"TC4 六肋耐压舱（{ph_s['m_tc4_kg']:.2f} kg），双带板口径全 ≥ {ph_s['min_ccs_ratio']:.4f}", "满足"],
            ["10", "动力线缆最大电流", "按 ≤ 10 A 确定电压", f"额定 1800 W @ 255 V 为 {bat_s['i_1800W_255V_A']:.2f} A（1.2× 建议为 {bat_s['i_2160W_255V_A']:.2f} A）", "满足"],
        ],
        col_widths_cm=[1.2, 3.4, 3.2, 5.8, 1.8],
        font_pt=8.9,
        left_align_cols={1, 2, 3},
    )

    add_heading_custom(doc, "1.2 任务书假设条件与物理闭环设计口径", 2)
    add_body_p(
        doc,
        "为兼顾课程设计任务书四项硬性假设与真实水下航行器的流体/结构物理一致性，本方案在设计之初确立了以下统一工程口径：",
    )
    add_body_p(
        doc,
        f"中段耐压圆筒外壁本身构成 Ø500 mm 平滑外蒙皮；艏部（s = 0–420 mm）与后段（s = {dim['A_mm']:.0f}–{dim['CUT_mm']:.0f} mm）采用 2.0 mm 厚碳纤维环氧（CFRP，ρ = 1600 kg/m³，总重 {dim['fairing_mass_kg']:.2f} kg）薄壁流线外罩平滑包覆，并在底部开设 Ø116 mm 开孔 DVL 声窗及自由进排水孔；罩内配置 2.60 kg 6061-T6 铝合金承力骨架（艏部铅/浮材座、中体湿舱设备框及去流段连杆导向隔框/舵轴框/推进器安装环），骨架按安装质量预算计入。外罩内其余空间按任务书假设①由 LD 1000 实体浮材、配平压铅与可自由排干的透水腔构成，重量核算同时列明水下总排水量（{dim['M_disp_kg']:.2f} kg）与出水排干后的空气中干重（{dim['M_dry_in_air_kg']:.2f} kg）。",
        bold_prefix="（1）流线外罩、承力骨架与重量双口径：",
    )
    add_body_p(
        doc,
        "严格执行任务书假设②至④：进流段仅探入 1 个完整前半球封头，不布置其他承压设备；除推进器外，全部承压设备（耐压舱圆筒、后半球封头、DVL、侧扫电子舱、外置侧扫换能器及 3 台设计尺寸充油湿式舵机）均 100% 布置于平行中体段；去流段除艉部推进器外零半球封头、零其他承压设备，仅布置 2.0 mm 非承压流线外罩、铝合金骨架、双瓣浮力材块及泡水实心不锈钢推拉连杆。",
        bold_prefix="（2）承压设备分段布置严控：",
    )
    add_body_p(
        doc,
        "动力电池组与控制电池组可用能量总比例统一按 81%（90% 放电深度 × 90% 综合供电效率）计算；电芯电压曲线严格读取自附件 4 第 6 页图 5.4(1) 常温 0.2 C 实测曲线（4.20 / 3.70 / 3.62 / 3.55 / 3.00 V）；控制侧除任务书 4 项设备 130 W 外，显式计入 3 通道舵机平均功耗 12 W及 3 W 辅助预算（合计 145 W），推进侧同步耦合持续零横倾差动抑滚诱导阻力并迭代收敛至航程主算。",
        bold_prefix="（3）电池效率、电压依据与主动抑滚联算口径：",
    )

    # ==================== 第 2 章 ====================
    add_heading_custom(doc, "2 平台主尺度确定与总布置设计", 1)
    add_heading_custom(doc, "2.1 母型线型保留与变长主尺度确定", 2)
    add_body_p(
        doc,
        f"母型 AUV 外径 D_m = 260 mm、全长 L_m = 2340 mm（进流半椭球长 210 mm、去流抛物线段长 440 mm、平行中体长 1690 mm）。设计艇外径 D = 500 mm，等比放大系数 K = 500 / 260 = 1.923077。依据附件 5 变长思路，本方案完整保留母型等比放大后的进流段（L_nose = 403.85 mm，s ∈ [0, 403.85] mm）与去流段（完整长 846.15 mm）低阻线型，并根据耐压舱、后平行中体湿舱设备及 115 mm（r = 18 mm）高压水密接插件折弯空间需求，将平行中体段确定为 1270.00 mm（s ∈ [403.85, {dim['mid_end_mm']:.2f}] mm），从而得到基准艇长 L_base = {dim['L_base_mm']:.1f} mm。",
    )
    add_body_p(
        doc,
        f"为在去流段艉部嵌入安装昊野 TZ1050S 推进器，在艉尖截去 80.0 mm，截尾艇长 L_cut = {dim['CUT_mm']:.1f} mm（去流段剩余 {dim['tail_cut_mm']:.2f} mm），推进器前端与截尾段轴向共用 170.0 mm（安装起点 S_0 = {calc.S0:.1f} mm），推进器画册总长 355.9 mm，故含推进器整艇总长 L_tot = {dim['L_tot_mm']:.1f} mm。外罩与中段 TC4 圆筒共同形成全长 {dim['CUT_mm']:.1f} mm 的连续光滑回转体湿表面（截尾后 S_bare = {dim['s_bare_cut_m2']:.4f} m²）。",
    )

    add_heading_custom(doc, "2.2 干舱三维总布置、装配通道与闭合散热路径设计", 2)
    add_body_p(
        doc,
        f"耐压舱圆筒段长 L_cyl = {dim['L_cyl_mm']:.1f} mm，前圆筒端面置于 F = {dim['F_mm']:.1f} mm，后圆筒端面置于 A = {dim['A_mm']:.1f} mm。前半球封头（R250）按假设②探入进流段内（s = 225.0–475.0 mm），在 s = 225–420 mm 全重叠区间取 2001 点，其外壁距 2.0 mm 进流段 CFRP 外罩内壁最小净隙为 +{dim['bow_hemi_fairing_min_clr_mm']:.2f} mm。s = 420–475 mm 改用贴合前封头的变厚填平层，外半径 250 mm，厚度由 6.13 mm 渐减为零。其截面积为 π(475−s)²，按与外罩相同密度计重，贴合面按设计接触处理。后盖采用沉头式 R246 × 18 mm 螺栓法兰（距 2.0 mm 后外罩内壁 R248 留 +{dim['flange_fairing_clr_mm']:.2f} mm 径向装配净隙，彻底避免法兰刮碰外罩）与 R232 mm 后半球组合，后半球顶点止于 s = {dim['aft_hemi_end_mm']:.1f} mm，在其后方留出 {dim['mid_end_mm'] - dim['aft_hemi_end_mm']:.2f} mm 完整 Ø500 mm 平行中体湿舱空间。",
    )
    add_body_p(
        doc,
        f"干舱前部顺次布置 3 盘控制电池（C1–C3，依次 264、282、282 节，20.0 mm 芯距）与 5 盘动力电池（P1–P5，每盘 320 节，20.0 mm 芯距），盘距放宽至 {ic_s['disc_pitch_mm']:.1f} mm（裸芯端面净隙 {ic_s['disc_cell_end_gap_mm']:.1f} mm；显式计入双侧 2.0 mm FR-4 定位板、镍带母排与绝缘层后的真实盘厚 {ic_s['disc_thick_mm']:.0f} mm，盘间实留 {ic_s['disc_tray_end_gap_mm']:.1f} mm 装配间隙），控制组与动力组间设 12.0 mm 防火隔离带；8 盘电池整体中心下偏 Z = +{calc.Z_BAT:.1f} mm 以无增重提升静稳度 BG，最宽的 320 节动力盘裸电芯过 Ø430 mm 内环肋净隙 +{ic_s['min_disc_rib_clr_mm']:.2f} mm，计入外圈 3.0 mm FR-4 定位环与铝导热箍环后实算过肋净隙仍达 +{ic_s['min_disc_tray_rib_clr_mm']:.2f} mm（C1 含盘架距前半球内壁 +{ic_s['min_disc_tray_dome_clr_mm']:.2f} mm）。后部依次布置主控计算机（MAIN）、光纤惯导（INS，顶部隔热区）、双路稳压模块（DC1/DC2）、底部主干线槽（WIRE）、控制 BMS（BMSC，Z = −75 mm）、12 V 隔离电源（DC12，Z = −85 mm）、按 Orion BMS 2-84 官方实物外廓（241.3 × 170.7 × 60.2 mm、1.475 kg，保守取整 171 × 242 × 61 mm、1.48 kg）建模的动力 BMS（BMSP，置于 s = 1195 mm、Z = −138 mm，过肋净隙 +7.56 mm、距 INS +9.50 mm），以及位于后半球腔内的主接触器（CONT）与推进器驱动器（DRV），构成单向高压路径。表 2-1 列出了 8 盘电池与 10 件干舱设备的三维坐标与过肋/封头净隙。",
    )
    add_body_p(
        doc,
        f"在第五、六道肋之间（s = 1080–1180 mm）设置四个铝合金导热座，固定段占 R217–242.5 mm，冷靴坐标与箱体模型实时绑定校验。主控下方的左右两靴分别自向下垂线偏转 20°–30°，两侧稳压模块的冷靴自水平向下偏转 8°–18°。基楔贴箱固定，沿 s 从 R187 升至 R207。长 70 mm 的滑楔沿 1∶5 斜面自 s1080 平移至 s1110，外缘由 R209 升至 R215，压在固定座内侧的 2 mm 导热垫上。推入时过肋余量 6 mm。按局部径向分片近似，预紧、分片导向及限位待详设。驱动器后端 s = 1430 mm，采用 70 × 70 mm 随球面变厚冷鞍，其外接盒同步纳入主程序穿舱内端防撞校核。导热件与紧固预算合计 {revision['cooling_kg']:.3f} kg，逐件计入配平。",
    )
    add_body_p(doc, f"按 R = Σ[L/(kA)] + Σ[R″/A] + 1/(hA) 估算，铝、导热垫与 TC4 的导热系数分别取 167、3、6.7 W/(m·K)，海水侧 h = 1500 W/(m²·K)。取单界面附加面积热阻 2×10⁻⁴ m²·K/W 作为设计假设。主控与稳压支路计箱壁、楔面、铝座与钛壳三个接触界面，驱动支路计两个。主控双路并联，按 70 mm 有效接触长度和内缘弧宽计，40 W 时温升 {th_s['dT_main_40W']:.2f} ℃。稳压支路按控制总负载 145 W 均分（每路 72.5 W）实时计算损耗：按 90% 效率口径单路损耗 {th_s['p_dc_loss_90pct_W']:.2f} W、温升 {th_s['dT_dc_90pct']:.2f} ℃；按 TEP 150-4815WI 规格书 89% 典型效率保守核算，单路损耗 {th_s['p_dc_loss_89pct_W']:.2f} W、温升 {th_s['dT_dc_89pct']:.2f} ℃。驱动器损耗按输入的 5% 估计，3 / 4 kn 温升分别为 {th_s['dT_drv_3kn']:.2f} / {th_s['dT_drv_4kn']:.2f} ℃。接触热阻与预紧力需实测。",
    )

    h8, r8 = read_csv_rows(DATA_DIR / "08_舱内设备三维布局防撞与散热校核.csv")
    add_table_caption(doc, "表 2-1  干舱 8 盘电池与 10 件电子设备三维布置及净隙校核表")
    add_three_line_table(
        doc,
        ["代码", "部件名称", "X (mm)", "Y (mm)", "Z (mm)", "最大半径 (mm)", "过肋净隙 (mm)", "封头净隙 (mm)", "分区/热管理"],
        [[r[0], r[1], r[4], r[5], r[6], r[7], r[8], r[9], r[10]] for r in r8],
        col_widths_cm=[1.0, 3.8, 1.3, 1.0, 1.0, 1.5, 1.4, 1.4, 3.0],
        font_pt=7.8,
        left_align_cols={1, 8},
    )

    add_heading_custom(doc, "2.3 平行中体湿舱设备、对角穿舱走廊与 3 通道舵系布置", 2)
    add_body_p(
        doc,
        f"后平行中体湿舱（s = {dim['aft_hemi_end_mm']:.1f}–{dim['mid_end_mm']:.2f} mm）内集中布置 DVL（Ø112 × 170 mm，s = {calc.S_DVL:.0f} mm，Z = {calc.Z_DVL:.0f} mm，最外半径 {dim['dvl_outer_r_mm']:.2f} < 250 mm，端面朝下对准外罩 Ø116 mm 声窗）、侧扫电子舱（Ø110 × 134 mm 横置，s = {calc.S_SS_ELEC:.0f} mm，Z = {calc.Z_SS_ELEC:.0f} mm）以及 3 台集成直角侧出轴式 1000 m 级充油湿式舵机（{rud_s['servo_spec']}，s = {rud_s['servo_s_mm']:.0f} mm，后端面止于 1659.5 < {dim['mid_end_mm']:.2f} mm，落入平行中体段）。两只外置侧扫换能器（500 × 46 × 32 mm，25° 斜装，中心半径 266 mm，内面与筒壁相切，纵视投影高度 {calc.side_projection()[1]:.2f} mm）位于中段圆筒两侧下方（s = 595–1095 mm），其水密电缆沿耐压筒外侧专用低阻整流压条线槽平顺引入后半球接插件，避免裸线迎流。",
    )
    add_body_p(
        doc,
        f"为避免后半球穿舱接插件与正后方 DVL/侧扫电子舱的实体碰撞，将 4 处水密穿舱孔全部布置于后半球四个对角空档走廊（(Y, Z) = (±102, −103) 与 (±108, +101) mm）。内外孔口沿同一球面法向定位，将外部校验走廊按完整水密插头+锁紧套+出线护套+最小折弯半径放宽至 115 mm（法向直段 65 mm + 向后折弯段 50 mm，包络半径 18 mm），舱内按 25 mm 锁紧螺母/接线端包络（半径 14 mm）同步校核 10 件箱体与 DRV 曲面冷鞍。三维欧氏距离全遍历结果显示：外部 115 mm 包络距 DVL、侧扫电子舱、3 台舵机及外罩内壁的最小净隙仍达 +{ic_s['conn_ext_115mm_min_clr_mm']:.1f} mm（其中距 DVL 达 +{ic_s['conn_ext_dvl_min_clr_mm']:.1f} mm），舱内 25 mm 端接包络距箱体及冷鞍最小净隙达 +{ic_s['conn_int_25mm_min_clr_mm']:.1f} mm，高于 22 mm 设计目标。",
    )
    add_body_p(
        doc,
        f"三台直角侧出轴舵机后部 30 mm 集成直角减速头中心位于前轴 s = {calc.FRONT_AXIS:.1f} mm（仍在平行中体段内），实现输出轴与前摇臂共轴直驱，彻底消除额外 90° 外置转向联轴器的轴向干涉隐患：顶部方向舵机向下伸出 Z 轴直驱 9 mm 方向摇臂（工作面 Z = {calc.YAW_ROD_Z_START:.0f} mm，距舵机筒底留 10 mm 轴伸、销头净隙 +6.0 mm），Ø6 mm 方向连杆由 Z = {calc.YAW_ROD_Z_START:.0f} mm 微斜接至后轴 Z = {calc.YAW_ROD_Z_END:.0f} mm；左右水平舵机向内伸出 Y 轴直驱 25 mm 水平摇臂（工作面 |Y| = {calc.H_ROD_Y_START:.0f} mm，距舵机筒内壁留 10 mm 轴伸、销头净隙 +6.0 mm），两根 Ø6 mm 水平连杆由 |Y| = {calc.H_ROD_Y_START:.0f} mm 微斜收至后轴 |Y| = {calc.H_ROD_Y_END:.0f} mm。后轴位于 s = {calc.RUD_AXIS_S:.2f} mm，s = 1920 mm 处采用内径 11 mm 可摆滑套导向。详见图 1、表 2-2 和图 1b。",
    )

    add_figure_block(
        doc,
        FIG_DIR / "fig1_general_arrangement.png",
        "图 1  1000 m 级 Ø500 mm 回转体 AUV 总布置与分站位横剖面图（含 2.0 mm 外罩、对角接插件走廊与双瓣浮材槽）",
        width_cm=15.4,
    )

    add_table_caption(doc, "表 2-2  全艇关键三维包络与装配净隙校核汇总表")
    add_three_line_table(
        doc,
        ["校核项", "几何位置与三维约束描述", "实算最小净隙 (mm)", "结论"],
        [
            ["前半球与进流段外罩内壁", f"R250 前半球 (F={dim['F_mm']:.0f}) 至 2.0 mm 进流外罩内壁", f"+{dim['bow_hemi_fairing_min_clr_mm']:.2f}", "无干涉"],
            ["后盖法兰与后外罩内壁", "R246 × 18 沉头法兰至 2.0 mm 后外罩内壁 (R248)", f"+{dim['flange_fairing_clr_mm']:.2f}", "无干涉"],
            ["DVL 外缘与主艇体包络", f"DVL (Ø112×170) s={calc.S_DVL:.0f}, Z={calc.Z_DVL:.0f}, R={dim['dvl_outer_r_mm']:.2f}<250", f"+{ic_s['dvl_radial_clr_mm']:.2f}", "开孔声窗"],
            ["后半球与后平段湿舱", f"后半球顶点 s={dim['aft_hemi_end_mm']:.0f} 至 DVL 前端 s={calc.S_DVL-56:.0f}", f"+{(calc.S_DVL-56)-dim['aft_hemi_end_mm']:.2f}", "无干涉"],
            ["4 处穿舱外部 115 mm 插头走廊", "插头+锁紧套+折弯 (65+50 mm, r=18) 至湿舱设备/外罩", f"+{ic_s['conn_ext_115mm_min_clr_mm']:.1f} (距DVL +{ic_s['conn_ext_dvl_min_clr_mm']:.1f})", "无干涉"],
            ["4 处穿舱舱内 25 mm 端接包络", "内侧螺母与线束 (25 mm, r=14) 至箱体及 DRV 冷鞍", f"+{ic_s['conn_int_25mm_min_clr_mm']:.1f}", "无干涉"],
            ["干舱 10 件设备两两净隙", f"含 Orion BMS 2-84 实物包络，45 对盒最小间距（{ic_s['min_dry_box_pair_names']}）", f"+{ic_s['min_dry_box_pair_mm']:.2f}", "无干涉"],
            ["8 盘电池过肋与端面净隙", f"裸芯 / 含3mm盘箍过肋；盘距{ic_s['disc_pitch_mm']:.0f}(盘厚{ic_s['disc_thick_mm']:.0f})端面隙", f"+{ic_s['min_disc_rib_clr_mm']:.2f}(含箍+{ic_s['min_disc_tray_rib_clr_mm']:.2f}) / +{ic_s['disc_tray_end_gap_mm']:.1f}", "无干涉"],
            ["第 3 块浮材与后穿舱口", f"块 3 止于 s={ic_s['block3_end_mm']:.0f} 至最近穿舱孔 s={ic_s['nearest_conn_s_mm']:.2f}", f"+{ic_s['block3_to_conn_axial_gap_mm']:.2f}", "无干涉"],
            ["方向舵连杆与双瓣浮材槽", "Ø6 杆中位 Y=9，Z=−123→−100，槽壁 Y=±15", f"+{ic_s['rudder_rod_lateral_clr_mm']:.2f}（最近侧）", "无干涉"],
            ["斜收水平连杆与外罩内壁", "Z=+25，|Y|=103→82 mm 经 s=1920 导向框至 0.25c 舵轴", f"+{ic_s['horiz_rod_fairing_min_clr_mm']:.2f}", "无干涉"],
            ["直角侧出轴前摇臂与舵机/湿舱", f"前轴 s={calc.FRONT_AXIS:.1f}，销头距舵机筒 / 距 DVL 轴向", f"+{val['水平前摇臂销头至舵机筒体']:.1f} / +{val['水平前摇臂至DVL轴向']:.1f}", "无干涉"],
            ["0.25c 舵轴摇臂摆动净隙", "水平臂扫掠至罩 / 至电机径向投影下界", f"+{ic_s['crank_outer_fairing_clr_mm']:.2f} / +{ic_s['crank_motor_tube_clr_mm']:.2f}", "无干涉"],
            ["前配平铅 8 角点三维包络", "s=255, |Y|=42, Z=188 距外罩内壁 / 距前半球", f"+{ic_s['bow_lead_min_fairing_clr_mm']:.2f} / +{ic_s['bow_lead_min_hemi_clr_mm']:.2f}", "零越界"],
            ["后配平铅 8 角点三维包络", "s=1760, |Y|=48, Z=184 距去流段外罩内壁", f"+{ic_s['aft_lead_min_fairing_clr_mm']:.2f}", "零越界"],
        ],
        col_widths_cm=[3.9, 6.7, 3.2, 1.6],
        font_pt=8.4,
        left_align_cols={0, 1},
    )
    add_heading_custom(doc, "2.4 关键接口及运动包络复核", 2)
    add_figure_block(doc,FIG_DIR/'fig5_interfaces.png',"图 1a  艏部收口、导热座、穿舱孔与推进器分段包络（尺寸单位 mm）",width_cm=15.4)
    add_body_p(doc, f"舵根沿艇体径向外移 3 mm，采用闭合尾缘 NACA 0012 厚度分布。绕 1/4 弦长轴从 −15° 到 +15° 每 0.25° 扫描一次，每片取 1001 个弦向站位、21 个厚度点。舵根对艇体的最小径向间隙为 {val['舵根全厚扫掠']:.2f} mm，舵梢对 R250 的最小间隙为 {val['舵梢全厚扫掠']:.2f} mm。再按各站最靠前位置估计，舵根间隙保守下界 {revision['root_bound_mm']:.2f} mm。四片舵体积分排水 {revision['rudder_L']:.4f} L。")
    add_body_p(doc, f"推进器按附件 3 第 45 页的 0–1500 m 型分段。电机筒 Ø94 mm，截尾处径向余量 {revision['motor_mm']:.2f} mm。导管最大外径 Ø243.5 mm，前缘 s = 2501.4 mm，距截尾 {revision['duct_mm']:.1f} mm。图中尾轴为示意。按可加长出线，在 s ≈ 2378 mm 处沿左下 45° 空档出线，假设护套半径 6 mm、弯曲半径 25 mm，转向艇艏后中心半径 79 mm。弯头与罩内壁保守余量 {val['假设电缆弯头至内壁保守余量']:.2f} mm，实际出线弯曲半径、支撑辐条、安装环、紧固件及活动关节待按采购图复核。")
    add_body_p(doc, f"附件表 11 共列出 {len(checks)} 项零硬编码复核（全部动态读取主程序参数）。穿舱端接按内球半径减去轴向伸入量计算，并对离散采样扣除半步距离。计入冷鞍外接盒后，内端 25 mm 最小保守净隙 {min(v for k,v in val.items() if '内端25mm对' in k):.2f} mm。DVL 相对外形半径余量仅 0.63 mm，Ø116 声窗与 Ø112 本体同心时单侧余 2 mm，需分别控制径向定位与孔位偏差。")

    add_heading_custom(doc,'2.5 舵机传动与冷靴装配',2)
    add_figure_block(doc,FIG_DIR/'fig6_motion.png','图 1b  两类摇臂的中位与极限位置、冷靴局部轴向截面',width_cm=15.4)
    add_body_p(doc,f"在 ±15° 范围取 301 个角度，连杆取 801 点。方向舵铰点的轴向位移为 9 sin δ，横向偏置为 9 cos δ，杆身至槽壁至少 3 mm，含 4 mm 半径销头的保守余量为 2 mm。水平舵相应位移为 25 sin δ 和 25 cos δ（Z 向）。滑套内最小剩余间隙分别为 {val['方向导向套内余量']:.2f} 和 {val['水平导向套内余量']:.2f} mm。")
    add_body_p(doc,f"短方向臂需要更大的杆力。用第 4 章升力线模型估算两片方向舵在 15° 的合力，假设铰矩臂为 0.05 倍弦长，考虑斜杆方向余弦后，4 kn、5 kn 分别约需 {calc.yaw_force(4)[1]:.1f} N、{calc.yaw_force(5)[1]:.1f} N。水平舵按每杆驱动单片计算，有效力臂下限 {val['水平舵有效力臂']:.2f} mm，对应两档杆力 {calc.pitch_force(4)[1]:.1f}、{calc.pitch_force(5)[1]:.1f} N。初选每杆静载预算 {calc.ROD_BUDGET_N:.0f} N，仅作选型目标，未计摩擦、冲击及失速。舵机选型须复核输出力矩、堵转电流及联轴结构。12 W 为巡航平均预算。")
    add_body_p(doc,f"舵体排水、干质量与自由水扣除均取积分中心 s = {revision['rudder_centroid_mm']:.2f} mm。三路连杆及端件共 0.95 kg，按三路等质量分配到各自中位端点的几何中点。")

    # ==================== 第 3 章 ====================
    add_heading_custom(doc, "3 1000 m 级 TC4 环肋耐压舱结构设计书", 1)
    add_heading_custom(doc, "3.1 设计压力口径、材料参数与从头几何质量积分", 2)
    add_body_p(
        doc,
        f"依据任务书要求采用“内环肋圆柱壳 + 双半球形封头”组合结构，并在课程设计中参照中国船级社（CCS）《潜水系统和潜水器入级规范》[3]按 1050 m 计算深度开展校核：静水设计外压 P = ρgH_d = {ph_s['P_design_MPa']:.3f} MPa，按 CCS 规范取 1.5 倍压力系数得规范计算压力 P_j = 1.5 P = {ph_s['P_calc_MPa']:.3f} MPa，整体失稳屈曲许用限值 1.2 P_j = {ph_s['P_glob_lim_MPa']:.3f} MPa（全文与表 3-2 保持完全统一压力口径）。材料选用 TC4（Ti-6Al-4V）钛合金：屈服强度 σ_s = 825 MPa，弹性模量 E = 110 GPa，密度 ρ_Ti = 4430 kg/m³，全表面计入 0.30 mm 腐蚀/加工减薄裕量（环肋双侧减薄 0.60 mm）及 0.01 塑性修正惩罚余量。",
    )
    add_body_p(
        doc,
        f"综合内部 74.0 mm 电池盘距与双带板口径整体失稳要求，确定 TC4 六肋耐压舱几何尺寸：圆筒外径 D_o = 500.0 mm、筒段长度 L_cyl = {dim['L_cyl_mm']:.1f} mm、筒壳壁厚 T = {ph_s['T_shell_mm']:.1f} mm（内半径 242.5 mm）；内部均布 N = {ph_s['N_rib']} 道矩形内环肋，肋高 H = 27.5 mm（过肋内净径 Ø430.0 mm），肋宽 B = {ph_s['B_rib_mm']:.1f} mm，等效计算长度 L_eq = L_cyl + 0.8 R_o = 960.0 mm，肋距 L_bay = {ph_s['L_bay_mm']:.2f} mm；前、后半球名义壁厚 S = {ph_s['S_head_mm']:.1f} mm（前半球 R250 焊接，后半球 R232 经 R246 × 18 mm 沉头法兰与 20 mm 筒端整体法兰环通过 24 × M8 钛螺栓及双道 O 形圈可拆密封）。耐压舱按几何积分，四个法向孔按圆柱体扣重，螺栓、密封与焊缝另计 2 kg 预算（见表 3-1）：壳体总成计算质量 {ph_s['m_tc4_kg']:.2f} kg，重心 s = {ph_s['s_tc4_mm']:.2f} mm（X = −{ph_s['s_tc4_mm']:.2f} mm）。",
    )

    h10, r10 = read_csv_rows(DATA_DIR / "10_TC4耐压舱从头几何质量重心分解表.csv")
    add_table_caption(doc, "表 3-1  TC4 六肋耐压舱从头几何质量与重心分解表")
    add_three_line_table(
        doc,
        ["结构部件名称", "几何积分质量 (kg)", "轴向重心 s (mm)", "SNAME 坐标 X (mm)"],
        r10,
        col_widths_cm=[6.8, 2.8, 2.9, 2.9],
        font_pt=9.0,
        left_align_cols={0},
    )

    add_heading_custom(doc, "3.2 CCS 规范十项强度与双带板口径稳定性校核", 2)
    add_body_p(
        doc,
        f"记腐蚀后有效筒厚 t = 7.20 mm、中面半径 R = 246.40 mm、单肋有效截面积 F_rib = (11.0 − 0.6)(27.5 − 0.3) = 282.88 mm²。肋间失稳压力 P_bay、整体失稳压力 P_global 与半球封头失稳压力 P_head 按下式计算：",
    )
    add_formula_p(doc, "P_e1 = 0.6 E (t / R)² / (u − 0.37)，  P_bay = 0.75 C_s1 P_e1 ≥ P_j = 15.832 MPa", "3-1")
    add_formula_p(doc, "P_e2 = min_n { [E / (n² − 1 + 0.5 α²)] · [ (t/R) α⁴ / (α² + n²)² + I_rib (n² − 1)² / (R³ L_bay) ] }", "3-2")
    add_formula_p(doc, "P_global = 0.83 C_s2 P_e2 ≥ 1.2 P_j = 18.998 MPa，  P_head = 0.84 C_s C_z E C² ≥ P_j", "3-3")
    add_body_p(
        doc,
        f"针对单肋组合截面惯性矩 I_rib 的带板有效宽度取值，本设计同时按两种带板宽度进行对比：① 保守有效带板宽口径（主控校核）：取 l_e = min(L_bay, L_bay·F_1(θ), 1.56(Rt)^(1/2)) = {ph_s['l_eff_mm']:.2f} mm（其中 F_1(θ) 为壳板弯矩衰减折减因子），得 I_rib = {ph_s['I_rib_le_mm4']:.1f} mm⁴、P_e2 = {ph_s['Pe2_le_MPa']:.2f} MPa、P_global = {ph_s['Pglobal_le_MPa']:.2f} MPa，相对 1.2 P_j = 19.00 MPa 的安全储备比达 {ph_s['glob_ratio_le']:.3f} ≥ 1.15；② CCS 2018 §4.3.2.1 整跨肋距口径（l = {ph_s['L_bay_mm']:.2f} mm）：得 I_rib = {ph_s['I_rib_l_mm4']:.1f} mm⁴、P_e2 = {ph_s['Pe2_l_MPa']:.2f} MPa、P_global = {ph_s['Pglobal_l_MPa']:.2f} MPa，安全储备比达 {ph_s['glob_ratio_l']:.3f}。表 3-2 与图 2 表明，全部十项安全储备比均 ≥ {ph_s['min_ccs_ratio']:.4f}，双口径均满足本方案取值要求。",
    )
    add_body_p(doc,"CCS 2018 第 4.1.1.1 条以钢质结构为基础。TC4 代入是课程类比，其他材料需另行认可。压力系数参见第 4.1.2.3 条。按第 4.3.3 节图线，在本方案 u≈2.094、β≈3.491 附近，取 K₁、K₂、Kₗ 为 1.10、1.50、0.75 作为工程包络。取值留有读图余量，肋距、壁厚或截面改变后需重新查图。"

    )

    h2, r2 = read_csv_rows(DATA_DIR / "02_TC4六肋耐压舱CCS十项校核.csv")
    add_table_caption(doc, "表 3-2  TC4 六肋耐压舱 CCS 规范十项强度与双带板口径稳定性校核表")
    add_three_line_table(
        doc,
        ["校核项目", "计算值 (MPa)", "许用值 (MPa)", "安全储备比", "校核结果"],
        r2,
        col_widths_cm=[6.2, 2.3, 2.3, 2.4, 2.2],
        font_pt=8.7,
        left_align_cols={0},
    )

    add_figure_block(
        doc,
        FIG_DIR / "fig4_hull_battery.png",
        "图 2  TC4 六肋耐压舱 CCS 十项安全储备比与动力电池盘 P1（320 节）截面排布图",
        width_cm=15.0,
    )

    add_heading_custom(doc, "3.3 对角穿舱开孔等面积补强与插头净隙核算", 2)
    add_body_p(
        doc,
        f"后半球封头 4 处水密接插件均布置于对角走廊区，按压力容器等面积补强法 η_reinf = [(D_b − d)(H_b − S)] / (d·S) ≥ 1.25 设计锻造补强凸台。需特别说明：TZ1050S 画册标注原配 8 芯 MCBH8M 接插件，而常规 SubConn Micro MCBH8M 额定仅 300 V / 5 A/pin，本艇 80S 动力组满电电压为 336 V、额定 1800 W @ 255 V 电流为 7.06 A（1.2× 建议 8.47 A），因此左下 Ø20 推进器动力穿舱口须选用绝缘耐压 ≥ 600 V 且采用双针并联载流（≥ 10 A/极）的高压兼容水密穿舱件（或厂商高压灌封改型）。表 3-3 汇总了 4 处开孔的补强比、质量以及外部 115 mm（r = 18 mm）插头/折弯走廊与舱内 25 mm 端接包络的实算最小净隙。计入 4 处凸台与水密接插件（{ph_s['m_tc4_plus_4openings_kg'] - ph_s['m_tc4_kg']:.2f} kg）后，耐压舱总成总重为 {ph_s['m_tc4_plus_4openings_kg']:.2f} kg。",
    )

    h9, r9 = read_csv_rows(DATA_DIR / "09_耐压舱4处穿舱开孔与MCBH8M净隙清单.csv")
    add_table_caption(doc, "表 3-3  耐压舱 4 处对角穿舱开孔补强与外部 115 mm 插头走廊三维净隙清单")
    add_three_line_table(
        doc,
        ["方位", "接插件名称", "孔径", "凸台", "补强比", "s (mm)", "总重(kg)", "外115mm净隙", "距DVL", "内25mm净隙"],
        [[r[0], r[1], r[2], r[3], r[4], r[5], r[8], f"+{r[9]}", f"+{r[10]}", f"+{r[11]}"] for r in r9],
        col_widths_cm=[1.7, 3.0, 0.9, 1.4, 1.2, 1.4, 1.3, 1.6, 1.3, 1.6],
        font_pt=7.8,
        left_align_cols={0, 1},
    )

    add_heading_custom(doc,"3.4 前后封头及后盖局部应力",2)
    front,rear=revision['heads']
    local=revision['local']
    add_body_p(doc,f"按外半径分别计算，前封头 R250 与后盖 R232 的有效厚度均为 6.20 mm。设计压力下平均膜应力分别为 {front['Mhead']:.2f}、{rear['Mhead']:.2f} MPa，限值 550 MPa。失稳压力分别为 {front['Phead']:.2f}、{rear['Phead']:.2f} MPa，均高于计算压力。详见数据表 13。")
    add_body_p(doc,"参照第 4.7.4.1 条，以孔缘及凸台连接处壳体中面环向压应力绝对值作课程筛查。每类孔单独建立轴对称四节点实体模型，取泊松比 0.34，按计算压力对外表面加载，封堵端推力等效分布于凸台环面。截断处施加完整厚球壳解析位移。")
    add_table_caption(doc,"表 3-4  后盖中面环向应力绝对值（MPa）")
    add_three_line_table(doc,["孔径 / mm","厚向层数","截断半径 / mm","孔缘","连接处","控制值"],[[str(x['hole']),str(x['n']),str(x['edge']),f"{x['bore']:.2f}",f"{x['joint']:.2f}",f"{x['stress']:.2f}"] for x in local if x['hole']],col_widths_cm=[2.6,2.4,3.5,2,2.5,2.5],font_pt=9,left_align_cols={0})
    add_body_p(doc,f"无孔球壳对照值为 {local[1]['stress']:.4f} MPa，解析值 {local[1]['exact']:.4f} MPa。厚向加密及改变截断半径引起的差异均在 5% 内。因本模型提取壳体中面环向膜应力，故从严采用规范纯膜应力限值 0.85 σ_s = {local[1]['limit']:.2f} MPa（而非含局部弯曲的 1.15 σ_s）：各工况最大值 {max(x['stress'] for x in local):.2f} MPa，安全储备比达 {min(x['ratio'] for x in local):.3f} ≥ 1.15。模型未计四孔耦合、焊趾与圆角峰值及局部非线性屈曲。网格与结果见数据表 12。")

    add_heading_custom(doc, "4 直航阻力估算、主动抑滚分析与推进器选型", 1)
    add_heading_custom(doc, "4.1 母型傅汝德换算与课件半经验附体阻力计算", 2)
    add_body_p(
        doc,
        f"由于本艇配置了 2.0 mm CFRP 连续流线外罩，全艇在水下完整保持母型放大后的平滑回转体外形，满足采用任务书附件 5 傅汝德换算法的流体物理前提。母型湿表面积 S_m = 1.7820 m²，设计艇截尾后裸湿表面积 S_bare = {dim['s_bare_cut_m2']:.4f} m²（L_cut = {dim['CUT_mm']/1000:.3f} m），按式 (4-1) 由母型 1–5 kn 试验数据换算裸艇体阻力；附体阻力严格按课程讲义 §3.2.7.3 半经验公式[4]分项核算：① 4 片 NACA 0012 十字尾舵（s = {rud_s['rudder_s0_mm']:.0f}–{rud_s['rudder_s1_mm']:.0f} mm，弦长 c = {rud_s['rudder_chord_mm']:.0f} mm，相对厚度 0.12，梢部 244.0 < 250 mm，数值积分外露总面积 A_rud = {rud_s['rudder_exposed_area_mm2']/1e6:.6f} m²），按式 (4-2) 计算；② 2 只外置侧扫换能器（迎流面积 0.002944 m²，C = 1.05），按式 (4-3) 计算：",
    )
    add_formula_p(doc, "R_hull = 0.5 ρ V² S_bare [ C_f(Re_s) + C_r(V_m) ]，  V_m = V · (L_m / L_cut)^(1/2)", "4-1")
    add_formula_p(doc, "R_rud = 0.5 ρ V² A_rud · [ 2 + 8(t/c) + 120(t/c)^4.5 ] · [ 0.08 / (lg Re_c − 2)² ]", "4-2")
    add_formula_p(doc, "R_sonar = 0.5 ρ V² A_s C，  R_base = R_hull + R_rud + R_sonar", "4-3")
    add_body_p(
        doc,
        "在 V ∈ [1.021, 5.000] kn 范围内，对应母型航速 V_m ∈ [1.000, 4.897] kn，100% 落于母型 1–5 kn 试验数据域内（零外推）。表 4-1 汇总了各航速下的直航阻力分解结果。",
    )

    h3, r3_csv = read_csv_rows(DATA_DIR / "03_阻力航速曲线与课件附体分项.csv")
    add_table_caption(doc, "表 4-1  AUV 基础直航阻力与附体阻力分项计算表（1.02–5.00 kn 零外推）")
    add_three_line_table(
        doc,
        ["航速 (kn)", "速度 (m/s)", "母型速 (kn)", "雷诺数 Re", "裸艇体 (N)", "4尾舵 (N)", "2侧扫 (N)", "基础总阻 (N)", "有效功率 (W)"],
        [[f"{float(r[0]):.2f}", r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]] for r in r3_csv],
        col_widths_cm=[1.4, 1.5, 1.6, 2.0, 1.8, 1.6, 1.6, 1.9, 2.0],
        font_pt=8.4,
        left_align_cols=set(),
    )

    add_heading_custom(doc, "4.2 持续零横倾主动抑滚水动力推导与舵角裕度优化", 2)
    r3k = rud_s["roll_3kn"]
    r4k = rud_s["roll_4kn"]
    add_body_p(
        doc,
        f"单桨反扭矩 Q_prop = 0.88 P_in / ω 在 3 kn 下约 {r3k['q_prop_Nm']:.3f} N·m，本艇静水复原刚度 K_φ = W·BG = {r3k['k_phi_Nm_rad']:.2f} N·m/rad 已可将 3 kn 被动横倾限制在 {r3k['phi_passive_deg']:.2f}°。为进一步保证侧扫声呐零横倾平稳成像并克服小展长尾舵稳态偏角过大的缺陷，本方案将十字尾舵合理后移至去流段较细处（s = 2210–2335 mm，弦长 125 mm，梢部 244 mm 仍严守 Ø500 mm 包络），使单片外露平均展长为 {calc.RUD_H_TIP-calc.rudder_geometry().avg:.2f} mm、有效展弦比 AR_e = {r3k['ar_eff']:.3f}、升力线斜率 C_Lα = {r3k['cl_alpha']:.3f} rad⁻¹、压力中心力臂 r_cp = {r3k['r_cp_m']:.4f} m。经与推进器特性迭代收敛（误差 < 10⁻⁶ N），3 kn 与 4 kn 实现持续零横倾仅需水平舵差动偏转 ±{r3k['delta_zero_roll_deg']:.2f}° 与 ±{r4k['delta_zero_roll_deg']:.2f}°，按 ±15° 有效不失速范围计仍保留 +{r3k['pitch_margin_to_15deg']:.2f}° / +{r4k['pitch_margin_to_15deg']:.2f}° 充足同向俯仰机动余量，且诱导增阻低至 +{r3k['dr_induced_N']:.3f} N / +{r4k['dr_induced_N']:.3f} N（见表 4-2）。",
    )

    add_table_caption(doc, "表 4-2  3 kn 与 4 kn 持续零横倾主动抑滚水动力迭代收敛参数表")
    add_three_line_table(
        doc,
        ["工况航速", "反扭矩 (N·m)", "被动横倾 (°)", "零横倾差动角 (°)", "俯仰余量(至15°)", "单舵铰链力矩 (N·m)", "诱导增阻 ΔR_i (N)"],
        [
            ["3.00 kn (巡航)", f"{r3k['q_prop_Nm']:.3f}", f"{r3k['phi_passive_deg']:.2f}", f"±{r3k['delta_zero_roll_deg']:.2f}", f"+{r3k['pitch_margin_to_15deg']:.2f}°", f"{r3k['t_hinge_each_Nm']:.4f}", f"+{r3k['dr_induced_N']:.3f}"],
            ["4.00 kn (高速)", f"{r4k['q_prop_Nm']:.3f}", f"{r4k['phi_passive_deg']:.2f}", f"±{r4k['delta_zero_roll_deg']:.2f}", f"+{r4k['pitch_margin_to_15deg']:.2f}°", f"{r4k['t_hinge_each_Nm']:.4f}", f"+{r4k['dr_induced_N']:.3f}"],
        ],
        col_widths_cm=[2.3, 2.0, 2.0, 2.3, 2.4, 2.4, 2.0],
        font_pt=8.7,
        left_align_cols={0},
    )

    add_heading_custom(doc, "4.3 推进器选型、画册匹配与 10 A 线缆过流校核", 2)
    add_body_p(
        doc,
        f"依据附件 3《昊野水下推进器产品画册》[5]（第 45 页），选用 0–1500 m 耐压级 TZ1050S 直流无刷导管推进器：额定电压 300 V DC（允许 255–345 V），额定最大输入功率 1800 W，最高转速 1750 rpm，总长 355.9 mm，画册标注连接器型号 MCBH8M（本艇动力穿舱口按 336 V 满电及双针并联载流要求选用 ≥ 600 V 高压兼容穿舱件）；按画册实标 0–1500 m 级空中重 8.0 kg、水中重 6.4 kg，其真实排水体积严格取 (8.0 − 6.4) / 1.025 = {dim['v_prop_tot_L']:.3f} L。表 4-3 与图 3 给出了含持续抑滚增阻的画册匹配结果：3.00 kn 巡航输入电功率 {prop_s['P3_W']:.2f} W（{prop_s['rpm3']:.1f} rpm）；4.00 kn 仅需 {prop_s['P4_W']:.2f} W（{prop_s['rpm4']:.1f} rpm）；在 5.00 kn 零外推上限处输入功率仅 {prop_s['P_noext_W']:.2f} W < 1800 W、转速 {prop_s['rpm_noext']:.1f} rpm < 1750 rpm，4 kn 工况满足任务书。5 kn 仅为曲线预测，距转速上限仅余约 6 rpm。最低允许电压 255 V 下额定 1800 W 电流为 {bat_s['i_1800W_255V_A']:.2f} A（计 95% 驱动效率 {bat_s['i_1800W_255V_esc95_A']:.2f} A），按画册 1.2 倍电源输出建议（2160 W）校核亦仅 {bat_s['i_2160W_255V_A']:.2f} A（计 95% 驱动 {bat_s['i_2160W_255V_esc95_A']:.2f} A），均严格小于 10 A。",
    )

    h4, r4_csv = read_csv_rows(DATA_DIR / "04_TZ1050S推进器画册匹配与10A校核.csv")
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
    add_heading_custom(doc, "5.1 电芯选型与双电池组成组参数", 2)
    add_body_p(
        doc,
        "依据附件 4《二次锂电池选型手册（752 厂）》[6]，动力与控制电池组统一选用圆柱型锂离子电芯 ICR18650（标称 3.7 V / 2.2 Ah，8.14 Wh，Ø18.3 × 65.2 mm，45.5 g）。直接读取附件 4 第 6 页图 5.4(1) 常温 0.2 C 实测放电曲线：满电 4.20 V、标称 3.70 V、80% DoD 约 3.62 V、90% DoD 约 3.55 V、放电截止 3.00 V。巡航实际放电倍率仅 0.02–0.05 C。",
    )
    add_body_p(
        doc,
        f"动力电池组选定 {calc.S_PROP}S{calc.P_PROP}P（{calc.N_PROP_CELLS} 节，5 盘 × 320 节，20.0 mm 芯距，74.0 mm 盘距，裸芯过肋 +{ic_s['min_disc_rib_clr_mm']:.2f} mm / 含 3 mm 盘箍 +{ic_s['min_disc_tray_rib_clr_mm']:.2f} mm）：满电 336.0 V ≤ 345 V，标称 296.0 V 正对 300 V 额定电压，90% DoD 电压 284.0 V ≥ 255 V（裕度 +29.0 V），全压范围 240.0–336.0 V，BMS 欠压停机点设于 255.0 V。控制电池组选定 {calc.S_CTRL}S{calc.P_CTRL}P（{calc.N_CTRL_CELLS} 节，264 + 282 + 282 节，20.0 mm 芯距）：全压 36.0–50.4 V（90% DoD 42.6–50.4 V，标称 44.4 V），经双路稳压输出 24 V 供给 130 W 探测控制设备与 12 W 舵机及 3 W 辅助预算（合计 145 W）。按每 69 节组成一个并联组，再串联 12 组。第一盘取第二盘 12 节补足 4 组，第二盘余下 270 节由第三盘补 6 节，第三盘余下 276 节组成末 4 组。跨盘母排须复核绝缘和均流。完整参数见表 5-1。",
    )

    add_table_caption(doc, "表 5-1  动力电池组与控制电池组成组参数汇总表")
    add_three_line_table(
        doc,
        ["参数项", "控制电池组", "动力电池组", "双组总计/备注"],
        [
            ["电芯型号", "ICR18650 (3.7 V / 2.2 Ah)", "ICR18650 (3.7 V / 2.2 Ah)", "752 厂圆柱锂离子电芯"],
            ["串并联配置", f"{calc.S_CTRL}S{calc.P_CTRL}P", f"{calc.S_PROP}S{calc.P_PROP}P", "物理分区 + 12 mm 防火带"],
            ["电芯数量 / 盘数", f"{calc.N_CTRL_CELLS} 节（264 + 282 + 282 节）", f"{calc.N_PROP_CELLS} 节（5 盘 × 320 节）", f"共 {calc.TOTAL_CELLS} 节（8 盘，盘距 74 mm）"],
            ["裸芯质量 (kg)", f"{calc.N_CTRL_CELLS * calc.M_CELL:.2f}", f"{calc.N_PROP_CELLS * calc.M_CELL:.2f}", f"合计 {calc.TOTAL_CELLS * calc.M_CELL:.2f} kg"],
            ["标称电压 (V)", "44.4", "296.0", "直配 300 V 推进器"],
            ["全压范围 (3.00–4.20 V)", "36.0–50.4 V", "240.0–336.0 V", "动力 BMS 欠压停机 255.0 V"],
            ["90% DoD 工作电压 (3.55–4.20 V)", "42.6–50.4 V", "284.0–336.0 V", "完全落入 255–345 V 窗"],
            ["标称总能量 (Wh)", f"{bat_s['e_ctrl_nom_Wh']:.2f}", f"{bat_s['e_prop_nom_Wh']:.2f}", f"合计 {bat_s['e_ctrl_nom_Wh'] + bat_s['e_prop_nom_Wh']:.2f} Wh"],
            ["可用总能量 (81%, Wh)", f"{bat_s['e_ctrl_use_Wh']:.2f}", f"{bat_s['e_prop_use_Wh']:.2f}", f"合计 {bat_s['e_ctrl_use_Wh'] + bat_s['e_prop_use_Wh']:.2f} Wh"],
            ["最大工作/额定电流 (A)", f"{bat_s['ctrl_battery_A']:.2f} A（36 V，效率 90%）" , "7.06 A（1800 W @ 255 V）", "全部满足 ≤ 10 A"],
        ],
        col_widths_cm=[4.2, 3.6, 3.8, 3.8],
        font_pt=8.7,
        left_align_cols={0, 3},
    )

    add_heading_custom(doc, "5.2 双电池组航程估算与巡航速度确定", 2)
    add_body_p(
        doc,
        "按附件 5 双电池组航程公式 (3.132)–(3.134)，AUV 有效航程取动力与控制续航的较小值：",
    )
    add_formula_p(doc, "R_AUV = min(T_1, T_2) · V = min( E_1 / P_prop(V),  E_2 / P_ctrl ) · V", "5-1")
    add_body_p(
        doc,
        f"式中 E_1 = {bat_s['e_prop_use_Wh']:.2f} Wh、E_2 = {bat_s['e_ctrl_use_Wh']:.2f} Wh，P_ctrl = 145.0 W。表 5-2 与图 4 给出了 3.0–5.0 kn 航程结果。选定巡航航速为 3.00 kn：控制侧续航 {res['range_rows'][0]['t_ctrl_h']:.2f} h、航程 {bat_s['range_ctrl_3kn_km']:.2f} km；动力侧含持续抑滚收敛增阻续航 {res['range_rows'][0]['t_prop_h']:.2f} h、航程 {bat_s['range_prop_3kn_coupled_km']:.2f} km（不计抑滚基础对照 {bat_s['range_prop_3kn_base_km']:.2f} km）；动力组先达到可用能量上限（两组航程差 {abs(bat_s['range_prop_3kn_coupled_km'] - bat_s['range_ctrl_3kn_km']):.2f} km），整艇有效航程达 {bat_s['range_auv_3kn_km']:.2f} km ≥ 200 km。",
    )

    h5, r5_csv = read_csv_rows(DATA_DIR / "05_双电池81pct可用率与航程表.csv")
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
        f"图 4  AUV 双电池组航程-航速特性曲线（巡航 3.00 kn 有效航程 {bat_s['range_auv_3kn_km']:.2f} km）",
        width_cm=13.5,
    )
    add_body_p(doc, f"固定放电深度 90%，若两路供电效率均由 90% 降至 89%，3 kn 有效航程为 {val['3kn全设备航程 效率89%']:.2f} km。若进一步降至 87%，则仅约 {bat_s['range_auv_3kn_km']*87/90:.2f} km。航程达标依赖实测效率、海流与附体阻力。")
    # ==================== 第 6 章 ====================
    add_heading_custom(doc, "6 三维重心、浮心计算与中性浮力配平", 1)
    add_heading_custom(doc, "6.1 LD 1000 浮材分块、外罩与承力骨架核算", 2)
    add_body_p(
        doc,
        f"依据任务书图 4 选用 1000 MSW 级 LD 1000 固体浮材（密度 390 kg/m³，净浮力 635 kg/m³）。全艇 5 块无交叠实体浮材按外罩曲面法向内偏 3 mm 限定外缘，其中罩厚 2 mm、净隙 1 mm。艏部反求椭圆法线对应点，尾段取各偏移直线的内包络。s = 15 mm 处内壁半径 {revision['skin_s15_mm']:.2f} mm，浮材半径 {revision['foam_s15_mm']:.2f} mm。其中块 3 止于 s = {ic_s['block3_end_mm']:.0f} mm，距最近对角穿舱孔留 +{ic_s['block3_to_conn_axial_gap_mm']:.2f} mm 净隙；块 4、5 分置 s = 1920 mm 导向隔框前后，均位于 Z ≤ −30 mm（高于水平连杆）且中心贯通 30 mm 避让槽（|Y| ≥ 15 mm）。五块浮材积分总计 {trim_s['foam_L']:.2f} L（干重 {trim_s['foam_kg']:.2f} kg，净浮力 {trim_s['foam_L'] * 0.635:.2f} kg），明细见表 6-1。",
    )

    h7, r7_csv = read_csv_rows(DATA_DIR / "07_LD1000实体浮材分块表.csv")
    add_table_caption(doc, "表 6-1  LD 1000 实体浮力材分块体积、质量与重心积分表")
    add_three_line_table(
        doc,
        ["浮材分块名称", "轴向范围 (mm)", "中心槽半宽 (mm)", "体积 (L)", "干重 (kg)", "净浮力 (kg)", "重心 s (mm)", "重心 Z (mm)"],
        [[r[0], f"{float(r[1]):.0f}–{float(r[2]):.0f}", r[3], r[4], r[5], r[6], r[7], r[8]] for r in r7_csv]
        + [["合计", "5 块零交叠", "—", f"{trim_s['foam_L']:.2f}", f"{trim_s['foam_kg']:.2f}", f"{trim_s['foam_L'] * 0.635:.2f}", "—", "—"]],
        col_widths_cm=[4.5, 2.0, 1.8, 1.4, 1.4, 1.5, 1.4, 1.4],
        font_pt=8.2,
        left_align_cols={0},
    )

    add_heading_custom(doc, "6.2 完整三维重心、浮心计算与严格中性配平", 2)
    add_body_p(
        doc,
        f"全艇实占水体积逐项计入 TC4 耐压舱、2.0 mm CFRP 前后流线外罩（总重 {dim['fairing_mass_kg']:.2f} kg）、2.60 kg 6061-T6 承力骨架、DVL、侧扫电子舱与外置换能器（1.472 L）、3 台 Ø58 × 115 充油舵机、泡水连杆、4 片尾舵（{revision['rudder_L']:.4f} L）、TZ1050S 推进器（按画册实标估算排水 {dim['v_prop_tot_L']:.3f} L，截尾内/外假设分计 0.850 / 0.711 L 消除重合段重复计浮）、5 块 LD 1000 浮材及前/后龙骨配平铅（前 {trim_s['lead_fwd_kg']:.2f} kg，后左 {trim_s['lead_aft_L_kg']:.3f} kg + 后右 {trim_s['lead_aft_R_kg']:.3f} kg，总计仅 {trim_s['lead_tot_kg']:.2f} kg）。表 6-2 表明：水下总排水量 G = B = {dim['M_disp_kg']:.2f} kg（差值 0.000 kg），X_G = X_B = −{abs(trim_s['X_CG_mm']):.2f} mm，Y_G = Y_B = 0.000 mm，稳心高 BG = +{trim_s['BG_mm']:.2f} mm；出水经外罩排水孔自然排干 {dim['V_water_flood_L']:.2f} L（{dim['M_water_flood_kg']:.2f} kg）自由透水腔海水后，整艇空气中干重为 {dim['M_dry_in_air_kg']:.2f} kg。",
    )

    h6, r6_csv = read_csv_rows(DATA_DIR / "06_三维重浮心与严格中性配平.csv")
    add_table_caption(doc, "表 6-2  AUV 完整三维重心、浮心计算与中性浮力配平表（海水密度 1025 kg/m³）")
    add_three_line_table(
        doc,
        ["分项名称", "质量 (kg)", "s (mm)", "X (mm)", "Y (mm)", "Z (mm)"],
        r6_csv,
        col_widths_cm=[6.4, 1.8, 1.8, 1.8, 1.8, 1.8],
        font_pt=8.0,
        left_align_cols={0},
    )

    # ==================== 第 7 章 ====================
    add_heading_custom(doc, "7 结论、工程假设边界与团队分工", 1)
    add_heading_custom(doc, "7.1 总体结论与工程假设边界说明", 2)
    add_body_p(
        doc,
        f"按课程方案的名义参数，工作深度、排水、中性浮力、巡航航程和最高航速指标满足任务书。最终方案基准艇长 {dim['L_base_mm']:.1f} mm（含推进器总长 {dim['L_tot_mm']:.1f} mm），水下排水量 {dim['M_disp_kg']:.2f} kg，排干后空气中干重 {dim['M_dry_in_air_kg']:.2f} kg，稳心高 BG = +{trim_s['BG_mm']:.2f} mm；TC4 六肋耐压舱几何积分总重 {ph_s['m_tc4_kg']:.2f} kg，CCS 保守带板与整跨带板双口径十项储备比全 ≥ {ph_s['min_ccs_ratio']:.4f}；3.00 kn 巡航持续零横倾差动角仅 ±{r3k['delta_zero_roll_deg']:.2f}°（留 +{r3k['pitch_margin_to_15deg']:.2f}° 俯仰裕度），有效航程 {bat_s['range_auv_3kn_km']:.2f} km ≥ 200 km；4.00 kn 推进功率仅 {prop_s['P4_W']:.2f} W，5.00 kn 零外推仍低于 1800 W 与 1750 rpm，线缆最大电流全小于 10 A。",
    )
    add_body_p(
        doc,
        "课程设计的验证范围如下。① 电池组 81% 可用能量比例（放电深度 90% × 供电效率 90%，已计驱动损耗，线缆峰值及热核算单列的 95% 不再重复扣减）为统一约定的系统级折算参数；详细设计中控制侧 48 V→24 V 稳压建议选用效率 ≥ 92% 的高效率隔离电源模块以留足系统效率裕度，本报告以 TEP 150-4815WI（典型效率 89%）作为尺寸包络及热损耗保守参考（该效率下 3 kn 航程仍为 202.33 km ≥ 200 km）；② 3 台集成直角侧出轴充油湿式舵机按典型 1000 m 级工程包络 Ø58 × 115 mm、1.20 kg/台及合计 12 W 平均功耗建模，详细设计阶段需按采购样机实测尺寸与堵转电流校核驱动与油囊补偿行程；③ 电池盘架（10.50 kg）已按 3 mm 径向铝箍与 70 mm 轴向总厚完成包络防撞校核，但 6061-T6 骨架（2.60 kg）、紧固密封件（2.00 kg）与推进器内外排水拆分仍属工程预算项，完整机构、公差、密封、多孔耦合与焊趾应力、材料压缩与深水浮力变化仍需结合详细设计、耐压试验和自航试验核验。",
    )

    add_heading_custom(doc, "7.2 团队任务分工表", 2)
    add_body_p(
        doc,
        "本小组共 6 名成员（含组长 1 名），按照总体统筹、耐压结构、阻力推进、电气能源、总布置配平及复核排版六大模块明确分工，工作量均衡，详见表 7-1（成员信息与推荐成绩待小组核对后填入）。",
    )

    add_table_caption(doc, "表 7-1  团队任务分工表")
    add_three_line_table(
        doc,
        ["序号", "姓名", "学号", "角色", "主要任务分工", "推荐成绩"],
        [
            ["1", "【待填】", "【待填】", "组长", "总体方案统筹、主尺度迭代确定、进度把控与终稿统稿", "【待填】"],
            ["2", "【待填】", "【待填】", "组员", "1000 m 级 TC4 耐压舱几何积分、CCS 双口径校核与穿舱补强", "【待填】"],
            ["3", "【待填】", "【待填】", "组员", "母型傅汝德阻力换算、附体阻力、主动抑滚优化与 TZ1050S 匹配", "【待填】"],
            ["4", "【待填】", "【待填】", "组员", "ICR18650 双电池组成组、10 A 过流校核、8 盘宽距排布与航程估算", "【待填】"],
            ["5", "【待填】", "【待填】", "组员", "外罩与骨架布置、对角接插件防撞、导热托架散热与三维中性配平", "【待填】"],
            ["6", "【待填】", "【待填】", "组员", "独立闭环复算程序开发、工程图绘制、排版核验与参考文献整理", "【待填】"],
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

    out_docx = OUT_DIR / "AUV_R4_终版.docx"
    doc.save(out_docx)
    print(f"Saved Word report: {out_docx}")
    return out_docx


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    # 实时运行独立闭环计算，同步写出 13 张 CSV、JSON 及 6 张 300 DPI 学术图
    res = calc.run_all(write_outputs=True, fig_dir=FIG_DIR, academic_figs=True)
    build_word_report(res)


if __name__ == "__main__":
    main()
