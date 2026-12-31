from pathlib import Path
from docx import Document
from docx.shared import Mm,Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH,WD_TAB_ALIGNMENT,WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from lxml import etree
import copy,subprocess,zipfile,csv,json,math
P=Path.cwd();A=P/'inspect/audit1160';O=P/'output'
doc=Document(O/'AUV_1160mm圆盘电池总体设计与校核报告.docx')
J=json.loads((A/'audit_summary.json').read_text());D=json.loads((A/'design.json').read_text());g=D['geometry'];s=D['structure']
heads=[];EQ=[]
old=(P/'inspect/build_389_report.py').read_text();exec(old[old.index('def p(t):'):old.index('def fmt(v,')],globals())
def page(t):return h(t,True)
def rows(n):return list(csv.DictReader((A/n).open(encoding='utf-8-sig')))
def f(x,n=3):return f'{float(x):.{n}f}'
def replace(old,new):
 for para in doc.paragraphs:
  for run in para.runs:
   if old in run.text:run.text=run.text.replace(old,new)
# Correct descriptions without altering baseline rounding. Additional continuous optimum is a cross-check, not new geometry.
replace('（圆盘式电池与总体性能校核）','（圆盘式电池与全面校核）')
replace('型录低速读图拟合，仅用于2～3 kn航程估算','型录3 kn读图近似并向2～3 kn外推，仅用于名义航程估算')
replace('最小裸径向净距3.504 mm','原筛选最小裸径向净距3.504 mm（完整名义轮廓复核见第15章）')
replace('相较1163 mm阶梯环方案','相较1163 mm阶梯环方案')
# Make the initial result matrix explicitly conditional.
for t in doc.tables:
 for r in t.rows:
  if not r.cells:continue
  if r.cells[0].text=='最大航速' and len(r.cells)==3 and r.cells[-1].text=='满足':
   r.cells[-1].paragraphs[0].runs[0].text='名义满足'
  if r.cells[0].text=='转向' and len(r.cells)==3 and r.cells[-1].text=='具备舵效':
   r.cells[-1].paragraphs[0].runs[0].text='舵效初估'
# appendix TOC on original contents page
titles=['15  几何装配与电池盘复核','16  重浮力与敏感性复核','17  耐压结构复算及适用边界','18  阻力、推进及航程独立复核','19  电气、尾舵及装配工程审查','20  指导书逐项核对与最终判定','21  数值资料及复算文件索引']
last=[q for q in doc.paragraphs if q.style.name=='Report TOC'][-1]
for i,t in enumerate(titles,17):
 q=doc.add_paragraph(style='Report TOC');q.paragraph_format.space_after=Pt(7);q.paragraph_format.tab_stops.add_tab_stop(Mm(165),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS);q.add_run(t+'\t'+str(i));last._p.addnext(q._p);last=q
page(titles[0])
p('以原方案未舍入数据和附件2实际尾部型值为输入，重新积分艇体曲面、体积，并逐节核验2928个电芯坐标。名义方案不改变：主艇体直径500 mm、舱长1160 mm、整艇358.650 kg。')
table('表15-1  几何尺寸与最小净距（独立复算）',['项目','计算值','复核意见'],[
 ['耐压舱外包络与艇体',f(J['hull_gap_mm'])+' mm','环肋/法兰处最小净距'],['电芯之间最小径向净距',f(J['min_cell_gap_mm'])+' mm','仅裸电芯'],['电池盘最小径向净距',f(J['min_disk_gap_mm'])+' mm','按40 mm渐变名义内轮廓复核'],['相邻电池盘轴向净距',f(J['min_axial_gap_mm'])+' mm','端子、连接片未计'],['主控前后最小轴向净距',f(J['main_axial_gap_mm'])+' mm','裸设备间距'],['主控/INS最小垂向净距',f(J['main_INS_vertical_gap_mm'])+' mm','仅几何包络'],['主控最小径向净距',f(J['main_radial_gap_mm'])+' mm','角点至圆筒内壁'],['INS最小径向净距',f(J['INS_radial_gap_mm'])+' mm','角点至圆筒内壁']],[64,38,70],9.5)
table('表15-2  电池盘串并联分组（从艏到艉）',['盘号','类别','节数','模块电气结构','复核径向间隙/mm'],[[r['disk'],'控制' if r['type']=='control' else '动力',r['cells'],('8S'+r['series_or_parallel']+'P') if r['type']=='control' else (r['series_or_parallel']+'S24P'),f(r['minimum_radial_gap_mm'])] for r in rows('battery_disks.csv')],[20,28,25,49,50],9.5)
p('控制盘20P＋42P＋48P＋43P＝153P，四盘按8串对应节点并联；动力盘16S×4＋7S＝71S，保持每级24并。当前仅确定电气拓扑及裸电芯阵列，不能证明BMS、熔断器、母排、插头、绝缘件均可装入。实际装配仍须建立三维模型及装配公差表。')
p('按任务书，除推进器外的承压设备应位于平行中体。耐压筒段543.348～1233.348 mm，中体403.846～1690.940 mm；DVL、声呐电子舱及换能器的轴向包络在中体内。前封头伸入艏段、后封头位于中体，符合该限制。附体横向突出不改变主回转体直径，但应计入整艇最大包络。')
page(titles[1])
p('独立求解浮力方程，固定质量m₀=295.733151 kg，泡沫密度ρf=390 kg/m³，水密度ρ=1025 kg/m³，设工作深度压缩率ε=0.01。以设备占积Ve、灌水空间Vw、外附体排水Vext和耐压舱弹性收缩ΔVp为输入。')
eq(r'V_b=\frac{m_0-\rho_f(V_e+V_w)-\rho[V_{ext}-V_w+\epsilon(V_e+V_w)-\Delta V_p]}{\rho(1-\epsilon)-\rho_f}')
eq(r'L_m=\frac{V_b-V_n-V_t}{\pi R^2},\quad V_f=V_b-V_e-V_w')
table('表16-1  质量与浮力闭合',['项目','独立复算'],[['主艇体几何容积（曲面积分）',f(J['Vbody_integrated_m3']*1000,6)+' L'],['反求主艇体容积',f(J['Vbody_solved_m3']*1000,6)+' L'],['平行中体长度',f(J['Lm_solved_mm'],6)+' mm'],['整艇质量',f(J['mass_kg'],6)+' kg'],['1000 m排水质量',f(J['volume_m3']*1025,6)+' kg'],['质量闭合残差',f(J['mass_error_kg'],9)+' kg'],['纵向重浮心差',f(J['SG_mm']-J['SB_mm'],9)+' mm'],['BG及回复力矩斜率',f(J['BG_mm'])+' mm；'+f(J['restore_Nm_rad'])+' N·m/rad']],[93,79],9.5)
table('表16-2  固定几何、不同工况下净浮力（正值上浮）',['深度/m','密度/kg·m⁻³','泡沫压缩/%','额外质量/kg','净浮力/kg当量'],[[r['depth_m'],r['rho'],f(float(r['foam_compression'])*100,1),r['extra_mass_kg'],f(r['net_buoyancy_kg'])] for r in rows('buoyancy_sensitivity.csv')],[25,34,36,35,42],9.5)
p('水面完全浸没时净正浮力约2.116 kg当量；1000 m标称中性。LD1000在任务书图4中标称工作深度1000 m，但未提供压缩曲线及吸水试验，ε=1%是待证假设。密度降低5 kg/m³或压缩增加0.5个百分点，均超过现有0.5 kg名义配重范围。')
p('0.25 kg前后配重重新分配最多改变纵向力矩0.328 kg·m（约0.914 mm重心位移）。1 kg等效偏置载荷位于重心以外0.5 m时，按现有BG估算平衡倾角约16.1°。因此正BG不等同于有充分纵倾裕量，必须实称和重新配平；配重槽不是应急抛载装置。')
page(titles[2])
p('材料输入为6061-T6候选铝合金，E=70 GPa、ν=0.33、屈服强度240 MPa。重新积分名义外肋、圆筒及封头连续体积，得到91.649792 kg，与原计算91.649799 kg相差不到0.00001 kg。加7 kg连接、密封等预算后约98.650 kg。')
table('表17-1  设计计算压力下独立复算',['校核项','复算值/MPa','初筛比较值/MPa','比值（裕度）'],[
 ['圆筒等效应力',f(J['cyl_MPa']),'160.000',f(160/J['cyl_MPa'])],['球头等效应力',f(J['head_MPa']),'160.000',f(160/J['head_MPa'])],['环肋名义环应力',f(J['ring_MPa']),'144.000',f(144/J['ring_MPa'])],['整体折减失稳压力',f(J['global_MPa']),'18.099',f(J['global_MPa']/18.09945)],['肋间折减失稳压力',f(J['local_MPa']),'15.083',f(J['local_MPa']/J['pcalc_MPa'])],['封头折减失稳压力',f(J['head_buckle_MPa']),'15.083',f(J['head_buckle_MPa']/J['pcalc_MPa'])]],[63,36,39,34],9.5)
p('整体弹性压力扫描n=2～30，最小值51.938796 MPa对应n=3，有效板宽90.640 mm、组合惯性矩175559.264 mm⁴。非弹性及折减系数沿用原课程筛选模型，表内比值并不是规范入级安全系数。环肋应力筛选裕度仅约3.24%，整体折减压力比初筛要求高约4.15%。')
table('表17-2  轴对称应力网格对比',['轴向步长/mm','单元数','最大等效应力/MPa','位移/mm'],[['1.0','18736','189.392','0.5295'],['0.5','46380','191.380','0.5252']],[37,36,61,38],9.5)
p('细网格峰值相对粗网格增加1.05%；最大应力约为名义屈服强度的79.74%。轴对称小应变线弹性求解只反映连续无孔结构的应力与位移，不能检验非轴对称屈曲、法兰螺栓、密封接触、孔口应力、初始椭圆度、焊接热影响区以及疲劳。未取得材料牌号/状态证书、连接详图和实测缺陷，故不能判定整舱满足完整规范。')
p('依据CCS《无人潜水器检验指南》GD035-2025第5.3.1.2条，外压容器还需按《潜水系统和潜水器入级规范》第4章校核；第5.3.2.3条对不超过4000 m的外压容器规定试验压力不小于设计压力的1.25倍，并需装配水密插件后试验。指南中的设计压力为超深处水压；尚未确定本艇的超深指标，本报告不把1.5倍工作水压等同于正式试验压力。')
page(titles[3])
p('以附件2数据重新进行PCHIP曲线积分，母型湿表面积1.782438 m²，新艇3.109425 m²。等傅汝德数传递母型剩余阻力，新艇摩擦系数由自身雷诺数求取。艇型轴向压缩、尾部改型及舵支撑未做CFD，故CR只能称相似换算值，不能称实测或独立CFD结果。')
H=J['best']
table('表18-1  连续优化与原网格解对比',['项目','0.001 kn网格','连续优化'],[['经济航速/kn','2.278',f(H['kn'],6)],['阻力/N','40.715',f(H['R_N'],6)],['推进输入/W','221.958',f(H['Pin_W'],6)],['控制续航/h','47.5074',f(H['Tc_h'],6)],['动力续航/h','47.4939',f(H['Tp_h'],6)],['航程/km','200.370',f(H['range_km'],6)]],[64,54,54],9.5)
p('连续求根在两电池续航几乎相等的位置，最大航程200.395688 km。原报告保留0.001 kn网格结果200.369777 km，更便于复现。二者差0.025911 km，不涉及重新设计艇长或电池。按连续最优速度完成200 km时控制负载允许151.299 W、推进输入允许222.333 W，分别仅比基准多0.299 W、0.439 W。')
table('表18-2  单项扰动后重新优化航程',['扰动工况','经济航速/kn','最大航程/km','200 km判定'],[[n,f(r['kn'],4),f(r['range_km']), '满足' if float(r['range_km'])>=200 else '不满足'] for n,r in zip(['名义基准','总阻力增加5%','总阻力增加10%','推进输入增加5%','控制负载增加5%','两侧可用能量降低5%','两侧可用能量降低10%','逆流0.1 kn','逆流0.2 kn'],rows('range_sensitivity.csv'))],[75,35,35,27],9.5)
p('推进器型号TZ1050S的功率曲线最低提供3 kn正向曲线，2.278 kn处的输入功率是近似外推，非真实低速测量。名义推力抵抗4 kn阻力裕量较大；推力折减20%且阻力增加10%时，交点仍估为4.283 kn。最大航速与航程均未计实际伴流、导管与尾部相互作用，必须用厂家具体型号或实测曲线复核。')
page(titles[4])
p('电池组标称能量9963.36 Wh、13870.56 Wh，电芯质量合计133.224 kg，按现有能量利用率与效率假设计算。控制侧151 W平均负载的最大估算电池电流约6.991 A（24 V最低电压、90%转换效率），动力侧最小端电压按213 V、额定功率1800 W及95%效率保守估算8.895 A，10 A限制仅在假设成立时满足，不包含瞬态。')
table('表19-1  电气及实物布置须落实事项',['项目','计算/现状','复核结论'],[['满充电压','298.2 V，距300 V仅1.8 V','电压等级不等于可用连续区间'],['控制备份','主动力和控制盘共一个耐压舱','没有独立应急电源舱'],['低温/寿命','厂家表未给实船温度与老化曲线','可用能量待验证'],['支撑件','2928节电芯；绝缘支架预算2 kg','强度/固定方式未证'],['BMS与母排','附件4 kg；线束1.5 kg','实际包络、绝缘、热设计未证'],['排水与配平','舵机、推进器等体积来自预算','实物质量、排水体积待确认']],[40,64,68],9.5)
p('若取3g为示例装配惯性载荷（非规范规定），最大单盘384节电芯质量17.472 kg，惯性力约514 N；所有电芯合计约3921 N。应建立载荷路径并校核连接、支撑和绝缘，不可仅凭2 kg结构预算判定通过。')
p('尾舵根弦170 mm、梢弦100 mm。根部设计半径225 mm，而距尾300 mm、130 mm处主艇体半径分别约217.6 mm、131.4 mm，根部存在约7.4～93.6 mm间隙，必须有真实承力支架或向内延伸舵根。当前尾部框架/湿式连杆仅为预算，外露结构阻力未准确计入。')
table('表19-2  名义轴截面补充筛选（示例载荷）',['轴','单片横向载荷/N','弯矩/N·m','等效应力/MPa'],[['垂直舵Φ12','70.93','3.724','36.465'],['水平舵Φ15','131.52','9.864','31.746']],[43,43,43,43],9.5)
p('示例按1.2倍名义最大航速、15°舵角、2倍横向载荷、半展长力臂及前版传动扭矩取实心轴弯扭合成应力；未含根部实际悬臂、轴承间距、轴颈台阶、连接和疲劳，未选定轴材料或验证1000 m舵机型号。该表不能证明真实轴系合格。')
page(titles[5])
p('采用详细AUV作业要求（2026-12-02）作为主约束，与综合评分文件的533 mm外径、≤500 kg不一致。质量结果同时低于两个上限；外径500 mm只符合详细任务书，需以教师最终口径为准。')
table('表20-1  指导书逐项判定',['要求或评分项','目前结果','结论'],[['500 mm主艇体直径','500 mm；综合文件为533 mm','按详细任务书满足'],['排水量≤600 kg','358.650 kg','满足'],['1000 m工作深度','外压初筛；LD1000标称1000 m','仅初筛'],['正常状态中性浮力','1000 m名义重浮力闭合','名义满足'],['重心、浮心与静稳性','X一致，BG=4.827 mm','名义满足'],['全部工作航程≥200 km','200.370 km网格；余量0.185%','名义满足'],['2～3 kn巡航','2.278 kn','名义满足'],['最大航速≥4 kn','4.764 kn，型录估算','名义满足'],['耐压舱设计书','解析初筛及轴对称有限元','已给出，实际待验证'],['阻力/有效马力曲线','独立积分、相似换算','已完成估算'],['总布置图及设备分布','两投影＋典型截面＋全电芯坐标','初步布置'],['电池/推进器选型','参数、功率、电压、串并联','已给出，型号待确认'],['团队分工','六人任务建议表','待真实人员填报']],[52,76,44],9.5)
p('工程标准方面，GD035-2025第5.2.1条要求设备和配重可靠固定；第5.5节要求舵系在目标潜深工作、进行功能及性能试验；第6.5节要求独立应急电源并与主电源电池舱隔离；第6.6节要求电池安装牢固、锂电满足适用规范；第8.1条要求考虑典型工况的初稳性。现方案尚未配置独立应急电源舱及可验证的失效回收系统，也缺少承压舵机实物、详细电气和连接设计。')
p('结论：本方案可作为课程总体方案的计算基线，不能声称真实可制造并已经满足全部安全与入级要求。若课程仅评估详细作业书所列项目，可提交本版并如实保留名义/初筛标识；若教师要求真实完整工程系统，必须补充应急电源、回收、支撑和航程裕度，再迭代质量、浮力、艇长及阻力。本次没有擅自改变基准方案或将未经验证的尺寸算为合格。')
page(titles[6])
p('配套资料包包含独立计算输入、计算代码、未舍入数值表、原始参考文件及轴对称有限元数据。以最终design.json作为基准，可复算的结果与历史方案筛选文件严格区分。')
table('表21-1  可复算文件对应关系',['文件（资料包内）','对应项目'],[['design.json','本版完整参数、位置、重量、浮力与2928个电芯坐标'],['tail_input.csv / mother_resistance.csv','母型尾型值与母型阻力系数'],['mass_moments.csv / buoyancy_moments.csv','重量及浮力分项、重浮心矩'],['battery_disks.csv / cell_coordinates.csv','9个圆盘与逐电芯位置'],['buckling_modes.csv','n=2～30整体弹性压力扫描'],['resistance_power_range.csv / cruise_search.csv','1～5 kn阻力功率数据及0.001 kn航程搜索'],['range_sensitivity.csv / speed_sensitivity.csv','航程、最大航速敏感性'],['buoyancy_sensitivity.csv','海水密度、浮力材压缩、额外质量敏感性'],['recalculate.py / audit_summary.json','独立复算程序、全精度摘要'],['FEM模型、NPZ、JSON、日志','轴对称线弹性有限元、网格及应力结果'],['总体布置、结构应力及性能曲线','与主报告一致的原始图片'],['课程原件与CCS参考文件','原始设计依据、型录、指南与规范']],[83,89],9.5)
p('复算环境：Python 3，NumPy与SciPy；在计算目录运行 python recalculate.py 即可重建独立核算表。有限元程序另依赖SciPy稀疏求解器。原始算例采用未舍入数值参与运算，报告中表格数值仅作展示舍入。')
p('补充参考依据：[8] 中国船级社. 无人潜水器检验指南，GD035-2025，2026年1月1日生效（第5.2、5.3、5.5、6.5、6.6及第8章）；[9] 中国船级社. 潜水系统和潜水器入级规范（2018版本，工作区已有参考件，非当前版适用性证明）；[10] 本次独立复算程序及附件数据。')
p('提交前仍须填写真实班级、姓名、学号、组别与分工。')
# native math
(A/'audit_eq.md').write_text('\n\n'.join('$$\n'+t+'\n$$' for _,t in EQ),encoding='utf-8')
subprocess.run(['pandoc',str(A/'audit_eq.md'),'-o',str(A/'audit_eq.docx')],check=True)
with zipfile.ZipFile(A/'audit_eq.docx') as z:
 root=etree.fromstring(z.read('word/document.xml'));ms=root.xpath('//m:oMath',namespaces={'m':'http://schemas.openxmlformats.org/officeDocument/2006/math'})
assert len(ms)==len(EQ)
for (q,_),mm in zip(EQ,ms):q._p.append(copy.deepcopy(mm))
doc.save(O/'AUV_1160mm_总体设计全面校核报告.docx')
