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
 txt(ax,0,-294,'前封头   |   静孔 2 处' if j==0 else '后封头   |   静孔 3 处',navy,12.3,weight='bold')
 pts=[(-80,0,'F1'),(80,0,'F2')] if j==0 else [(-72,-128,'R1'),(72,-128,'R2'),(0,0,'R3')]
 for x,y,lab in pts:
  ax.add_patch(Circle((x,y),28,fc='#D4EBED',ec=teal,lw=1.1))
  ax.add_patch(Circle((x,y),9,fc='white',ec=navy,lw=1))
  txt(ax,x,y+53,lab,teal,11)
 txt(ax,0,295,'Y = ±80，Z = 0' if j==0 else 'R1、R2 舵控     R3 动力',grey,11.4)

a=axs[1];a.set_xlim(-9,139);a.set_ylim(72,-72)
txt(a,65,-62,'舵翼展开   |   站位 s（mm）',navy,12.3,weight='bold')
for i,(x,y,name,col,cl) in enumerate([(0,-26,'水平舵',teal,'#D6EFEC'),(30,23,'垂向舵',blue,lt)]):
 box(a,x,y-7,100,14,cl,col)
 a.plot([x+25]*2,[y-12,y+12],lw=1.6,c=col)
 a.scatter(x+25,y,c=col,s=25)
 txt(a,x+62,y,name+'   25% 弦长',col,11.3,weight='bold')
 for j,xx in enumerate([x,x+25,x+100]):
  txt(a,xx,y+(-16 if i==0 else 17),str(1935+xx),col if j==1 else grey,10.7)
a.annotate('',(25,-2),(55,-2),arrowprops=dict(arrowstyle='<->',color=gold,lw=1.2))
txt(a,86,-2,'轴距 30 mm',gold,11.1)
txt(a,65,60,'等压油浸舵机在舱外传扭',navy,11.5)
plt.subplots_adjust(wspace=.09,left=.02,right=.98,bottom=.03,top=.97)
save(f,'Dholes')

f,a=plt.subplots(figsize=(11.3,3.5))
a.axis('off');a.set_xlim(-.5,11.5);a.set_ylim(-.18,3.55)
a.plot([0,11],[1.58]*2,color=navy,lw=1.8,zorder=-2)
for i in range(4):
 x=2.75*i+1.375
 box(a,x-1.09,1.03,2.18,1.13,'#E0F3F0' if i==0 else '#E6F0F6',teal if i==0 else blue)
 txt(a,x,1.83,'P'+str(i+1)+'    '+('21S16P' if i==0 else '20S16P'),navy,12,weight='bold')
 txt(a,x,1.36,'336 芯    88.2 V' if i==0 else '320 芯    84.0 V',navy,11.3)
 a.plot([x,x],[2.16,2.43],color=teal,lw=1.2)
 box(a,x-.64,2.43,1.28,.47,'white',teal)
 txt(a,x,2.67,'就地采样',teal,10.8)
 if i<3:a.plot([x+.64,x+2.75-.64],[2.67]*2,color=teal,ls='--',lw=1.6)
for i,v in enumerate(['0','88.2','172.2','256.2','340.2']):
 x=2.75*i
 a.scatter(x,1.58,c=gold,s=30,zorder=3)
 txt(a,x,.64,v+' V',gold,11.5,weight='bold')
txt(a,5.5,3.28,'隔离通信至动力 BMS 主板',teal,12.6,weight='bold')
txt(a,5.5,.1,'满电节点电位以动力组负极为参考，电池组与艇壳绝缘',grey,11.3)
save(f,'Dseries')

f,ax=plt.subplots(1,2,figsize=(11.4,3.65),gridspec_kw={'width_ratios':[1.45,1]})
a=ax[0];a.axis('off');a.set_xlim(210,251);a.set_ylim(-5.8,19.5)
txt(a,230.5,18,'锁合剖面   |   径向向外 →',navy,12.5,weight='bold')
box(a,214,-3.8,36,3.8,lt,blue)
a.add_patch(Polygon([(214,13),(223.5,13),(223.5,6),(220.4,6),(220.4,0),(224.9,0),(224.9,1.86),(228.1,1.86),(228.1,0),(229.4,0),(229.4,1.86),(232.6,1.86),(232.6,0),(250,0),(250,15.3),(214,15.3)],fc='#E4F0ED',ec=teal,lw=1))
a.add_patch(Polygon([(214,0),(220,0),(220,6.10),(223,6.10),(223,12.1),(214,12.1)],fc='#BCD5E5',ec=blue,lw=1.2))
for x in [226.5,231]:
 from matplotlib.patches import Ellipse
 a.add_patch(Ellipse((x,.93),2.98,1.86,fc=gold,ec='none'))
a.plot([234,246],[0,0],c=teal,lw=3)
txt(a,217,8.8,'爪头',blue,10.7,weight='bold')
txt(a,233,-1.9,'筒端环',navy,11.1)
txt(a,235,13,'封头加厚口缘',teal,11.5,weight='bold')
txt(a,240,3.1,'承压肩',teal,11.4)
txt(a,240,5.2,'r 234～246',teal,10.6)
txt(a,228.6,5.0,'双密封',gold,10.3)
a.plot([228.6,228.6],[3.7,1.3],lw=.8,color=gold)
txt(a,211.8,7.3,'轴向 u',grey,10.1,rotation=90)
a=ax[1];a.axis('off');a.set_xlim(-2,32);a.set_ylim(-3,19)
txt(a,15,17.8,'周向展开   |   单个 30° 节距',navy,12.5,weight='bold')
box(a,0,2.5,30,8.5,'#F0F4F6',grey)
box(a,0,2.5,13,8.5,'#E2F1ED',teal)
box(a,13,2.5,14,8.5,'#E1ECF7',blue)
box(a,14.5,3.3,12,6.9,'#BDD6E4',blue)
txt(a,6.5,7.6,'入口',teal,11.2)
txt(a,6.5,5.5,'13°',teal,11.2)
txt(a,20.5,7.6,'爪头 12°',navy,11.1)
txt(a,20.5,5.5,'转槽 14°',navy,11.1)
a.annotate('',xy=(20.5,12.6),xytext=(6.5,12.6),arrowprops=dict(arrowstyle='->',color=gold,lw=1.4))
txt(a,13.5,14.4,'旋入 14°',gold,11)
txt(a,15,-.1,'两端各 12 爪，锁后加止转叉',grey,11.3)
plt.subplots_adjust(wspace=.09,left=.015,right=.99,bottom=.015,top=.98)
save(f,'Dlock')
