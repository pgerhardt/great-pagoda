"""Check the one-vacancy argument on explicit fillings of several orders."""

from collections import Counter, defaultdict
from itertools import product

from bridges import connected, turn
from small import AXES, CORE, shift

BITS = list(product((0, 1), repeat=3))


def filling(n, m, lead, word):
    # Construct indexed bars directly from the half-block definitions.
    bars = defaultdict(set)
    fixed = set("xyz")

    def add(label, b, h):
        bars[label].add(tuple(2 * x + y for x, y in zip(b, h)))

    for h, label in CORE.items():
        if label != "-":
            add(label, (0, 0, 0), h)
    for i in AXES:
        for a in range(-n, n + 1):
            if not a:
                continue
            b = [0, 0, 0]
            b[i] = a
            for h in BITS:
                if abs(a) == n or h[(i - 1) % 3] == 0:
                    add("xyz"[i], b, h)

    bit = 0
    for i in AXES:
        j, k = (i + 1) % 3, (i + 2) % 3
        for a in range(1 - n, n):
            if not a:
                continue
            length = n - abs(a)
            t = 0
            if i == lead:
                t = min(m, length - 1)
            if i == (lead + 1) % 3 and abs(a) > m:
                t = length - 1
            side = (word >> bit) & 1
            bit += int(t > 0)
            if i != 2 or a > 0:
                fixed.add((i, a))
            b = [0] * 3
            b[i] = a
            for r in range(-length, length + 1):
                b[j] = r
                for h in BITS:
                    if (
                        (not r and h[k])
                        or abs(r) > t
                        or (0 < abs(r) <= t and h[i] == side)
                    ):
                        add((i, a), b, h)
                if 0 < abs(r) <= t:
                    label = (i, a, r)
                    if a == 1 and side == 1 and (j != 2 or r > 0):
                        fixed.add(label)
                    for z in range(abs(r) - length, length - abs(r) + 1):
                        b[k] = z
                        for h in BITS:
                            if z or h[i] != side:
                                add(label, b, h)
                    b[k] = 0
    assert bit == 4 * n - 8 - 2 * m
    assert len(bars) == 2 * n * n + 1
    total = sum(map(len, bars.values()))
    assert (
        len(set().union(*bars.values()))
        == total
        == 8 * (4 * n**3 + 6 * n * n + 8 * n + 3) // 3 - 1
    )
    return bars, {a: bars[a] for a in fixed}


def check_ray(selected, u, m, sign):
    v, w = (u + 1) % 3, (u + 2) % 3
    H = selected.copy()
    chain = [H.pop((u, 1, sign * j)) for j in range(1, m + 1)]
    last = chain.pop()
    assert len(last) == 20
    for axis in (v, w):
        connected(H, axis)
    # Use the inner pin column. All four possible cap footprints are then
    # obtained by turning, and both columns by translating along signed v.
    pin = next(q for q in last if q[w] == 0 and q[v] == 2 * sign * m + int(sign < 0))
    key = {q for q in last if q[w] not in (0, 1)} | {pin, shift(pin, w, 1)}
    count = 0
    # The gap may precede any interval or follow the pin.
    for gap in range(m + 1):
        group = H.copy()
        for j, cells in enumerate(chain):
            group["moving", j] = {shift(q, v, sign * int(j >= gap)) for q in cells}
        connected(group, w)
        occupied = set().union(*group.values())
        for _ in range(4):
            key = turn(key, w, pin, 1)
            pose = {shift(q, v, sign * int(gap < m)) for q in key}
            if occupied & pose:
                continue
            count += 1
            connected({**group, "key": pose}, u)
            for step in (-1, 1):
                assert any(shift(q, w, step) in occupied for q in pose)
    assert count >= 2
    return count


def main():
    stats = Counter()
    for n in range(3, 8):
        for m in range(1, n - 1):
            size = 1 << (4 * n - 8 - 2 * m)
            words = (
                range(size)
                if n <= 4
                else sorted({0, size - 1, (size - 1) // 3, 2 * (size - 1) // 3})
            )
            for u, word in product(AXES, words):
                bars, selected = filling(n, m, u, word)
                stats["layouts"] += 1
                for axis in AXES:
                    connected(selected, axis)
                for i, sign in [(0, 1), (0, -1), (1, 1), (1, -1), (2, 1)]:
                    site = (i, sign * (n - 1))
                    j = (i + 1) % 3
                    key = {
                        q
                        for q in bars[site]
                        if q[j] not in (0, 1) or q[i] % 2 == int(sign > 0)
                    }
                    assert len(key) == 18
                    for axis in AXES:
                        connected({**bars, site: key}, axis)
                    stats["outward"] += 1
                for sign in (-1, 1):
                    if m == n - 2 and (u, 1, sign * m) in selected:
                        stats["strings"] += 1
                        stats["endpoints"] += check_ray(selected, u, m, sign)
    print("One-vacancy checks", dict(stats))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
