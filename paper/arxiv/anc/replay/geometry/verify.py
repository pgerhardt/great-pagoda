"""Independent audit of exported geometry. No imports from model or solver."""

import gzip
import hashlib
import json
import xml.etree.ElementTree as ET
from collections import Counter
from itertools import product
from pathlib import Path


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def masks(name):
    # Bit y+2*z. Read across the dimensioned stock from left to right.
    f, l = name.split("-")
    l = int(l)
    if f == "A":
        return [15, 15, 1, 1, 15, 15]
    if f.startswith("P") and f != "P0":
        width = 2 * int(f[1:])
        assert 2 <= width <= (l - 6) // 2
        side = [15] * ((l - 2) // 2 - width) + [3] * width
        return side + [10, 10] + side[::-1]
    mid = {
        "P0": [3, 3],
        "K1": [3, 2],
        "K2": [2, 2],
    }[f]
    flank = (
        ([15, 15] + [3] * ((l - 6) // 2))
        if f[0] == "K"
        else [15] * ((l - len(mid)) // 2)
    )
    return flank + mid + flank[::-1]


def unpack(cs):
    return {tuple(p) for p in cs}


def check(n):
    stem = f"geometry/n{n}"
    d = json.loads(Path(stem + ".json").read_text())
    L = 4 * n + 2
    inv = d["types"]
    sol = d["canonical"]
    assert len(inv) == ([3, 4, 6][n - 1] if n <= 3 else 3 * n - 4)
    assert len(sol) == 2 * n * n + 1
    if n == 6:
        # INFINITY, construction part 1, Figures 1-7. Distances for the
        # final two X bars follow the drawing and the chord lengths.
        assert {k: v["count"] for k, v in inv.items()} == {
            "A-6": 1,
            "P0-6": 21,
            "P0-10": 14,
            "P1-10": 4,
            "P0-14": 10,
            "P1-14": 2,
            "P2-14": 2,
            "P0-18": 6,
            "P1-18": 2,
            "P3-18": 2,
            "P0-22": 4,
            "P1-22": 2,
            "K2-26": 2,
            "K1-26": 1,
        }
        assert masks("P3-18") == [15] * 2 + [3] * 6 + [10] * 2 + [3] * 6 + [15] * 2
    assert Counter(p["name"] for p in sol) == {k: v["count"] for k, v in inv.items()}
    assert sorted(p["id"] for p in sol) == sorted(
        i for v in inv.values() for i in v["ids"]
    )
    target = set()
    shell = set()
    for p in product(range(L), repeat=3):
        s = sum((abs(2 * x + 1 - L) + 1) // 4 for x in p)
        if s <= n:
            target.add(p)
        if s == n:
            shell.add(p)
    assert target == unpack(d["target"]) and shell == unpack(d["shell"])
    seen = set()
    signatures = set()
    for k, v in inv.items():
        cs = unpack(v["cells"])
        ms = masks(k)
        assert cs == {
            (x, y, z)
            for x, m in enumerate(ms)
            for y, z in product(range(2), repeat=2)
            if m & (1 << (y + 2 * z))
        }
        # Slice areas up to reversal already distinguish these, except A and K2 at n=1.
        signatures.add(
            tuple(
                sorted(
                    (
                        tuple(m.bit_count() for m in ms),
                        tuple(m.bit_count() for m in ms[::-1]),
                    )
                )
            )
        )
    assert len(signatures) == len(inv) - (n == 1)
    for c in sol:
        r = c["rotation"]
        assert sorted(map(abs, r)) == [1, 2, 3]
        assert (
            sum(i < 0 for i in r)
            + sum(abs(i) > abs(j) for a, i in enumerate(r) for j in r[a + 1 :])
        ) % 2 == 0
        shape = inv[c["name"]]["cells"]
        size = [len(masks(c["name"])), 2, 2]
        ps = {
            tuple(
                d0 + (p[i - 1] if i > 0 else size[-i - 1] - 1 - p[-i - 1])
                for i, d0 in zip(r, c["origin"])
            )
            for p in shape
        }
        assert ps == unpack(c["cells"]) and len(ps) == len(shape) and not seen & ps
        assert all((min(a) + max(a) + 1 - L) == 4 * b for a, b in zip(zip(*ps), c["b"]))
        seen.update(ps)
    assert (
        shell <= seen <= target
        and target - seen == unpack(d["voids"])
        and len(target - seen) == (1 if n == 1 else 3)
    )
    xml = ET.fromstring(gzip.decompress(Path(stem + ".xmpuzzle").read_bytes()))
    for i, g in enumerate(xml.findall("shapes/voxel")):
        x, y, z = [int(g.get(k)) for k in "xyz"]
        cells = {
            (j % x, j // x % y, j // (x * y)) for j, k in enumerate(g.text) if k != "_"
        }
        assert cells == (unpack(inv[g.get("name")]["cells"]) if i else target)
        if not i:
            assert {
                p for p in cells if g.text[p[0] + x * (p[1] + p[2] * y)] == "#"
            } == shell
    assert [
        int(g.get("count")) for g in xml.findall("problems/problem/shapes/shape")
    ] == [v["count"] for v in inv.values()]
    return dict(
        order=n,
        types=len(inv),
        pieces=len(sol),
        shell=len(shell),
        volume=len(seen),
        holes=len(target - seen),
        geometry_sha256=digest(stem + ".json"),
    )


if __name__ == "__main__":
    data = [check(n) for n in range(1, 6)]
    print(data)
    Path("results/geometry.json").write_text(json.dumps(data, indent=2) + "\n")
