"""Unit cells are lower corners. A block is two cells on each axis."""

import gzip
import json
import xml.etree.ElementTree as ET
from collections import Counter
from functools import cache
from itertools import permutations, product
from pathlib import Path

D = range(3)
BITS = list(product(range(2), repeat=3))
# Independently transcribed rows of Ishino's inventory, in displayed order.
TABLE = [
    [("A", 1), ("K2", 1), ("K1", 1)],
    [("A", 1), ("P0", 5), ("K2", 2), ("K1", 1)],
    [("A", 1), ("P0", 9), ("P1", 2), ("P0", 4), ("K2", 2), ("K1", 1)],
    [
        ("A", 1),
        ("P0", 13),
        ("P1", 4),
        ("P0", 6),
        ("P1", 2),
        ("P0", 4),
        ("K2", 2),
        ("K1", 1),
    ],
    [
        ("A", 1),
        ("P0", 17),
        ("P1", 4),
        ("P0", 10),
        ("P2", 2),
        ("P1", 2),
        ("P0", 6),
        ("P1", 2),
        ("P0", 4),
        ("K2", 2),
        ("K1", 1),
    ],
]
FILES = [
    "6/0870R 6/0870 6/0358",
    "6/0870R 6/0102 10/006FFF 10/002FFF",
    "6/0870R 6/0102 10/006CFF 10/0102 14/00018FFFFF 14/00008FFFFF",
    "6/0870R 6/0102 10/006CFF 10/0102 14/006CFF 14/0102 18K2 18K1",
    "6/0870R 6/0102 10/006CFF 10/0102 14/00018F3FFF 14/006CFF 14/0102 18P1 18P0 22K2 22K1",
]


def length(name):
    return int(name.split("-")[1])


def family(n):
    """Stock by chord half-length k. Keep repeated types in one quota."""
    if type(n) is not int or n < 1:
        raise ValueError("order must be a positive integer")
    stock = Counter({"A-6": 1})
    for k in range(1, n):
        d = n - k
        size = 4 * k + 2
        stock[f"P0-{size}"] = 4 * d + 2 - (k == 1)
        if k >= 2:
            # Two short-cut spokes. From radius two, also two full-cut
            # spokes. At length ten these are the same type.
            for t in [1] if d == 1 else [1, k - 1]:
                stock[f"P{t}-{size}"] += 2
                stock[f"P0-{size}"] -= 2
    stock[f"K2-{4 * n + 2}"] = 1 if n == 1 else 2
    stock[f"K1-{4 * n + 2}"] = 1
    return stock


def inventory(n):
    counts = family(n)
    if n > 5:
        source = "https://infinity.weblog.to/archives/" + (
            "32564694.html" if n == 6 else "32683250.html"
        )
        return {
            name: dict(
                count=count,
                ids=[f"{name}.{i + 1:02}" for i in range(count)],
                source=source,
                cells=sorted(piece(name)),
            )
            for name, count in counts.items()
        }
    ans = {}
    for (f, count), file in zip(TABLE[n - 1], FILES[n - 1].split(), strict=True):
        l = int(file.split("/")[0] if "/" in file else file[:2])
        name = f + "-" + str(l)
        ans[name] = dict(
            count=count,
            ids=[f"{name}.{i + 1:02}" for i in range(count)],
            source="https://puzzlewillbeplayed.com/"
            + ("Burrs/" if "/" in file else "GreatPagoda/")
            + file
            + ".gif",
            cells=sorted(piece(name)),
        )
    assert counts == {k: v["count"] for k, v in ans.items()}
    return ans


@cache
def piece(name):
    f = name.split("-")[0]
    l = length(name)
    m = l // 2

    def keep(x, y, z):
        if x < 2 or x >= l - 2:
            return True
        j = abs(2 * x + 1 - l) // 2
        if f == "A":
            return y == z == 0
        if f == "K2":
            return z == 0 and (j >= 1 or y == 1)
        if f == "K1":
            return z == 0 and (x != m or y == 1)
        if f == "P0":
            return j >= 1 or z == 0
        if j < 1:
            return y == 1
        return j >= 1 + 2 * int(f[1:]) or z == 0

    return frozenset(p for p in product(range(l), range(2), range(2)) if keep(*p))


def blocks(n, shell=False):
    return [
        b
        for b in product(range(-n, n + 1), repeat=3)
        if (n if shell else 0) <= sum(map(abs, b)) <= n
    ]


def expand(n, bs):
    return {tuple(2 * (n + a) + v for a, v in zip(b, bit)) for b in bs for bit in BITS}


def target(n):
    return expand(n, blocks(n))


def transforms(mirror=False):
    for p in permutations(D):
        sign = (-1) ** sum(p[i] > p[j] for i in D for j in range(i + 1, 3))
        for s in product([-1, 1], repeat=3):
            if sign * s[0] * s[1] * s[2] == (-1 if mirror else 1):
                yield tuple((i + 1) * v for i, v in zip(p, s))


ROT = list(transforms())


def rotate(p, r):
    return tuple(p[i - 1] if i > 0 else -p[-i - 1] - 1 for i in r)


def offset(p, d):
    return tuple(a + b for a, b in zip(p, d))


def normal(cells):
    d = tuple(-min(a) for a in zip(*cells))
    return frozenset(offset(c, d) for c in cells)


@cache
def poses(name, axis):
    ans = {}
    for r in ROT:
        if abs(r[axis]) == 1:
            ps = normal([rotate(c, r) for c in piece(name)])
            ans.setdefault(ps, r)
    return ans


def positions(n, name, axis, b):
    d = tuple(2 * (n + b[i]) - (length(name) // 2 - 1 if i == axis else 0) for i in D)
    for cells, r in poses(name, axis).items():
        yield dict(
            name=name,
            axis=axis,
            b=b,
            rotation=r,
            origin=d,
            cells=sorted(offset(c, d) for c in cells),
        )


def assigned(n):
    # The construction, not a restriction on the search. INFINITY Fig. 4-9.
    if n == 1:
        for a, f in enumerate(["A", "K1", "K2"]):
            yield a, (0, 0, 0), f + "-6"
        return
    for a in D:
        for j in range(1 - n, n):
            b = [0] * 3
            b[(a + 2) % 3] = j
            f = "P0"
            if j == 0:
                f = "K1" if a == 0 else "K2"
            elif a == 0 and j == n - 1:
                f = "A"
            elif a == 1 and abs(j) < n - 1:
                f = "P1"
            elif a == 2 and 2 <= abs(j) < n - 1:
                f = "P" + str(n - 1 - abs(j))
            yield a, tuple(b), f + "-" + str(4 * (n - abs(j)) + 2)
    for j in range(1, n - 1):
        for k in range(1, n - j):
            for u, v in product([-1, 1], repeat=2):
                yield (
                    (2, (u * k, v * j, 0), "P0-" + str(4 * (n - j - k) + 2))
                    if j == 1
                    else (0, (0, v * j, u * k), "P0-" + str(4 * (n - j - k) + 2))
                )


def construct(n):
    slots = list(assigned(n))
    inv = inventory(n)
    assert Counter(k for _, _, k in slots) == Counter(
        {k: v["count"] for k, v in inv.items()}
    ), slots
    choices = [list(positions(n, k, a, b)) for a, b, k in slots]
    for cs in choices:
        for c in cs:
            c["occ"] = set(c["cells"])

    def fit(todo):
        if not todo:
            return []
        i = min(range(len(todo)), key=lambda j: len(todo[j]))
        for c in todo[i]:
            rest = [
                [s for s in cs if c["occ"].isdisjoint(s["occ"])]
                for j, cs in enumerate(todo)
                if j != i
            ]
            if all(rest):
                sol = fit(rest)
                if sol is not None:
                    return [c] + sol

    sol = fit(choices)
    assert sol is not None, ("construction failed", n)
    counts = Counter()
    for c in sol:
        c.pop("occ")
        k = c["name"]
        counts[k] += 1
        c["id"] = f"{k}.{counts[k]:02}"
    return sol


def canonical(n):
    if n == 1:
        return construct(n)
    # Retain the Figure 4-9 slots, including A on +Z. Reverse the transverse
    # orientation of the fitted frame to match the upper webs in Figure 5.
    # The replacement corner keeps the pin on the inward side of its spoke.
    seed = construct(n)
    size = 4 * n + 2
    occupied = set().union(*(set(p["cells"]) for p in seed if p["name"] != "A-6"))
    out = []
    for p in seed:
        k = p["name"]
        c = set(p["cells"])
        b = tuple(p["b"])
        a = p["axis"]
        if k == "A-6":
            k = "P0-6"
            c = next(
                set(x["cells"])
                for x in positions(n, k, a, b)
                if occupied.isdisjoint(x["cells"])
            )
        elif k == "P0-6" and b == (0, 0, 1 - n):
            k = "A-6"
            c = next(
                set(x["cells"])
                for x in positions(n, k, a, b)
                if c.issuperset(x["cells"]) and (2 * n, 2 * n + 1, 3) in x["cells"]
            )
        flipped = {(x, size - 1 - y, size - 1 - z) for x, y, z in c}
        d = (b[0], -b[1], -b[2])
        item = next(v for v in positions(n, k, a, d) if set(v["cells"]) == flipped)
        item["id"] = next(
            v["id"]
            for v in seed
            if v["name"] == k and tuple(v["b"]) == d and v["axis"] == a
        )
        out.append(item)
    assert all(
        min(z for x, y, z in v["cells"] if y == 2 * n) == 2 * n + 1
        for v in out
        if v["axis"] == 1 and abs(v["b"][0]) == n - 1
    )
    return out


def write_burr(n, inv, t, outer):
    root = ET.Element("puzzle", version="2")
    E = ET.SubElement
    E(root, "gridType", type="0")
    E(root, "colors")
    shapes = E(root, "shapes")

    def grid(name, size, cs, var):
        x, y, z = size
        g = E(shapes, "voxel", name=name, type="0", x=str(x), y=str(y), z=str(z))
        g.text = "".join(
            "+" if p in var else "#" if p in cs else "_"
            for p in (q[::-1] for q in product(range(z), range(y), range(x)))
        )

    grid("Crystal", [4 * n + 2] * 3, t, t - outer)
    prob = E(E(root, "problems"), "problem", state="0", name=f"Pagoda {n}")
    pieces = E(prob, "shapes")
    for i, (k, d) in enumerate(inv.items(), 1):
        grid(k, (length(k), 2, 2), piece(k), set())
        E(pieces, "shape", id=str(i), count=str(d["count"]))
    E(prob, "result", id="0")
    E(prob, "bitmap")
    E(root, "comment").text = "A uses the bounding square of its round shaft."
    ET.indent(root)
    Path(f"geometry/n{n}.xmpuzzle").write_bytes(
        gzip.compress(ET.tostring(root), mtime=0)
    )


def main(orders=range(1, 6)):
    for n in orders:
        inv = inventory(n)
        t = target(n)
        outer = expand(n, blocks(n, True))
        sol = canonical(n)
        cs = [p for c in sol for p in c["cells"]]
        assert len(cs) == len(set(cs)) and set(cs) <= t and not outer - set(cs)
        print(n, len(sol), len(t), len(cs), sorted(t - set(cs)))
        assert len(t) - len(cs) == (1 if n == 1 else 3)
        doc = dict(
            order=n,
            size=4 * n + 2,
            types=inv,
            target=sorted(t),
            shell=sorted(outer),
            canonical=sol,
            voids=sorted(t - set(cs)),
            shaft=dict(
                piece="A-6", axis="x", interval=[2, 4], center_yz=[0.5, 0.5], radius=0.5
            ),
        )
        Path(f"geometry/n{n}.json").write_text(
            json.dumps(doc, separators=(",", ":")) + "\n"
        )
        write_burr(n, inv, t, outer)


if __name__ == "__main__":
    import sys

    main([int(x) for x in sys.argv[1:]] or range(1, 6))
