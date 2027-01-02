# -*- coding: utf-8 -*-
"""八盘集中式 AUV 总布置图。Python、NumPy、Matplotlib。站位及尺寸均为 mm。
投影视图叠画偏离剖切面的设备。内走线、密封小件以及装配基座省略。
"""
from pathlib import Path
from math import hypot, sqrt, pi
import numpy as np
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt, patheffects
from matplotlib.font_manager import fontManager
from matplotlib.patches import Rectangle,Polygon,Circle
from cells81 import SPECS
dest=Path(__file__).resolve().parent
for name in ('msyh.ttc','msyhbd.ttc','simhei.ttf'):
    local=Path('C:/Windows/Fonts')/name
    if local.is_file():fontManager.addfont(str(local))
mpl.rcParams.update({'font.family':['Microsoft YaHei','DejaVu Sans'],'font.size':12,
 'axes.unicode_minus':False,'lines.solid_capstyle':'round','pdf.fonttype':42})
navy='#193855';blue='#22699C';teal='#087F7B';gold='#B95716';grey='#526A7C';lead='#594A6A'
metal='#5C7186';foam='#E3F1EF';ctrl='#A6D5ED';power='#97DBCE';instrument='#FAD8A9';dry='#D7E3F3'
plum='#DECFE9';cable='#85612F';light='#A8BDCC'
halo=[patheffects.withStroke(linewidth=3.2,foreground='white')]
radii=np.array([130.,126.96261682243,122.22429906542,115.78504672897,107.15887850467,
                96.58878504673,84.19626168224,70.10280373832,52.24299065421,31.95327102804,10.57009345794])
KEND=9+(radii[9]-47*130/250)/(radii[9]-radii[10])
b=870
lead_offset=360
# 名义配平来自 light81.calc，线束与保护件 3 kg 位于 Y=−16 mm。
mf,ma,yf=2.698308,7.842797,-6.118472
mass=272.628608
tf,ta=mf*1e6/(11.34*80*120),ma*1e6/(11.34*80*136)
T=b+760
la=T-lead_offset
tail_start=T-620
full=T+425.9 # 绘图横坐标以艏尖后30 mm为零，标注长度用实际尺寸
c=460
rear=c+370
hx=np.r_[np.linspace(-30,140,210),tail_start+np.arange(10)*620/KEND,T]
hr=np.r_[250*np.sqrt(1-((hx[:210]-140)/170)**2),radii[:10]*250/130,47]
def rad(s):
    return np.interp(s,hx,hr)

def txt(a,x,y,s,col=navy,fs=12.8,**kw):
    a.text(x,y,s,ha='center',va='center',color=col,fontsize=fs,zorder=15,**kw)
def rect(a,x,y,w,h,fc,ec=navy,lw=.85,**kw):
    a.add_patch(Rectangle((x,y),w,h,facecolor=fc,edgecolor=ec,lw=lw,**kw))
def disk(a,x,y,r,fc,ec=navy,lw=.85,**kw):
    a.add_patch(Circle((x,y),r,facecolor=fc,edgecolor=ec,lw=lw,**kw))
def path(a,x,y,col=navy,lw=.85,**kw):
    a.plot(x,y,lw=lw,color=col,**kw)
def caption(a,x,y,tx,ty,txtval,col=navy):
    end=ty+(-25 if ty>y else 25)
    path(a,[x,x,tx],[y,end,end],col,.9,zorder=12)
    a.scatter(x,y,s=9,color=col,zorder=13)
    txt(a,tx,ty,txtval,col,12.4,path_effects=halo)
def dim(a,x1,x2,y,label,dy=-33):
    path(a,[x1,x2],[y]*2,grey,.8)
    for x in [x1,x2]:
        path(a,[x-8,x+8],[y-10,y+10],grey,.95)
    txt(a,(x1+x2)/2,y+dy,label,grey,12.2,path_effects=halo)

def vessel(a):
    a.fill_between(hx,-hr,hr,facecolor=foam,edgecolor=navy,lw=1.3,zorder=0)
    for x in [140,tail_start]:
        path(a,[x,x],[-250,250],light,.8,ls=(0,(4,3)),zorder=.15)
    for r,col in [(250,metal),(239,'white')]:
        u=np.linspace(-r,0,181)
        x=np.r_[c+u,rear-u[::-1]]
        y=np.r_[np.sqrt(r*r-u*u),np.sqrt(r*r-u[::-1]**2)]
        a.fill_between(x,-y,y,facecolor=col,edgecolor=metal,lw=.55,zorder=.35 if r==250 else .4)
    for sign in (-1,1):
        rect(a,c,min(sign*236,sign*250),370,14,metal,metal,.25)
        for x in np.linspace(c+21,rear-21,4):
            rect(a,x-21,min(sign*215,sign*236),42,21,metal,metal,.25)
        for x in (c-20,rear):
            rect(a,x,min(sign*214,sign*239),20,25,metal,metal,.25)
    for x in (c,rear):
        for sign in (-1,1):
            path(a,[x,x],[sign*215,sign*250],'white',.95,zorder=3)
def inside(a,plan):
    # 中剖面中的 C1、C2 为中心圆孔，其余均为贯通方窗。
    for code,offset,n,r,series,parallel in SPECS:
        x=c+offset
        fill,edge=(ctrl,blue) if code[0]=='C' else (power,teal)
        g=18 if code in ('C1','C2') else 105
        rect(a,x-35,-r,70,r-g,fill,edge,.83)
        rect(a,x-35,g,70,r-g,fill,edge,.83)
        if not plan:
            txt(a,x,-153 if code=='C1' else -169,code,edge,11.7,weight='bold')
            txt(a,x,-127,f'{parallel}P' if code[0]=='C' else f'{series}S',edge,10.2)
    rect(a,463,-100,400,200,dry,navy,1.0)
    txt(a,663,-11,'主控系统',navy,14,weight='bold')
    if not plan:txt(a,663,39,'400 × 200 × 200',grey,11.8)
    rect(a,872,-72.5 if plan else -73.5,150,145 if plan else 147,dry)
    txt(a,947,0,'INS',navy,12.8,weight='bold',path_effects=[patheffects.withStroke(linewidth=4,foreground=dry)])
    for sn in (-1,1):
        if plan:rect(a,910,sn*104-25,86,50,plum,lead)
        else:rect(a,909,sn*114-18,90,36,plum,lead)
    # 开孔位置按球面方程标定。孔座外形简化。
    for sn in (-1,1):
        y0=-sn*80 if plan else 0
        rect(a,c-sqrt(250**2-80**2),y0-9,27,18,instrument,navy,.7,zorder=1)
    rect(a,rear+222,-28,27,56,metal,metal,.7)
    rect(a,rear+222,-9,27,18,instrument,navy,.7)
def wet(a,plan):
    # s=199 处两圆柱偏置于异舷，纵剖显示右舷 DVL 及声窗外包投影。
    if plan:
        disk(a,199,-172,56,instrument,gold,1.1)
        disk(a,199,172,55,instrument,gold,1.1)
        txt(a,199,-172,'DVL',gold,11.8,weight='bold')
        txt(a,199,172,'声呐',gold,11.8,weight='bold')
        for sn in (-1,1):
            rect(a,290,min(sn*216.85,sn*265.30),500,48.45,instrument,gold,zorder=3.2)
    else:
        u=np.linspace(-56,56,161)
        ymax=np.sqrt(250**2-(172-np.sqrt(56**2-u*u))**2)
        a.fill_between(199+u,88,ymax,facecolor='#BEDEEA',edgecolor=blue,lw=.68,alpha=.75,zorder=1.7)
        rect(a,143,-82,112,170,instrument,gold,.85,zorder=2.1,alpha=.9)
        rect(a,144,-67,110,134,'none',gold,.73,zorder=2.3,ls=(0,(3,2)))
        txt(a,199,0,'DVL',gold,12,weight='bold',path_effects=[patheffects.withStroke(linewidth=4,foreground=instrument)])
        path(a,[143,255],[88,88],blue,1.35,zorder=3)
        rect(a,290,84.82,500,55.20,'none',gold,.97,zorder=4,ls=(0,(4,2)))
    if plan:
        rect(a,100,-yf-60,80,120,lead,lead)
        for sn in (-1,1):rect(a,la-40,sn*39-34,80,68,lead,lead)
    else:
        rect(a,100,185-tf/2,80,tf,lead,lead,zorder=3)
        rect(a,la-40,140-ta/2,80,ta,lead,lead,zorder=3)
def propulsion(a,plan):
    def proj(y,z):return -y if plan else z
    # 仅示意舱外缆路。两根舵轴各距对应前缘 25。
    axis=T-240 if plan else T-210
    for yl,yr in ([(-184,-72),(72,184)] if plan else [(-184,184)]):path(a,[axis,axis],[yl,yr],lead,1.5,zorder=2.5)
    for sn in (-1,1):
        u=np.linspace(axis-12,axis+12,20)
        a.fill_between(u,sn*rad(u),sn*182,facecolor=grey,edgecolor=navy,lw=.6)
        rect(a,axis-6,min(sn*182,sn*184),12,2,lead,lead,.4)
        rect(a,axis-25,min(sn*184,sn*334),100,150,'#BDD4E4',navy,1)
        path(a,[axis,axis],[sn*184,sn*334],grey,.93,ls=(0,(4,2)))
    # 舵控缆二接入点在舵机端面偏右 20，机壳和传动轴中心仍在 Y=0。
    for i,yt,zt,ym,ax,shift in [(-131,-72,0,-72,T-240,0),(126,20,65,0,T-210,-40),(136,72,0,72,T-240,0)]:
        p,q,mid=proj(i,-118),proj(yt,zt),proj(ym,zt)
        x=rear+sqrt(250**2-131**2-118**2)
        phi=np.linspace(0,pi/2,61)
        length=hypot(yt-i,zt+118)
        u=np.r_[0.,40*(1-np.cos(phi)),length-40+40*np.sin(phi)]/length
        sx=np.r_[x+20,T-490+shift+40*np.sin(phi),T-410+shift-40*np.cos(phi)]
        path(a,np.r_[sx,T-410],np.r_[p+(q-p)*u,q],lead,1.1,ls=(0,(3,1.5)),zorder=2.7)
        rect(a,x,p-9,20,18,plum,lead,.85,zorder=2.9)
        rect(a,T-410,mid-32,110,64,plum,lead,.9,zorder=3)
        path(a,[T-300,ax-16],[mid,mid],lead,1.6,zorder=3)
        rect(a,ax-16,mid-16,32,32,plum,lead,.83,zorder=3.1)
    u=np.linspace(0,1,86)
    xx=np.r_[1100,T-430+170*u,T-190+170*u,T]
    zz=np.r_[0,22.5*(1-np.cos(np.pi*u)),22.5*(1+np.cos(np.pi*u)),0]
    path(a,xx,proj(zz*2/3,-zz*52/45),cable,1.32,ls=(0,(4,2)),zorder=4.3)
    rect(a,1080,-15,20,30,instrument,navy,.55,zorder=4.4)
    rect(a,T,-23,57,46,navy)
    profile=[(35,-26),(95,-46),(245,-46),(353,-35),(395.9,-14)]
    a.add_patch(Polygon([(T+x,z) for x,z in profile]+[(T+x,-z) for x,z in reversed(profile)],color=navy))
    for h in (-117.5,100):rect(a,T+260,h,89.9,17.5,blue)
    path(a,[T+270,T+310,T+270],[-105,0,105],grey,2)
    path(a,[T+313,T+345],[95,-95],grey,4)

def view(f,plan):
    a=f.add_axes([0,.004 if plan else .534,1,.463])
    a.set_xlim(-70,full+40)
    a.set_ylim(369,-366)
    a.set_aspect('equal');a.axis('off')
    vessel(a);inside(a,plan);wet(a,plan);propulsion(a,plan)
    path(a,[0,full],[0,0],grey,.59,ls=(0,(10,4,2,4)),alpha=.48,zorder=4)
    txt(a,10,-311,'俯视' if plan else '纵剖',navy,14.6,weight='bold')
    return a
def overall():
    f=plt.figure(figsize=(12.4,9.5))
    a=view(f,False)
    for label in [(199,-55,183,-312,'右舷 DVL',gold),(417,-202,416,-312,'控制 10S106P',blue),
                  (720,-202,706,-312,'动力 81S10P',teal),(952,-114,947,-312,'BMS ×2',lead),
                  (T-355,-20,T-381,-312,'补偿舵机 ×3',lead),(T-190,-287,T-60,-312,'垂向舵',navy),
                  (T+190,-42,T+190,-214,'TZ1060',navy),(134,185,60,310,f'艏铅 {mf:.3f} kg',lead),
                  (220,178,241,310,'透声窗',blue),(460,135,470,310,'外贴换能器 ×2',gold),
                  (697,232,721,310,'环肋筒壳',navy),(991,186,965,310,'半球封头',navy),
                  (la,140,1220,310,f'艉铅 {ma:.3f} kg',lead),(T-149,82,T+35,304,'LD 1000 浮力材',teal)]:
        caption(a,*label)
    txt(a,T+230,160,'Φ235 × 395.9',grey,12.1)
    axis=f.add_axes([0,.462,1,.076]);axis.set_xlim(-70,full+40);axis.set_ylim(58,-58);axis.axis('off')
    for x1,x2,label in [(-30,140,'艏 170'),(140,tail_start,f'平行中体 {b}'),(tail_start,T,'艉 620'),(T,full-30,'推进器 395.9')]:
        dim(axis,x1,x2,18,label,-43)
    a=view(f,True)
    for label in [(199,-201,192,-312,'DVL 朝下',gold),(526,-248,520,-312,'侧扫声呐换能器',gold),
                  (953,-108,865,-312,'稳压器 ×2',lead),(1017,-131,1092,-312,'静穿舱件',lead),
                  (T-130,-22.5*(1+np.cos(np.pi*60/170)),T-55,-289,'推进电缆',cable),(199,211,100,303,'声呐电子舱',gold),
                  (T-206,264,T-53,301,'独立水平舵',navy)]:
        caption(a,*label)
    dim(a,210,1080,302,'耐压舱 870',38)
    txt(a,663,40,'方窗 210 × 210',grey,11.8)
    txt(a,T+223,205,f'全长 {full:,.1f} mm'.replace(',',' '),navy,13.6,weight='bold')
    txt(a,T+223,265,'主艇体直径 500 mm',grey,12.3)
    txt(a,T+223,325,f'空气中质量 {mass:.2f} kg',navy,12.3,weight='bold')
    for x,y in [(T+90,-168),(T+210,-273)]:
        a.annotate('',xy=(x,y),xytext=(T+210,-168),arrowprops=dict(arrowstyle='->',color=navy,lw=1.15))
    txt(a,T+210,-312,'+Y',navy,12.2)
    txt(a,T+67,-210,'+X',navy,12.2)
    for ext in ('png','pdf'):
        f.savefig(dest/('layout81.'+ext),dpi=330,bbox_inches='tight',pad_inches=.026,facecolor='white')
    plt.close(f)
if __name__=='__main__':
    overall()
