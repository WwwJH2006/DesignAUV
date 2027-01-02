# -*- coding: utf-8 -*-
"""轻型艇 6 个典型横截面。运行 python -B cellplot81.py 同时输出矢量 PDF 和 PNG。
仅需同目录的 cells81.py 与 Matplotlib，几何统一为 mm，从艉向艏看，+Y 向右，+Z 向下。
"""
from pathlib import Path
from math import sqrt, hypot, radians, cos, sin
from itertools import combinations
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.patches import Circle, Polygon, Rectangle
from matplotlib.collections import PatchCollection
from cells81 import SPECS, group, pitch, CELL_R, verify

root = Path(__file__).resolve().parent
for file in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf"):
    font = Path("C:/Windows/Fonts") / file
    if font.is_file():
        fontManager.addfont(str(font))
mpl.rcParams.update({"font.family":["Microsoft YaHei", "SimHei", "DejaVu Sans"],
                     "pdf.fonttype":42, "axes.unicode_minus":False,
                     "lines.solid_capstyle":"round"})
navy, dark, steel = "#193855", "#4B657A", "#61778D"
teal, blue, plum, purple = "#087F7B", "#22699C", "#DECFE9", "#5F4773"
amber, tan, foam = "#AE571C", "#FAD8A9", "#E3F1EF"
paper, dry, tray = "white", "#D7E6F6", "#F1F6FA"
C_FWD, C_AFT = 460, 830
RIB_CENTRES = [C_FWD + 21 + i*(370-42)/3 for i in range(4)]
TRAYS = {key: (ds, n, radius, ns, np) for key,ds,n,radius,ns,np in SPECS}
CTRL = ["#215984", "#85BCE0", "#497DA6", "#94CED0"]
PROP = ["#086667", "#67BCAC", "#1C8A7B", "#A8D184"]


def text(a,y,z,word,size=14,color=navy,**kw):
    a.text(y,z,word,ha="center",va="center",fontsize=size,color=color,**kw)


def circle(a,r,face,edge=navy,lw=.95):
    a.add_patch(Circle((0,0),r,facecolor=face,edgecolor=edge,lw=lw))


def rectangle(a,y,z,w,h,face=dry,edge=navy,lw=1.05):
    a.add_patch(Rectangle((y-w/2,z-h/2),w,h,facecolor=face,edgecolor=edge,lw=lw))


def envelope(a,s):
    # 采用 s−30 局部站位，所有切面均位于平行段，其余切面均为圆柱外形。
    assert 140 <= s <= 953
    kend = 9+(31.953271028037385-47*130/250)/(31.953271028037385-10.570093457943925)
    r = 250 - max(0,s-1010)*kend/620*(130-126.96261682242991)*250/130
    circle(a,r,foam)
    if C_FWD <= s <= C_AFT:
        circle(a,250,steel)
        rib = any(abs(s-x)<=21 for x in RIB_CENTRES)
        circle(a,236,"#9CAEC0" if rib else paper,navy,.68)
        inner = 215 if rib else 236
        if rib:
            circle(a,inner,paper,navy,.68)
    else:
        dx = max(C_FWD-s,s-C_AFT)
        assert dx > 20  # 六个选定切面都不落在加厚口缘上。
        circle(a,sqrt(250**2-dx**2),steel)
        inner = sqrt(239**2-dx**2)
        circle(a,inner,paper,navy,.68)
    if 290 <= s <= 790:
        alpha = radians(25)
        for sign in (-1,1):
            profile = [(sign*(r*cos(alpha)-u*sin(alpha)), r*sin(alpha)+u*cos(alpha))
                       for r,u in ((250,-23),(282,-23),(282,23),(250,23))]
            a.add_patch(Polygon(profile,facecolor=tan,edgecolor=amber,lw=.88))
    return inner


def colour_indices(n,np):
    # 相邻且属不同串组的格点不可同色。颜色只区分局部并联组，不代表极性。
    data = group(n,np)
    pairs = {(min(i,j),max(i,j)) for (x,y,i,_),(u,v,j,_) in combinations(data,2)
             if i!=j and hypot(x-u,y-v)<=pitch(n)+1e-7}
    colors = {i: (i-1)%4 for i in range(1,max(x[2] for x in data)+1)}
    assert all(colors[i]!=colors[j] for i,j in pairs)
    return colors


def cut(a,key,s):
    ds,n,r,ns,np = TRAYS[key]
    assert abs(s-C_FWD-ds)<=35
    assert r<envelope(a,s)
    palette = CTRL if key[0]=="C" else PROP
    colors = colour_indices(n,np)
    circle(a,r,tray,palette[0],.94)
    if key!='C1':
        from matplotlib.patches import Wedge
        a.add_patch(Wedge((0,0),212.5,30,150,width=3.5,color=amber))
    chips = [Circle((y,z),CELL_R) for y,z,i,j in group(n,np)]
    paint = [palette[colors[i]] for y,z,i,j in group(n,np)]
    a.add_collection(PatchCollection(chips,facecolors=paint,edgecolors=paper,lw=.18))
    if key in ("C1","C2"):
        circle(a,18,paper,amber,1.2)
    else:
        rectangle(a,0,0,210,210,paper,dark,.8)
        if 463<=s<=863:
            rectangle(a,0,0,200,200,dry,navy,1.05)
            text(a,0,-22,"主控",15.5,weight="bold")
            text(a,0,25,"200 × 200",12.8,dark)
        elif 872<=s<=1022:
            rectangle(a,0,0,145,147,dry,navy,1.05)
            text(a,0,0,"INS",16.5,weight="bold")
        else:
            raise AssertionError("该选定切面未穿过舱内设备")
    if key in ("C1","C2"):
        footer=f"{n} 芯   {ns}S{np}P    Φ36 线孔"
    else:
        footer=f"{n} 芯   {ns}S{np}P    方窗 210 × 210"
    text(a,0,293,footer,14.1,dark)


def electronics(a,s):
    r=envelope(a,s)
    assert max(hypot(129,80),hypot(70,132),hypot(72.5,73.5))<r
    rectangle(a,0,0,145,147)
    text(a,0,0,"INS",16.5,weight="bold")
    for sign in (-1,1):
        rectangle(a,sign*104,0,50,160,plum,purple)
        rectangle(a,0,sign*114,140,36,plum,purple)
        text(a,sign*104,0,"稳压器",12.9,purple,rotation=90)
        text(a,0,sign*114,"BMS",12.2,purple,weight="bold")
    text(a,0,293,"稳压器至惯导净距 6.5 mm",14.1,dark)


def main():
    data = verify(C_FWD,False)
    assert sum(rec[0].startswith("C") for rec in data) == 1060
    assert TRAYS["C1"][1:] == (270,182,10,27)
    assert TRAYS["C2"][1:] == (370,208,10,37)
    fig=plt.figure(figsize=(12.5,8.0),facecolor=paper)
    sections=[("A","控制盘 C1","C1",347),("B","控制盘 C2","C2",419),
              ("C","C3（同 C4）","C3",499),("D","动力盘 P1","P1",647),
              ("E","P4（排布同 P2、P3）","P4",890),("F","后封头","",953)]
    for i,(letter,name,key,s) in enumerate(sections):
        a=fig.add_axes([(i%3)/3,.5-.5*(i//3),1/3,.5])
        a.set_aspect("equal")
        a.set_xlim(-329,329)
        a.set_ylim(328,-328)
        a.axis("off")
        text(a,0,-293,f"{letter}   {name}    s = {s+30}",15.2,navy,weight="bold")
        if key:
            cut(a,key,s)
        else:
            electronics(a,s)
    for file in ("cellplot81.png","cellplot81.pdf"):
        fig.savefig(root/file,dpi=360,bbox_inches="tight",pad_inches=.02,facecolor=paper)
    plt.close(fig)


if __name__=="__main__":
    main()
