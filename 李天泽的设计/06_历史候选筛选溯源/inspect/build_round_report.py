from pathlib import Path
import json,math,copy,subprocess,zipfile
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
from matplotlib.patches import Rectangle, Polygon, Circle
from matplotlib.font_manager import FontProperties
from scipy.interpolate import PchipInterpolator
from scipy.integrate import quad
from openpyxl import load_workbook
P=Path.cwd();I=P/'inspect';O=P/'output';W=I/'report_round20261229';W.mkdir(exist_ok=True)
D=json.load(open(I/'round_modules_selected.json'));g=D['geometry'];a=D['structure'];best=D['best'];fem=json.load(open(I/'round_modules_fem.json'));m=g['mass'];rho=1025.;grav=9.81
nc=8*D['cp'];npow=1704;Ec=nc*8.14;Ep=npow*8.14;Ecu=Ec*.8*.9;Epu=Ep*.8*.95
w=load_workbook(next(P.glob('unpacked/**/*.xlsx')),data_only=True).active
x=np.array([w.cell(i,6).value for i in range(10,21)])/1000;y=np.array([w.cell(i,7).value for i in range(10,21)])/1000;xt=x*g['Lt']/.44;rt=y*.5/.26;rt[0]=.060;tail=PchipInterpolator(xt,rt);td=tail.derivative()
def nose(A,B):
 e=math.sqrt(1-(B/A)**2);return math.pi*B*B*(1+A/B/e*math.asin(e))
fm=PchipInterpolator(x,y);dm=fm.derivative();Sm=nose(.21,.13)+2*math.pi*.13*1.69+quad(lambda s:2*math.pi*fm(s)*math.sqrt(1+dm(s)**2),0,.44,points=x)[0]
Sd=nose(g['Ln'],.25)+math.pi*.5*g['Lm']+quad(lambda s:2*math.pi*tail(s)*math.sqrt(1+td(s)**2),0,g['Lt'],points=xt)[0]
kns=np.arange(1,5.01,.5);rm=[3.72,8.13,14.2,21.89,31.21,42.12,54.64,68.74,84.42];knot=1852/3600
cf=lambda U,L:.075/(math.log10(U*L/1.3e-6)-2)**2
cr=PchipInterpolator(kns,[R/(.5*rho*(k*knot)**2*Sm)-cf(k*knot,2.34) for k,R in zip(kns,rm)])
def point(k):
 U=k*knot;Cf=cf(U,g['L']);CR=float(cr(k*math.sqrt(2.34/g['L'])));q=.5*rho*U*U;R=1.15*q*Sd*(Cf+CR)+q*(2*.046*.032*1.2+.06885*.02+.0006);pin=47*R/grav+.4*(R/grav)**2+20;return dict(kn=k,Cf=Cf,CR=CR,R=R,Pe=R*U,Pin=pin,Tc=Ecu/151,Tp=Epu/pin,range=min(Ecu/151,Epu/pin)*k*1.852)
R=[point(float(k)) for k in np.arange(1,5.001,.1)]
assert abs(point(best['kn'])['range']-best['range'])<1e-6
assert abs(sum(q['mass'] for q in g['rows'])-m)<1e-7
assert abs(sum(v for v,s,z in g['buoy'])-g['Vdeep'])<1e-8
assert sum(q['count'] for q in g['groups'] if q['kind']=='control')==nc
assert sum(q['count'] for q in g['groups'] if q['kind']=='power')==npow
plt.rcParams['font.family']=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc').get_name();plt.rcParams['axes.unicode_minus']=False
u=np.array([q['kn'] for q in R]);r=np.array([q['R'] for q in R]);pe=np.array([q['Pe'] for q in R]);T=lambda k:9.81*(25-4.25*(k-3))
fig,ax=plt.subplots(1,2,figsize=(10,3.7),layout='constrained')
ax[0].plot(u,r,color='#235b85',lw=2,label='整艇阻力');xx=np.linspace(3,5,101);ax[0].plot(xx,T(xx),'--',color='#ad6236',label='1750 rpm推力估计');ax[0].scatter([D['vmax']],[T(D['vmax'])],color='#ba772e');ax[0].annotate(f"{D['vmax']:.3f} kn",(D['vmax'],T(D['vmax'])),xytext=(-75,-26),textcoords='offset points',arrowprops={'arrowstyle':'->'});ax[0].set(xlabel='航速 / kn',ylabel='力 / N');ax[0].legend(fontsize=9)
ax[1].plot(u,pe,color='#235b85',lw=2);ax[1].set(xlabel='航速 / kn',ylabel='有效功率 / W')
for z in ax:z.grid(alpha=.22)
fig.savefig(W/'resistance.png',dpi=220);plt.close(fig)
fig,ax=plt.subplots(figsize=(8.4,3.45),layout='constrained');xx=np.linspace(2,3,501);ax.plot(xx,[point(k)['range'] for k in xx],color='#216c7a',lw=2.2);ax.axhline(200,color='#ac6239',ls='--',label='要求200 km');ax.scatter([best['kn']],[best['range']],color='#ad6236');ax.annotate(f"{best['kn']:.3f} kn，{best['range']:.2f} km",(best['kn'],best['range']),xytext=(20,-20),textcoords='offset points',arrowprops={'arrowstyle':'->'});ax.set(xlabel='巡航航速 / kn',ylabel='航程 / km');ax.grid(alpha=.2);ax.legend();fig.savefig(W/'range.png',dpi=220);plt.close(fig)
z=np.load(I/'round_modules_fem_0.5_10.npz');pts=z['points'];tri=z['elements'];val=z['stress'];fig,ax=plt.subplots(figsize=(10,3.6),layout='constrained')
for sign in [1,-1]:
 verts=np.stack([pts[tri,1],sign*pts[tri,0]],axis=2);co=PolyCollection(verts,array=val,cmap='turbo',edgecolors='none');co.set_clim(0,200);ax.add_collection(co)
ax.set(xlim=(-245,935),ylim=(-255,255),xlabel='相对筒体前端轴向位置 / mm',ylabel='径向坐标 / mm');ax.set_aspect('equal');fig.colorbar(co,ax=ax,label='von Mises应力 / MPa');fig.savefig(W/'stress.png',dpi=220);plt.close(fig)
# Accurate-scale two projections and representative cell face.  No fabricated solid details.
L=g['L']*1000;ln=g['Ln']*1000;be=g['be']*1000;ca=g['cylstart']*1000;ce=g['cylend']*1000;ro=a['ro'];zoff=0.25*1000-ro-a['h']-4
xx=np.linspace(0,L,900);rb=np.array([250*math.sqrt(max(0,1-((s-ln)/ln)**2)) if s<ln else 250 if s<=be else float(tail((L-s)/1000))*1000 for s in xx])
fig,axs=plt.subplots(3,1,figsize=(12,10),gridspec_kw={'height_ratios':[1.15,1.15,1]},layout='constrained')
cs={'control':'#6fa7d3','power':'#e2ad57'}
for idx,ax in enumerate(axs[:2]):
 ax.fill_between(xx,-rb,rb,color='#e8efe8',edgecolor='#506570',lw=1)
 th=np.linspace(-math.pi/2,math.pi/2,120);X=np.r_[ca-ro*np.cos(th),ce+ro*np.cos(th[::-1])];Y=np.r_[ro*np.sin(th),ro*np.sin(th[::-1])];off=zoff if idx==0 else 0
 ax.fill(X,Y+off,fc='#dcecf7',ec='#4276a3',lw=1)
 for loc in np.linspace(ca,ce,5)[1:-1]:
  for side in [-1,1]:ax.add_patch(Rectangle((loc-a['b']/2,off+side*ro if side>0 else off-ro-a['h']),a['b'],a['h'],fc='#6e8da1',ec='none'))
 for i,q in enumerate(sorted(g['groups'],key=lambda p:p['s'])):
  s=q['s']*1000;rad=max(math.hypot(*p) for p in q['points'])+9.15
  ax.add_patch(Rectangle((s-32.6,off-rad),65.2,2*rad,fc=cs[q['kind']],ec='white',lw=.8));ax.text(s,off,f"{'C' if q['kind']=='control' else 'P'}{q['count']}",rotation=90,ha='center',va='center',fontsize=7)
 em=g['em']*1000
 if idx==0:
  ax.add_patch(Rectangle((em-200,g['zmain']*1000-100),400,200,fc='#78889c',ec='white'));ax.text(em,g['zmain']*1000,'主控',ha='center',va='center',color='white',fontsize=9)
  ax.add_patch(Rectangle((em+70-75,g['zins']*1000-73.5),150,147,fc='#41a79b',ec='white'));ax.text(em+70,g['zins']*1000,'INS',ha='center',va='center',fontsize=8)
  ax.add_patch(Rectangle((g['sdvl']*1000-56,45),112,170,fc='#b97a91',ec='white'));ax.text(g['sdvl']*1000,120,'DVL',ha='center',fontsize=8)
  ax.add_patch(Rectangle((g['ssonar']*1000-67,-155),134,110,fc='#83a9a1',ec='white'));ax.text(g['ssonar']*1000,-103,'声呐舱',ha='center',fontsize=8)
  ax.add_patch(Rectangle((g['sD']*1000-85,-235.5),170,75,fc='#aa9cce',ec='white'));ax.text(g['sD']*1000,-196,'上舵机',ha='center',fontsize=7)
 else:
  ax.add_patch(Rectangle((em-200,-100),400,200,fc='#78889c',ec='white'));ax.text(em,0,'主控/INS投影',ha='center',color='white',fontsize=8)
  for sgn in [-1,1]:
   ax.add_patch(Rectangle((g['sD']*1000-85,sgn*140-50),170,100,fc='#aa9cce',ec='white'));ax.text(g['sD']*1000,sgn*140,'舵机',ha='center',fontsize=7)
   ax.add_patch(Rectangle((g['sonar']*1000-250,sgn*241-16),500,32,fc='#b97a91',ec='white'));ax.text(g['sonar']*1000,sgn*241,'换能器',ha='center',fontsize=7)
  ax.add_patch(Rectangle((g['sdvl']*1000-56,-56),112,112,fc='#b97a91',ec='white'));ax.text(g['sdvl']*1000,0,'DVL',ha='center',fontsize=7)
 span=105 if idx==0 else 150;root=225;sf=L-300
 for sgn in [-1,1]:
  xy=np.array([[sf,root],[sf+170,root],[sf+121,root+span],[sf+21,root+span]]);xy[:,1]*=sgn;ax.add_patch(Polygon(xy,fc='#d98e55',ec='#a66e3f',lw=.7))
 ax.add_patch(Rectangle((L-171.4,-47),231.4,94,fc='#7b8b96',ec='white'));ax.text(L-60,0,'主推',ha='center',color='white',fontsize=8)
 ax.axhline(0,color='#70818c',ls=':',lw=.6);ax.set_xlim(-25,L+190);ax.set_ylim(400,-400);ax.set_aspect('equal');ax.set_title(('侧视（Z向下）' if idx==0 else '俯视（Y向右舷）')+'　轴向距离s / mm');ax.set_xlabel('s / mm');ax.set_ylabel('mm')
ax=axs[2];q=max(g['groups'],key=lambda q:q['count']);ax.add_patch(Circle((0,0),a['ro']-a['t'],fill=False,ec='#486780',lw=1.5));
for y0,z0 in q['points']:ax.add_patch(Circle((y0,z0),9.15,fc=cs[q['kind']],ec='#537c96',lw=.25))
ax.set(xlim=(-235,235),ylim=(-235,235),aspect='equal',title=f"典型圆盘：{q['count']}节圆柱电芯，径向截面 / mm");ax.axis('off')
fig.savefig(W/'layout.png',dpi=220);plt.close(fig)
# Reuse the existing course report template formatting and native table helpers only.
old=Path('inspect/build_389_report.py').read_text()
exec(old[old.index('# template cover:'):old.index('# cover intact, TOC')].replace("（轻量化与总体性能校核）","（圆盘式电池与总体性能校核）"),globals())
def row(name):return next(q for q in g['rows'] if q['name']==name)
def f(v,n=3):return f'{v:.{n}f}'
def para(t):return p(t)
def page(title):return new(title)
def line(t):return p(t)
def h2(t):return sub(t)
def result(v,threshold,unit=''):return '满足' if v>=threshold else '不满足'
# TOC: each listed chapter starts a deliberately separated page.
q=doc.add_paragraph('目录','Heading 1');q.alignment=WD_ALIGN_PARAGRAPH.CENTER;q.paragraph_format.page_break_before=True
titles=['1  任务要求及设计思路','2  艇型与尺度确定','3  圆盘式总体布置','4  电池盘及舱外装配校核','5  重量与重心核算','6  排水体积与浮心校核','7  耐压舱结构设计与应力','8  稳定性及有限元校核','9  母型阻力换算与新艇阻力','10  推进器及电池选型','11  航程与经济航速','12  尾舵设计与操纵性','13  总体指标与结论','14  组员分工与参考文献']
for i,t0 in enumerate(titles,3):
 q=doc.add_paragraph(style='Report TOC');q.paragraph_format.space_after=Pt(7);q.paragraph_format.tab_stops.add_tab_stop(Mm(165),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS);q.add_run(t0+'\t'+str(i))
page(titles[0])
p('本设计仅完成AUV部分，以1000 m级自主水下作业为任务背景。采用直径500 mm回转体主艇型、单耐压舱、九个独立圆盘式电池模块、单主推进器及十字形尾舵；不设置悬停推进器。所选方案为本轮圆盘式搜索中优先缩短耐压舱的1160 mm方案，而非最轻的1173 mm方案。')
table('表1-1  任务与结果',['项目','任务要求','本方案'],[['主艇体外径','500 mm','500 mm'],['空气中质量','≤600 kg',f(m)+' kg'],['最大工作深度','1000 m','1000 m'],['航程（全部设备工作）','≥200 km',f(best['range'])+' km'],['巡航速度','2～3 kn',f(best['kn'])+' kn'],['最大航速','≥4 kn',f(D['vmax'])+' kn'],['正常浮力状态','中性浮力','1000 m名义平衡'],['操纵功能','航行转向','单推+十字舵']],[62,56,54])
p('详细AUV任务书[1]规定外径500 mm、排水量不超过600 kg；综合评分材料另有尺寸及重量口径，采用更直接的AUV专用任务书参数。本设计质量亦小于500 kg。艇长区分主艇体长度与推进器外伸后的包络长度。')
h2('1.1  已知主要设备')
table('表1-2  指导书设备参数',['设备','外形 / mm','质量 / kg','功率 / W'],[['主控','400×200×200','15','40'],['INS','150×145×147','5','20'],['DVL','Φ112×170','2.6','10'],['侧扫声呐电子舱','Φ110×134','2.6','60（整套）'],['侧扫换能器','500×46×32，2个','2.8','计入声呐']],[42,65,30,35])
p('设计流程：任务约束→母型阻力换算与推进匹配→动力/控制双电池配置→圆盘式排布与耐压结构筛选→重浮力反求艇长→重新计算阻力、航程、舵效及静稳性。以s表示从艏向艉的正轴距离；按指导书SNAME坐标X=−s、Y向右舷、Z向底部。')
page(titles[1])
p('以母型艇长2340 mm、外径260 mm为基础，保持艏部半椭球长短轴比例，径向半径扩大到250 mm。尾段采用母型尾部型值[2]，径向按500/260、轴向缩放到450 mm，尾口半径修正到60 mm以预留主推机身。')
eq(r'L_n=210\times500/260=403.846\ \mathrm{mm},\quad L=L_n+L_m+L_t')
eq(r'r_n(s)=R\sqrt{1-[(s-L_n)/L_n]^2}')
table('表2-1  尾段型值（距艇尾x，PCHIP插值）',['x/mm','r/mm','x/mm','r/mm'],[[f(xt[i]*1000,1),f(rt[i]*1000,2),f(xt[i+6]*1000,1) if i+6<len(xt) else '—',f(rt[i+6]*1000,2) if i+6<len(xt) else '—'] for i in range(6)],[43]*4)
eq(r'V_n=\frac{2}{3}\pi R^2L_n,\quad V_m=\pi R^2L_m,\quad V_t=\pi\int_0^{L_t}r_t^2\,dx')
h2('2.1  联合寻优与方案取舍')
table('表2-2  已计算的圆盘式候选方案',['外径/mm','筒长/mm','舱总长/mm','控制组','整艇/kg','航程/km'],[['463','710','1173','8S152P','356.814','200.169'],['470','690','1160','8S153P','358.650','200.370'],['470','690','1160','8S154P','359.241','200.851']],[25,27,28,33,30,29],9.5)
p('按舱径、壳厚、外环肋和电池盘完整性进行离散筛选，限制壳体外包络、圆盘裸间隙、强度与稳定性，随后校核纵向配平及航程。最轻方案与舱最短方案不同；本轮确定1160 mm方案，因此不混用356.814 kg方案数据。')
table('表2-3  最终主艇体尺度',['艏段/mm','中体/mm','尾段/mm','主艇体长/mm','长径比'],[[f(g['Ln']*1000),f(g['Lm']*1000),f(g['Lt']*1000),f(g['L']*1000),f(g['L']/.5)]],[34,34,34,38,32])
p('主艇体长2140.940 mm；若推进器机体在尾段内轴向占用171.4 mm、厂商总长294～356 mm，则装配总长约2263.5～2325.5 mm。实际外伸及重心应依据选定版本安装图修订。')
page(titles[2])
p('主控按400 mm纵向尺寸布置，INS与主控上下分层；电池不包围主控。前部3个圆盘为控制电池，后部6个圆盘含5个动力盘与1个控制盘，各盘仅使用同一电池体系。两端低直径圆盘利用半球封头。')
pic(W/'layout.png',157,'图3-1  总体布置、侧视/俯视及典型圆盘截面（轴向距离s向艉）')
p('图为名义几何包络投影。推进器、端子、接插件、支承件和舵机均需详细装配图验证；投影重合不等于实体干涉。')
page(titles[3])
rows=[]
for i,q in enumerate(sorted(g['groups'],key=lambda q:q['s']),1):
 rr=max(math.hypot(*xy) for xy in q['points'])+9.15
 rows.append([i,'控制' if q['kind']=='control' else '动力',q['count'],f(q['s']*1000,1),f(2*rr,1),f(q['R']-rr,3)])
table('表4-1  9个完整电池盘（依艇艏至艇艉）',['盘号','类型','电芯数','s/mm','裸外径/mm','径向净距/mm'],rows,[20,28,24,33,33,34],9.5)
p('电芯最大直径18.3 mm、长度65.2 mm；径向中心距19.3 mm、轴向层距68.7 mm，裸电芯间隙1.0及3.5 mm。盘内采用成对六角密排；最大裸外径约419.4 mm，最小裸径向净距3.504 mm。圆盘支撑2 kg，分体连接件含在1.5 kg线束预算内。')
table('表4-2  关键设备名义位置',['设备','s/mm','Y/mm','Z/mm'],[['耐压舱轴心',f((g['cylstart']+g['cylend'])*500,1),'0',f(zoff,1)]]+[[name,f(row(name)['s']*1000,1),'0',f(row(name)['z']*1000,1)] for name in ['主控','INS','DVL','声呐电子舱','推进器','前配重','后配重']]+[['侧舵机',f(g['sD']*1000,1),'±140','−80'],['上舵机',f(g['sD']*1000,1),'0','−198'],['两侧换能器',f(g['sonar']*1000,1),'±241.1','112.4']],[64,36,36,36],9.5)
p(f"耐压舱顶点s={g['headstart']*1000:.2f}～{g['headend']*1000:.2f} mm，圆筒前后端{g['cylstart']*1000:.2f}、{g['cylend']*1000:.2f} mm。主控两侧轴向净距各7.35 mm；后封头至中体尾端222.59 mm，环肋及法兰外径490 mm，舱轴下移1 mm后最小艇壳净距4 mm。舱外设备包络预计满足轴向布置，绝缘及安装公差待复核。")
page(titles[4])
eq(r'X_G=\frac{\sum m_iX_i}{\sum m_i},\quad Z_G=\frac{\sum m_iZ_i}{\sum m_i}')
rows=[[q['name'],f(q['mass']),f(-q['s']*1000,2),f(q['z']*1000,2),f(-q['mass']*q['s']*1000,1),f(q['mass']*q['z']*1000,1)] for q in g['rows']]
rows.append(['合计 / 重心',f(m),f(-g['SG']*1000,2),f(g['ZG']*1000,2),f(-g['SG']*m*1000,1),f(g['ZG']*m*1000,1)])
table('表5-1  重量与重心核算（Y向对称）',['项目','m/kg','X/mm','Z/mm','mX/(kg·mm)','mZ/(kg·mm)'],rows,[48,23,24,22,30,25],9)
p(f"整艇质量{m:.4f} kg。控制电池55.692 kg、动力电池77.532 kg、耐压结构{a['mass']:.3f} kg、浮力材料{D['foam_mass']:.3f} kg。前、后各0.25 kg可调名义配铅，留有配重槽。安装件、舵机及附件为设计质量预算，需实际称重校正；不得把0.5 kg视为制造后的最终配重量。")
page(titles[5])
p('采用LD1000浮力材料，密度390 kg/m³，按任务书材料表[1]；工作深度体积压缩率暂取1%。体积平衡中扣除灌水孔及外部湿空间、泡沫压缩和耐压壳弹性收缩，并计入舵、换能器及推进器外露排水。')
eq(r'V_f=V_b-V_e-V_w,\quad m=m_0+\rho_f V_f')
eq(r'm=\rho(V_b+V_{ext}-V_w-\epsilon V_f-\Delta V_p)')
vb=g['Vbody'];vw=-sum(v for v,s,z in g['buoy'][6:10]);ve=vb-g['Vfoam']-vw;vext=sum(v for v,s,z in g['buoy'][3:6])
table('表6-1  浮力计算输入与结果',['物理量','结果'],[['固定质量m₀/kg',f(m-D['foam_mass'])],['设备结构排除占积Ve/L',f(ve*1000)],['灌水空间Vw/L',f(vw*1000)],['附体有效体积Vext/L',f(vext*1000)],['浮力材料体积Vf/L',f(g['Vfoam']*1000)],['主艇体几何体积Vb/L',f(vb*1000)],['耐压舱弹性体积收缩/L',f(g['shrink']*1000)],['1000 m有效排水体积/L',f(g['Vdeep']*1000)]],[105,67],9.5)
eq(r'X_B=\frac{\sum V_iX_i}{\sum V_i},\quad Z_B=\frac{\sum V_iZ_i}{\sum V_i}')
names=['艏部','平行中体','尾部','四片舵','两侧换能器','外伸推进器','DVL灌水窗口','舵机灌水空间','前配重灌水区','后配重灌水区','浮力材压缩','耐压舱收缩']
rows=[[n,f(v*1000),f(-s*1000,2),f(z*1000,2),f(-v*s*1e6,1),f(v*z*1e6,1)] for n,(v,s,z) in zip(names,g['buoy'])]
rows.append(['合计 / 浮心',f(g['Vdeep']*1000),f(-g['SB']*1000,2),f(g['ZB']*1000,2),f(-g['SB']*g['Vdeep']*1e6,1),f(g['ZB']*g['Vdeep']*1e6,1)])
table('表6-2  浮心核算（扣除项为负号）',['项目','V/L','X/mm','Z/mm','VX/(L·mm)','VZ/(L·mm)'],rows,[46,25,24,22,30,25],9)
p(f"G=B={m*grav:.3f} N，纵向重浮心均为X={-g['SG']*1000:.3f} mm；BG={g['BG']*1000:.3f} mm，小角度恢复力矩斜率{m*grav*g['BG']:.3f} N·m/rad。水面预计为正浮力，压缩率和实艇配重需试验确定。")
page(titles[6])
p('单耐压舱采用外环肋圆筒与两半球形封头组合，材料候选6061-T6铝合金；密度2700 kg/m³，E=70 GPa、ν=0.33、屈服强度240 MPa为课程计算输入，实际材料状态及连接区应复验。')
eq(r'p_w=\rho gh=10.05525\ \mathrm{MPa},\quad p_c=1.5p_w=15.082875\ \mathrm{MPa}')
table('表7-1  结构参数及质量',['项目','名义值'],[['圆筒外径 / 内径','470 / 427 mm'],['圆筒长度 / 耐压舱总长','690 / 1160 mm'],['筒体 / 封头壁厚','21.5 / 13.0 mm'],['减薄计算厚度','21.0 / 12.5 mm'],['外环肋','3道，60×10 mm'],['肋距','172.5 mm'],['连接部位','外径490 mm连续凸台，40 mm渐变'],['连续结构质量',f(a['continuous_solid_mass'])+' kg'],['连接件、密封等质量预留','7.000 kg'],['耐压总质量',f(a['mass'])+' kg']],[80,92])
h2('7.1  圆筒及球壳应力')
p('采用闭口厚壁圆筒和完整球壳的Lamé解析解，内压取0，外压取设计计算压力。以a为内半径、b为外半径，最大名义等效应力在内表面。减薄0.5 mm用于初步考虑尺寸公差。')
eq(r'A=-\frac{pb^2}{b^2-a^2},\ B=-\frac{pa^2b^2}{b^2-a^2},\ \sigma_r=A-B/r^2,\ \sigma_\theta=A+B/r^2,\ \sigma_z=A')
eq(r'\sigma_{\mathrm{cyl}}=\frac{\sqrt{3}pb^2}{b^2-a^2},\qquad \sigma_{\mathrm{head}}=\frac{3pb^3}{2(b^3-a^3)}')
table('表7-2  减薄工况名义应力',['项目','计算/MPa','初筛限值/MPa','判断'],[['圆筒等效应力',f(a['cyl']),160,'满足'],['球壳等效应力',f(a['head']),160,'满足'],['环肋名义环向应力',f(a['ring_stress']),144,'满足']],[59,39,46,28])
p('上述限值为本课程的初筛计算口径；设计计算压力、安全系数和允许应力均不能替代完整入级规范的材料、制造、检验与试验要求。')
page(titles[7])
p('外压整体稳定性以减薄截面、肋距、等效长度进行非弹性初筛。记R为筒壁中面半径、l为肋距、F为肋截面面积、I为有效板宽组合截面惯性矩，等效长度Le=690+0.8×235=878 mm；扫描周向波数n=2～30。')
eq(r'M=\frac{\pi R}{L_e},\quad p_e=\frac E{n^2-1+0.5M^2}\left[\frac tR\left(\frac{M^2}{M^2+n^2}\right)^2+\frac{I(n^2-1)^2}{R^3l}\right]')
eq(r'\sigma_e=\frac{p_eR}{t+F/l},\quad\sigma_j=\begin{cases}\sigma_e,&\sigma_e\le\sigma_y/2\\\sigma_y(1-\sigma_y/(4\sigma_e)),&\sigma_e>\sigma_y/2\end{cases}')
p('整体压力取0.83σj(t+F/l)/R；肋间以u=0.643l/√(Rt)、曲板弹性压力0.6E(t/R)²/(u−0.37)作非弹性修正并乘0.75；球头以C=0.93th/(b−th/2)、0.84EC²求理想压力并经非弹性及0.9折减。')
table('表8-1  稳定性初筛结果',['项目','计算/MPa','比较值/MPa','结论'],[['整体理想弹性最小压力',f(a['pe']),f(a['n'],0)+'阶波数','供折减'],['整体非弹性压力',f(a['global_screen']),'18.099','满足'],['肋间非弹性压力',f(a['local_screen']),'15.083','满足'],['封头非弹性压力',f(a['head_screen']),'15.083','满足']],[60,40,44,28],9.5)
pic(W/'stress.png',145,'图8-1  15.083 MPa外压减薄轴对称模型等效应力')
table('表8-2  网格细化计算',['轴向步长/mm','单元数','峰值应力/MPa','最大位移/mm'],[[q['dx'],q['elements'],f(q['peak_vm']),f(q['max_disp'],4)] for q in fem['results']],[43]*4,9.5)
p('线弹性轴对称模型细网格峰值191.380 MPa，小于名义屈服强度240 MPa；未模拟孔口、螺栓、密封接触、焊接缺陷及非轴对称压溃，因此仍须详细结构校核及外压试验。')
page(titles[8])
p('基于附件5[3]的相似换算方法，先将母型试验阻力反算剩余阻力系数，再以等傅汝德数插值得到设计艇CR；摩擦阻力按新艇自身雷诺数重新计算。海水运动黏度暂取1.3×10⁻⁶ m²/s。')
eq(r'Re=\frac{vL}{\nu},\quad C_f=\frac{0.075}{(\lg Re-2)^2},\quad C_{R,m}=\frac{R_m}{0.5\rho v_m^2S_m}-C_{f,m}')
eq(r'v_m=v_d\sqrt{\frac{L_{mother}}{L_d}},\quad C_{R,d}(Fr)=C_{R,m}(Fr)')
p(f'母型湿表面积Sm={Sm:.4f} m²；新艇按三段回转曲面积分得到Sd={Sd:.4f} m²。主艇体取15%修正并另计附体阻力；该系数为课程估算假设。')
eq(r'R_d=1.15\frac{\rho v_d^2S_d}{2}(C_{f,d}+C_{R,d})+\frac{\rho v_d^2}{2}[2(0.046)(0.032)(1.2)+0.06885(0.02)+0.0006]')
table('表9-1  新艇阻力复算',['航速/kn','母型R/N','新艇Cf','新艇CR','新艇R/N','有效功率/W'],[[f(k,1),f(rm0,2),f(point(k)['Cf'],6),f(point(k)['CR'],6),f(point(k)['R'],2),f(point(k)['Pe'],2)] for k,rm0 in zip(kns,rm)],[24,29,29,29,29,32],9.5)
pic(W/'resistance.png',165,'图9-1  阻力-航速、推进器推力及有效功率曲线')
p('5 kn时等傅汝德对应母型数据略超范围，属于外推；实际新艇剩余阻力仍须通过CFD或试验验证，本报告未将母型总阻力系数直接套用新艇。')
page(titles[9])
p('依据附件3[4]选TZ1050S推进器1500 m版本，额定功率1800 W，额定转速1750 r/min，外罩直径243.5 mm，厂商总长294～356 mm、空气质量6.9～8.0 kg，设计取8 kg。型录列可选电压等级72～300 VDC，不能理解为单一实际配置已确认全电压范围。')
eq(r'T(k)=9.81[25-4.25(k-3)]\ \mathrm N,\quad 3\le k\le5')
p(f"按型录1750 rpm推力曲线近似，4 kn推力{T(4):.2f} N大于阻力{point(4)['R']:.2f} N，推力/阻力交点{D['vmax']:.3f} kn。未计伴流与推力减额，属名义最大航速。")
table('表10-1  控制侧功率预算',['项目','功率/W','依据'],[['主控、INS、DVL、声呐','40+20+10+60','指导书'],['推进控制信号及深度传感','3+2','设计估计'],['舵机待机与控制','7.92','预算'],['舵机平均动作','7.50','3×50 W×5%'],['合计 / 计算','150.42 / 151','计算取整']],[78,45,49],9.5)
p('选附件4[5]的ICR18650：3.7 V、2.2 Ah、Φ18.3×65.2 mm、45.5 g，最大放电电流2.2 A。单芯工作范围暂按3.0～4.2 V；控制8串通过稳压输出24 V，动力71串适应10 A动力回路。')
table('表10-2  电池组参数',['参数','控制电池','动力电池'],[['串并联方式','8S153P','71S24P'],['电芯数量','1224','1704'],['标称电压/V','29.6','262.7'],['估计电压范围/V','24～33.6','213～298.2'],['容量/Ah','336.6','52.8'],['标称能量/Wh',f(Ec,2),f(Ep,2)],['电芯质量/kg','55.692','77.532'],['可用电量比例 / 转换效率','80% / 90%','80% / 95%']],[68,52,52],9.5)
eq(r'I_{p,max}=\frac{1800}{213\times0.95}=8.896\ \mathrm A<10\ \mathrm A')
p('71串满充298.2 V，距离300 V等级仅1.8 V；需厂家确认具体控制器最大连续输入、保护限值及瞬态回馈。8串低电压端需适配升降压电源，动力与控制盘必须独立绝缘、分支保护及BMS管理。')
page(titles[10])
p('全任务设备持续工作，控制侧按151 W计算。推进输入功率由型录低速读图拟合，仅用于2～3 kn航程估算，不能视为高航速实测耗电。')
eq(r'P_p=47\frac R{9.81}+0.4\left(\frac R{9.81}\right)^2+20\ \mathrm W')
eq(r'E_{c,u}=9963.36\times0.8\times0.90=7173.6192\ \mathrm{Wh}')
eq(r'E_{p,u}=13870.56\times0.8\times0.95=10541.6256\ \mathrm{Wh}')
eq(r't_c=E_{c,u}/151,\quad t_p=E_{p,u}/P_p,\quad S=1.852k\min(t_c,t_p)')
table('表11-1  经济航速搜索',['航速/kn','阻力/N','推进输入/W','航程/km','判断'],[[f(q['kn'],3),f(q['R'],2),f(q['Pin'],2),f(q['range'],3),'满足' if q['range']>=200 else '不满足'] for q in [point(2),point(2.1),point(2.2),best,point(2.3),point(2.4),point(2.5),point(3)]],[34,34,38,38,28],9.5)
pic(W/'range.png',156,'图11-1  2～3 kn巡航速度与航程曲线')
p(f"以0.001 kn网格搜索，经济航速{best['kn']:.3f} kn，阻力{best['R']:.3f} N，控制续航{best['Tc']:.4f} h，动力续航{best['Tp']:.4f} h，航程{best['range']:.3f} km。余量仅{best['range']-200:.3f} km（{(best['range']/200-1)*100:.3f}%）；未另外计入逆流、老化、额外任务负载和预留返航电量。")
page(titles[11])
p('采用十字形尾舵，两个垂直舵用于偏航，两个水平舵用于俯仰及差动横滚。推进器只提供主推，故不考虑无航速悬停转向。初步估算取根弦170 mm、梢弦100 mm，两垂直舵展长105 mm、水平舵150 mm。舵根安装半径225 mm、轴向根部起点距艇尾300 mm，须按装配实际校核尾壳及传动根部。')
table('表12-1  舵系参数',['项目','垂直舵','水平舵'],[['数量','2','2'],['根弦 / 梢弦/mm','170 / 100','170 / 100'],['单舵展长/mm','105','150'],['单舵面积/m²','0.014175','0.020250'],['舵轴直径/mm','12','15'],['舵机储备','1个共用方向','2个独立水平']],[64,54,54])
eq(r'S_f=\tfrac12(c_r+c_t)b,\quad AR=\frac{(2b)^2}{2S_f},\quad a_f=\frac{2\pi AR}{2+\sqrt{4+AR^2}}')
eq(r'F_Y=\frac{1}{2}\rho v^2(2S_f)a_f\delta,\quad N=F_Y(s_f-s_B)')
b=.105;sf=.5*(.17+.10)*b;AR=(2*b)**2/(2*sf);slope=2*math.pi*AR/(2+math.sqrt(4+AR**2))
def rud(k):
 v=k*knot;F=.5*rho*v*v*(2*sf)*slope*math.radians(15);return F,F*(g['sfin']-g['SB'])
qd=.5*rho*(1.2*D['vmax']*knot)**2;mac=2/3*.17*(1+.1/.17+(.1/.17)**2)/(1+.1/.17)
Tv=2*qd*(2*sf)*mac*.15+.5;Th=2*qd*(.02025)*mac*.15+.5
table('表12-2  15°舵角力矩估算',['航速或校核项','数值','判断'],[[f(k,3)+' kn',f(rud(k)[0],2)+' N / '+f(rud(k)[1],2)+' N·m','具有舵效'] for k in [best['kn'],4,D['vmax']]]+[['垂直舵传动扭矩',f(Tv,3)+' N·m','≤7.65'],['单水平舵传动扭矩',f(Th,3)+' N·m','≤7.65']],[58,70,44])
p('舵机暂按24 V、50 W、5 N·m及2:1减速等级配套，传动效率0.90×0.85，输出扭矩7.65 N·m。扭矩预算采用1.2倍最大航速、铰链系数0.15、2倍载荷及0.5 N·m摩擦项。舵机均为待落实的1000 m耐压设备预算，真实回转直径、动稳性和舵轴强度需结合详细轴系、流场及试验验证。')
page(titles[12])
table('表13-1  总体结果及各项校核',['指标','设计结果','判断'],[['主艇体外径／长度',f(500,0)+' / '+f(g['L']*1000)+' mm','满足'],['耐压舱径／长度','470 / 1160 mm','初筛通过'],['空气中整艇质量',f(m)+' kg','满足'],['1000 m排水体积',f(g['Vdeep']*1000)+' L','平衡'],['重心X、Z',f(-g['SG']*1000)+' / '+f(g['ZG']*1000)+' mm','—'],['浮心X、Z',f(-g['SB']*1000)+' / '+f(g['ZB']*1000)+' mm','—'],['重浮心高差',f(g['BG']*1000)+' mm','正静稳性'],['控制、动力电池','8S153P / 71S24P','名义满足'],['最大航速',f(D['vmax'])+' kn','满足'],['经济航速与航程',f(best['kn'])+' kn / '+f(best['range'])+' km','名义满足'],['最大应力',f(fem['results'][-1]['peak_vm'])+' MPa','初筛通过'],['转向','单推＋十字尾舵','具备舵效']],[64,77,31],9.5)
p('本轮选用完整圆盘电池组，耐压舱比1178 mm完整盘旧方案缩短18 mm，采用470 mm外径及690 mm圆筒长；整艇空气中质量358.650 kg。其相较1163 mm阶梯环方案增加约0.046 kg，与最轻356.814 kg圆盘候选相比增加约1.84 kg，但减小耐压舱长度13 mm。')
h2('13.1  必须落实的工程验证')
p('（1）圆盘支撑、轴向3.5 mm间隙及高低压之间绝缘、端部引线与BMS需详细装配图；控制电池前后分体的连接与保护需落实。')
p('（2）1500 m推进器具体高压配置、低速功率曲线及母线瞬态须确认；71S满充与300 V等级余量极小。')
p('（3）耐压舱需完整三维失稳、初始缺陷、孔口、连接与密封校核及外压试验。浮力材料压缩、外购件排水体积及实物称量须验证，并预留配重调节。')
p('（4）本方案航程名义余量仅0.185%，不应视为可靠实艇续航储备。报告只用于课程方案比较，不能替代实艇制造、下潜及安全验收文件。')
page(titles[13])
p('课程要求每组六人，未提供实际组员姓名、学号及分工记录，以下为待组员核实的任务分工表，不编造姓名或成绩。')
table('表14-1  组员分工（待填）',['序号','姓名','学号','角色','建议任务','推荐成绩'],[[i,'________','________','组长' if i==1 else '组员',t,'____'] for i,t in enumerate(['总体方案与报告统筹','艇型和总布置','耐压结构校核','重浮力与稳性','阻力、推进及舵','电池、航程与图表'],1)],[14,25,31,24,54,24],9.5)
h2('参考文献与计算依据')
for s in ['[1] 哈尔滨工程大学. AUV设计作业要求-20261202；海洋机器人课程设计作业要求及评分标准.','[2] 课程附件1、附件2：母型艇（直径260、长度2340）及尾部型值表，2022.','[3] 课程附件5：航程及经济航速估算过程-20251110；基于缩比模型阻力试验结果估算阻力-20241128.','[4] 昊野科技. 产品画册（中文版本，2025年3月24日更新）. 课程附件3，TZ1050S推进器选型及推力曲线.','[5] 752厂. 二次锂电池选型手册. 课程附件4，圆柱形锂离子电池性能表.','[6] 中国船级社. 无人潜水器检验指南；潜水系统和潜水器入级规范. 作为外压设计原则参考，不代表本方案已经入级审查.','[7] 课程附件6：海洋机器人设计课程设计报告模板.']:
 q=doc.add_paragraph(s,'Report Text');q.paragraph_format.first_line_indent=Mm(0)
p('以未舍入数值参与全部计算，正文表格为显示舍入值。')
# native Word equations
(W/'equations.md').write_text('\n\n'.join('$$\n'+t+'\n$$' for _,t in EQ),encoding='utf8')
subprocess.run(['pandoc',str(W/'equations.md'),'-o',str(W/'equations.docx')],check=True)
with zipfile.ZipFile(W/'equations.docx') as zz:
 rt=etree.fromstring(zz.read('word/document.xml'));maths=rt.xpath('//m:oMath',namespaces={'m':'http://schemas.openxmlformats.org/officeDocument/2006/math'})
assert len(maths)==len(EQ),(len(maths),len(EQ))
for (q,t),mm in zip(EQ,maths):q._p.append(copy.deepcopy(mm))
dest=O/'AUV_1160mm圆盘电池总体设计与校核报告.docx';doc.save(dest);print(dest,'equations',len(EQ))
