# -*- coding: utf-8 -*-
"""集中电池八盘的逐芯几何与电气分组。均用 mm，s 正向为向艉，Z 向下。

rows(c) 返回 (盘号, 盘内编号, s, Y, Z, 盘内串号, 并号) 行列表，c 为前缝站位。
控制四支路独立采样、盘端并联。动力盘内串号加 0、21、41、61 即为整组串号。
程序核查邻接关系和名义空间，母排、绝缘、针脚与装配公差须另按实件复核。
"""
from math import atan2, hypot, sqrt
from itertools import combinations
from functools import lru_cache

# 盘号、相对前缝中心、芯数、盘半径、盘内串数、盘内并数
SPECS = (
    ('C1', -113, 270, 182, 10, 27),
    ('C2',  -41, 370, 208, 10, 37),
    ('C3',   39, 200, 208, 10, 20),
    ('C4',  111, 200, 208, 10, 20),
    ('P1',  187, 189, 208, 21,  9),
    ('P2',  259, 180, 208, 20,  9),
    ('P3',  331, 180, 208, 20,  9),
    ('P4',  411, 180, 208, 20,  9),
)
OFFSETS = tuple(x[1] for x in SPECS)
COUNTS = tuple(x[2] for x in SPECS)
CELL_R = 9.15


def pitch(n):
    return 19.5 if n in (189, 180) else 19.2


def hole_distance(n, y, z):
    """芯体外壁至中心孔边的最短距离。方孔角附近用欧氏距离。"""
    d = (hypot(y, z) - 18 if n in (270, 370)
         else hypot(max(0, abs(y) - 105), max(0, abs(z) - 105)))
    return d - CELL_R


def _round(n):
    """圆孔盘按点对选择，相同半径用 (Y,Z) 解决取点次序。"""
    p = pitch(n)
    half = []
    for j in range(-13, 14):
        for i in range(-12, 13):
            y, z = p * (i + j % 2 / 2), p * sqrt(3) * j / 2
            if (y > 0 or y == 0 and z > 0) and hole_distance(n, y, z) >= 6:
                half.append((y, z))
    half.sort(key=lambda a: (round(hypot(*a), 8), *a))
    pts = [(sign*y, sign*z) for y, z in half[:n//2] for sign in (-1, 1)]
    pts.sort(key=lambda a: (a[1], -a[0]))
    # 沿 Z 分成六带，每带再沿 Y 分组，电路蛇形往返。
    ordered = []
    count = n // 10
    for i, size in enumerate((1, 2, 2, 2, 2, 1)):
        band = pts[len(ordered):len(ordered) + count * size]
        band.sort(key=lambda a: (-a[0], -a[1]))
        blocks = [band[j:j+count] for j in range(0, len(band), count)]
        for block in (blocks[::-1] if i % 2 else blocks):
            ordered.extend(block)
    return ordered


# (中心半径上限，孔边净距下限，行奇偶偏置，底部对称留空点)
# 留空点用 (2|Y|/p, 2Z/(sqrt(3)p)) 的整数指标指定。
# 上部负 Z 侧给线束留连续通道，下部成对留空以调节纵剖面的垂向一阶矩。
_RING = {
    200: (195, 2.2, 0, {(16, 6), (13, 9), (10, 10), (7, 11)}),
    189: (195, 4.0, 1, {(9, 10), (6, 11), (4, 11)}),
    180: (193, 4.0, 0, {(19, 3), (18, 4), (14, 8), (8, 10), (5, 11)}),
}


def _square(n):
    outer, inner, phase, unused = _RING[n]
    p = pitch(n)
    pts = []
    for j in range(-13, 14):
        for i in range(-13, 14):
            k = 2*i + (j + phase) % 2
            y, z = p*k/2, p*j*sqrt(3)/2
            if hypot(y, z) > outer or hole_distance(n, y, z) < inner:
                continue
            if (abs(k), j) in unused:
                continue
            if j < 0 and abs(k) <= 1:
                if not (n == 189 and (k, j) == (0, -7)):
                    continue
            pts.append((y, z))
    if n == 189:
        # 从 190 个位置另去掉上部中线一芯，不引入横向偏心。
        assert len(pts) == 190
        pts.remove((0.0, -7*p*sqrt(3)/2))
    # 从开口一侧沿环向依次分组。同方向点按原格点次序稳定排序。
    return sorted(pts, key=lambda k: round(atan2(k[0], k[1]), 12))


@lru_cache(None)
def group(n):
    """给定单盘芯数，返回逐芯 (Y, Z, 盘内串号, 并号)，编号从 1 起。"""
    if n not in COUNTS:
        raise ValueError('单盘芯数应为 270、370、200、189 或 180')
    pts = _round(n) if n in (270, 370) else _square(n)
    np = n // 10 if n in (270, 370, 200) else 9
    return tuple((y, z, i//np + 1, i % np + 1) for i, (y, z) in enumerate(pts))


def rows(c):
    return [(name, i, c+ds, y, z, k, j)
            for name, ds, n, _, _, _ in SPECS
            for i, (y, z, k, j) in enumerate(group(n), 1)]


def audit(n):
    """遍历每对电芯，验证最小距离、并联组内连通及相邻串组的单节距接点。"""
    pts = group(n)
    _, _, _, radius, ns, np = next(s for s in SPECS if s[2] == n)
    assert len(pts) == n == ns*np
    assert {(s, j) for _, _, s, j in pts} == {
        (i + 1, k + 1) for i in range(ns) for k in range(np)}
    adj = [set() for _ in pts]
    links = set()
    dmin = float('inf')
    for i, j in combinations(range(n), 2):
        y, z, s, _ = pts[i]
        yy, zz, ss, _ = pts[j]
        d = hypot(y-yy, z-zz)
        dmin = min(dmin, d)
        if d <= pitch(n) + 1e-7:
            if s == ss:
                adj[i].add(j)
                adj[j].add(i)
            else:
                links.add((min(s, ss), max(s, ss)))
    assert abs(dmin-pitch(n)) < 1e-7
    for k in range(ns):
        todo = [k*np]
        seen = set(todo)
        while todo:
            new = adj[todo.pop()] - seen
            seen.update(new)
            todo.extend(new)
        assert len(seen) == np
    assert all((i, i+1) in links for i in range(1, ns))
    delta = max(j-i for i, j in links)
    assert delta <= (3 if n in (270, 370) else 1)
    hole = min(hole_distance(n, y, z) for y, z, _, _ in pts)
    rim = radius - max(hypot(y, z) for y, z, _, _ in pts) - CELL_R
    assert min(hole, rim) >= 2.2
    assert abs(sum(p[0] for p in pts)) < 1e-7
    zsum = sum(p[1] for p in pts)
    assert abs(zsum + (pitch(n)*sqrt(3)/2 if n == 189 else 0)) < 1e-7
    if n in _RING:
        assert min(hypot(y, z + 150) for y, z, _, _ in pts) - CELL_R > 9
    return dict(count=n, gap=dmin-2*CELL_R, hole=hole, rim=rim,
                dz=zsum/n, delta=delta, volts=(delta+1)*4.2)


def verify(c=0, verbose=True):
    if not __debug__:
        raise RuntimeError('请保留断言。')
    data = rows(c)
    assert len(data) == 1769
    assert sum(row[0][0] == 'C' for row in data) == 1040 == 10*(27+37+20+20)
    assert sum(row[0][0] == 'P' for row in data) == 729 == (21+20*3)*9
    assert [v-u-70 for u,v in zip(OFFSETS, OFFSETS[1:])] == [2,10,2,6,2,2,10]
    for name, ds, n, radius, ns, np in SPECS:
        assert min(abs(ds), abs(ds-370)) - 35 >= 4
        assert radius <= 208
        q = audit(n)
        if verbose:
            print(f"{name} s={c+ds:g}  {ns}S{np}P  {n}芯  芯隙{q['gap']:.3f}  "
                  f"孔边{q['hole']:.3f}  外缘{q['rim']:.3f}  Z偏置{q['dz']:.6f}  "
                  f"相邻最大串号差{q['delta']}  邻芯静态端子压差上界{q['volts']:.1f} V")
    zsum = sum(r[4] for r in data)
    assert abs(zsum + 19.5*sqrt(3)/2) < 1e-7
    if verbose:
        print('全体电芯合计 Z / mm、Z矩 / (kg·mm)', zsum, zsum*.0455)
    return data


if __name__ == '__main__':
    verify()
