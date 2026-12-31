from pathlib import Path
import json,math,csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
import numpy as np
P=Path(__file__).resolve().parent
d=json.loads((P/'design.json').read_text());g=d['geometry']
q=sorted(g['groups'],key=lambda z:z['s'])
ds=list(csv.DictReader((P/'battery_disks.csv').open(encoding='utf-8-sig')))
fig,axs=plt.subplots(3,3,figsize=(12,12),layout='constrained')
for i,(a,ax,dd) in enumerate(zip(q,axs.flat,ds),1):
 color='#5F99C2' if a['kind']=='control' else '#DEA450'
 r=float(dd['outer_diameter_mm'])/2+float(dd['minimum_radial_gap_mm'])
 ax.add_patch(Circle((0,0),r,fill=False,ec='#334B60',lw=1.3))
 for y,z in a['points']:ax.add_patch(Circle((y,z),9.15,fc=color,ec='#435363',lw=.22))
 ax.set(xlim=(-230,230),ylim=(-230,230),aspect='equal',title=f"{i} | {'Control' if a['kind']=='control' else 'Power'} | {a['count']} cells\ns={a['s']*1000:.1f} mm / gap={float(dd['minimum_radial_gap_mm']):.2f} mm",xlabel='Y / mm',ylabel='Z / mm')
 ax.grid(alpha=.14);ax.set_xticks([-200,-100,0,100,200]);ax.set_yticks([-200,-100,0,100,200])
fig.suptitle('Nine battery modules — bare cell envelope, nominal inner contour',fontsize=17)
fig.savefig(P/'battery_all_disks.png',dpi=200)
