# -*- coding: utf-8 -*-
"""集中电池方案总布置及典型横剖面。依赖 auv.py、bus.py、numpy、matplotlib。"""
from pathlib import Path
from math import pi,sqrt,hypot,radians,sin,cos
import numpy as np
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Polygon,Circle
from matplotlib.font_manager import fontManager
from matplotlib import patheffects
import auv, bus
d=Path(__file__).resolve().parent
for f in ['msyh.ttc','msyhbd.ttc','simhei.ttf']:
 font=Path('C:/Windows/Fonts/')/f
 if font.is_file():fontManager.addfont(str(font))
mpl.rcParams.update({'font.family':['Microsoft YaHei','DejaVu Sans'],'font.size':12,'axes.unicode_minus':False,'lines.solid_capstyle':'round','pdf.fonttype':42})
navy='#193855';blue='#22699C';teal='#087F7B';gold='#B95716';grey='#526A7C';lt='#DDE8EF';lead='#594A6A'
metal='#5C7186';foam='#E3F1EF'; ctrl='#A6D5ED'; power='#97DBCE'; instrument='#FAD8A9';dry='#D7E3F3';cable='#85612F';plum='#DECFE9'
halo=[patheffects.withStroke(linewidth=2.3,foreground='white')]
w=auv.FINAL
tail_start=w['a']+w['b']
tail_end=w['T']
total_length=tail_end+395.9
horizontal_axis,vertical_axis=tail_end-250,tail_end-220
tray_r,tray_z=204,5
def save(f,name):
 f.savefig(d/(name+'.png'),dpi=350,bbox_inches='tight',pad_inches=.045,facecolor='white')
 f.savefig(d/(name+'.pdf'),bbox_inches='tight',pad_inches=.045,facecolor='white')
 plt.close(f)
def txt(a,x,y,s,co=navy,fs=12.6,**kw):
 a.text(x,y,s,ha='center',va='center',color=co,fontsize=fs,zorder=12,**kw)
def box(a,x,y,w,h,col,edge=navy,lw=.9,**kw):a.add_patch(Rectangle((x,y),w,h,facecolor=col,edgecolor=edge,lw=lw,**kw))
def disk(a,x,y,r,co,ec=navy,lw=.8):a.add_patch(Circle((x,y),r,facecolor=co,edgecolor=ec,lw=lw))
def line(a,x,y,c=navy,lw=.9,**kw):a.plot(x,y,lw=lw,color=c,**kw)
def axis(a):
 a.set_aspect('equal');a.axis('off')
def dim(a,x1,x2,h,s,offset=-42,co=grey):
 line(a,[x1,x2],[h,h],co)
 for x in [x1,x2]:
  line(a,[x-10,x+10],[h-12,h+12],co)
 txt(a,(x1+x2)/2,h+offset,s,co,12.2,path_effects=halo)
def label(a,x,y,tx,ty,s,co=navy):
 yend=ty+(-26 if ty>y else 26)
 line(a,[x,tx,tx],[y,.50*(ty+y),yend],co,.84,zorder=10)
 a.scatter([x],[y],s=9,c=co,zorder=10)
 txt(a,tx,ty,s,co,12.3,path_effects=halo)
def propeller(a):
 s=tail_end
 box(a,s,-23,57,46,navy)
 profile=[(35,-26),(95,-46),(245,-46),(353,-35),(395.9,-14)]
 a.add_patch(Polygon([(s+x,z) for x,z in profile]+[(s+x,-z) for x,z in reversed(profile)],color=navy))
 for h in (-117.5,100):box(a,s+260,h,89.9,17.5,blue)
 line(a,[s+270,s+310,s+270],[-105,0,105],grey,2);line(a,[s+313,s+345],[95,-95],grey,4)
def drives(a,plan):
 # 艏朝左，俯视图图面向下为 -Y，纵剖图图面向下为 +Z。
 def project(y,z):return -y if plan else z
 # R1、R2 两路静态出线；艉部两次 R40 圆弧过渡。
 u=np.linspace(0,1,101)
 phi=u*pi/2
 for inlet,ty,tz,ay,az,s in [(-72,-72,0,-72,0,horizontal_axis),(72,20,65,0,65,vertical_axis)]:
  p,q=project(inlet,-128),project(ty,tz)
  m=project(ay,az)
  length=hypot(ty-inlet,tz+128)
  run=np.r_[0,40*(1-np.cos(phi)),length-40+40*np.sin(phi)]
  sta=np.r_[w['mc']-135,1705+40*np.sin(phi),1785-40*np.cos(phi)]
  entry=project(inlet,-68+60*np.sin(-phi))
  if plan:entry=np.full_like(phi,p)
  line(a,np.r_[w['mc']-195+60*(1-np.cos(phi)),sta],np.r_[entry,p+(q-p)*run/length],lead,1.05,zorder=3,ls=(0,(3,1)))
  disk(a,1660.317,p,8,plum,lead,.9)
  box(a,1785,m-32,110,64,plum,lead,.86,zorder=3.2)
  line(a,[1895,s-16],[m,m],lead,1.8,zorder=3)
  box(a,s-16,m-16,32,32,plum,lead,.8,zorder=3.1)
  if (plan and s==horizontal_axis) or (not plan and s==vertical_axis):
   line(a,[s,s],[-184,184],lead,.95,ls='--',zorder=3.2)
 # 推进电缆经 R3，在舵轴交叉段 Y=+50、Z=−50。
 stations=np.r_[1708,1738+202*u,2010+160*u,tail_end]
 disp=np.r_[0,25*(1-np.cos(np.pi*u)),25*(1+np.cos(np.pi*u)),0]
 line(a,stations,project(disp,-disp),cable,1.45,ls='--',zorder=4.2)
 box(a,1708,-15,30,30,instrument,navy,.6)
def hull(a,plan=False):
 axis(a)
 a.set_xlim(-65,total_length+65);a.set_ylim(385,-385)
 sn=np.linspace(0,260,260)
 xs=np.r_[sn,tail_start+np.arange(10)*w['t']/auv.KEND,tail_end]
 rr=np.r_[250*np.sqrt(1-((sn-260)/260)**2),np.array(auv.radii[:10])*250/130,47]
 a.fill_between(xs,-rr,rr,facecolor=foam,edgecolor=navy,linewidth=1.4)
 for i in (260,tail_start):
  line(a,[i,i],[-250,250],grey,.75,ls='--')
 c=w['c'];end=c+w['L']
 for r,co in [(250,metal),(238,'white')]:
  u=np.linspace(-r,0,181)
  hx=np.r_[c+u,end-u[::-1]]
  hr=np.r_[np.sqrt(r*r-u*u),np.sqrt(r*r-u[::-1]**2)]
  a.fill_between(hx,-hr,hr,color=co,lw=.4)
 for sign in (-1,1):
  box(a,c,min(sign*232,sign*250),w['L'],18,metal,metal,.3)
  for x in np.linspace(c+21,end-21,7):
   box(a,x-21,min(sign*214,sign*232),42,18,metal,metal,.3)
  box(a,c-20,min(sign*214,sign*238),20,24,metal,metal,.3)
  box(a,end,min(sign*214,sign*238),20,24,metal,metal,.3)
  axis_s=horizontal_axis if plan else vertical_axis
  # 两舵前缘、后缘均错开 30 mm，舵轴为各自弦长的 25%。
  foot=auv.radius(axis_s)
  box(a,axis_s-9,min(sign*foot,sign*184),18,184-foot,grey,grey)
  box(a,axis_s-25,min(sign*184,sign*334),100,150,'#BDD4E4',navy)
  line(a,[axis_s,axis_s],[184*sign,334*sign],grey,.7,ls='--')
 for x,sg,cy in [(end+250,-1,0)]:
  box(a,min(x,x+sg*24),cy-28,24,56,metal,metal)
  box(a,min(x,x+sg*24),cy-9,24,18,instrument,navy)
 for sign in [-1,1]:
  yy=80*sign if plan else 0
  box(a,c-sqrt(250**2-80**2),yy-8,30,16,instrument,navy,.7)
 fore,aft=auv.trim(w)
 for x,L,b,y,m in [(w['lead1'],110,105,57.5,fore),(w['lead2'],100,90,50,aft)]:
  h=m*1e6/2/11.34/L/b
  if plan:
   for sn in (-1,1):box(a,x-L/2,y*sn-b/2,L,b,lead,lead)
  else:box(a,x-L/2,135-h/2,L,h,lead,lead)
 for idx,xx in enumerate(w['centers']):
  col,edge=(ctrl,blue) if idx<4 else (power,teal)
  z=(0 if plan else tray_z)
  box(a,xx-35,z-tray_r,70,2*tray_r,col,edge,.8)
  if plan:
   txt(a,xx,-94,'C'+str(idx+1) if idx<4 else 'P'+str(idx-3),edge,11.8,weight='bold')
  else:
   for v in (-180,180):
    line(a,[xx-32,xx+32],[z+v,z+v],edge,.8)
 box(a,w['nav']-75,-72.5 if plan else -63.5,150,145 if plan else 147,dry)
 txt(a,w['nav'],0 if plan else 10,'INS',navy,11.8)
 box(a,w['mc']-200,-100 if plan else -68,400,200,dry)
 txt(a,w['mc'],0 if plan else 32,'主控',navy,12.9,path_effects=[patheffects.withStroke(linewidth=4.0,foreground=dry)])
 wet=w['wet']
 if plan:
  for sn in (-1,1):
   box(a,c-143,104*sn-25,86,50,plum,lead)
   box(a,w['tr']-250,min(sn*216.85,sn*265.30),500,48.45,instrument,gold)
  disk(a,wet,0,56,instrument,gold)
  line(a,[w['centers'][0]-35,w['centers'][-1]+35],[0,0],cable,2.1)
 else:
  for sn in [-1,1]:box(a,c-145,114*sn-18,90,36,plum,lead)
  box(a,wet-55,-187,110,134,instrument,gold)
  box(a,wet-56,70,112,170,instrument,gold)
  box(a,wet-56,240,112,8,blue,blue)
  box(a,w['tr']-250,84.82,500,55.2,'none',gold,1.1,linestyle='--')
 drives(a,plan)
 line(a,[0,total_length],[0,0],grey,.6,zorder=4,ls=(0,(10,4,2,4)),alpha=.52)
 propeller(a)
def overall():
 f=plt.figure(figsize=(12.5,7.72))
 a=f.add_axes([0,.52,1,.465]);hull(a)
 txt(a,75,-312,'纵剖',navy,14,weight='bold')
 for v in [(320,-124,272,-312,'声呐电子舱',gold),(740,-140,800,-312,'控制电池 ×4',blue),
           (1034,-140,1080,-312,'动力电池 ×4',teal),(528,-114,525,-312,'BMS ×2',lead),
           (1418,-128,1360,-312,'舵机电缆',lead),(1840,-22,1705,-312,'补偿舵机 ×2',lead),
           (vertical_axis,-290,2225,-312,'垂向舵',navy),(tail_end+215,-43,2455,-214,'TZ1060',navy),
           (w['lead1'],135,105,322,'艏铅块',lead),(320,225,368,322,'DVL 朝下',gold),
           (656,240,675,322,'环肋筒壳',navy),(1010,133,1055,322,'外贴换能器 ×2',gold),
           (1570,219,1480,322,'半球封头',navy),(w['lead2'],135,1780,322,'艉铅块',lead),
           (2090,70,2285,300,'LD 1000 浮力材',teal)]:
  label(a,*v)
 txt(a,2435,180,'Φ235 × 395.9',grey,11.8)
 a=f.add_axes([0,.015,1,.465]);hull(a,True)
 txt(a,75,-312,'俯视',navy,14,weight='bold')
 for v in [(320,0,289,-312,'舱外仪器',gold),(859,-244,952,-312,'侧扫声呐换能器',gold),
           (528,-105,545,-312,'稳压器 ×2',lead),(1660,-72,1410,-312,'静态穿舱孔',lead),
           (1940,-50,1750,-312,'推进电缆',cable),(horizontal_axis,290,1825,304,'水平舵',navy)]:
  label(a,*v)
 dim(a,w['c']-250,w['c']+w['L']+250,308,'单耐压舱  1 330',44)
 dim(a,w['centers'][0]-35,w['centers'][-1]+35,107,'电池段  580',48,navy)
 txt(a,2265,-282,'+Y',navy,12)
 for ex,ey in [(2145,-145),(2265,-230)]:
  a.annotate('',xy=(ex,ey),xytext=(2265,-145),arrowprops=dict(arrowstyle='->',color=navy,lw=1.15))
 txt(a,2125,-198,'+X',navy,12)
 txt(a,2390,232,'全长  2 605.9 mm',navy,13.4,weight='bold')
 txt(a,2390,320,'主艇体直径  500 mm',grey,12.3)
 ax=f.add_axes([0,.436,1,.113]);axis(ax);ax.set_xlim(-65,total_length+65);ax.set_ylim(91,-91)
 for u,v,ss in [(0,260,'艏 260'),(260,tail_start,'平行中体 1 290'),(tail_start,tail_end,'艉 660'),(tail_end,total_length,'推进器 395.9')]:dim(ax,u,v,26,ss,-50)
 save(f,'Dga')
def cross(a,title,caption,width=333):
 axis(a);a.set_xlim(-width,width);a.set_ylim(width*.955,-width*1.03)
 txt(a,0,-width*.911,title,navy,14,weight='bold')
 txt(a,0,width*.873,caption,grey,12.4)
def inner(a,rib):
 r=250
 disk(a,0,0,r,metal)
 disk(a,0,0,232,'#8599AB' if rib else 'white',navy,.5)
 if rib:disk(a,0,0,214,'white',navy,.6)
def sections():
 f=plt.figure(figsize=(12.5,7.8))
 def panel(i,title,caption,width=333):
  a=f.add_axes([.333*(i%3),.5-.5*(i//3),.333,.5])
  cross(a,title,caption,width)
  return a
 a=panel(0,'A   舱外仪器    s = 320','上下分置，DVL 端面朝下')
 disk(a,0,0,250,foam)
 t=np.linspace(-56,56,110)
 a.fill_between(t,240,np.sqrt(250**2-t**2),color=blue)
 box(a,-55,-187,110,134,instrument,gold);box(a,-56,70,112,170,instrument,gold)
 txt(a,0,-120,'声呐\n电子舱',navy,11.5)
 txt(a,0,155,'DVL',navy,13,weight='bold')
 line(a,[-250,250],[0,0],grey,.7,ls='-.')
 for ex,ey in [(160,0),(0,54)]:
  a.annotate('',xy=(ex,ey),xytext=(0,0),arrowprops=dict(arrowstyle='->',color=navy,lw=1.1))
 txt(a,197,-26,'+Y',navy,12);txt(a,-42,36,'+Z',navy,12)
 a=panel(1,'B   前封头    s = 528','两侧稳压器距惯导各 6.5 mm')
 disk(a,0,0,250,foam)
 disk(a,0,0,sqrt(250**2-100**2),metal)
 disk(a,0,0,sqrt(238**2-100**2),'white')
 box(a,-72.5,-63.5,145,147,dry)
 txt(a,0,10,'INS',navy,14,weight='bold')
 for sign in (-1,1):
  box(a,-70,sign*114-18,140,36,plum,lead)
  txt(a,0,sign*114,'BMS',lead,10.5)
  box(a,sign*104-25,-80,50,160,plum,lead)
  txt(a,sign*104,0,'稳压',lead,10.5,rotation=90)
 a=panel(2,'C   艉部设备    s = 1 840','两台充油舵机，底部左右分置压铅')
 r=auv.radius(1840)
 disk(a,0,0,r,foam)
 h=auv.trim(w)[1]*1e6/2/11.34/100/90
 for sign in (-1,1):
  box(a,sign*50-45,135-h/2,90,h,lead,lead)
  txt(a,sign*50,135,'铅','white',10.9)
 for y,z,num in [(-72,0,'H'),(0,65,'V')]:
  disk(a,y,z,32,plum,lead,1.0)
  txt(a,y,z,num,lead,12,weight='bold')
 off=25*(1-cos(pi*(1840-1738)/202))
 disk(a,off,-off,8,cable,cable,.7)
 label(a,off,-off,93,-112,'推进缆',cable)
 txt(a,-100,-113,'水平舵机',lead,11.7)
 line(a,[-72,-100],[-32,-83],lead,.9)
 txt(a,127,51,'垂向舵机',lead,11.7)
 line(a,[32,64],[65,51],lead,.9)
 # 三个切面均取盘心。C1 和 P2 经过肋位，P1 位于肋间。
 for i,n,k,name,cap in [(3,360,0,'D   控制盘 C1    s = 668','360 芯，10S36P，中心孔 Φ36'),
                        (4,336,4,'E   动力盘 P1    s = 962','336 芯，21S16P，单盘最高 88.2 V'),
                        (5,320,5,'F   动力盘 P2    s = 1 034','320 芯，20S16P，P3、P4 同构')]:
  a=panel(i,name,cap)
  rib=any(abs(w['centers'][k]-s)<=21 for s in np.linspace(w['c']+21,w['c']+w['L']-21,7))
  inner(a,rib)
  disk(a,0,tray_z,tray_r,'#F3F7FB',navy,.75)
  pal=('#20598C','#78AFD5','#497DA6','#8EC6C8') if i==3 else ('#096561','#77C8BF','#178E81','#86AD64')
  # 四色标记按串号索引，同色仅可在互不相邻的分区复用。
  scheme={360:'0123012301',336:'012301230132310321032',320:'01230123021201303123'}[n]
  rows=bus.group(n)
  assert set(auv.tray(n))=={(y,z) for y,z,_,_ in rows}
  for j,(y,z,series,_) in enumerate(rows):
   assert all(s==series or hypot(y-u,z-v)>20 or scheme[s-1]!=scheme[series-1] for u,v,s,_ in rows[:j])
   disk(a,y,z+tray_z,9.15,pal[int(scheme[series-1])],'white',.16)
  disk(a,0,tray_z,18,'white',cable,1)
  if i>3:
   ang=radians(25)
   for sign in [-1,1]:
    a.add_patch(Polygon([(sign*(r*cos(ang)-y*sin(ang)),r*sin(ang)+y*cos(ang)) for r,y in [(250,-23),(282,-23),(282,23),(250,23)]],facecolor=instrument,edgecolor=gold,lw=1.05))
    line(a,[sign*210*cos(ang),sign*306*cos(ang)],[210*sin(ang),306*sin(ang)],gold,.94,ls='--')
 save(f,'Dcells')
if __name__=='__main__':
 overall()
 sections()
