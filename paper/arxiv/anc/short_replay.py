"""Expand Appendix B and check both the individual-bar sweeps and the lower-bound examples."""

import argparse
import json
from itertools import product

import replay_paths as replay
import short
from witness import verify

XYZ = "xyz"


def example(n, m, lead, word, site, outward, words):
    # Decode into the older generator's masks for the bar-level expansion.
    # The outward case starts with the translational proxy for the analytic turn.
    code = lead + site
    order = [g for g in replay.GROUPS if n != 2 or len(g) != 2]
    tokens = []
    for step in short.opening(code, words[code], outward):
        mask = sum(1 << order.index(short.LABELS[a]) for a in step[2:])
        tokens.append(step[:2] + f"{mask:04x}")
    cells, steps = replay.build(n, m, lead, word, site, {code: tokens}, joint=True)
    replay.check(cells, steps)
    doc = dict(order=n, m=m, lead=lead, word=word, site=site, pin="inward",
               cells={k: sorted(v) for k, v in cells.items()}, steps=steps)
    if outward:
        key, = steps[0]["bars"]
        sign = 1 if site[1] == "+" else -1
        i = XYZ.index(site[0].lower())
        j = (i + 1) % 3
        # Return the caps to the target and set the pin in its outer column.
        doc["pin"] = "outward"
        doc["inset"] = [9, 100]
        doc["cells"][key] = sorted(
            tuple(x + sign * (a == i and p[j] in (0, 1)) for a, x in enumerate(p))
            for p in cells[key]
        )
        steps[0] = {"bars": [key], "axis": XYZ[j], "degrees": -90 * sign}
    return doc


def reach(parts, axis, ray):
    # Compute directed reachability by explicit voxel pairs in each lane.
    lanes = {}
    graph = {g: {g} for g in parts}
    for g, body in parts.items():
        for p in body:
            lanes.setdefault((p[axis-1], p[axis-2]), []).append((p[axis], g))
    for lane in lanes.values():
        for (x, i), (y, j) in product(lane, repeat=2):
            if y == x + 1 or (ray and y > x):
                graph[i].add(j)
    for j in graph:
        for i in graph:
            if j in graph[i]:
                graph[i].update(graph[j])
    return graph


def lower(doc):
    n, cells = doc["order"], doc["cells"]
    key = "Y+" + str(n-1)
    assert doc["lead"] == ("s" if n == 2 else "x") and doc["site"] == "Y+"
    for opening in (0, 1):
        bars = cells.copy()
        bars[key] = [(x, y + opening, z) for x, y, z in cells[key]]
        for axis in range(3):
            assert all(s == bars.keys() for s in reach(bars, axis, True).values())
        locked = set(XYZ) | {a + str(-j) for a in "XY" for j in range(1, n)}
        if n > 2:
            locked.update(("X+1", "Y+1", "Z+1"))
        for axis in range(3):
            r = reach(bars, axis, False)
            assert locked <= r["x"]
            for b in locked:
                if n == 2 or axis != 1 or b != "Y+1":
                    assert "x" in r[b]
    if n > 2:
        for offset in (0, 1):
            part = {k: cells[k] for k in locked}
            part["Y+1"] = [(x, y + offset, z) for x, y, z in part["Y+1"]]
            for axis in range(3):
                assert all(s == locked for s in reach(part, axis, True).values())


def suite(last):
    words = short.read()
    result = dict(through_order=last, replays=0, moves=0, splits=0, lower_examples=0)
    for n in range(2, last+1):
        for m in range(1, n-1) if n > 2 else [0]:
            for lead in "xyz" if n > 2 else "s":
                for word in sorted({0, 2**(4*n-8-2*m)-1}):
                    for site in short.SITES:
                        for outward in (False, True):
                            doc = example(n, m, lead, word, site, outward, words)
                            steps = doc["steps"]
                            assert sum(s.get("split", False) for s in steps) == 2*n*n
                            if outward:
                                assert verify(doc)["moves"] == len(steps)
                            assert len(steps) <= 2*n*n + (3 if n > 2 else 2) + outward
                            if site == "Y+" and lead in "sx" and not outward:
                                lower(doc)
                                result["lower_examples"] += 1
                            result["replays"] += 1
                            result["moves"] += len(steps)
                            result["splits"] += 2*n*n
    return result


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, default=5)
    parser.add_argument("--example", action="store_true")
    parser.add_argument("--turn-example", action="store_true")
    args = parser.parse_args()
    if args.example or args.turn_example:
        doc = example(5, 1, "x", 173, "Y+", args.turn_example, short.read())
        assert verify(doc) == dict(bars=51, moves=53 + args.turn_example, separations=50)
        print(json.dumps(doc, separators=(",", ":")))
    else:
        print(json.dumps(suite(args.through)))
