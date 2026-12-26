"""Finite lower-bound check independent of the path table and choice of bars.

Use the complete assembly for each first slide. Before the last adjustment,
discard everything outside the ray-irreducible part containing the core.
Trying every slide of that part gives a necessary test, even if the original
assembly could move several parts in one step. For positive sites also
allow the first adjustment to erase the key, relaxing any further key turn.
Compare with the distance formula only after obtaining the lower bounds.
"""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
from pathlib import Path
import sys

from notches import CORE, core_atom, graph, shift, slide_choices
from witness import inventory

SITES = ("X-", "Y-", "X+", "Y+", "Z+")


@lru_cache(maxsize=8000)
def lanes(body, axis):
    lane = defaultdict(list)
    for p in body:
        lane[p[axis-1], p[axis-2]].append(p[axis])
    return {xy: (min(L), max(L)) for xy, L in lane.items()}


@lru_cache(maxsize=300000)
def before(a, b, axis):
    # Every ordered pair, including those separated by intervening bars.
    left, right = lanes(a, axis), lanes(b, axis)
    return any(xy in right and lo < right[xy][1] for xy, (lo, _) in left.items())


def matrices(bars, axis):
    old = list(bars.values())
    new = list(shift(bars, axis, bars).values())

    def pair(a, b, j):
        forward, reverse = [0]*len(a), [0]*len(b)
        for u, x in enumerate(a):
            for v, y in enumerate(b):
                if u != v and before(x, y, j):
                    forward[u] |= 1 << v
                    reverse[v] |= 1 << u
        return forward, reverse

    return [(pair(old, old, j), pair(new, old, j), pair(old, new, j)) for j in range(3)]


def splittable(mask, tables, size):
    # Select each directed edge according to which of its endpoints moved.
    graphs = []
    for (f, r), (p, q), (s, t) in tables:
        graphs.append([((p[i] & ~mask) | (f[i] & mask)) if mask >> i & 1
                       else ((s[i] & mask) | (f[i] & ~mask)) for i in range(size)])
        graphs.append([((t[i] & ~mask) | (r[i] & mask)) if mask >> i & 1
                       else ((q[i] & mask) | (r[i] & ~mask)) for i in range(size)])

    def reduce(part):
        if part & (part-1) == 0:
            return True
        for edges in graphs:
            seen = todo = part & -part
            while todo:
                v = todo & -todo
                extra = edges[v.bit_length()-1] & part & ~seen
                seen |= extra
                todo = (todo ^ v) | extra
            if seen != part:
                return reduce(seen) and reduce(part ^ seen)
        return False

    return reduce((1 << size)-1)


def last(bars):
    # The core must slide relative to itself. A key turn cannot do this.
    assert CORE <= bars.keys()
    for axis in range(3):
        adj = graph(bars, axis, False)
        if all(CORE <= adj[s] for s in CORE):
            continue
        tables = None
        for moving in slide_choices(adj, frozenset(bars)):
            if 0 < len(moving & CORE) < 3:
                if tables is None:
                    tables = matrices(bars, axis)
                mask = sum(1 << i for i, s in enumerate(bars) if s in moving)
                if splittable(mask, tables, len(bars)):
                    return True
    return False


def bound(n, m, lead, word, site, turned):
    start = inventory(dict(order=n, m=m, lead=lead, word=word, site=site, pin="inward"))
    names = defaultdict(set)
    key = site + str(n-1)
    direction = 1 if site[1] == "+" else -1
    axis = "XYZ".index(site[0])
    for p, s in start.items():
        if turned and s == key:
            p = p[:axis]+(p[axis]+direction,)+p[axis+1:]
        names[s].add(p)
    bars = {s: frozenset(body) for s, body in names.items()}
    assert core_atom(bars) == bars
    assert core_atom({s: bars[s] for s in CORE}).keys() == CORE
    if last(bars):
        return 1
    if site.endswith("-"):
        # No claim about longer paths is needed for the two negative sites.
        return 2
    for d in range(3):
        adj = graph(bars, d, False)
        assert all(CORE <= adj[s] for s in CORE)
        for moving in slide_choices(adj, frozenset(bars)):
            if last(core_atom(shift(bars, d, moving))):
                return 2
    # An extra turn can only obstruct more than deleting the key for free.
    del bars[key]
    return 2 if last(core_atom(bars)) else 3


def run(args):
    n, m, lead, site, offset, step = args
    rows = []
    for word in range(offset, 1 << (4*n-8-2*m), step):
        for turned in (False, True):
            rows.append((n, m, lead, word, site, turned, bound(n, m, lead, word, site, turned)))
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, default=4, choices=(2, 3, 4))
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    stocks = [(2, 0, "s")] + [(n, m, lead) for n in range(3, args.through+1)
                              for m in range(1, n-1) for lead in "xyz"]
    tasks = [(n,m,l,site,i,step) for n,m,l in stocks for site in SITES
             for step in [min(1 << (4*n-8-2*m), 16)] for i in range(step)]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        rows = [r for batch in pool.map(run, tasks) for r in batch]
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here / "replay" if (here / "replay").is_dir() else here.parents[2]))
    from motion.distance import adjustments
    counts = Counter()
    for n,m,lead,word,site,turned,lower in rows:
        assert lower == adjustments(n,m,lead,word,site), (n,m,lead,word,site,turned,lower)
        counts[n,lower] += 1
    print(json.dumps({n: {k: counts[n,k] for k in (1,2,3)}
                      for n in range(2, args.through+1)}, indent=2))
