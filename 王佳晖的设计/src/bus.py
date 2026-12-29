# -*- coding: utf-8 -*-
"""电池盘局部坐标和串并联分区。单位 mm，盘心为原点，+Z 向下。

group(n) 返回 (Y, Z, 盘内串号, 组内并联序号)。P1 至 P4 的串号
分别加 0、21、41、61 即为整包串号。控制盘在盘端并联。
检查仅针对盘内电芯的几何和电位关系，不等同于汇流排或绝缘设计。
"""
from itertools import combinations
from math import hypot, sqrt

# 按 Z 递增分带，列表元素是各带的串组数。绕中心孔折返。
BANDS = {
    320: (1, 2, 2, 2, 3, 3, 2, 2, 2, 1),
    336: (2, 2, 2, 2, 3, 2, 2, 2, 2, 2),
    360: (1, 2, 2, 2, 2, 1),
}


def tray(n):
    """在六角点阵上成对取距盘心最近的正反点，保留穿线孔。"""
    if n not in BANDS:
        raise ValueError('电芯数须为 320、336 或 360')
    pitch = 19.2 if n == 360 else 19.5
    half = []
    for j in range(-13, 14):
        for i in range(-12, 13):
            y = pitch * (i + (j % 2) * .5)
            z = pitch * sqrt(3) * j / 2
            if (y > 0 or y == 0 and z > 0) and hypot(y, z) > 20:
                half.append((y, z))
    half.sort(key=lambda p: (round(hypot(*p), 8), *p))
    return [(sign*y, sign*z) for y, z in half[:n//2] for sign in (1, -1)]


def group(n):
    """各带先沿 Y 划成等数并联组，再按蛇形串接。并号仅作索引。"""
    points = sorted(tray(n), key=lambda p: (p[1], -p[0]))
    count = 36 if n == 360 else 16
    out = []
    for k, size in enumerate(BANDS[n]):
        band = points[len(out):len(out) + count*size]
        band.sort(key=lambda p: (-p[0], -p[1]))
        groups = [band[j:j+count] for j in range(0, len(band), count)]
        for block in groups[::-1] if k % 2 else groups:
            series = len(out)//count + 1
            for parallel, (y, z) in enumerate(block, 1):
                out.append((y, z, series, parallel))
    return out


def audit(n):
    """穷举各盘一倍节距邻边，验证组内连通和连续串组之间的邻接。"""
    rows = group(n)
    pitch = 19.2 if n == 360 else 19.5
    count = 36 if n == 360 else 16
    ns = n//count
    assert len(rows) == n and len(set(p[:2] for p in rows)) == n
    assert {(s, p) for _, _, s, p in rows} == {
        (s, p) for s in range(1, ns+1) for p in range(1, count+1)}
    coords = {(y, z) for y, z, _, _ in rows}
    assert all((-y, -z) in coords and 18+9.15 <= hypot(y, z) <= 204-9.15
               for y, z in coords)
    adj = [set() for _ in rows]
    links = set()
    for i, j in combinations(range(n), 2):
        y, z, s, _ = rows[i]
        a, b, t, _ = rows[j]
        distance = hypot(y-a, z-b)
        assert distance >= pitch-1e-7
        if distance <= pitch+1e-7:
            if s == t:
                adj[i].add(j)
                adj[j].add(i)
            else:
                links.add((min(s, t), max(s, t)))
    for s in range(1, ns+1):
        members = {i for i, p in enumerate(rows) if p[2] == s}
        todo = [min(members)]
        reached = set(todo)
        while todo:
            new = adj[todo.pop()] - reached
            todo.extend(new)
            reached.update(new)
        assert reached == members
    assert all((s, s+1) in links for s in range(1, ns))
    delta = max(t-s for s, t in links)
    assert delta <= {320: 5, 336: 4, 360: 3}[n]
    return delta


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('请用普通模式运行，以保留断言。')
    for n in (336, 320, 360):
        delta = audit(n)
        print(f'{n} 芯，组内连通、连续串组相邻，盘内邻芯最大串号差 {delta}，'
              f'按 4.2 V/串，两芯任意端子间静态压差上界 {(delta+1)*4.2:.1f} V')
