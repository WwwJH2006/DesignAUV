"""后封头单孔局部模型，轴对称四节点等参实体，mm / MPa。仅作课程方案估算。"""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from functools import lru_cache


@lru_cache(maxsize=64)
def solve(bore, boss, extra, n, outer, wall, pressure, E, edge=80.0, nu=0.34):
    """绕孔法线旋转。bore、boss 为半径。边界取完整厚壁球 Lamé 位移。"""
    inner = outer - wall
    step = wall / n
    nc = int(np.ceil((boss - bore) / step))
    ne = int(np.ceil((edge - boss) / step))
    m = int(np.ceil(extra / step))
    rr = np.r_[np.linspace(bore, boss, nc + 1), np.linspace(boss, edge, ne + 1)[1:]]
    z0 = np.sqrt(inner**2 - rr**2)
    z1 = np.sqrt(outer**2 - rr**2)
    zz = np.linspace(z0, z1, n + 1)
    grid = np.arange(zz.size).reshape(zz.shape)
    xy = np.column_stack([np.tile(rr, n + 1), zz.ravel()])

    def cells(g):
        return np.stack([g[:-1, :-1], g[:-1, 1:], g[1:, 1:], g[1:, :-1]], axis=-1).reshape(-1, 4)

    conn = cells(grid)
    if m:
        top = np.arange(xy.shape[0], xy.shape[0] + m * (nc + 1)).reshape(m, nc + 1)
        top = np.vstack([grid[-1, : nc + 1], top])
        xy = np.vstack(
            [
                xy,
                np.column_stack(
                    [
                        np.tile(rr[: nc + 1], m),
                        (z1[None, : nc + 1] + np.linspace(0, extra, m + 1)[1:, None]).ravel(),
                    ]
                ),
            ]
        )
        conn = np.vstack([conn, cells(top)])
    ids = (2 * conn[:, :, None] + [0, 1]).reshape(-1, 8)
    coords = xy[conn]
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    mu = E / (2 * (1 + nu))
    C = np.diag([2 * mu, 2 * mu, 2 * mu, mu])
    C[:3, :3] += lam
    u = np.array([-1, 1, 1, -1])
    v = np.array([-1, -1, 1, 1])

    def strain_matrix(x, y):
        N = (1 + x * u) * (1 + y * v) / 4
        grad = np.array([u * (1 + y * v), v * (1 + x * u)]) / 4
        J = grad @ coords
        det = np.linalg.det(J)
        if det.min() <= 0:
            raise ValueError("网格翻转")
        gradx = np.linalg.inv(J) @ grad
        radius = coords[:, :, 0] @ N
        B = np.zeros((len(conn), 4, 8))
        B[:, 0, ::2] = gradx[:, 0, :]
        B[:, 1, 1::2] = gradx[:, 1, :]
        B[:, 2, ::2] = N / radius[:, None]
        B[:, 3, ::2] = gradx[:, 1, :]
        B[:, 3, 1::2] = gradx[:, 0, :]
        return B, radius * det

    # 省略刚度及荷载共有的2π。双向两点高斯积分。
    K = np.zeros((len(conn), 8, 8))
    gauss = np.array([-1, 1]) / np.sqrt(3)
    for x in gauss:
        for y in gauss:
            B, j = strain_matrix(x, y)
            K += (B.transpose(0, 2, 1) @ C @ B) * j[:, None, None]
    size = xy.size
    K = coo_matrix(
        (K.ravel(), (np.repeat(ids, 8, axis=1).ravel(), np.tile(ids, (1, 8)).ravel())), shape=(size, size)
    ).tocsr()
    f = np.zeros_like(xy)

    def load(seq, plug=0):
        # 从孔内向外沿外表面走，压力朝材料内部。封堵力按凸台环面均摊。
        first, last = seq[:-1], seq[1:]
        delta = xy[last] - xy[first]
        normal = np.column_stack([delta[:, 1], -delta[:, 0] * (1 + plug)])
        for g in gauss:
            t = (1 + g) / 2
            f0 = pressure * (xy[first, 0] + t * delta[:, 0])[:, None] * normal / 2
            f[first] += (1 - t) * f0
            f[last] += t * f0

    if m:
        load(top[-1], bore**2 / (boss**2 - bore**2))
        load(top[::-1, -1])
        load(grid[-1, nc:])
    else:
        load(grid[-1])
    if not np.isclose(f[:, 1].sum(), -pressure * edge**2 / 2):
        raise ValueError("施压合力不平衡")
    coef = -pressure * outer**3 / (outer**3 - inner**3)
    cut = grid[:, -1]
    rc = np.linalg.norm(xy[cut], axis=1)
    disp = np.zeros_like(xy)
    disp[cut] = xy[cut] * (coef / E * ((1 - 2 * nu) + (1 + nu) * inner**3 / (2 * rc**3)))[:, None]
    free = np.ones_like(xy, dtype=bool)
    free[cut] = False
    if bore == 0:
        free[grid[:, 0], 0] = False
    free = free.ravel()
    d = disp.ravel()
    d[free] = spsolve(K[free][:, free], (f.ravel() - K @ d)[free])
    # 在壳板中面直接评价孔口内缘及凸台外缘左右的环向正应力
    if n % 2:
        raise ValueError("厚向层数应为偶数")
    stresses = []
    for i, x in [(0, -1), (nc - 1, 1), (nc, -1)]:
        iel = (n // 2) * (ne + nc) + i
        radial = xy[conn[iel, 0 if x < 0 else 1], 0]
        rr_mid = (np.sqrt(inner**2 - radial**2) + np.sqrt(outer**2 - radial**2)) / 2
        # 对中面两侧单元取平均，避免在材料分界处使用单侧节点梯度。
        vals = []
        for j, y in [(iel, -1), (iel - (ne + nc), 1)]:
            B, _ = strain_matrix(x if bore else 0, y)
            vals.append(float((C @ B[j] @ d[ids[j]])[2]))
        stresses.append(abs(sum(vals) / 2))
    exact = abs(coef * (1 + inner**3 / (2 * ((outer + inner) / 2) ** 3)))
    return len(conn), max(stresses), stresses[0], max(stresses[1:]), exact


def study(ph, R, wall, pressure, E, fy):
    rows = []
    # 模型提取壳体中面环向膜应力，故从严采用规范纯膜应力限值 0.85 * fy（而非含弯曲的 1.15 * fy）
    lim = 0.85 * fy
    for hole, diam, h in [(0, 36, 0)] + sorted(
        set((o["d_h"], o["d_b"], o["h_b"] - wall) for o in ph["openings"])
    ):
        for n, edge in [(6, 80), (12, 80), (12, 90)]:
            elems, stress, bore, joint, ref = solve(
                hole / 2, diam / 2, h, n, R, wall - 0.3, pressure, E, edge
            )
            rows.append(
                dict(
                    hole=hole,
                    diam=diam,
                    n=n,
                    edge=edge,
                    elements=elems,
                    bore=bore,
                    joint=joint,
                    stress=stress,
                    limit=lim,
                    ratio=lim / stress,
                    exact=ref if not hole else None,
                )
            )
    for k in range(0, len(rows), 3):
        coarse, fine, long = rows[k : k + 3]
        if fine["exact"] and abs(fine["stress"] / fine["exact"] - 1) > 0.01:
            raise ValueError("完整球壳解偏差超过1%")
        if max(abs(row["stress"] / fine["stress"] - 1) for row in [coarse, long]) > 0.05:
            raise ValueError("局部应力对网格或边界敏感")
        if min(row["ratio"] for row in [coarse, fine, long]) < 1.15:
            raise ValueError("孔边中面环向膜应力储备比低于1.15")
    return rows
