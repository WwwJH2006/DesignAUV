import numpy as np,math,json,itertools
s=open('inspect/support_compact_scan.py').read();exec(s[:s.rindex('rs=[]')],globals())
def sides(ro,t,th,cp):
 px=68.7;ds=np.arange(65,ro-th-2,.5);rads=lattice(19.3);nc=8*cp;npow=1704
 front=[];rear=[]
 for n in range(3,8):
  xs=-ds[:,None]+px*np.arange(n)[None,:];rb=np.minimum(ro-t,np.sqrt(np.maximum(0,(ro-th)**2-np.maximum(0,-xs+1)**2)))
  cap=2*np.searchsorted(rads,rb-9.15-3.5,side='right')
  for bits in itertools.product((0,1),repeat=n):
   # front all-control. rear all-power, or mixed full disks with a separate control disk.
   if all(bits) or (sum(bits)<=2 and n>=5):
    mask=np.array(bits,dtype=bool);gn=np.where(mask,8,24);cap1=cap//gn*gn
    C=cap1[:,mask].sum(axis=1);Q=cap1[:,~mask].sum(axis=1)
    ok=(cap1.min(axis=1)>0)&((C>=8) if mask.all() else (Q>=npow))
    for i in np.where(ok)[0]:
     row=[dict(start=float(x),count=int(c),R=float(r),kind='control' if b else 'power') for x,c,r,b in zip(xs[i],cap1[i],rb[i],bits)]
     obj=(float(xs[i,-1]+65.2),float(ds[i]),row,int(C[i]),int(Q[i]),n)
     (front if mask.all() else rear).append(obj)
 # best front for each required quantity, but preserve count and depths
 out=[]
 cache={}
 for b in rear:
  for n in (3,4,5):
   # prefer near maximum front cells within cap; rear full separate disks as needed
   if n+b[5]>10:continue
   key=(n,b[3]);a=cache.get(key,'miss')
   if a=='miss':
    x=[a for a in front if a[5]==n and a[3]+b[3]>=nc];a=min(x,key=lambda r:r[0]) if x else None;cache[key]=a
   if a is None:continue
   ext=a[0]+b[0]
   if ext>315:continue
   out.append((ext,a,b))
 out.sort(key=lambda r:r[0])
 # distinct row pattern/length, keep first 8
 pick=[];seen=set()
 for x in out:
  k=(math.ceil((x[0]+410)/5),x[1][5],x[2][5],tuple(q['kind'] for q in x[2][2]))
  if k not in seen:pick.append(x);seen.add(k)
  if len(pick)>=8:break
 return pick
res=[]
for ro in [229.5,230.,231.5,233.,234.5,235.]:
 for t in (20.5,21.,21.5):
  th=12.5 if ro<=233.5 else 13.
  for cp in (152,153,154):
   for ext,C,Q in sides(ro,t,th,cp):
    import copy
    C,Q=copy.deepcopy(C),copy.deepcopy(Q)
    for k,target,step in [('control',8*cp,8),('power',1704,24)]:
     rows=[q for g in (C,Q) for q in g[2] if q['kind']==k];excess=sum(q['count'] for q in rows)-target
     for q in sorted(rows,key=lambda q:-q['count']):
      d=min(excess,q['count']-step);q['count']-=d;excess-=d
     if excess:break
    if excess:continue
    lc=math.ceil((ext+410)/5)*5;st=strengthbest(ro,t,th,lc)
    if not st:continue
    vr,n,b,h,struct=st;vv,ve=endvol(ro,t,th);ms=2700*(math.pi*(ro**2-(ro-t)**2)*lc*1e-9+vv+vr)+7-trans_saving(ro,t,th,40)
    a=dict(ro=float(ro),t=t,th=th,L=lc,c=C,q=Q,mass=ms,continuous_solid_mass=ms-7,fitting_allowance=7,nr=n,b=b,h=h,Vr=ve+vr+baseext,**struct)
    res.append(dict(cp=cp,structure=a))
 print('radius',ro,'count',len(res),flush=True)
json.dump(res,open('inspect/round_modules_fast.json','w'),indent=2)
