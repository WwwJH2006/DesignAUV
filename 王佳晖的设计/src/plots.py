import sys,os
from pathlib import Path
d=Path(__file__).resolve().parent
sys.path.insert(0,str(d/'lib'))
from auv import *
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt,numpy as np
from matplotlib.patches import Rectangle,Polygon,Circle,FancyArrowPatch
from matplotlib.font_manager import fontManager,FontProperties
for f in ['msyh.ttc','msyhbd.ttc','simhei.ttf']:
 fontManager.addfont('C:/Windows/Fonts/'+f)
mpl.rcParams.update({'font.family':'Microsoft YaHei','font.size':11,'axes.unicode_minus':False,'lines.solid_capstyle':'round','pdf.fonttype':42})
navy='#193855';blue='#22699C';teal='#087F7B';gold='#B95716';grey='#607487';lt='#DDE8EF';lead='#594A6A'
def save(f,name):
 f.savefig(d/(name+'.png'),dpi=320,bbox_inches='tight',pad_inches=.045,facecolor='white')
 if name[1:] in ['ga','cells']:f.savefig(d/(name+'.pdf'),bbox_inches='tight',pad_inches=.045,facecolor='white')
 plt.close(f)
def txt(a,x,y,s,co=navy,fs=11,**kw):
 a.text(x,y,s,ha='center',va='center',color=co,fontsize=fs,**kw)
def box(a,x,y,w,h,col,edge=navy,**kw):a.add_patch(Rectangle((x,y),w,h,facecolor=col,edgecolor=edge,lw=.9,**kw))
def axis(a):
 a.set_aspect('equal');a.axis('off')
def dim(a,x1,x2,h,s,offset=-40):
 a.plot([x1,x2],[h,h],lw=.8,c=grey)
 for x in [x1,x2]:
  a.plot([x-10,x+10],[h-13,h+13],lw=.8,c=grey)
 txt(a,(x1+x2)/2,h+offset,s,navy,11)
def label(a,x,y,tx,ty,s,co=navy):
 a.plot([x,tx,tx],[y,(ty+y)*.5,ty+(-24 if ty>y else 24)],lw=.8,c=co)
 a.scatter([x],[y],s=8,c=co)
 txt(a,tx,ty,s,co,10.7)

from matplotlib.ticker import MultipleLocator
def graph(xmax,ymax,xmin,xloc,yloc,ylabel):
    f,a=plt.subplots(figsize=(8.15,3.65))
    a.set(xlim=(xmin,xmax),ylim=(0,ymax))
    a.xaxis.set_major_locator(MultipleLocator(xloc))
    a.yaxis.set_major_locator(MultipleLocator(yloc))
    a.grid(color=lt,linewidth=.7)
    a.set_axisbelow(True)
    a.set_xlabel('航速  /  kn',color=navy)
    a.set_ylabel(ylabel,color=navy)
    a.tick_params(colors=navy)
    for key,sp in a.spines.items():sp.set_color('none' if key in ['top','right'] else grey)
    return f,a
f,a=graph(4.08,150,1,.5,30,'直航阻力  /  N')
vx=np.linspace(1,4,250)
a.plot(vx,[drag(i)[4] for i in vx],c=blue,ls='--',lw=2,label='裸艇换算')
a.plot(vx,[drag(i)[5] for i in vx],c=teal,lw=2.5,label='设计阻力（K = 1.35）')
for x,ds in [(2.15,(-12,17)),(4,(-62,11))]:
    y=drag(x)[5]
    a.plot([x,x],[0,y],color=grey,lw=.8,ls=':')
    a.scatter(x,y,s=32,color=gold,zorder=3)
    a.annotate(f'{x:g} kn   {y:.2f} N',(x,y),xytext=ds,ha='center',color=gold,textcoords='offset points')
a.legend(loc='upper left',frameon=False,labelcolor=navy)
save(f,'Ddrag')
f,a=graph(3,340,2,.1,50,'静水航程  /  km')
vx=np.linspace(2,3,501)
vals=np.array([energy(i) for i in vx])
a.plot(vx,vals[:,2]*1.852*vx,c=blue,ls='--',lw=1.7,label='动力电池')
a.plot(vx,vals[:,3]*1.852*vx,c=gold,ls='--',lw=1.7,label='控制电池')
a.plot(vx,vals[:,4],c=teal,lw=3.0,label='整艇航程')
a.axhline(200,color=grey,lw=1.1,ls=':')
a.text(2.99,206,'任务 200 km',ha='right',color=grey,fontsize=10)
for x,ds,ha in [(2.15,(-11,-66),'center'),(2.189,(51,26),'left')]:
    y=energy(x)[4]
    a.scatter(x,y,s=34,color=navy,zorder=3)
    a.annotate(f'{x:g} kn   {y:.2f} km',(x,y),xytext=ds,ha=ha,color=navy,textcoords='offset points',arrowprops=dict(arrowstyle='-',color=grey,lw=.8),bbox=dict(boxstyle='round,pad=0.2',fc='white',ec='none'))
a.legend(loc='lower right',frameon=False,labelcolor=navy,ncol=3)
save(f,'Drange')


from power.audit_power import check,SCENARIOS
f,a=graph(2.30,255,2.0,0.05,10,'航程  /  km')
a.set_ylim(170,254)
a.axvspan(2.061,2.197,facecolor='#D6EFE9',alpha=.85)
a.axvline(2.15,color=teal,lw=1,ls=':')
a.axhline(200,color=grey,lw=1,ls='--')
a.text(2.298,201.4,'200 km',color=grey,ha='right',fontsize=10)
v=np.linspace(2.0,2.30,601)
for name,tag,col,ls in zip(SCENARIOS,'ABCDE',[navy,blue,teal,gold,'#855A8E'],['-','--','-','-',':']):
 a.plot(v,[check(x,name)[-1] for x in v],c=col,lw=2.2,ls=ls,label=tag)
a.legend(loc='lower left',ncol=5,frameon=False,fontsize=10,handlelength=1.9,columnspacing=1,labelcolor=navy)
a.scatter(2.15,208.656,color=navy,s=26,zorder=5)
a.annotate('2.15 kn   最低 208.66 km',(2.15,208.656),(2.105,187),arrowprops=dict(arrowstyle='-',lw=.8,color=grey),color=navy,ha='center',bbox=dict(boxstyle='round,pad=0.2',fc='white',ec='none'))
save(f,'Dcross')
from matplotlib.patches import Circle,FancyBboxPatch
f,axs=plt.subplots(1,3,figsize=(11.7,4.4),gridspec_kw=dict(width_ratios=[1.14,1.46,1.2]))
for ax in axs:axis(ax)
for j in [0,2]:
 ax=axs[j]; ax.set_xlim(-295,295);ax.set_ylim(330,-320)
 for r,c in [(250,lt),(232,'white')]:ax.add_patch(Circle((0,0),r,fc=c,ec=navy,lw=1))
 ax.axvline(0,ls='-.',lw=.6,c=grey)
 ax.axhline(0,ls='-.',lw=.6,c=grey)
 txt(ax,0,-294,'前封头   |   静孔 2 处' if j==0 else '后封头   |   摆动孔 2 处 · 静孔 1 处',navy,12.3,weight='bold')
 pts=[(-80,0,'F1'),(80,0,'F2')] if j==0 else [(-72,-128,'R1'),(72,-128,'R2'),(0,0,'R3')]
 for x,y,lab in pts:
  ax.add_patch(Circle((x,y),28,fc='#D4EBED',ec=teal,lw=1.1))
  ax.add_patch(Circle((x,y),9,fc='white',ec=navy,lw=1))
  txt(ax,x,y+53,lab,teal,11)
 txt(ax,0,295,'Y = ±80，Z = 0' if j==0 else 'Y = ±72，Z = −128',grey,11.4)
a=axs[1];a.set_xlim(-12,227);a.set_ylim(195,-205)
txt(a,107,-183,'双轴传动   |   后视投影',navy,12,weight='bold')
# 从艉向艏看，Y向右；图形压缩，不以比例读数
x0=107
a.plot([x0-100,x0+100],[0,0],c=teal,lw=3.4)
a.plot([x0,x0],[-153,96],c=blue,lw=3.4)
for xx,yy,ww,hh,c in [(x0-72,-128,0,128,teal),(x0,-128,72,0,blue)]:
 a.add_patch(FancyBboxPatch((xx-15,yy-15),ww+30,hh+30,boxstyle='round,pad=0,rounding_size=15',fc=lt,ec=c,lw=1.4))
 for xx1,yy1 in [(xx,yy),(xx+ww,yy+hh)]:
  a.add_patch(Circle((xx1,yy1),11,ec=c,fc='white',lw=1))
  a.add_patch(Circle((xx1,yy1),5,ec=c,fc=c))
a.add_patch(Circle((x0+50,50),8,ec=gold,fc=gold))
txt(a,x0+50,76,'电缆',gold,11.7)
txt(a,x0-49,128,'水平轴 1960',teal,11.1)
txt(a,x0+46,157,'垂向轴 1990',blue,11.1)
plt.subplots_adjust(wspace=.13,left=.025,right=.98,bottom=.03,top=.97)
save(f,'Dholes')
