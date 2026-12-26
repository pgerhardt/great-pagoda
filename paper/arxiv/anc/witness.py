"""Validate one concrete disassembly from JSON. Python standard library only.

This file can be copied out of the archive. It imports no layout generator or
motion code. Scan the target lattice for the owner of each voxel, then check
the moves directly with exact integer distances.
"""

import json
import sys
from fractions import Fraction
from itertools import product

XYZ = "xyz"


def require(test, location):
    if not test:
        raise ValueError(location)


def inventory(doc):
    n, m, lead, word, site = (doc[k] for k in ("order", "m", "lead", "word", "site"))
    require(all(type(t) is int for t in (n, m, word)), "order, m, word")
    require(
        (n == 2 and m == 0 and lead == "s")
        or (n >= 3 and 1 <= m <= n - 2 and lead in tuple(XYZ)),
        "parameters",
    )
    require(doc["pin"] in ("inward", "outward") and site in ("X+", "X-", "Y+", "Y-", "Z+"), "key")
    u = XYZ.find(lead)
    v = (u + 1) % 3
    flips = {}
    for i in range(3):
        for a in range(2 - n, n - 1):
            if a and (i == u or (i == v and abs(a) > m)):
                flips[i, a] = word % 2
                word //= 2
    require(word == 0, "orientation bits")
    key = "XYZ".index(site[0]), (n - 1 if site[1] == "+" else 1 - n)
    central = ["x", "y", "x", "y", "z", "z", "x", None]
    owners = {}
    for b in product(range(-n, n + 1), repeat=3):
        if sum(map(abs, b)) > n:
            continue
        nz = [i for i in range(3) if b[i]]
        for h in product((0, 1), repeat=3):
            p = tuple(2 * a + bit for a, bit in zip(b, h))
            if not nz:
                label = central[4 * h[0] + 2 * h[1] + h[2]]
            elif len(nz) == 1:
                i = nz[0]
                a = b[i]
                if abs(a) == n or h[i - 1] == 0:
                    label = XYZ[i]
                elif (i, a) == key and h[i] == int((a > 0) == (doc["pin"] == "inward")):
                    label = None
                else:
                    label = XYZ[i].upper() + f"{a:+}"
            else:
                if len(nz) == 3:
                    # Blocks outside the coordinate planes belong to crossings.
                    i = u if abs(b[v]) <= m else v
                    cross = True
                else:
                    i = next(j for j in nz if b[(j + 1) % 3])
                    notch = abs(b[(i + 1) % 3])
                    cut = abs(b[i]) + notch < n and (
                        (i == u and notch <= m) or (i == v and abs(b[i]) > m)
                    )
                    cross = cut and h[i] != flips[i, b[i]]
                label = XYZ[i].upper() + f"{b[i]:+}"
                if cross:
                    label += f"/{b[(i+1)%3]:+}"
            if label is not None:
                owners[p] = label
    return owners


def opening_turn(doc, cells, move):
    """Check a true outward turn by the cap-slab bound in Section 8."""
    site = doc["site"]
    sign = 1 if site[1] == "+" else -1
    u = site[0].lower()
    i = XYZ.index(u)
    j, k = (i + 1) % 3, (i + 2) % 3
    key = site + str(doc["order"] - 1)
    require(
        move == {"bars": [key], "axis": XYZ[j], "degrees": -90 * sign},
        "opening turn",
    )
    num, den = doc["inset"]
    require(type(num) is int and type(den) is int and den > 0, "inset fraction")
    e = Fraction(num, den)
    require(0 <= e <= Fraction(9, 100), "inset range")
    half = Fraction(1, 2)
    # In the outward radial coordinate the cap center starts at (-1/2,-1/2).
    # For each angle the inward support is a*cos(t)+b*sin(t). Its maximum
    # is sqrt(a^2+b^2), attained within the quarter turn.
    require((3 * half - e) ** 2 + (half - e) ** 2 <= 9 * half**2, "cap sweep")
    pivot, = [p for p in cells[key] if p[j] == 0]
    for name, body in cells.items():
        if name != key:
            for p in body:
                if p[j] in (-2, -1, 2, 3):
                    # The near face of a stationary voxel is half a unit
                    # closer to the pivot than its center.
                    require(sign * (p[i] - pivot[i]) <= -2, "cap slab")
    rotated = []
    for p in cells[key]:
        q = list(p)
        q[i] = pivot[i] - sign * (p[k] - pivot[k])
        q[k] = pivot[k] + sign * (p[i] - pivot[i])
        rotated.append(tuple(q))
    # The pin is a cylinder and does not change its occupied region.
    return {**cells, key: rotated}


def verify(doc):
    owners = inventory(doc)
    cells = doc["cells"]
    require(
        set(owners.values()) == set(cells) and len(cells) == 2 * doc["order"] ** 2 + 1,
        "piece labels",
    )
    for k, points in cells.items():
        for p in points:
            require(
                len(p) == 3
                and all(type(t) is int for t in p)
                and owners.pop(tuple(p), None) == k,
                ("voxel", k, p),
            )
    require(not owners, "missing material")

    start = int(doc["pin"] == "outward")
    if start:
        require(doc["steps"], "missing turn")
        cells = opening_turn(doc, cells, doc["steps"][0])

    # Retain post-opening coordinates for every part and accumulate common-frame
    # offsets. In any shared lane, the rearmost moving voxel
    # must not encounter a stationary one even arbitrarily far ahead.
    pos = {k: [0, 0, 0] for k in cells}
    pieces = [set(cells)]
    for number, move in enumerate(doc["steps"][start:], start + 1):
        direction = move["direction"]
        require(
            set(move) == {"bars", "direction", "split"}
            and direction in ("+x", "-x", "+y", "-y", "+z", "-z")
            and type(move["split"]) is bool
            and isinstance(move["bars"], list),
            ("move", number),
        )
        s = 1 if direction[0] == "+" else -1
        i = XYZ.index(direction[1])
        group = set(move["bars"])
        require(group and len(group) == len(move["bars"]), ("group", number))
        parents = [part for part in pieces if group < part]
        require(len(parents) == 1, ("part", number))
        part = parents[0]
        if not move["split"]:
            for k in group:
                pos[k][i] += s
        # A split fails if a stationary voxel lies farther along its lane.
        # A slide fails if the translated and stationary voxels coincide.
        back = {}
        for k in group:
            for point in cells[k]:
                q = tuple(a + d for a, d in zip(point, pos[k]))
                if move["split"]:
                    lane = q[i - 2], q[i - 1]
                    back[lane] = min(back.get(lane, s * q[i]), s * q[i])
                else:
                    back[q] = True
        for k in part - group:
            for point in cells[k]:
                q = tuple(a + d for a, d in zip(point, pos[k]))
                if move["split"]:
                    lane = q[i - 2], q[i - 1]
                    ok = lane not in back or s * q[i] < back[lane]
                else:
                    ok = q not in back
                require(ok, ("collision", number, k, q))
        if move["split"]:
            pieces.remove(part)
            pieces.extend([group, part - group])
    require(all(len(part) == 1 for part in pieces), "unfinished disassembly")
    return dict(bars=len(pieces), moves=len(doc["steps"]), separations=len(pieces) - 1)


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        print(json.dumps(verify(json.load(f))))
