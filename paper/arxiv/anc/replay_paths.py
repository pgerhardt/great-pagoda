"""Expand a disassembly into physical bar IDs and check its full axial sweeps.

Only Python's standard library is needed. The witnesses start with the inward
pin. For the other start use the analytic opening turn in Sections 7 and 8.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from strings import filling

SITES = ("X+", "X-", "Y+", "Y-", "Z+")
AXES = "xyz"
GROUPS = "X+ X+k X- X-k Y+ Y+k Y- Y-k Z+ Z+k Z- Z-k x y z".split()


def read_words():
    table = {}
    for line in Path(__file__).with_name("paths.txt").read_text().splitlines():
        code, *steps = line.split()
        assert code not in table
        table[code] = steps
    assert set(table) == {a + s for a in "sxyz" for s in SITES}
    return table


def build(n, m, lead, word, site, table, joint=False):
    if n == 2:
        assert m == 0 and lead == "s" and word == 0
    else:
        assert n >= 3 and 1 <= m <= n - 2 and lead in tuple(AXES)
        assert 0 <= word < 2 ** (4 * n - 8 - 2 * m)
    assert site in SITES
    bars, _ = filling(n, m, AXES.find(lead), word)
    bodies, groups, labels = {}, defaultdict(list), {}
    for bar, cells in bars.items():
        if isinstance(bar, str):
            name = group = bar
        else:
            i, a, *crossing = bar
            group = AXES[i].upper() + ("+" if a > 0 else "-")
            if abs(a) == n - 1:
                group += "k"
            name = AXES[i].upper() + f"{a:+}"
            if crossing:
                name += f"/{crossing[0]:+}"
            if group == site + "k":
                j = (i + 1) % 3
                cells = {
                    p for p in cells if p[j] not in (0, 1) or p[i] % 2 == int(a < 0)
                }
                assert len(cells) == 18
        assert name not in bodies
        bodies[name] = cells
        groups[group].append(name)
        labels[bar] = name
    order = [g for g in GROUPS if n != 2 or len(g) != 2]
    assert set(order) == groups.keys()
    steps = []

    def move(direction, names, split):
        steps.append(dict(direction=direction.lower(), bars=sorted(names), split=split))

    for token in table[lead + site]:
        sign, axis = token[:2]
        mask = int(token[2:], 16)
        assert len(token) == 6 and 0 < mask < 1 << len(order)
        names = [
            b for bit, g in enumerate(order) if (mask >> bit) & 1 for b in groups[g]
        ]
        move(sign + axis, names, axis.isupper())
    assert joint or steps[0] == dict(
        direction=site[1] + site[0].lower(), bars=groups[site + "k"], split=False
    )

    # All stacks are now isolated. Split off their layers from far to near.
    for u in range(3):
        for sign in (1, -1):
            for radius in range(n - 2, 0, -1):
                a = sign * radius
                layer = [k for k in bars if isinstance(k, tuple) and k[:2] == (u, a)]
                if radius > 1:
                    move(
                        ("+" if sign > 0 else "-") + AXES[u],
                        [labels[k] for k in layer],
                        True,
                    )
                for k in layer:
                    if len(k) == 3:
                        w = (u + 2) % 3
                        (half,) = {p[u] % 2 for p in bars[k] if p[w] in (0, 1)}
                        move(("+" if half else "-") + AXES[u], [labels[k]], True)
    return bodies, steps


def check(bodies, steps):
    """Treat each listed split as a ray, with no preset upper distance."""
    cells = dict(bodies)
    assert len(set().union(*cells.values())) == sum(map(len, cells.values()))
    parts = [set(cells)]
    for number, step in enumerate(steps, 1):
        g = set(step["bars"])
        assert g and len(g) == len(step["bars"])
        (parent,) = [piece for piece in parts if g < piece]
        direction = step["direction"]
        sign = {"+": 1, "-": -1}[direction[0]]
        u = AXES.index(direction[1])
        v, w = (u + 1) % 3, (u + 2) % 3
        still = set().union(*(cells[k] for k in parent - g))
        if step["split"]:
            last = {}
            for p in still:
                lane = (p[v], p[w])
                t = sign * p[u]
                if lane not in last or t > last[lane]:
                    last[lane] = t
            for k in g:
                for p in cells[k]:
                    t = sign * p[u]
                    assert last.get((p[v], p[w]), t - 1) < t, (
                        "blocked ray",
                        number,
                        k,
                        p,
                    )
            parts.remove(parent)
            parts.extend((g, parent - g))
        else:
            for k in g:
                shifted = {p[:u] + (p[u] + sign,) + p[u + 1 :] for p in cells[k]}
                assert still.isdisjoint(shifted), ("blocked step", number, k)
                cells[k] = shifted
    assert len(parts) == len(bodies) and all(len(piece) == 1 for piece in parts)


def suite(last):
    table = read_words()
    total = moves = splits = 0
    for n in range(2, last + 1):
        for m in (range(1, n - 1) if n >= 3 else [0]):
            for lead in ("s" if n == 2 else "xyz"):
                bits = 4 * n - 8 - 2 * m
                for word in sorted({0, (1 << bits) - 1}):
                    for site in SITES:
                        bodies, steps = build(n, m, lead, word, site, table)
                        check(bodies, steps)
                        assert len(steps) == 2 * n * n + (6 if n == 2 else 18) + int(
                            site[1] == "-"
                        )
                        assert sum(step["split"] for step in steps) == 2 * n * n
                        total += 1
                        moves += len(steps)
                        splits += sum(step["split"] for step in steps)
    return dict(through_order=last, starts=total, moves=moves, separations=splits)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, default=6)
    parser.add_argument(
        "--example", nargs=5, metavar=("N", "M", "LEAD", "WORD", "SITE")
    )
    args = parser.parse_args()
    if args.example:
        order, depth, lead, word, site = args.example
        bodies, steps = build(
            int(order), int(depth), lead, int(word), site, read_words()
        )
        check(bodies, steps)
        print(
            json.dumps(
                dict(
                    order=int(order),
                    m=int(depth),
                    lead=lead,
                    word=int(word),
                    site=site,
                    pin="inward",
                    cells={k: sorted(v) for k, v in bodies.items()},
                    steps=steps,
                )
            )
        )
    else:
        assert args.through >= 2
        print(json.dumps(suite(args.through)))
