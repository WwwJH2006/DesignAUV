"""主动抗横滚 AUV 总复核。运行 python -B -X utf8 audit81.py，不用 -O。仅用标准库。
路径以脚本所在目录为准。在同目录下创建或更新「复算结果」。
工况含故意保留的不达标边界，断言验证报告中列出的正负结果是否一致。
"""
from motion import *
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
def balance(b,o):
    z=calc(b,lead_offset=o)
    assert z['ok']
    for i in range(1,4):
        eq(fsum(t[1]*t[i+1] for t in z['G']),rho*fsum(t[1]*t[i+1] for t in z['B'])+(z['M']*z['BG'] if i==3 else 0))
    eq(fsum(t[1] for t in z['G']),rho*fsum(t[1] for t in z['B']))
    for key,label,unit in (('G','质量与重心','kg'),('B','体积与浮心','L')):
        a=z[key]
        save(str(b)+'_'+label,['项目',unit,'X_mm','Y_mm','Z_mm','X矩','Y矩','Z矩'],
        [(n,m,-x,y,z,-m*x,m*y,m*z) for n,m,x,y,z in a+[('合计及中心',*aggregate(a))]])
    gaps=tail81.check(b,o,z['ma'])
    save(str(b)+'_艉部间隔',['项目','净隙_mm'],gaps.items())
    checks=[]
    for i,(label,ex) in enumerate(cases(b)):
        r=calc(b,ex,lead_offset=o)
        assert r['ok']
        if r['ok']:tail81.check(b,o,r['ma'])
        checks.append([label,sum(x[0] for x in ex),r['mf'],r['ma'],r.get('yf'),r.get('BG'),r.get('fg'),r.get('ag'),'可调' if r['ok'] else '不可调'])
    save(str(b)+'_配平工况',['工况','增重_kg','前铅_kg','后铅_kg','前铅Y_mm','BG_mm','前铅至壳_mm','后铅至壳_mm','结论'],checks)
    return z
def run():
    if not __debug__:raise RuntimeError('请勿关闭断言')
    folder.mkdir(exist_ok=True)
    assert len(cells)==1870 and len(set((n,x,y,z) for n,i,x,y,z,s,j in cells))==1870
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
    w=balance(870,360)
    T=w['T']
    dx=.02
    volume=fsum(pi*radius(dx*(i+.5),T)**2*dx/1e6 for i in range(50*T))
    eq(volume,sum(r[1] for r in w['hull']),2e-6)
    eq(w['M'],272.628608)
    eq(w['BG'],12.755885)
    eq(w['mrail'],5.433028)
    assert 208<209<212.5<214 and w['ma']>7.8
    alt=calc(870,cases(870)[-1][1])
    eq(alt['BG'],8.634,.0006)
    assert alt['ma']>=.75
    lengths=[]
    for b in range(830,876):
        pack=[calc(b,ex) for name,ex in cases(b)]
        lengths.append([b,pack[0]['M'],pack[0]['BG'],*[r['ma'] for r in pack],all(r['ok'] for r in pack) and pack[0]['BG']>=12 and pack[-1]['ma']>=.75])
    save('中体长度扫描',['长度_mm','空气质量_kg','名义BG_mm',*[name+'后铅_kg' for name,ex in cases(870)],'各项满足'],lengths)
    assert min(row[0] for row in lengths if row[-1])==870
    x=pt(w,2.5);y=worst(w,2.5);u=pt(w,4)
    eq(x['动力可用电量'],810*8.14*.81)
    eq(x['控制可用电量'],1060*8.14*.81)
    eq(x['图表原功率'],50+50*(x['总阻']/9.80665-2.6)/1.2)
    eq(u['图表原功率'],500+100*(u['总阻']/9.80665-9.1)/1.4)
    eq(y['查图推力'],x['总阻']/(.95*e.G0)+.38)
    eq(x['航程'],208.768313)
    eq(y['航程'],202.244303)
    assert pt(w,2.5,True,.38,160,2.5)['航程']>=200
    assert .95*23.4*e.G0>u['总阻']
    assert pt(w,2.5,mode='front')['航程']<200<=pt(w,2.5,mode='LD')['航程']
    assert 2300/(81*3.25*.98)<10<2760/(81*3.25*.98)
    assert 258/(32.5*.81)<10 and 2760/(81*3.25*.98*10)<1.1
    assert y['图表原功率']/(20*pi)<2 and worst(w,4)['图表原功率']/(100*pi/3)<6
    points=[pt(w,v/100) for v in range(200,401)]
    save('阻力与功率',points[0].keys(),[p.values() for p in points])
    save('口径比较',['口径','航速_kn','总阻_N','输入_W','航程_km'],[[mode,v,p['总阻'],p['图表原功率'],p['航程']] for v in [2.5,4] for mode in ['wet','LD','front'] for p in [pt(w,v,mode=mode)]])
    data=scan(w)
    save('全设备航程',['航速_kn','名义航程_km','三项不利_km','名义输入_W','不利输入_W'],[[v,a['航程'],b['航程'],a['图表原功率'],b['图表原功率']] for v,a,b in data])
    for i,lo,hi in [(1,2.395,2.740),(2,2.473,2.524)]:
        passed=[r[0] for r in data if r[i]['航程']>=200]
        assert (min(passed),max(passed))==(lo,hi)
    for obj,tag in [(w,'名义'),(alt,'联合增重')]:
        k=stiffness(obj)
        H=scenario(k)
        save('响应_'+tag,['时间_s','横滚_deg','角速度_deg_s','实舵_deg','差动力矩_Nm','扰动_Nm','指令_deg'],H)
        for i,j in zip(perf(H)[1:3],perf(scenario(k,dt=.0025))[1:3]):eq(i,j,.02)
    results=list(matrix())
    save('横滚参数扫描',['工况','惯量_kgm2','时间常数_s','舵效倍率','角度偏差_deg','全程峰值_deg','测线峰值_deg','角速度峰值_deg_s','实舵峰值_deg','力矩RMS_Nm','测线限幅占比','达标'],results)
    assert len(results)==108 and all(r[-1] for r in results)
    bounds=[max(r[i] for r in results) for i in range(5,11)]
    print('质量、名义BG、联合BG、联合后铅',w['M'],w['BG'],alt['BG'],alt['ma'])
    print('名义、三项不利航程',x['航程'],y['航程'])
    print('横滚 108 组最大值',bounds)
    print('报告数值复现完成。迎流面积相似假设下航程不足。')
if __name__=='__main__':
    run()
