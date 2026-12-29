from pathlib import Path
import json, math, copy, subprocess, zipfile
from lxml import etree
import numpy as np
from docx import Document
from docx.shared import Mm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH,WD_TAB_ALIGNMENT,WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.style import WD_STYLE_TYPE
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.font_manager import FontProperties
from scipy.interpolate import PchipInterpolator
from openpyxl import load_workbook
P=Path.cwd(); I=P/'inspect'; O=P/'output'; W=I/'report389';W.mkdir(exist_ok=True)
D=json.load(open(I/'design460_light.json'));g=D['geometry'];a=D['structure'];best=D['best'];R=D['resistance'];fem=json.load(open(I/'design460_fem.json'))
plt.rcParams['font.family']=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc').get_name();plt.rcParams['axes.unicode_minus']=False
u=np.array([q['kn'] for q in R]);r=np.array([q['R'] for q in R]);pe=np.array([q['Pe'] for q in R]);T=lambda k:9.81*(25-4.25*(k-3))
fig,ax=plt.subplots(1,2,figsize=(10,3.7),layout='constrained')
ax[0].plot(u,r,color='#235b85',lw=2,label='整艇阻力');x=np.linspace(3,5,101);ax[0].plot(x,T(x),'--',color='#ad6236',label='1750 rpm推力估计');ax[0].scatter([D['vmax']],[T(D['vmax'])],color='#ba772e');ax[0].annotate('4.665 kn',(D['vmax'],T(D['vmax'])),xytext=(-68,-28),textcoords='offset points',arrowprops={'arrowstyle':'->'});ax[0].set(xlabel='航速 / kn',ylabel='力 / N');ax[0].legend(fontsize=9)
ax[1].plot(u,pe,color='#235b85',lw=2);ax[1].set(xlabel='航速 / kn',ylabel='有效功率 / W')
for z in ax:z.grid(alpha=.22)
fig.savefig(W/'resistance.png',dpi=220);plt.close(fig)
fig,ax=plt.subplots(figsize=(8.4,3.7),layout='constrained');mask=(u>=2-1e-9)&(u<=3+1e-9);ux=np.r_[u[mask],best['kn']];rx=np.r_[[q['range'] for q in R if 2-1e-9<=q['kn']<=3+1e-9],best['range']];idx=np.argsort(ux);ax.plot(ux[idx],rx[idx],lw=2.2,color='#216c7a');ax.axhline(200,color='#ac6239',ls='--',label='任务要求200 km');ax.scatter([best['kn']],[best['range']],color='#ad6236');ax.annotate('2.299 kn，215.13 km',(best['kn'],best['range']),xytext=(35,-4),textcoords='offset points',arrowprops={'arrowstyle':'->'});ax.set(xlabel='巡航航速 / kn',ylabel='航程 / km',ylim=(162,225));ax.grid(alpha=.2);ax.legend();fig.savefig(W/'range.png',dpi=220);plt.close(fig)
z=np.load(I/'design460_fem_0.5_10.npz');pts=z['points'];tri=z['elements'];val=z['stress'];fig,ax=plt.subplots(figsize=(11,4.0),layout='constrained')
for sign in [1,-1]:
 verts=np.stack([pts[tri,1],sign*pts[tri,0]],axis=2);co=PolyCollection(verts,array=val,cmap='turbo',edgecolors='none');co.set_clim(0,200);ax.add_collection(co)
ax.set(xlim=(-240,1045),ylim=(-255,255),xlabel='相对筒体前端轴向位置 / mm',ylabel='径向坐标 / mm');ax.set_aspect('equal');fig.colorbar(co,ax=ax,label='von Mises应力 / MPa');fig.savefig(W/'stress.png',dpi=220);plt.close(fig)
# template cover: keep title and original institutional formatting
tpl=next(P.glob('unpacked/**/*模板.docx'));doc=Document(tpl);ps=doc.paragraphs
def editcover(i,txt):
 p=ps[i];r=p.runs
 if r:r[0].text=txt;[setattr(x,'text','') for x in r[1:]]
 else:p.add_run(txt)
editcover(1,'2026年秋季学期');editcover(10,'1000 m级AUV总体方案设计');editcover(11,'（轻量化与总体性能校核）');editcover(18,'班级：____________________');editcover(19,'组号：____________________');editcover(20,'姓名：____________________________');editcover(21,'          ____________________________');editcover(23,'2026年12月29日')
body=doc._element.body
for el in list(body):
 if el is body.sectPr:continue
 if el not in [p._p for p in ps[:28]]:body.remove(el)
sec=doc.sections[0];sec.page_width=Mm(210);sec.page_height=Mm(297);sec.left_margin=Mm(19.05);sec.right_margin=Mm(19.05);sec.top_margin=Mm(17);sec.bottom_margin=Mm(17)
for tag in ['w:docGrid','w:headerReference','w:footerReference','w:pgNumType']:
 for el in list(sec._sectPr.findall(qn(tag))):sec._sectPr.remove(el)
sec.different_first_page_header_footer=True
for p in sec.header.paragraphs:p.clear()
for p in sec.first_page_header.paragraphs:p.clear()
for p in sec.first_page_footer.paragraphs:p.clear()
for part in [sec.header,sec.first_page_header,sec.footer,sec.first_page_footer]:
 for pp in part.paragraphs:
  for node in list(pp._p.xpath('.//w:pBdr')):node.getparent().remove(node)
  # Explicitly disable inherited header border
  pr=pp._p.get_or_add_pPr();bd=OxmlElement('w:pBdr');bot=OxmlElement('w:bottom');bot.set(qn('w:val'),'nil');bd.append(bot);pr.append(bd)
for pp in doc.paragraphs:
 for node in list(pp._p.xpath('.//w:highlight')):node.getparent().remove(node)
fp=sec.footer.paragraphs[0];fp.clear();fp.alignment=WD_ALIGN_PARAGRAPH.CENTER
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');fp._p.append(fld)
# Use Chinese serif and template-style A4 with native headings.
def sty(name,size,bold=False,spacing=1.25):
 s=doc.styles[name];s.font.name='Times New Roman';s.font.size=Pt(size);s.font.bold=bold;s.font.color.rgb=RGBColor(0,0,0);s._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Serif CJK SC')
 pf=s.paragraph_format;pf.line_spacing=spacing;pf.space_before=Pt(0);pf.space_after=Pt(3);return s
# cover paragraph explicit formatting stays in its existing runs; do not change Normal
for name,sz,b in [('Report Text',11,False),('Report Caption',10,False),('Report Table',10,False),('Report Equation',11,False),('Report TOC',12,False)]:
 if name not in doc.styles:doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
 sty(name,sz,b,1.12)
for name,sz in [('Heading 1',17),('Heading 2',13)]:
 if name not in doc.styles:doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
 s=sty(name,sz,True);s.paragraph_format.keep_with_next=True;s.paragraph_format.space_before=Pt(5);s.paragraph_format.space_after=Pt(4)
doc.styles['Report Text'].paragraph_format.first_line_indent=Mm(7.5)
doc.styles['Report Table'].paragraph_format.space_after=Pt(0)
doc.styles['Report Table'].paragraph_format.line_spacing=Pt(12.8)
doc.styles['Report Equation'].paragraph_format.space_after=Pt(2)
EQ=[];heads=[]
def p(t):return doc.add_paragraph(t,'Report Text')
def h(t,new=False):
 q=doc.add_heading(t,1);q.paragraph_format.page_break_before=new;heads.append(t);return q
def sub(t,new=False):
 q=doc.add_heading(t,2);q.paragraph_format.page_break_before=new;return q
def cap(t):
 q=doc.add_paragraph(t,'Report Caption');q.alignment=WD_ALIGN_PARAGRAPH.CENTER;q.paragraph_format.keep_with_next=True;return q
def pic(path,w,caption):
 q=doc.add_paragraph(style='Report Caption');q.alignment=WD_ALIGN_PARAGRAPH.CENTER;q.paragraph_format.keep_with_next=True;q.add_run().add_picture(str(path),width=Mm(w));q=doc.add_paragraph(caption,'Report Caption');q.alignment=WD_ALIGN_PARAGRAPH.CENTER
def eq(t):
 q=doc.add_paragraph(style='Report Equation');q.alignment=WD_ALIGN_PARAGRAPH.CENTER;EQ.append((q,t));return q
def table(title,cols,rows,widths=None,size=10):
 cap(title);t=doc.add_table(rows=0,cols=len(cols));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
 m=OxmlElement('w:tblCellMar')
 for edge,v in [('top','0'),('bottom','0'),('left','60'),('right','60')]:
  el=OxmlElement('w:'+edge);el.set(qn('w:w'),v);el.set(qn('w:type'),'dxa');m.append(el)
 t._tbl.tblPr.append(m)
 if widths is None:widths=[172/len(cols)]*len(cols)
 for c,w in zip(t.columns,widths):c.width=Mm(w)
 for j,vals in enumerate([cols]+list(rows)):
  cells=t.add_row().cells
  for i,(cell,v) in enumerate(zip(cells,vals)):
   cell.width=Mm(widths[i]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   q=cell.paragraphs[0];q.style='Report Table';q.alignment=WD_ALIGN_PARAGRAPH.LEFT if i==0 else WD_ALIGN_PARAGRAPH.CENTER
   run=q.add_run(str(v));run.font.size=Pt(size);run.bold=j==0
   if j==0:q.paragraph_format.keep_with_next=True
  trp=t.rows[-1]._tr.get_or_add_trPr();trp.append(OxmlElement('w:cantSplit'))
  if j==0:trp.append(OxmlElement('w:tblHeader'))
  if j==0 or j==len(rows):
   for cell in cells:
    tcPr=cell._tc.get_or_add_tcPr();b=OxmlElement('w:tcBorders')
    for edge in (['top','bottom'] if j==0 else ['bottom']):
     e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'12' if edge=='top' or j==len(rows) else '6');e.set(qn('w:color'),'000000');b.append(e)
    tcPr.append(b)
 return t
def fmt(v,n=3):return f'{v:.{n}f}'
def rr(k):return min(R,key=lambda q:abs(q['kn']-k))
def new(t):return h(t,True)
# cover intact, TOC and explicitly balanced pages.
q=doc.add_paragraph('目录','Heading 1');q.alignment=WD_ALIGN_PARAGRAPH.CENTER;q.paragraph_format.page_break_before=True
toc=[('1  任务要求及总体设计思路',3),('2  艇型尺度与轻量化设计',4),('3  总体布置与空间校核',6),('4  重量、浮力与静稳性校核',8),('5  耐压舱设计及结构校核',10),('6  阻力、推进功率与推进器选型',12),('7  电池系统、经济航速与航程',14),('8  尾舵设计与操纵性校核',16),('9  设计结果与结论',17),('10  组员分工与参考文献',18)]
for t,n in toc:
 q=doc.add_paragraph(style='Report TOC');q.paragraph_format.space_after=Pt(11);q.paragraph_format.tab_stops.add_tab_stop(Mm(165),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS);q.add_run(t+'\t'+str(n))
new('1  任务要求及总体设计思路')
p('本设计面向1000 m水深的自主水下航行任务，仅完成AUV部分。设计采用单耐压舱、独立圆盘电池组、单主推进器与十字形尾舵，取消悬停推进器。以满足全部任务设备工作、航速、航程、潜深和重浮平衡约束为前提，降低空气中整艇质量。')
table('表1-1  设计约束与主要设计值',['项目','任务要求','设计值'],[['主艇体外径','500 mm','500 mm'],['质量','≤600 kg','389.63 kg'],['潜深','1000 m','1000 m'],['航程','≥200 km','215.13 km'],['巡航航速','2～3 kn','2.299 kn'],['最大航速','≥4 kn','4.665 kn'],['浮力状态','中性浮力','名义B≈G'],['操纵','航行转向','十字形尾舵']],[55,58,59])
p('依据详细AUV任务书[1]采用500 mm主艇体外径及600 kg质量限制。综合评分文件另列533 mm及500 kg，存在口径差异；本方案质量同时满足两个上限，主艇体直径按详细任务书执行。尾舵及换能器外伸不计入主艇体外径。')
sub('1.1  已知设备与设计坐标系')
table('表1-2  任务设备参数（来源：[1]）',['设备','外形 / mm','质量 / kg','功耗 / W'],[['主控','400×200×200','15','40'],['INS','150×145×147','5','20'],['DVL','Φ112×170','2.6','10'],['声呐电子舱','Φ110×134','2.6','60（含换能器）'],['侧扫换能器','500×46×32，2个','2×1.4','计入声呐']],[37,63,32,40])
p('取SNAME坐标系：原点在艇艏尖点，X向艏，Y向右舷，Z向下。布置图采用轴向距离s向艉为正，故X=−s。设计步骤为：确定设备及电池需求→初定尺度并换算阻力→推进器和双电池迭代→耐压结构与布置→重浮平衡反求艇长→重新核算水动力与操纵性。')
new('2  艇型尺度与轻量化设计')
sub('2.1  艏、中、艉三段型线')
p('母型艇长2340 mm、直径260 mm、艏部为210×130 mm半椭球。保持艏部椭圆长短轴比例，将艏段放大至半径250 mm、长度403.846 mm。中段保持圆柱形，尾段利用附件2[2]型值，轴向缩放到450 mm，径向按500/260放大；艇尾开口半径改为60 mm以容纳推进器。')
eq(r'L_n=210\times\frac{500}{260}=403.846\ \mathrm{mm},\quad L=L_n+L_m+L_t')
eq(r'r_n(s)=R\sqrt{1-\left(\frac{s-L_n}{L_n}\right)^2},\quad 0\le s\le L_n')
p('尾段采用保形三次插值（PCHIP），避免型值直线连接引起折角。尾段坐标x从艇尾向艏，尾半径r如下。')
w=load_workbook(next(P.glob('unpacked/**/*.xlsx')),data_only=True).active
vals=[(w.cell(i,6).value*450/440,60 if i==10 else w.cell(i,7).value*500/260) for i in range(10,21)]
table('表2-1  新艇尾部型值（mm）',['距艇尾x','半径r','距艇尾x','半径r'],[[fmt(vals[i][0],1),fmt(vals[i][1],2),fmt(vals[i+6][0],1) if i+6<11 else '—',fmt(vals[i+6][1],2) if i+6<11 else '—'] for i in range(6)],[43]*4)
eq(r'V_n=\frac{2}{3}\pi R^2L_n,\quad V_m=\pi R^2 L_m,\quad V_t=\pi\int_0^{L_t}r_t^2\,dx')
sub('2.2  耐压舱直径与轻量化选择')
p('耐压舱直径扩大可提高每层电芯数量、缩短筒长，但外压所需壁厚、封头面积和加强环尺寸也会提高。按外径440～500 mm、内/外环肋及厚度等组合筛查，先用结构强度、稳定性、装配约束剔除不可行解，再比较同口径浮力与总质量。')
opts=json.load(open(I/'diameter_opt.json'));rows=[]
for rad in [220,225,230,235,240,245,250]:
 q0=next(q for q in opts if q['ro']==rad);rows.append([2*rad,'外肋' if q0['ring']=='outer' else '内肋',q0['L'],fmt(q0['mass'],2),fmt(q0['whole390'],2)])
table('表2-2  直径初筛比较（同一连接预算、LD1000）',['外径/mm','环肋','筒长/mm','舱质量/kg','整艇/kg'],rows,[29,28,35,40,40])
p('初筛选择Φ460 mm外环肋方案。再采用渐变加强结构和7 kg连接附件预算，并重新调整内部布局，得到最终389.63 kg方案。初筛比较值不是最终质量。')
sub('2.3  排水体积与中体长度反求',True)
p('选任务书LD1000浮力材料（密度390 kg/m³、标称工作深度1000 m）。外部载体空间除设备、压力壳、框架、配铅及必要灌水区外填充浮力材料。将浮力材料在工作深度的体积压缩率暂取1%，耐压舱弹性体积收缩0.483 L。')
eq(r'V_f=V_b-V_e-V_w,\quad m=m_0+\rho_f V_f')
eq(r'm=\rho(V_b+V_{ext}-V_w-\epsilon V_f-\Delta V_p)')
eq(r'V_b=\frac{m_0-\rho_f(V_e+V_w)-\rho[V_{ext}-V_w+\epsilon(V_e+V_w)-\Delta V_p]}{\rho(1-\epsilon)-\rho_f}')
vb=sum(v for v,s,z in g['buoy'][:3]);vewet=vb-g['foam_volume'];vw=-sum(v for v,s,z in g['buoy'][6:10]);vext=sum(v for v,s,z in g['buoy'][3:6])
table('表2-3  体积平衡输入与结果',['物理量','数值'],[['固定质量m₀（不含浮力材）','319.309 kg'],['设备及结构排除占积Ve',fmt((vewet-vw)*1000)+' L'],['灌水体积Vw',fmt(vw*1000)+' L'],['附体有效体积Vext',fmt(vext*1000)+' L'],['耐压舱包络（含环肋/过渡估计）',fmt(g['pressure_volume']*1000)+' L'],['浮力材体积Vf',fmt(g['foam_volume']*1000)+' L'],['艏部几何体积',fmt(g['buoy'][0][0]*1000)+' L'],['中体几何体积',fmt(g['buoy'][1][0]*1000)+' L'],['尾部几何体积',fmt(g['buoy'][2][0]*1000)+' L'],['主艇体几何体积Vb',fmt(vb*1000)+' L'],['1000 m有效排水体积',fmt(g['volume']*1000)+' L']],[104,68])
eq(r'L_m=\frac{V_b-V_n-V_t}{\pi R^2}=1441.270\ \mathrm{mm}')
eq(r'L=403.846+1441.270+450=2295.116\ \mathrm{mm}')
p('体积平衡给出中体长度1441.27 mm，主艇体长2295.12 mm，长径比4.590。浮力材料质量70.323 kg，配铅2.50 kg；主艇体长度与质量由体积及布置联合确定，而非直接按比例缩小。推进器导流罩及后伸部件124.5 mm计入预计安装总长2419.62 mm。')
p('压缩率尚无实测值，按相同壳体收缩量，每增加1个百分点泡沫压缩，浮力减少约1.848 kg等效质量；需在水池称重及高压试验后利用前后配重调整。')
new('3  总体布置与空间校核')
p('控制电池布置于耐压舱前端，动力电池布置于后端，主控与INS在中央上下分层，BMS在主控两侧。所有电池独立成盘，不包围主控或INS。舱外DVL、声呐及舵机均位于中体，推进器布置在尾段。')
pic(O/'AUV_389kg总体布置校核.png',169,'图3-1  AUV总体布置、侧视及俯视投影和设备截面')
p('图中为总体布置示意，详细外形、端子和连接器需按厂家安装图落实；投影重合不代表空间实体重合。')
sub('3.1  关键设备中心及装配间隙',True)
table('表3-1  主要设备安装位置（s、Y、Z单位mm）',['部件','s','Y','Z','尺寸或说明'],[['耐压舱','988.31','0','3','Φ460×1265'],['主控','923.86','0','81.2','400×200×200'],['INS','923.86','0','−96.3','150×145×147'],['DC/BMS','923.86','±130','105','两侧400×50×60预算'],['DVL','1750.12','0','130','Φ112×170'],['声呐电子舱','1750.12','0','−100','Φ110×134'],['换能器','988.31','±241.08','112.42','500×46×32'],['左右舵机','1750.12','±140','−80','170轴向包络'],['方向舵机','1750.12','0','−198','170轴向包络'],['推进器','2241.67','0','0','机体Φ94'],['前配重','220.00','±58','150','两对称配重格'],['后配重','1700.12','±130','150','两对称配重格']],[40,28,27,25,52],9.5)
table('表3-2  安装空间初步核对',['位置','名义净距 / mm','判断'],[['外环肋与主艇体','4.00','无干涉'],['电芯与舱内壁','3.58','未扣绝缘层'],['主控与内壁','4.66','无干涉'],['INS与内壁','21.61','无干涉'],['主控与INS','4.00','无干涉'],['BMS与主控','5.00','无干涉'],['球头至中体尾端','224.31','服务区'],['推进器与尾孔','13.00','几何满足'],['尾舵根与艇壳','7.39','几何满足']],[69,52,51])
p('耐压舱圆筒前端s=585.806 mm，后端1390.806 mm，半球顶点355.806～1620.806 mm。最大外环肋半径243 mm，舱轴下移3 mm后仍留4 mm。动力电池和控制电池轴向与主控之间各保留约10 mm名义空间。')
new('4  重量、浮力与静稳性校核')
sub('4.1  重量与重心计算')
eq(r'X_G=\frac{\sum m_i X_i}{\sum m_i},\quad Y_G=\frac{\sum m_i Y_i}{\sum m_i},\quad Z_G=\frac{\sum m_i Z_i}{\sum m_i}')
rows=[[q['name'],fmt(q['mass']),fmt(-q['s']*1000,2),fmt(q['z']*1000,2),fmt(-q['mass']*q['s']*1000,1),fmt(q['mass']*q['z']*1000,1)] for q in g['rows']]
rows.append(['合计 / 重心',fmt(g['mass']),fmt(-g['SG']*1000,2),fmt(g['ZG']*1000,2),fmt(-g['SG']*g['mass']*1000,1),fmt(g['ZG']*g['mass']*1000,1)])
table('表4-1  整艇重量与重心计算（Y向对称，一阶矩为零）',['项目','m/kg','X/mm','Z/mm','mX/(kg·mm)','mZ/(kg·mm)'],rows,[48,23,24,22,30,25],9)
p('整艇质量389.6326 kg。电池、耐压结构、浮力材料分别为148.421、105.329和70.323 kg，占质量约83.2%。保留前后各1.25 kg铅块，左右对称；用于实际称重及纵倾修正。')
sub('4.2  浮心、重浮平衡及静稳性',True)
eq(r'X_B=\frac{\sum V_iX_i}{\sum V_i},\quad Y_B=\frac{\sum V_iY_i}{\sum V_i},\quad Z_B=\frac{\sum V_iZ_i}{\sum V_i}')
names=['艏部','平行中体','尾部','四片舵','两侧换能器','外伸推进器','DVL灌水窗口','舵机灌水空间','前配重灌水区','后配重灌水区','浮力材压缩','耐压舱收缩']
rows=[[n,fmt(v*1000),fmt(-s*1000,2),fmt(z*1000,2),fmt(-v*s*1e6,1),fmt(v*z*1e6,1)] for n,(v,s,z) in zip(names,g['buoy'])]
rows.append(['合计 / 浮心',fmt(g['volume']*1000),fmt(-g['SB']*1000,2),fmt(g['ZB']*1000,2),fmt(-g['SB']*g['volume']*1e6,1),fmt(g['ZB']*g['volume']*1e6,1)])
table('表4-2  排水体积及浮心计算（负值为灌水或压缩扣除）',['项目','V/L','X/mm','Z/mm','VX/(L·mm)','VZ/(L·mm)'],rows,[46,25,24,22,30,25],9.5)
eq(r'G=mg=3822.296\ \mathrm{N},\qquad B=\rho g\nabla=3822.296\ \mathrm{N}')
p('1000 m工况有效排水体积380.129 L，水面有效排水体积382.416 L，等效正浮力约2.343 kg。通过改变耐压舱轴向位置和内部质量分布，使纵向重浮心一致。')
table('表4-3  重浮心结果',['点','X/mm','Y/mm','Z/mm'],[['G','−1110.102','0','6.642'],['B','−1110.102','0','0.435']],[43]*4)
eq(r'BG=Z_G-Z_B=6.207\ \mathrm{mm}')
eq(r'M_R=mg\,BG\sin\phi,\quad M_R(10^\circ)=4.120\ \mathrm{N\cdot m}')
p('小角度恢复力矩斜率为23.725 N·m/rad，重心在浮心下方，具有正静稳性；纵向静力矩为零。此结果是名义静态校核，不替代航行中水动力稳定性分析。')
new('5  耐压舱设计及结构校核')
sub('5.1  设计压力、材料及几何参数')
p('采用一个环肋加强圆柱壳与两半球封头组合耐压舱。参考CCS《无人潜水器检验指南》及《潜水系统和潜水器入级规范》[5-6]的外压设计思路。铝合金壳体以下采用课程预设计解析筛查，非规范直接认可的压溃计算。')
eq(r'p_w=\rho gh=10.05525\ \mathrm{MPa},\quad p_c=1.5p_w=15.082875\ \mathrm{MPa}')
table('表5-1  耐压舱结构参数',['项目','取值'],[['候选材料','6061-T6，密度2700 kg/m³'],['弹性模量、泊松比、屈服强度','70 GPa、0.33、240 MPa（计算输入）'],['圆柱外径 / 内径','460 / 418 mm'],['圆柱长度 / 总长','805 / 1265 mm'],['圆柱 / 半球名义厚度','21 / 12.5 mm'],['减薄校核厚度','20.5 / 12.0 mm'],['加强环数量、名义截面','4道，45×13 mm（外置）'],['加强环纵向间距','161 mm'],['连接过渡','Φ480连续端部凸台，70 mm渐变'],['连续结构质量 / 连接附件','98.329 / 7.000 kg'],['总质量','105.329 kg']],[78,94])
sub('5.2  厚壁筒体及封头应力')
p('以外半径b、内半径a、外压p、内压0，取闭口圆筒Lamé解，远离端部内表面处计算等效应力。完整球形封头考虑内表面应力集中。')
eq(r'A=-\frac{pb^2}{b^2-a^2},\quad B=-\frac{pa^2b^2}{b^2-a^2}')
eq(r'\sigma_r=A-B/r^2,\quad\sigma_\theta=A+B/r^2,\quad\sigma_z=A')
eq(r'\sigma_{\mathrm{eq,cyl}}=\frac{\sqrt{3}pb^2}{b^2-a^2},\quad\sigma_{\mathrm{eq,head}}=\frac{3pb^3}{2(b^3-a^3)}')
table('表5-2  减薄工况名义解析应力',['项目','计算/MPa','筛查限值/MPa','结果'],[['圆筒等效应力',fmt(a['cyl'],2),'160','满足'],['球壳等效应力',fmt(a['head'],2),'160','满足'],['环肋名义环向应力',fmt(a['ring_stress'],2),'144','满足']],[57,39,45,31])
p('限值160 MPa及144 MPa为本次课程初筛口径。材料实际热处理状态、焊接区性能和腐蚀/尺寸公差须进一步确认。')
sub('5.3  稳定性及轴对称有限元校核',True)
p('以减薄0.5 mm后的圆筒及加强环尺寸计算。取中面半径R、肋距l、有效板宽组成的截面惯性矩I、等效长度Le=805+0.8×230=989 mm。扫描周向波数n=2～30，取理想弹性压力最小值，再以材料非弹性修正和初筛系数折减。')
eq(r'M=\frac{\pi R}{L_e},\quad p_e=\frac{E}{n^2-1+0.5M^2}\left[\frac{t}{R}\left(\frac{M^2}{M^2+n^2}\right)^2+\frac{I(n^2-1)^2}{R^3l}\right]')
eq(r'\sigma_e=\frac{p_eR}{t+F/l},\quad\sigma_j=\begin{cases}\sigma_e,&\sigma_e\le\sigma_y/2\\\sigma_y(1-\sigma_y/(4\sigma_e)),&\sigma_e>\sigma_y/2\end{cases}')
p('整体初筛压力为0.83σj(t+F/l)/R；局部肋间采用曲板公式，u=0.643l/√(Rt)，理想压力0.6E(t/R)²/(u−0.37)，以同类非弹性修正及0.75系数折减。封头取C=0.93th/(R外−th/2)，理想压力0.84EC²，按相应非弹性修正与0.9系数折减。')
table('表5-3  稳定性初筛结果',['项目','计算/MPa','比较值/MPa','结论'],[['整体理想弹性（n=2）',fmt(a['pe'],3),'—','供折减'],['整体非弹性压力','18.658','18.099（1.2pc）','满足'],['肋间非弹性压力','16.490','15.083','满足'],['封头非弹性压力','20.641','15.083','满足']],[59,36,52,25],9.5)
p('对减薄模型（圆柱20.5、封头12、外肋高12.5 mm）建立轴对称三角单元线弹性模型，外部施加均布15.083 MPa压力，内侧近似零压力，约束刚体位移。设置连续端部凸台与70 mm厚度过渡，不含螺栓孔和接触。')
pic(W/'stress.png',124,'图5-1  减薄耐压舱轴对称等效应力分布（非屈曲分析）')
table('表5-4  网格细化结果',['轴向步长/mm','单元数','峰值/MPa','最大位移/mm'],[[v['dx'],v['elements'],fmt(v['peak_vm'],3),fmt(v['max_disp'],4)] for v in fem['results']],[43]*4)
p('细网格局部峰值184.082 MPa低于名义屈服240 MPa；未完成三维压溃及连接校核。接合面承压约2.507 MN/35995 mm²=69.64 MPa，待落实开孔及密封。')
new('6  阻力、推进功率与推进器选型')
sub('6.1  母型艇阻力换算')
p('按任务附件5[3]的傅汝德换算方法。母型长2.34 m、湿表面积约1.7824 m²，设计艇湿表面积3.3516 m²；海水密度1025 kg/m³，运动黏度暂取1.3×10⁻⁶ m²/s。先由母型试验阻力反算剩余阻力系数，再按等傅汝德数插值，不直接移用母型总阻力系数。')
eq(r'Re=\frac{vL}{\nu},\quad C_f=\frac{0.075}{(\lg Re-2)^2},\quad C_{R,m}=\frac{R_m}{0.5\rho v_m^2S_m}-C_{f,m}')
eq(r'Fr=\frac{v}{\sqrt{gL}},\quad v_m=v_d\sqrt{\frac{L_{mother}}{L_d}},\quad C_{R,d}(Fr)=C_{R,m}(Fr)')
p('母型试验航速与阻力采用任务书给定数据。各点重新计算母型Cf和CR，对CR随航速进行PCHIP插值。另取主艇体15%修正（保留原方案假设），以及根据附体投影和舵面积估算的附体阻力。')
eq(r'R_d=1.15\frac{\rho v_d^2S_d}{2}(C_{f,d}+C_{R,d})+R_{app}')
eq(r'R_{app}=\frac{\rho v_d^2}{2}[2(0.046)(0.032)(1.2)+0.06885(0.02)+0.0006]')
rows=[]
for k,rm in zip(np.arange(1,5.1,.5),[3.72,8.13,14.2,21.89,31.21,42.12,54.64,68.74,84.42]):
 q=rr(k);rows.append([fmt(k,1),fmt(rm,2),fmt(q['Cf'],6),fmt(q['CR'],6),fmt(q['R'],2),fmt(q['Pe'],2)])
table('表6-1  母型试验数据及新艇阻力复算',['航速/kn','母型R/N','新艇Cf','新艇CR','新艇R/N','有效功率/W'],rows,[24,29,29,29,29,32],9.5)
eq(r'P_e=R_dv_d,\quad 1\ \mathrm{kn}=0.514444\ \mathrm{m/s}')
p('以4 kn为例，新艇Cf=0.003606、CR=0.010532，总阻力130.219 N，有效功率267.961 W。最大5 kn端点的等傅汝德对应母型航速略高于母型数据上限，属于小幅外推。阻力模型用于课程估算，实际新艇CR需要CFD或试验独立确认。')
sub('6.2  阻力及有效功率曲线、推进器匹配',True)
pic(W/'resistance.png',170,'图6-1  新艇阻力-航速、推进器推力及有效功率曲线')
p('依据附件3昊野画册[4]选用TZ1050S推进器1500 m版本，额定功率1800 W，额定转速1750 rpm，机体直径94 mm，导流罩外径243.5 mm，安装预算质量8 kg。选用与70串电池210～294 V级供电相匹配的高压配置（实际计算下限210 V），最终订货需确认连续输入范围。')
table('表6-2  推进器选型参数',['型号','最大功率','额定转速','耐压版本','可选工作电压'],[['TZ1050S','1800 W','1750 r/min','1500 m','72～300 VDC（选配）']],[30,31,34,32,45])
p('根据画册1750 rpm的3 kn及5 kn推进器推力曲线，保守读取推力并线性插值。忽略船身效率与推力减额，符合附件5选型口径；未另增逆流或额外功率储备。')
eq(r'T(k)=9.81[25-4.25(k-3)]\ \mathrm{N},\quad 3\le k\le5')
eq(r'T(4)=203.56\ \mathrm{N}>R(4)=130.22\ \mathrm{N}')
eq(r'T(k)=R(k)\Rightarrow k_{\max}=4.665\ \mathrm{kn}')
p('低速输入功率采用3 kn曲线拟合外推（R/g以kgf计），仅用于2～3 kn续航估算；4 kn以上最大航速由推力平衡确定，不把这个低速拟合当作实测高航速耗电。')
eq(r'P_p=47(R/9.81)+0.4(R/9.81)^2+20\ \mathrm{W}')
p('在2.299 kn下，阻力44.219 N，有效功率52.298 W，推进输入功率239.982 W，等效推进效率约21.79%。厂家没有提供该确切低速工作点的直接测量结果，因此215 km航程属于该模型下的计算值。')
new('7  电池系统、经济航速与航程')
sub('7.1  任务设备与电芯选型')
table('表7-1  控制侧任务设备功率预算',['设备','功率/W','说明'],[['主控','40','24 V'],['INS','20','24 V'],['DVL','10','24 V'],['侧扫声呐','60','24 V'],['推进控制信号','3','估计'],['深度传感器','2','估计'],['舵机待机及控制','7.92','估计'],['舵机动作','7.50','3×50 W×5%'],['合计 / 计算取值','150.42 / 151','W']],[59,43,70])
p('从附件4[7]选ICR18650圆柱锂离子电芯，标称3.7 V、容量2.2 Ah、Φ18.3×65.2 mm、单体质量45.5 g，最大放电电流2.2 A。电压计算范围暂按每芯3.0～4.2 V。控制电池7串，稳压输出24 V；动力电池70串，以适应大功率下10 A线缆限制。')
eq(r'U=N_s U_0,\quad Q=N_pQ_0,\quad E=N_sN_pU_0Q_0,\quad m=N_sN_pm_0')
table('表7-2  双电池组配置',['参数','控制电池','动力电池'],[['串并联方式','7S186P','70S28P'],['电芯数量','1302','1960'],['标称电压/V','25.9','259'],['工作电压范围/V','21～29.4','210～294'],['额定容量/Ah','409.2','61.6'],['标称能量/Wh','10598.28','15954.40'],['电芯质量/kg','59.241','89.180'],['可用电量比例','80%','80%'],['电源转换效率','90%','95%']],[68,52,52])
eq(r'I_{p,\max}=\frac{1800}{210\times0.95}=9.023\ \mathrm A<10\ \mathrm A')
p('按最低动力电压计算，单电芯平均最大放电电流9.023/28=0.322 A，低于2.2 A。控制侧平均输入电流约7.99 A；舵机同时额定动作时峰值约15.50 A，控制母线选20 A等级，分支独立保护。动力回路满足10 A约束；实际峰值、浪涌和短路保护须确认。')
sub('7.2  圆盘电池布置、能量及航程',True)
rows=[]
for typ,tag in [('control','C'),('power','P')]:
 for i,q in enumerate(sorted([q for q in g['groups'] if q['kind']==typ],key=lambda q:q['s'])):
  rows.append([tag+str(i+1),q['count'],fmt(q['s']*1000,2),fmt(q['R']-max(math.hypot(*xy) for xy in q['points'])-9.15,2)])
table('表7-3  独立电池盘中心及电芯裸间隙',['盘号','电芯数','s/mm','径向裸间隙/mm'],rows,[35,32,52,53])
p('轴向盘间距70.2 mm，电芯65.2 mm，盘间保留5 mm；电芯与内壁最小裸间隙3.58 mm。按前4层、后6层独立安装，实际单体连片及绝缘需要在该余量内落实。控制各盘可并联子组，动力各盘以28P串段连接。')
eq(r'E_{c,u}=10598.28\times0.8\times0.90=7630.762\ \mathrm{Wh}')
eq(r'E_{p,u}=15954.4\times0.8\times0.95=12125.344\ \mathrm{Wh}')
eq(r't_c=\frac{E_{c,u}}{151},\quad t_p=\frac{E_{p,u}}{P_p},\quad S=1.852k\min(t_c,t_p)')
p('在2～3 kn以0.001 kn间隔扫描，以控制电和动力电最短续航时间计算航程。在2.299 kn时，控制续航50.535 h，动力续航50.526 h；两者基本同步耗尽可用电量。')
eq(r'S_{\max}=1.852\times2.299\times50.526=215.127\ \mathrm{km}')
table('表7-4  巡航速度与航程',['k/kn','Pp/W','航程/km','判断'],[[fmt(k,3),fmt(q['Pin'],2),fmt(q['range'],2),'满足' if q['range']>=200 else '不满足'] for k,q in [(2,rr(2)),(2.1,rr(2.1)),(2.2,rr(2.2)),(2.299,best),(2.4,rr(2.4)),(2.5,rr(2.5)),(3,rr(3))]],[43]*4)
p('任务设备40+20+10+60 W持续工作，未靠关闭设备满足航程。电池可用比例及电源效率均是设计输入，并未另附航程储备。')
new('8  尾舵设计与操纵性校核')
p('主推配十字尾舵，垂直舵共同转向，两个水平舵用于俯仰和差动横滚控制。尾舵根部需避开缩短后的尾壳，取安装半径225 mm，舵轴s=2046.12 mm，根部前缘1995.12 mm、后缘2165.12 mm，根部最小间隙7.39 mm。')
table('表8-1  舵系设计参数',['项目','水平舵','垂直舵'],[['数量','2','2'],['根弦 / 梢弦/mm','170 / 100','170 / 100'],['单舵展长/mm','150','105'],['单舵面积/m²','0.020250','0.014175'],['舵轴直径/mm','15','12'],['总外伸宽/高/mm','750','660']],[62,55,55])
eq(r'S_f=\tfrac12(c_r+c_t)b,\quad AR=\frac{(2b)^2}{2S_f},\quad a_f=\frac{2\pi AR}{2+\sqrt{4+AR^2}}')
eq(r'F_Y=\frac12\rho v^2(2S_f)a_f\delta,\quad N=F_Y(s_f-s_B)')
p('选15°舵角估算侧力，舵心力臂0.953 m。舵机用5 N·m、24 V、20 r/min、50 W等级耐压产品，外置2:1减速，传动效率0.90×0.85，可用输出7.65 N·m。铰链力矩按1.2倍估计最大航速、铰链系数0.15、平均气动弦长0.1380 m及动态/摩擦修正计算。')
table('表8-2  舵力与执行器校核',['工况或项目','计算结果','判断'],[['2.299 kn偏航侧力／力矩','11.47 N / 10.93 N·m','具备舵效'],['4 kn偏航侧力／力矩','34.72 N / 33.09 N·m','具备舵效'],['4.665 kn偏航侧力／力矩','47.22 N / 45.00 N·m','具备舵效'],['方向舵传动所需扭矩','5.989 N·m','＜7.65'],['水平舵传动所需扭矩','4.064 N·m','＜7.65']],[62,67,43])
eq(r'\sigma_b=\frac{32M_b}{\pi d^3},\quad\tau=\frac{16T}{\pi d^3},\quad\sigma_{eq}=2\sqrt{\sigma_b^2+3\tau^2}')
p('垂直、水平舵轴采用最大估算航速的保守载荷136.0 N、190.4 N及扭矩9 N·m，取2倍应力系数后，等效应力152.51、120.44 MPa，均低于暂取200 MPa许用应力。需在详细轴伸、支承及密封结构确定后复核。当前校核说明具备转向力矩，不等同于已验证回转直径。')
new('9  设计结果与结论')
pic(W/'range.png',163,'图9-1  设计艇巡航航速与航程曲线')
table('表9-1  最终总体设计指标核对',['指标','结果','判断'],[['空气中整艇质量','389.63 kg','满足'],['主艇体直径、长','500、2295.12 mm','满足'],['预计含推进器总长','2419.62 mm','估算'],['耐压舱直径、总长','460、1265 mm','初步校核'],['动力电 / 控制电','15.954 / 10.598 kWh','满足'],['设计航程、巡航航速','215.13 km / 2.299 kn','名义满足'],['最大航速','4.665 kn','名义满足'],['1000 m重浮平衡','B≈G=3822.30 N','名义满足'],['重浮心高差','6.207 mm','正静稳性'],['动力电池最大计算电流','9.02 A','满足'],['操纵能力','单推、十字舵','初步满足']],[66,76,30])
p('本方案通过加大耐压舱内径、独立电池盘布置、外环肋结构、缩短中体及采用LD1000浮力材，实现389.63 kg名义整艇质量。通过体积与质量迭代后，1000 m重浮平衡及纵向重浮心对齐；动力、控制电池在经济航速处可用时间基本一致。')
p('工程边界：浮力材料压缩率与部分安装质量尚未实测，推进器低速功率来自拟合；压力壳稳定性为预筛，轴对称模型未涵盖初始缺陷、开孔、接触及疲劳。故本报告为满足指导书的课程方案设计，尚需厂家资料、装配模型及水压试验确认，不作为实际下潜制造依据。')
new('10  组员分工与参考文献')
p('按任务书每组六人填写。以下保留姓名、学号、实际分工与推荐成绩空栏，待组员核实后填写，任务范围仅供分配。')
table('表10-1  团队任务分工表',['序号','姓名','学号','角色','任务分工（建议）','推荐成绩'],[[i,'______','________','组长' if i==1 else '组员',t,'____'] for i,t in enumerate(['总体方案、报告统筹','艇型与总体布置','耐压结构设计与校核','重量、浮力与静稳性','阻力、推进器与尾舵','电池、航程与图表'],1)],[13,25,31,24,55,24],9.5)
sub('参考文献与计算依据')
for s in ['[1] 哈尔滨工程大学. AUV设计作业要求-20261202；海洋机器人设计课程设计作业要求及评分标准.','[2] 课程附件1、附件2：母型艇（直径260、长度2340）及尾部型值表，2022.','[3] 课程附件5：航程及经济航速估算过程-20251110；基于缩比模型阻力试验结果估算阻力-20241128.','[4] 昊野. 产品画册（中文版本，2025年3月24日更新）. 课程附件3，TZ1050S推进器.','[5] 中国船级社. 无人潜水器检验指南，2025.','[6] 中国船级社. 潜水系统和潜水器入级规范，2018.','[7] 752厂. 二次锂电池选型手册. 课程附件4，ICR18650圆柱锂离子电池性能表.','[8] 课程附件6：海洋机器人设计课程设计报告模板.']:
 q=doc.add_paragraph(s,'Report Text');q.paragraph_format.first_line_indent=Mm(0)
p('计算数据随报告保留：重浮心核算及阻力功率航程核算表采用未舍入数据，正文表格为显示舍入值。')
# Convert LaTeX to native math using pandoc, then insert in existing document.
(W/'equations.md').write_text('\n\n'.join('$$\n'+t+'\n$$' for _,t in EQ),encoding='utf8')
subprocess.run(['pandoc',str(W/'equations.md'),'-o',str(W/'equations.docx')],check=True)
with zipfile.ZipFile(W/'equations.docx') as zf:
 rt=etree.fromstring(zf.read('word/document.xml'));ns={'m':'http://schemas.openxmlformats.org/officeDocument/2006/math'};maths=rt.xpath('//m:oMath',namespaces=ns)
assert len(maths)==len(EQ),(len(maths),len(EQ))
for (q,t),m in zip(EQ,maths):q._p.append(copy.deepcopy(m))
dest=O/'AUV_389kg总体方案设计与校核报告.docx';doc.save(dest);print(dest, 'equations',len(EQ))
