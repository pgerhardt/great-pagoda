"""Standalone finite checks. Python 3.12, no external modules or data sets."""

from collections import Counter
from itertools import product

SITES = ("X+", "X-", "Y+", "Y-", "Z+")
AXES = range(3)
# Center coordinates are in x,y,z order. A dash denotes the one vacancy.
CORE = dict(zip(product((0, 1), repeat=3), "xyxyzzx-"))


def build(n, lead, word):
    """Construct each piece in normalized coordinates, independently of the census."""
    bars = {}

    def put(name, p):
        bars.setdefault(name, set()).add(p)

    for b in product(range(-n, n + 1), repeat=3):
        if sum(map(abs, b)) > n:
            continue
        nz = [i for i in AXES if b[i]]
        for h in product((0, 1), repeat=3):
            p = tuple(2 * a + t for a, t in zip(b, h))
            if not nz:
                if CORE[h] != "-":
                    put(CORE[h], p)
                continue
            if len(nz) == 1:
                u = nz[0]
                if abs(b[u]) == n or h[(u - 1) % 3] == 0:
                    put("xyz"[u], p)
                    continue
            elif len(nz) == 2:
                u = next(i for i in nz if b[(i + 1) % 3])
            else:
                u = lead
            v, w = (u + 1) % 3, (u + 2) % 3
            name = "XYZ"[u] + ("+" if b[u] > 0 else "-")
            if abs(b[u]) == n - 1:
                name += "k"
            if n == 3 and lead == u and abs(b[u]) == abs(b[v]) == 1:
                if b[w] or h[u] == (word >> int(b[u] > 0)) & 1:
                    name += "/" + str(b[v])
            put(name, p)
    assert len(bars) == 2 * n * n + 1
    return bars


def key_options(bars):
    for name, cells in bars.items():
        if len(cells) != 20:
            continue
        a = next(j for j in AXES if len({p[j] for p in cells}) == 6)
        mid = {p for p in cells if p[a] in (0, 1)}
        assert len(mid) == 4
        for pin in sorted(p for p in mid if p[a] == 0):
            key = (cells - mid) | {pin, shift(pin, a, 1)}
            yield name, a, pin, [key] + [s for k, s in bars.items() if name != k]


def shift(p, a, d):
    q = list(p)
    q[a] += d
    return tuple(q)


def contact(parts):
    owner = {p: i for i, s in enumerate(parts) for p in s}
    assert len(owner) == sum(map(len, parts))
    graphs = []
    for a in AXES:
        g = [set() for _ in parts]
        for p, i in owner.items():
            j = owner.get(shift(p, a, 1))
            if j is not None and j != i:
                g[i].add(j)
        graphs.append(g)
    return graphs


def closure(g, front, active):
    seen = set()
    while front:
        i = front.pop()
        if i not in seen:
            seen.add(i)
            front.extend((g[i] & active) - seen)
    return seen


def rigid(gs, s):
    # A closed proper subset splits any strongly connected subset into one side.
    if len(s) < 2:
        return False
    for g in gs:
        for i in s:
            r = closure(g, [i], s)
            if r != s:
                return rigid(gs, r) or rigid(gs, s - r)
    return True


def choices(g):
    """All nonempty successor-closed subsets with the key fixed."""
    allids = set(range(len(g)))
    back = [{i for i, adj in enumerate(g) if j in adj} for j in range(len(g))]

    def visit(yes, no):
        undecided = allids - yes - no
        if not undecided:
            if yes:
                yield yes
            return
        i = min(undecided)
        yield from visit(yes | closure(g, [i], allids), no)
        yield from visit(yes, no | closure(back, [i], allids))

    yield from visit(set(), closure(back, [0], allids))


def finite(parts, a, pin):
    """Overestimate quarter turns by admitting *every* disjoint endpoint."""
    b, c = (a + 1) % 3, (a + 2) % 3

    def rotate(p):
        q = list(p)
        q[b] = pin[b] - (p[c] - pin[c])
        q[c] = pin[c] + (p[b] - pin[b])
        return tuple(q)

    key = [parts[0]]
    for _ in range(3):
        key.append({rotate(p) for p in key[-1]})
    start = (0, ((0, 0, 0),) * (len(parts) - 1))
    seen = {start}
    todo = [start]
    while todo:
        angle, offsets = todo.pop()
        state = [key[angle]] + [
            {tuple(x + y for x, y in zip(p, t)) for p in ps}
            for ps, t in zip(parts[1:], offsets)
        ]
        occupied = set().union(*state[1:])
        more = [
            (k, offsets)
            for k in ((angle + 1) % 4, (angle - 1) % 4)
            if not key[k] & occupied
        ]
        for axis, g in enumerate(contact(state)):
            back = [{i for i, adj in enumerate(g) if j in adj} for j in range(len(g))]
            for d, graph in [(1, g), (-1, back)]:
                for moving in choices(graph):
                    more.append(
                        (
                            angle,
                            tuple(
                                shift(t, axis, d) if i in moving else t
                                for i, t in enumerate(offsets, 1)
                            ),
                        )
                    )
        for item in more:
            if item not in seen:
                seen.add(item)
                todo.append(item)
        if len(seen) > 500:
            raise RuntimeError("open frontier")
    return len(seen)


def main():
    for n in (2, 3):
        hist = Counter()
        for lead, word in [(0, 0)] if n == 2 else product(AXES, range(4)):
            bars = build(n, lead, word)
            for name, a, pin, parts in key_options(bars):
                gs = contact(parts)
                if name in {s + "k" for s in SITES}:
                    u = (a - 1) % 3
                    if pin[u] % 2 == int(name[1] == "+"):
                        assert all(
                            closure(g, [i], set(range(len(g)))) == set(range(len(g)))
                            for g in gs
                            for i in range(len(g))
                        )
                        hist["locked start"] += 1
                    else:
                        hist["slide start"] += 1
                elif rigid(gs, set(range(1, len(parts)))):
                    hist["rigid"] += 1
                else:
                    hist["finite " + str(finite(parts, a, pin))] += 1
        expected = (
            {"locked start": 5, "slide start": 5, "rigid": 2}
            if n == 2
            else {"locked start": 60, "slide start": 60, "rigid": 100, "finite 3": 20}
        )
        if hist != expected:
            raise ValueError(hist)
        print(n, hist)


if __name__ == "__main__":
    assert __debug__
    main()
