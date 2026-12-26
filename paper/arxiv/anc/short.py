"""Check the interval certificate in Appendix B. No numerical sampling or SMT.

An affine coordinate is a triple (constant, coefficient of m-1, coefficient
of n-m-2). Bounds are inclusive lower corners of unit voxels.
"""

import json
from collections import Counter
from functools import cache
from itertools import product
from pathlib import Path

LABELS = dict(zip("ABCDEFGHIJKLxyz", "X+ X+k X- X-k Y+ Y+k Y- Y-k Z+ Z+k Z- Z-k x y z".split()))
CORE = {"x": ["000", "010", "110"], "y": ["001", "011"], "z": ["100", "101"]}
SITES = "X- Y- X+ Y+ Z+".split()


def constant(t):
    return (t, 0, 0)


def add(x, t):
    return (x[0] + t, x[1], x[2])


def reflect(x):
    return (1 - x[0], -x[1], -x[2])


def span(a, b, sign):
    return (a, b) if sign == "+" else (reflect(b), reflect(a))


def less(a, b):
    return a[0] < b[0] and a[1] <= b[1] and a[2] <= b[2]


@cache
def boxes(lead, key, letter):
    name = LABELS[letter]
    i = "xyz".index(name[0].lower())

    def order(a, b, c):
        # Convert local (u,v,w) coordinates to the fixed (x,y,z) frame.
        local = (a, b, c)
        return local[-i:] + local[:-i]

    N = (6, 2, 2) if lead != "s" else (4, 0, 0)  # 2n
    M = (2, 2, 0)  # 2m, unused at n=2
    unit = (constant(0), constant(1))
    low, high = [(x, x) for x in unit]
    result = []
    if len(name) == 1:
        for p in CORE[name]:
            result.append(tuple((constant(int(t)),) * 2 for t in p))
        for sign in "+-":
            result.append(order(span(N, add(N, 1), sign), unit, unit))
            result.append(order(span(constant(2), add(N, -1), sign), unit, low))
        return result

    outer = len(name) == 3
    assert outer or lead != "s"
    radial = span(add(N, -2) if outer else constant(2),
                  add(N, -1 if outer else -3), name[1])
    middle = (span(add(N, -2), add(N, -2), name[1])
              if name == key + "k" else radial)
    result.append(order(middle, unit, high))
    for sign in "+-":
        arm = span(constant(2), constant(3) if outer else add(N, -1), sign)
        result.append(order(radial, arm, unit))
        if outer:
            continue
        for other in "+-":
            far = span(constant(2), add(N, -3), other)
            if lead == name[0].lower():
                result.append(order(radial, span(constant(2), add(M, 1), sign), far))
            elif i == ("xyz".index(lead) + 1) % 3:
                band = span(add(M, 2), add(N, -3), name[1])
                result.append(order(band, span(constant(2), add(N, -3), sign), far))
    return result


def read():
    lines = Path(__file__).with_name("short.txt").read_text().splitlines()
    words = {}
    for line in lines:
        code, *steps = line.split()
        assert code not in words and steps
        words[code] = steps
    assert set(words) == {a + b for a in "sxyz" for b in SITES}
    return words


def opening(code, steps, outward):
    """Represent the forced turn by its equivalent key-only slide."""
    key = next(c for c, name in LABELS.items() if name == code[1:] + "k")
    first = steps[0]
    assert first[:2] == code[2] + code[1].lower()
    assert len(first) >= 4 and first[2:].count(key) == 1
    if not outward:
        return steps
    return [first[:2] + key, first.replace(key, ""), *steps[1:]]


def certify(code, steps):
    lead, key = code[0], code[1:]
    groups = {c for c, g in LABELS.items() if lead != "s" or len(g) != 2}
    parts = [groups]
    offsets = {i: [0, 0, 0] for i in groups}
    counts = Counter()
    for step in steps:
        sign, axis, *bars = step
        assert sign in "+-" and axis in "xyzXYZ"
        move = set(bars)
        assert move and len(move) == len(bars)
        parent, = [g for g in parts if move < g]
        d, h = "xyz".index(axis.lower()), 1 if sign == "+" else -1
        ray = axis.isupper()
        for a, b in product(sorted(move), sorted(parent - move)):
            shift = [x - y + h * (i == d)
                     for i, (x, y) in enumerate(zip(offsets[a], offsets[b]))]
            counts["group_pairs"] += 1
            for left, right in product(boxes(lead, key, a), boxes(lead, key, b)):
                counts["box_pairs"] += 1
                for i, ((lo, hi), (start, end)) in enumerate(zip(left, right)):
                    # On a ray only an inequality that persists counts.
                    if not (ray and i == d and h == 1) and less(add(hi, shift[i]), start):
                        break
                    if not (ray and i == d and h == -1) and less(end, add(lo, shift[i])):
                        break
                else:
                    raise ValueError((code, step, a, b, left, right, shift))
        if ray:
            parts.remove(parent)
            parts.extend([move, parent - move])
            counts["splits"] += 1
        else:
            for i in move:
                offsets[i][d] += h
            counts["adjustments"] += 1
    assert len(parts) == len(groups) and all(len(part) == 1 for part in parts)
    return counts


def check():
    summary = {}
    for outward in (False, True):
        total, costs = Counter(), {}
        for code, steps in read().items():
            result = certify(code, opening(code, steps, outward))
            total.update(result)
            costs[code] = result["adjustments"]
        for lead in "sxyz":
            a = [costs[lead + site] for site in SITES]
            assert min(a) == 1 + outward and max(a) == (2 if lead == "s" else 3) + outward
        summary["outward" if outward else "inward"] = dict(total, costs=costs)
    return summary


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    print(json.dumps(check(), indent=2))
