"""图4和图5。需要 Matplotlib，推荐安装微软雅黑。"""
from light81 import *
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
fig,ax=axis('阻力  R  /  N',(1.98,4.03),(0,96),.25,20)
x=[j/100 for j in range(200,401)]
p=[trial(w,v) for v in x]
for ck,cc,ls,label in [('总阻',navy,'-','全艇阻力'),('裸阻',teal,'--','裸艇阻力'),('',gold,'-.','四舵、换能器与支座')]:
    ax.plot(x,[u[ck] if ck else u['总阻']-u['裸阻'] for u in p],lw=2.3,ls=ls,color=cc,label=label)
mark(2.51,p[51]['总阻'],'2.51 kn    33.99 N',(-30,34),navy)
mark(4,p[-1]['总阻'],'4 kn    83.92 N',(-119,4),navy)
save('resistance81',3)
fig,ax=axis('静水航程  D  /  km',(2,3),(130,240),.1,20)
rows=[(*r,trial(w,r[0],r[1]['查图推力']/19+.38,158)) for r in scans(w)]
ax.axvspan(2.489,2.529,color='#E3F2EF',zorder=0)
ax.axhline(200,ls=':',lw=1.6,color=grey)
for index,color,label,ls in [(1,navy,'按画册，控制 153 W','-'),(4,gold,'安装损失 5%、读数加 0.38 kgf、控制 158 W','--')]:
    ax.plot([r[0] for r in rows],[r[index]['航程'] for r in rows],ls=ls,lw=2.3,color=color,label=label)
mark(2.658,rows[658][1]['航程'],'220.62 km',(22,-2),navy)
mark(2.51,rows[510][1]['航程'],'208.34 km',(-90,15),navy)
mark(2.51,rows[510][4]['航程'],'201.74 km',(-80,-44),gold)
ax.text(2.012,201.8,'200 km',color=grey,fontsize=10.5)
save('range81',2)
