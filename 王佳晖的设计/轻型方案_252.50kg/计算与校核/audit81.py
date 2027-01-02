"""轻型 AUV 总复核。运行 python -B -X utf8 audit81.py，不用 -O。仅用标准库。
路径以脚本所在目录为准。在同目录下创建或更新「复算结果」。
工况含故意保留的不达标边界，断言验证报告中列出的正负结果是否一致。
"""
from light81 import *
from math import isclose, fsum
import envelope81 as inner
import tail81
root=Path(__file__).resolve().parent
folder=root/'复算结果'
def save(path,header,rows):
    def fix(x):
        if x is None:return ''
        if isinstance(x,float):return f'{x:.10f}'
        return x
    with (folder/(path+'.tsv')).open('w',encoding='utf-8-sig',newline='') as out:
        wr=csv.writer(out,delimiter='\t',lineterminator='\n')
        wr.writerow(header)
        for row in rows:wr.writerow(map(fix,row))
def eq(a,b,tol=1e-6):
    if not isclose(a,b,rel_tol=1e-10,abs_tol=tol):
        raise ValueError((a,b))
def stress(w,v):
    # 在输入功率图上，将需求正推力由 R/g 提高到 R/(0.95g)+0.38 kgf。
    return trial(w,v,trial(w,v)['查图推力']*(1/.95-1)+.38,158)
def balance(b,o):
    z=calc(b,lead_offset=o)
    assert z['ok']
    for i in range(1,4):
        eq(fsum(t[1]*t[i+1] for t in z['G']),rho*fsum(t[1]*t[i+1] for t in z['B'])+(z['M']*z['BG'] if i==3 else 0))
    eq(fsum(t[1] for t in z['G']),rho*fsum(t[1] for t in z['B']))
    eq(tail81.aft_mass(b,o),z['ma'])
    for key,label,unit in (('G','质量与重心','kg'),('B','体积与浮心','L')):
        a=z[key]
        save(str(b)+'_'+label,['项目',unit,'X_mm','Y_mm','Z_mm','X矩','Y矩','Z矩'],
        [(n,m,-x,y,z,-m*x,m*y,m*z) for n,m,x,y,z in a+[('合计及中心',*aggregate(a))]])
    gaps=tail81.check(b,o,z['ma'])
    save(str(b)+'_艉部间隔',['项目','净隙_mm'],gaps.items())
    checks=[]
    for i,(label,ex) in enumerate(cases(b)):
        r=calc(b,ex,lead_offset=o)
        assert r['ok']==(b==830 or i!=5)
        if r['ok']:tail81.check(b,o,r['ma'])
        checks.append([label,sum(x[0] for x in ex),r['mf'],r['ma'],r.get('yf'),r.get('BG'),r.get('fg'),r.get('ag'),'可调' if r['ok'] else '不可调'])
    save(str(b)+'_配平工况',['工况','增重_kg','前铅_kg','后铅_kg','前铅Y_mm','BG_mm','前铅至壳_mm','后铅至壳_mm','结论'],checks)
    return z
def results(w):
    b=w['b']
    rec=scans(w)
    table=[]
    for v,m,r,c1 in rec:
        s=stress(w,v)
        table.append([v,m['总阻'],m['图表原功率'],m['按100W封底功率'],m['航程'],r['航程'],c1['航程'],s['图表原功率'],s['航程']])
        if m['画册航程'] is not None:eq(m['航程'],m['画册航程'])
        eq(s['查图推力'],m['总阻']/(.95*e.G0)+.38)
    save(str(b)+'_航程扫描',['航速_kn','总阻_N','画册_W','低端按100W复核_W','画册工况_km','读数不利_km','读数及控制不利_km','三项不利_W','三项不利_km'],table)
    limits=[]
    for idx,name in [(4,'画册'),(5,'读图偏差'),(6,'读图与控制'),(8,'三项不利')]:
        passed=[r[0] for r in table if r[idx]>=200]
        opt=max(table,key=lambda r:r[idx])
        limits.append([name,min(passed),max(passed),opt[0],opt[idx]])
    save(str(b)+'_航速区间',['条件','达标下限_kn','达标上限_kn','最优速度_kn','最优航程_km'],limits)
    assert limits[-1][1:3]==[2.489,2.529 if b==790 else 2.495]
    points=[trial(w,v/100) for v in range(200,401)]
    save(str(b)+'_阻力与功率',points[0].keys(),[p.values() for p in points])
    v=2.51 if b==790 else 2.493
    save(str(b)+'_口径比较',['剩余系数相似基准','速度_kn','阻力_N','输入_W','航程_km'],[[name,s,*p] for s in (v,4) for q in [trial(w,s)] for name,p in [('湿面积',(q['总阻'],q['图表原功率'],q['航程'])),('长乘直径',alternative(w,s,'LD')),('迎流圆面积',alternative(w,s))]])
    x=trial(w,v); y=stress(w,v)
    assert x['航程']>=200 and y['航程']>=200
    print(f"中体 {b} mm　M={w['M']:.6f} kg　BG={w['BG']:.5f} mm　v={v} kn　名义 {x['航程']:.5f} km　三项不利 {y['航程']:.5f} km")
def run():
    if not __debug__:raise RuntimeError('请勿关闭断言')
    folder.mkdir(exist_ok=True)
    assert len(cells)==1769 and len(set((n,x,y,z) for n,i,x,y,z,s,j in cells))==1769
    save('电芯坐标与端子编号',['盘','芯号','s_mm','Y_mm','Z_mm','盘内串号','并号','全动力串号'],[list(r)+[r[5]+{'P1':0,'P2':21,'P3':41,'P4':61}[r[0]] if r[0][0]=='P' else ''] for r in cells])
    a=inner.check()
    assert min(a.values())>0
    save('舱内外装配',['项目','净隙_mm'],a.items())
    save('画册第67页正推力',['输入_W','2kn_kgf','3kn_kgf','4kn_kgf'],e.TZ1060)
    save('母型输入',['航速_kn','总阻_N','湿面积Cr'],zip(e.MODEL_SPEEDS,e.MODEL_DRAG,e.MODEL_CR))
    save('耐压与波数',['截面','波数','Pn_MPa','Pt_MPa','工作弯压应力_MPa','试压弯压应力_MPa'],[[n,*r] for n,k in [('中环','ref_mid'),('端环','ref_end')] for r in d[k]['modes']])
    save('耐压敏感性',['工况','许用压力_MPa','工作压力_MPa'],[[x,y,d['p']] for x,y in d['sensitivity']])
    eq(d['minpa'],11.28752747)
    assert d['minpa']>d['p'] and d['sensitivity'][-1][1]<d['p']
    for key in ('mid','end'):
        for x,y in zip(d[key]['Pa'],d['ref_'+key]['Pa']):eq(x,y)
    # 以离散截面独立积分三段外形，步长 0.02 mm。
    w=balance(790,300);z=balance(830,360)
    for obj in (w,z):
        T=obj['T']
        dx=.02
        v=fsum(pi*radius(dx*(i+.5),T)**2*dx/1e6 for i in range(50*T))
        eq(v,sum(r[1] for r in obj['hull']),2e-6)
        eq(trial(obj)['动力可用电量'],729*8.14*.81)
        eq(trial(obj)['控制可用电量'],1040*8.14*.81)
        results(obj)
    eq(w['M'],252.50277961);eq(z['M'],260.55311079)
    eq(trial(w)['图表原功率'],50+50*(trial(w)['总阻']/9.80665-2.596)/(3.794-2.596))
    eq(trial(w,4)['图表原功率'],400+100*(trial(w,4)['总阻']/9.80665-7.7)/(9.1-7.7))
    eq(stress(w,2.51)['航程'],201.74388506)
    assert trial(w,4)['总阻']<23.4*e.G0
    assert alternative(w,2.51)[2]<200 and alternative(w,2.51,'LD')[2]>=200
    assert stress(z,2.51)['航程']<200
    assert 2300/(81*3.25*.98)<10<2760/(81*3.25*.98)
    assert 258/(32.5*.81)<10 and 2300/(81*3.25*.98*9)<1.1
    lengths=[]
    for b in range(773,806):
        pack=[calc(b,ex) for name,ex in cases(b)]
        lengths.append([b,pack[0]['M'],*[r['ma'] for r in pack],all(r['ok'] for r in pack[:-1])])
    save('主方案中体长度扫描',['长度_mm','空气质量_kg',*[name+'后铅_kg' for name,ex in cases(790)],'除重型外配平均满足'],lengths)
    assert min(row[0] for row in lengths if row[-1] and row[6]>=.4)==790
    print('数值与报告相符。边界复现成功：主案重型增重不可调，等迎流面积系数移用航程不足，加长案 2.51 kn 三项不利航程不足。')
if __name__=='__main__':
    run()
