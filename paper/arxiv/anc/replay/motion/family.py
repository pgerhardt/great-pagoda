"""Certificates for the regular Pagoda family. The stored frame is (-x,-y,z)
relative to the proof. Macro paths use stored directions, normalized group names.
"""

import json
from pathlib import Path
from collections import defaultdict
from motion.certify import indices, tip, turn, replay
from solver.family import patterns
from solver.cover import Problem, members

POLARITY = (-1, -1, 1)
SITES = tuple(c + s for c in "XYZ" for s in "+-")
GOOD = tuple(site for site in SITES if site != "Z-")
PATHS = Path("datasets/physical_templates.json")


def radial(row):
    """Spoke axis and signed radius. The crossing bar belongs to that spoke."""
    a, b = row["axis"], row["b"]
    if not any(b):
        return a, 0
    u = (a - (2 if all(b[j] for j in range(3) if j != a) else 1)) % 3
    assert b[u]
    return u, POLARITY[u] * b[u]


def group(n, row):
    u, d = radial(row)
    if not d:
        return "xyz"[u]
    return "XYZ"[u] + ("+" if d > 0 else "-") + ("k" if abs(d) == n - 1 else "")


def classify(n, key):
    a, b = key["axis"], key["b"]
    if sum(map(bool, b)) == 2:
        return "cross", "blocked"
    u = (a - 1) % 3
    label = group(n, key)[:2]
    assert abs(b[u]) == n - 1
    if label == "Z-":
        return label, "blocked"
    outward = tip(key)[u] % 2 == (b[u] > 0)
    return label, "turn" if outward else "slide"


def buckets(n, rows):
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[group(n, r)].append(i)
    return dict(sorted(groups.items()))


def outward_step(site):
    u = "XYZ".index(site[0])
    return 2 * u + int((site[1] == "+") != (POLARITY[u] == 1))


def spin_for(key):
    u = (key["axis"] - 1) % 3
    direction = 1 if key["b"][u] > 0 else -1
    for s in (-1, 1):
        c = turn(key, s)
        if min(p[u] for p in c) == min(p[u] for p in key["cells"]) + direction:
            return s
    raise AssertionError("no outward turn")


def expand_path(n, rows, template):
    """Substitute actual piece masks and finish by separating parallel layers."""
    groups = buckets(n, rows)
    masks = [sum(1 << i for i in ids) for ids in groups.values()]

    def unmask(m):
        return sum(masks[i] for i in indices(m))

    lead, kind = classify(n, rows[0])
    assert kind != "blocked"
    path = [(unmask(a), unmask(m), d, u) for a, m, d, u in template]
    assert path[0] == ((1 << len(rows)) - 1, 1, outward_step(lead), 1)
    sense = 0
    if kind == "turn":
        sense = spin_for(rows[0])
        path.pop(0)
    for ids, active in zip(groups.values(), masks):
        by_depth = defaultdict(list)
        for i in ids:
            u, t = radial(rows[i])
            by_depth[t].append(i)
        for t, layer in sorted(by_depth.items(), reverse=True):
            part = sum(1 << i for i in layer)
            if part != active:
                path.append((active, part, 2 * u + int(POLARITY[u] < 0), 0))
                active ^= part
            for i in layer:
                r = rows[i]
                if sum(map(bool, r["b"])) == 2:
                    # A P0 crossing fills the layer normal to u at its middle.
                    assert abs(r["rotation"][u]) == 3
                    path.append((part, 1 << i, 2 * u + int(r["rotation"][u] > 0), 0))
                    part ^= 1 << i
            assert part.bit_count() == 1
    return sense, path


def create():
    import sys

    sys.path.insert(0, ".build")
    import slides

    n = 6
    p = Problem(n)
    data = {}
    for lead, (fixed, pairs) in enumerate(patterns(n, p.rows)):
        sol = tuple(members(fixed | sum(pr[0] for pr in pairs)))
        for sc in p.expand(sol):
            rows = [p.rows[i] for i in sc]
            site, kind = classify(n, rows[0])
            if kind != "slide":
                continue
            groups = buckets(n, rows)
            assert len(groups) == 15
            bodies = [
                [c for i in ids for c in rows[i]["cells"]] for ids in groups.values()
            ]
            for depth in [4, 6, 8, 12, 18]:
                ok, _, steps = slides.search(bodies, 5000, depth)
                if ok:
                    break
            assert ok
            sense, path = expand_path(n, rows, steps)
            assert replay(rows, path, sense, 0)
            data[str(lead) + site] = steps
    assert len(data) == 15
    PATHS.write_text(json.dumps(data, sort_keys=True, indent=1) + "\n")


if __name__ == "__main__":
    create()
