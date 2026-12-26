"""Independent finite check of the obstruction in Sections 10 and 11.

Run with CPython 3.12 and assertions enabled. Only the standard library is
used. No mesh, inventory generator, graph routine or solver is imported
from the article. Counts are cumulative through each indicated order.
"""

from itertools import product
from collections import Counter

B = list(product([0, 1], repeat=3))


def point(u, x, y, z):
    return (x, y, z)[-u:] + (x, y, z)[:-u]


def voxel(u, a, b, c, i, j, k):
    return point(u, 2 * a + i, 2 * b + j, 2 * c + k)


def init(n, lead, m, flips):
    g = {
        ("k", 0): {(0, 0, 0), (0, 1, 0), (1, 1, 0)},
        ("k", 1): {(0, 0, 1), (0, 1, 1)},
        ("k", 2): {(1, 0, 0), (1, 0, 1)},
    }
    for u in range(3):
        for a in range(-n, n + 1):
            if not a:
                continue
            g["k", u].update(
                voxel(u, a, 0, 0, i, j, k) for i, j, k in B if abs(a) == n or not k
            )
            if abs(a) == n or (u == 2 and a < 0):
                continue
            s = g["s", u, a] = set()
            F = flips.get((u, a), 0)
            depth = (
                min(m, n - 1 - abs(a))
                if u == lead
                else n - 1 - abs(a) if u == (lead + 1) % 3 and abs(a) > m else 0
            )
            for b in range(abs(a) - n, n - abs(a) + 1):
                cut = 0 < abs(b) <= depth
                s.update(
                    voxel(u, a, b, 0, i, j, k)
                    for i, j, k in B
                    if (k if not b else (not cut or i == F))
                )
                if (
                    cut
                    and u == lead
                    and a == 1
                    and F
                    and ((lead + 1) % 3 != 2 or b > 0)
                ):
                    g["c", b] = {
                        voxel(u, a, b, c, i, j, k)
                        for c in range(1 + abs(b) - n, n - abs(b))
                        for i, j, k in B
                        if c or i != F
                    }
    return g


def delta(q, u, s):
    if u == 0:
        return (q[0] + s, q[1], q[2])
    if u == 1:
        return (q[0], q[1] + s, q[2])
    return (q[0], q[1], q[2] + s)


def owner(g):
    O = {q: p for p, l in g.items() for q in l}
    assert len(O) == sum(map(len, g.values()))
    return O


def sc(g, u):
    # Reachability in both directions from a common vertex.
    O = owner(g)
    for d in [-1, 1]:
        seen = set()
        queue = [next(iter(g))]
        while queue:
            p = queue.pop()
            if p in seen:
                continue
            seen.add(p)
            queue.extend(O[r] for q in g[p] if (r := delta(q, u, d)) in O)
        if seen != g.keys():
            return False
    return True


# For each choice of orientations, keep only the selected non-key set.
# Enumerate each possible gap and all four cap footprints in an affected row.
if not __debug__:
    raise RuntimeError("enable assertions")
N = Counter()
for n in range(3, 7):
    for m in range(1, n - 1):
        for u in range(3):
            v, w = (u + 1) % 3, (u + 2) % 3
            axes = [(u, a) for a in range(2 - n, n - 1) if a] + [
                (v, a) for a in range(2 - n, n - 1) if abs(a) > m
            ]
            for f in product([0, 1], repeat=len(axes)):
                flips = dict(zip(axes, f))
                g = init(n, u, m, flips)
                assert all(sc(g, r) for r in range(3))
                N["intact"] += 1
                if m != n - 2 or not flips[u, 1]:
                    continue
                for sign in [-1, 1]:
                    if v == 2 and sign < 0:
                        continue
                    H = {p: q for p, q in g.items() if p[0] != "c" or p[1] * sign < 0}
                    assert sc(H, v) and sc(H, w)
                    N["affected"] += 1
                    for k in range(m + 1):
                        R = dict(H)
                        for j in range(1, m):
                            R["c", sign * j] = {
                                delta(q, v, sign * (j > k)) for q in g["c", sign * j]
                            }
                        assert sc(R, w)
                        A = owner(R)
                        p = 2 * sign * m + (sign > 0 if m > k else sign < 0)
                        pin = {point(u, 2, p, h) for h in range(2)}
                        assert sc(dict(R, pin=pin), u)
                        N["gap states"] += 1
                        for i0, j0 in product([-1, 0], repeat=2):
                            caps = {
                                point(u, 2 + i0 + i, p + j0 + r, 2 * c + h)
                                for c in [-1, 1]
                                for i, r, h in B
                            }
                            N["candidate footprints"] += 1
                            if set(A).isdisjoint(caps):
                                N["disjoint footprints"] += 1
                                for d in [-1, 1]:
                                    assert any(delta(q, w, d) in A for q in caps)
    print(n, N, flush=True)

assert N == {
    "intact": 69564,
    "affected": 850,
    "gap states": 3980,
    "candidate footprints": 15920,
    "disjoint footprints": 4830,
}
