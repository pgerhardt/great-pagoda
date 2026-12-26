"""Finite regression checks for the hand obstructions and the two three-bar paths.

Use only the finite voxel sets from small.py. In the missing-bridge cases discard
all unneeded bars. Try every cap orientation and every pin position allowed by
the proposed invariant, including endpoints that a physical turn may not reach.
"""

from collections import Counter
from itertools import product

from small import AXES, CORE, SITES, build, key_options, shift


def turn(cells, axis, pivot, sign):
    u, v = (axis + 1) % 3, (axis + 2) % 3
    result = set()
    for p in cells:
        q = list(p)
        q[u] = pivot[u] - sign * (p[v] - pivot[v])
        q[v] = pivot[v] + sign * (p[u] - pivot[u])
        result.add(tuple(q))
    return result


def three():
    # (key axis, right-handed sign, first bar, exit axis, sign, second bar, axis, sign)
    for a, s, i, j, d, r, t, e in [
        (1, 1, 2, 1, -1, 0, 2, -1),
        (2, -1, 1, 2, 1, 0, 1, 1),
    ]:
        bars = {}
        for axis in AXES:
            bars[axis] = {p for p, b in CORE.items() if b == "xyz"[axis]}
            for p in product(range(-2, 4), repeat=3):
                if p[axis] not in (0, 1) and all(
                    p[h] in (0, 1) for h in AXES if h != axis
                ):
                    bars[axis].add(p)
        pin = next(p for p in bars[a] if p[a] == 0)
        others = set().union(*(b for k, b in bars.items() if k != a))
        # Every open slab swept by either cap misses all other bars.
        assert all(q[a] in (0, 1) for q in others)
        bars[a] = turn(bars[a], a, pin, s)
        assert bars[a].isdisjoint(others)
        for bar, axis, sign in ((i, j, d), (r, t, e)):
            moving = bars.pop(bar)
            for p, q in product(moving, set().union(*bars.values())):
                assert (
                    any(p[k] != q[k] for k in AXES if k != axis)
                    or (q[axis] - p[axis]) * sign <= 0
                )
    print("Both three-bar witnesses verified")


def connected(bars, axis):
    owner = {p: k for k, coords in bars.items() for p in coords}
    assert len(owner) == sum(map(len, bars.values()))
    edges = {
        (i, owner[q]) for p, i in owner.items() if (q := shift(p, axis, 1)) in owner
    }
    for arcs in [edges, {(j, i) for i, j in edges}]:
        seen = {"x"}
        while new := {j for i, j in arcs if i in seen} - seen:
            seen.update(new)
        assert seen == set(bars)


def missing_bridge(H, u, b, pin, key):
    v, w = (u + 1) % 3, (u + 2) % 3
    assert pin[u] == 2 and pin[w] == 0 and pin[v] // 2 == b
    for j in (v, w):
        connected(H, j)
    walls = set().union(*H.values())
    valid = 0
    for _ in range(4):
        key = turn(key, w, pin, 1)
        for p in (0, 1):
            moved = {shift(q, v, 2 * b + p - pin[v]) for q in key}
            if moved & walls:
                continue
            valid += 1
            connected({**H, "key": moved}, u)
            # The non-key group cannot split. A relative step along w or
            # across a v block boundary must hit this group even in isolation.
            for axis, direction in ((w, 1), (w, -1), (v, 2 * p - 1)):
                assert any(shift(q, axis, direction) in walls for q in moved)
    assert valid > 0
    return valid


def audit():
    exceptions = Counter()
    counts = Counter()
    endpoints = 0
    for n in (2, 3):
        for lead, word in [(0, 0)] if n == 2 else product(AXES, range(4)):
            bars = build(n, lead, word)
            retained = {
                i: bar
                for i, bar in bars.items()
                if "/" not in i and not i.startswith("Z-")
            }
            for b in (-1, 1):
                label = "XYZ"[lead] + "+/" + str(b)
                if (
                    label in bars
                    and (lead != 1 or b == 1)
                    and any(
                        q[lead] == 2 and q[(lead + 2) % 3] == 0 for q in bars[label]
                    )
                ):
                    retained[label] = bars[label]
            for name, a, pin, parts in key_options(bars):
                if name in {s + "k" for s in SITES}:
                    u = (a - 1) % 3
                    if pin[u] % 2 == int(name[1] == "+"):
                        for axis in AXES:
                            connected({**bars, name: parts[0]}, axis)
                        counts[n, "outward"] += 1
                elif name not in retained:
                    for axis in AXES:
                        connected(retained, axis)
                    counts[n, "non-key"] += 1
                else:
                    assert n == 3 and "/" in name
                    H = {i: v for i, v in retained.items() if i != name}
                    b = int(name.split("/")[1])
                    endpoints += missing_bridge(H, lead, b, pin, parts[0])
                    exceptions[lead] += 1
    assert counts == {
        (2, "outward"): 5,
        (3, "outward"): 60,
        (2, "non-key"): 2,
        (3, "non-key"): 100,
    }
    assert (
        endpoints == 60
    )  # Both initial pin choices revisit the same candidate states.
    assert exceptions == {0: 8, 1: 4, 2: 8}
    print(
        "Hand obstructions",
        dict(counts),
        "exceptional cases by leading axis",
        dict(exceptions),
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    three()
    audit()
