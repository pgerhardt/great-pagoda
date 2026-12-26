"""Test the two-adjustment obstruction without importing the distance formula.

For +x with y leading and m=n-3, project the full first-step contacts onto
a fixed set of ordinary bars, chosen identically for all four notch pairs.
Enumerate every projected slide, permit all possible splits, and enumerate
every remaining core-changing slide. A surviving lock is a lower bound.
Passing the relaxation alone would not certify that a path exists.
"""

from collections import Counter, defaultdict
from functools import cache
import argparse
import json
from itertools import product

from witness import inventory

CORE = frozenset("xyz")


def graph(bars, axis, ray):
    # For rays retain even the edges that skip intervening bars.
    lanes = defaultdict(list)
    for s, body in bars.items():
        for p in body:
            lanes[p[axis-1], p[axis-2]].append((p[axis], s))
    g = {s: {s} for s in bars}
    for line in lanes.values():
        line.sort()
        for i, (a, s) in enumerate(line):
            for j in range(i+1, len(line)):
                b, t = line[j]
                assert a < b
                if not ray and b > a+1:
                    break
                g[s].add(t)
    # Close before restricting to the retained set.
    for k, reach in g.items():
        for seen in g.values():
            if k in seen:
                seen.update(reach)
    return g


def slide_choices(g, keep):
    # One sign suffices. Every negative slide is a positive slide of
    # its complement up to translation. Include motion of discarded bars
    # alone by allowing the empty projection outside this function.
    succ = {s: g[s] & keep for s in keep}
    pred = {t: {s for s in keep if t in succ[s]} for t in keep}

    def branch(yes, no):
        undecided = keep - yes - no
        if not undecided:
            if yes and no:
                yield yes
            return
        s = min(undecided)
        if not succ[s] & no:
            yield from branch(yes | succ[s], no)
        if not pred[s] & yes:
            yield from branch(yes, no | pred[s])

    yield from branch(frozenset(), frozenset())


def core_atom(bars):
    # Split along a ray whenever possible. Any strongly connected set in
    # all three ray graphs must survive every such split, in any order.
    while True:
        for axis in range(3):
            g = graph(bars, axis, True)
            subset = {s for s in bars if s in g['x'] and 'x' in g[s]}
            if len(subset) != len(bars):
                bars = {s: bars[s] for s in subset}
                break
        else:
            return bars


def shift(bars, axis, moving):
    return {s: frozenset(p[:axis]+(p[axis]+1,)+p[axis+1:] for p in body)
            if s in moving else body for s, body in bars.items()}


@cache
def last_move(pose):
    bars = core_atom(dict(pose))
    assert CORE <= bars.keys()
    possible = False
    # A final adjustment must change the core. All three axes and both
    # directions are included. A lock containing x suffices for rejection.
    for axis in range(3):
        g = graph(bars, axis, False)
        for moving in slide_choices(g, frozenset(bars)):
            if not 0 < len(moving & CORE) < 3:
                continue
            if len(core_atom(shift(bars, axis, moving))) == 1:
                possible = True
    return possible


def probe(n, word, turned):
    doc = dict(order=n, m=n-3, lead="y", site="X+", pin="inward", word=word)
    bars = defaultdict(set)
    key = "X+" + str(n-1)
    for p, s in inventory(doc).items():
        if turned and s == key:
            # Section 8 identifies this translation with the turn endpoint.
            p = (p[0]+1, p[1], p[2])
        bars[s].add(p)
    keep = CORE | {"X+1", "Z+1", "Y-1", "Y+1", "Y+1/+1", "Y-1/+1"}
    keep |= {f"X-{j}" for j in range(1, n)}
    small = {s: frozenset(bars[s]) for s in keep}
    assert all(small.values()) and key not in keep
    # A first key turn, if legal, leaves every retained bar fixed.
    poses = {tuple(sorted(small.items()))}
    for axis in range(3):
        ray = graph(bars, axis, True)
        assert all(v == bars.keys() for v in ray.values())
        g = graph(bars, axis, False)
        assert all(CORE <= g[s] for s in CORE)
        for moving in slide_choices(g, keep):
            poses.add(tuple(sorted(shift(small, axis, moving).items())))
    results = [last_move(p) for p in poses]
    return any(results), len(poses)


def check(n):
    counts = Counter()
    for word, turned in product(range(1 << (2*n-2)), (False, True)):
        possible, poses = probe(n, word, turned)
        minus, plus = (word >> (n-3)) & 1, (word >> (n-2)) & 1
        counts[f"{minus}{plus}_" + ("open" if possible else "locked")] += 1
        counts["first_poses"] += poses
        # Compare only after searching. Passing here means the relaxation
        # did not rule out two moves. A full path is checked separately.
        assert possible == ((minus, plus) == (1, 0)), (n, word, turned)
    return dict(order=n, **dict(sorted(counts.items())))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, default=6, choices=(4, 5, 6))
    args = parser.parse_args()
    print(json.dumps([check(n) for n in range(4, args.through+1)], indent=2))
