"""Recount normalized layouts by exact cover after fixing the three core bars.
Only the chord, core, and key-replacement lemmas are used. Python standard library.
"""

from collections import Counter, defaultdict
from functools import cache
from itertools import product

AX = range(3)
BITS = list(product(range(2), repeat=3))


def ones(mask):
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def matrix(n, kinds):
    free = set()
    for b in product(range(-n, n + 1), repeat=3):
        distance = sum(map(abs, b))
        if not 0 < distance <= n:
            continue
        nz = [i for i in AX if b[i]]
        for h in BITS:
            if len(nz) == 1 and (distance == n or h[(nz[0] - 1) % 3] == 0):
                continue
            free.add((b, h))
    kind = []
    by_type = [0] * len(kinds)
    columns = defaultdict(int)
    for index, (k, t) in enumerate(kinds):
        for i in AX:
            j, l = (i + 1) % 3, (i + 2) % 3
            for a, b in product(range(k - n, n - k + 1), repeat=2):
                if abs(a) + abs(b) != n - k:
                    continue
                for mid, face, side in product(
                    (j, l), range(2), range(2) if t else [0]
                ):
                    cells = set()
                    for m, h in product(range(-k, k + 1), BITS):
                        if not m and h[mid] != face:
                            continue
                        if 0 < abs(m) <= t and h[j + l - mid] != side:
                            continue
                        pos = [0, 0, 0]
                        pos[i], pos[j], pos[l] = m, a, b
                        cells.add((tuple(pos), h))
                    if not cells <= free:
                        continue
                    row = 1 << len(kind)
                    kind.append(index)
                    by_type[index] |= row
                    for cell in cells:
                        columns[cell] |= row
    assert set(columns) == free
    # Identical columns give the same exact-one equation.
    cols = sorted(set(columns.values()), key=lambda v: (v.bit_count(), v))
    hit = [0] * len(kind)
    ban = [0] * len(kind)
    for c, rows in enumerate(cols):
        for r in ones(rows):
            hit[r] |= 1 << c
            ban[r] |= rows

    return kind, by_type, cols, hit, ban


def solve(n):
    stock = Counter()
    for k in range(1, n):
        d = n - k
        cuts = [] if k == 1 else [1] if d == 1 else [1, k - 1]
        stock.update((k, t) for t in cuts * 2 + [0] * (4 * d + 2 - 2 * len(cuts)))
    kind, by_type, cols, hit, ban = matrix(n, stock)

    @cache
    def ways(open_cols, live, quota):
        if open_cols == 0:
            return int(not any(quota))
        best = None
        for c in ones(open_cols):
            rows = live & cols[c]
            if best is None or rows.bit_count() < best.bit_count():
                best = rows
            if best.bit_count() <= 1:
                break
        total = 0
        for r in ones(best):
            i = kind[r]
            q = list(quota)
            q[i] -= 1
            blocked = ban[r] | (by_type[i] if q[i] == 0 else 0)
            total += ways(open_cols & ~hit[r], live & ~blocked, tuple(q))
        return total

    ans = ways((1 << len(cols)) - 1, (1 << len(kind)) - 1, tuple(stock.values()))
    ways.cache_clear()
    return ans


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    for n in range(2, 7):
        layouts = solve(n)
        assert layouts == (1 if n == 2 else 3 * 2 ** (4 * n - 10))
        print(n, layouts, layouts * (8 * n - 4), flush=True)
