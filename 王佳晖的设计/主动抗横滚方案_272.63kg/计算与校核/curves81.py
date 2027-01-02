"""图4和图5。需要 Matplotlib，推荐安装微软雅黑。"""
from motion import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.ticker import MultipleLocator
for f in ['msyh.ttc','msyhbd.ttc','simhei.ttf']:
    a=Path('C:/Windows/Fonts')/f
    if a.exists():fontManager.addfont(str(a))
mpl.rcParams.update({'font.family':['Microsoft YaHei','DejaVu Sans'],'axes.unicode_minus':False,'font.size':11.3,'pdf.fonttype':42})
navy='#163E5C';teal='#047F77';gold='#B75218';grey='#526779';blue='#3980AF'
def axis(ylabel,xlim,ylim,dx,dy):
    fig,ax=plt.subplots(figsize=(8.8,4.3))
    ax.spines[['right','top']].set_visible(False)
    ax.spines[['bottom','left']].set_color(grey)
    ax.tick_params(colors=grey,length=3.5)
    ax.set(xlim=xlim,ylim=ylim)
    ax.set_ylabel(ylabel,color=navy);ax.set_xlabel('航速  v  /  kn',color=navy)
    ax.xaxis.set_major_locator(MultipleLocator(dx));ax.yaxis.set_major_locator(MultipleLocator(dy))
    ax.grid(axis='y',color='#D8E4EC',lw=.8);ax.set_axisbelow(True)
    return fig,ax
def mark(x,y,label,shift,c):
    ax.plot([x],[y],'o',ms=7,mew=1.4,mec='white',color=c,zorder=4)
    ax.annotate(label,xy=(x,y),xytext=shift,textcoords='offset points',color=c,fontsize=11.5,weight='bold',arrowprops=dict(arrowstyle='-',color=c))
def save(name,n):
    ax.legend(loc='upper left',ncol=n,fontsize=10.5,frameon=False,handlelength=2.2,columnspacing=1.3,borderaxespad=.6)
    fig.tight_layout()
    for ext in ['png','pdf']:fig.savefig(Path(__file__).with_name(name+'.'+ext),dpi=300,bbox_inches='tight',pad_inches=.06)
    plt.close(fig)
w=calc()
fig,ax=axis('阻力  R  /  N',(1.98,4.03),(0,102),.25,20)
x=[j/100 for j in range(200,401)]
p=[pt(w,v) for v in x]
for ck,cc,ls,label in [('总阻',navy,'-','全艇阻力'),('裸阻',teal,'--','裸艇阻力'),('',gold,'-.','四舵、换能器与支座')]:
    ax.plot(x,[u[ck] if ck else u['总阻']-u['裸阻'] for u in p],lw=2.3,ls=ls,color=cc,label=label)
mark(2.50,p[50]['总阻'],'2.50 kn     36.52 N',(-30,34),navy)
mark(4,p[-1]['总阻'],'4 kn    91.91 N',(-119,0),navy)
save('resistance81',3)
fig,ax=axis('静水航程  D  /  km',(2,3),(120,245),.1,20)
rows=scan(w)
ax.axvspan(2.473,2.524,color='#E3F2EF',zorder=0)
ax.axhline(200,ls=':',lw=1.6,color=grey)
for index,color,label,ls in [(1,navy,'画册基准，控制侧 155 W','-'),(2,gold,'安装损失、曲线偏差与 160 W 同时计入','--')]:
    ax.plot([r[0] for r in rows],[r[index]['航程'] for r in rows],ls=ls,lw=2.3,color=color,label=label)
mark(2.638,rows[638][1]['航程'],'220.29 km',(20,-5),navy)
mark(2.50,rows[500][1]['航程'],'208.77 km',(-95,12),navy)
mark(2.50,rows[500][2]['航程'],'202.24 km',(-68,-49),gold)
ax.text(2.012,201.8,'200 km',color=grey,fontsize=10.5)
save('range81',2)
fig,ax=axis('横滚角  /  °',(0,24),(-2.45,2.98),2,1)
ax.set_xlabel('时间  /  s',color=navy)
for val in (2,-2):ax.axhline(val,ls=':',color=grey)
ax.axvspan(0,5,color='#e6edef');ax.axvspan(12,13,color='#fae7d6')
for k1,clr,lbl in [(scenario(stiffness(w)),teal,'名义配平'),(scenario(stiffness(calc(870,cases(870)[-1][1])),12,.25,.8,bias=-.2),gold,'联合增重、低舵效与负偏差')]:
    ax.plot([r[0] for r in k1],[r[1] for r in k1],color=clr,lw=1.9,label=lbl)
ax.text(2.5,-1.6,'起始过渡段',ha='center',color=grey)
ax.text(12.5,-1.6,'叠加脉冲',ha='center',color=gold)
save('attitude',2)
fig,ax=axis('静恢复力矩  /  (N·m)',(0,10),(0,7.2),1,1)
ax.set_xlabel('横倾角  /  °',color=navy)
for k1,clr,lbl in [(stiffness(w),teal,'修订版'),(stiffness(calc(870,cases(870)[-1][1])),navy,'修订版联合增重'),(8.4707,grey,'原 252.50 kg 版')]:
    ax.plot([i/10 for i in range(101)],[k1*sin(radians(i/10)) for i in range(101)],color=clr,lw=2.4,label=lbl)
save('static',3)
