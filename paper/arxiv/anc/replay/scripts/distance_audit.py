"""Independent checks on the per-start distance proof through order six.

Use all original bars for initial ray and contact graphs. One bit per layout
tracks graph reachability, without requiring the same path for different
layouts. For the final slide project onto a few bars, exhaust all possible
moving subsets there and seek a residual component no ray can split.
"""

import argparse
from collections import Counter, defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import time

from motion.distance import SITES, adjustments, witness, distance
from motion.distance_certificate import check
from strings import filling

CORE = set("xyz")


def patterns(bits):
    # Bit j of each integer records a statement for the layout with word j.
    length = 1 << bits
    all_words = (1 << length) - 1
    ones = []
    for i in range(bits):
        k = 1 << i
        ones.append((all_words // ((1 << (2*k))-1)) * (((1 << k)-1) << k))
    return all_words, ones


def labels(bodies):
    out = {}
    for b, cells in bodies.items():
        if isinstance(b, str):
            out[b] = cells
        else:
            u, j, *cross = b
            name = "XYZ"[u]+f"{j:+}"
            if cross:
                name += f"/{cross[0]:+}"
            out[name] = cells
    return out


def origins(n, m, lead):
    bits = 4*n-8-2*m
    full, choices = patterns(bits)
    pair = []
    for word in [0, (1 << bits)-1]:
        pair.append(labels(filling(n, m, "xyz".find(lead), word)[0]))
    low, high = pair
    active = sorted({s.split("/")[0] for s in low if "/" in s},
                    key=lambda s: (s[0], int(s[1:])))
    assert len(active) == bits
    switches = dict(zip(active, choices))
    owners = defaultdict(list)
    for bar in low:
        a, b = low[bar], high[bar]
        for voxel in a | b:
            if voxel in a and voxel in b:
                mask = full
            else:
                flip = switches[bar.split("/")[0]]
                mask = flip if voxel in b else full ^ flip
            owners[voxel].append((bar, mask))
    for variants in owners.values():
        assert len(variants) in (1, 2)
        assert sum(v for _, v in variants) == full
        if len(variants) == 2:
            assert variants[0][1] & variants[1][1] == 0
    return full, owners, low, high


def select_key(owners, low, full, site, n, pose):
    # pose is the inward pin, the outward pin, or the post-turn configuration.
    name = site + str(n-1)
    u = "XYZ".index(site[0])
    v = (u+1) % 3
    h = int(site[1] == "-") ^ (pose == "outward")
    result = owners.copy()
    for p in low[name]:
        assert result.pop(p) == [(name, full)]
    for p in low[name]:
        if p[v] in (0, 1) and p[u] % 2 != h:
            continue
        q = p
        if pose == "turned":
            q = p[:u] + (p[u] + (1 if site[1] == "+" else -1),) + p[u+1:]
        assert q not in result
        result[q] = [(name, full)]
    return result


def edges(owners, axis):
    lanes = defaultdict(list)
    for p, variants in owners.items():
        lanes[p[:axis]+p[axis+1:]].append((p[axis], variants))
    adj, ray = defaultdict(int), defaultdict(int)
    for lane in lanes.values():
        lane.sort()
        for (x, a), (y, b) in zip(lane, lane[1:]):
            for (s, first), (t, second) in product(a, b):
                if s == t:
                    continue
                enabled = first & second
                if enabled:
                    ray[s, t] |= enabled
                    if x+1 == y:
                        adj[s, t] |= enabled
    # In a fixed set, consecutive occupied cells give the same transitive
    # closure as all ordered lane pairs. Recompute after any deletion.
    return adj, ray


def reach(graph, names, full, start="x"):
    def run(reverse):
        succ = defaultdict(list)
        for (a, b), value in graph.items():
            succ[b if reverse else a].append((a if reverse else b, value))
        seen = dict.fromkeys(names, 0)
        seen[start] = full
        queue = deque([start])
        while queue:
            a = queue.popleft()
            for b, mask in succ[a]:
                new = seen[b] | (seen[a] & mask)
                if new != seen[b]:
                    seen[b] = new
                    queue.append(b)
        return seen
    return run(False), run(True)


def static_edges(bars, axis, adjacent=False):
    lanes = defaultdict(list)
    for name, points in bars.items():
        for p in points:
            lanes[p[:axis]+p[axis+1:]].append((p[axis], name))
    result = set()
    for lane in lanes.values():
        lane.sort()
        for (x, s), (y, t) in zip(lane, lane[1:]):
            assert x != y
            if (not adjacent or x+1 == y) and s != t:
                result.add((s, t))
    return result


def unsplittable(bars):
    # Remove anything separated by any ray. Finding a remainder suffices:
    # such a set stays together under *every* sequence of separations.
    if len(bars) < 2:
        return False
    for axis in range(3):
        graph = static_edges(bars, axis)
        for source in sorted(bars):
            closure = {source}
            while True:
                more = {b for a, b in graph if a in closure} - closure
                if not more:
                    break
                closure.update(more)
            if len(closure) < len(bars):
                return any(unsplittable({s: bars[s] for s in group})
                           for group in (closure, bars.keys()-closure))
    return True


def intact(bars):
    for axis in range(3):
        graph = dict.fromkeys(static_edges(bars, axis), 1)
        assert all(all(tab.values()) for tab in reach(graph, bars, 1))


def shift(bars, subset, axis, sign):
    return {s: {p[:axis]+(p[axis]+sign,)+p[axis+1:] for p in body}
            if s in subset else body for s, body in bars.items()}


def reduced(n, m, lead, word, site):
    # Select a subset before allowing the last core-changing slide.
    negx = {f"X-{j}" for j in range(1, n)}
    base = CORE | negx | {"X+1"}
    if site == "Y+":
        return base | {f"Y-{j}" for j in range(1, n)} | {"Y+1", "Z+1"}, "Y+1"
    if site == "Y-":
        d = 1 if lead == "y" else m+1
        bars = base | {f"Y+{j}" for j in range(1, d+2)} | {f"Y+{d}/+1"}
        if d == 1:
            bars.add("Z+1")
        return bars, None
    assert site == "X+" and lead == "y"
    bars = base | {"Z+1", "Y+1", "Y-1"}
    if n-m >= 4:
        bars.update(("Y+2", "Y+1/+1"))
    elif word & (1 << (n-2)):
        bars.add("Y+1/+1")
    else:
        bars.add("Y-1/+1")
    return bars, "X+1"


def projections(n, m, lead, words, site, locked, low, high, counts):
    # The first-step constraints were computed with all bars. Group only
    # those projections whose retained bar geometries are exactly identical.
    varying = sorted({s.split("/")[0] for s in low if "/" in s},
                     key=lambda s: (s[0], int(s[1:])))
    bits = {s: 1 << j for j, s in enumerate(varying)}
    seen = set()
    for word in words:
        subset, mobile = reduced(n, m, lead, word, site)
        selected = frozenset(s for s in subset if s in bits and bits[s] & word)
        signature = frozenset(subset), selected
        if signature in seen:
            continue
        seen.add(signature)
        bars = {s: (high if s.split("/")[0] in selected else low)[s] for s in subset}
        assert all("/" not in s or s.split("/")[0] in subset for s in subset)
        cases = [bars]
        if mobile is not None:
            cases.append(shift(bars, {mobile}, "XYZ".index(mobile[0]), 1))
        for case in cases:
            counts["projected_poses"] += 1
            if mobile is not None:
                intact(case)
            # The negative x path rules out -x core motion by itself.
            # Remove those bars for the -y test. For +y both paths suffice.
            for axis, target in enumerate("yz"):
                if not axis or site == "Y+":
                    graph = dict.fromkeys(static_edges(case, axis, True), 1)
                    assert reach(graph, case, 1)[0][target]
            if site != "Y+":
                final = {k: v for k, v in case.items() if not k.startswith("X-")}
                last_slide_y(final, counts)
    if locked is not None:
        # Test for every word: omitted pieces may affect the contact paths
        # proving that a retained bar cannot move before the projection.
        for word in words:
            subset, mobile = reduced(n, m, lead, word, site)
            for axis, (ahead, behind) in enumerate(locked):
                for s in subset:
                    assert (ahead[s] >> word) & 1
                    if s != mobile or axis != "XYZ".index(mobile[0]):
                        assert (behind[s] >> word) & 1


def last_slide_y(bars, counts):
    rest = sorted(bars.keys()-CORE)
    constraints = static_edges(bars, 1, True)
    for choice in product((False, True), repeat=len(rest)):
        subset = {"z"} | {s for s, on in zip(rest, choice) if on}
        if any(b in subset and a not in subset for a, b in constraints):
            continue
        counts["legal_projected_final_slides"] += 1
        assert unsplittable(shift(bars, subset, 1, -1)), (bars.keys(), subset)


def audit(params):
    n, m, lead = params
    full, owners, low, high = origins(n, m, lead)
    layouts = full.bit_length()
    counts = Counter(layouts=layouts)
    intact({s: low[s] for s in CORE})
    for site in SITES:
        costs = [adjustments(n,m,lead,j,site) for j in range(layouts)]
        for pose in ("outward", "inward", "turned"):
            occ = select_key(owners, low, full, site, n, pose)
            locked = []
            for axis in range(3):
                near, far = edges(occ, axis)
                around = reach(far, low, full)
                assert all(v == full for tab in around for v in tab.values())
                a, b = reach(near, low, full)
                locked.append((a, b))
                if pose == "outward":
                    assert all(v == full for tab in (a, b) for v in tab.values())
                elif site.endswith("+"):
                    assert all(tab[g] == full for tab in (a,b) for g in CORE)
            if pose == "outward":
                continue
            hard = [i for i, d in enumerate(costs) if d == (2 if site == "Y-" else 3)]
            if hard:
                projections(n, m, lead, hard, site, locked if site != "Y-" else None,
                            low, high, counts)
            for cost in sorted(set(costs)):
                choices = [i for i, d in enumerate(costs) if d == cost]
                pin = "inward" if pose == "inward" else "outward"
                counts[f"distance_{2*n*n+cost+int(pin=='outward')}"] += len(choices)
                for word in sorted({choices[0], choices[-1]}):
                    doc = witness(n, m, lead, word, site, pin)
                    assert len(doc["steps"]) == distance(n, m, lead, word, site, pin)
                    counts["bar_replays"] += 1
            counts["finite_starts"] += layouts
    return dict(n=n, m=m, lead=lead, **counts)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=12)
    parser.add_argument("--max-order", type=int, choices=range(2, 7), default=6)
    args = parser.parse_args()
    start = time.monotonic()
    instances = [(2,0,"s")] + [(n,m,l) for n in range(3, args.max_order+1)
                                for m in range(1,n-1) for l in "xyz"]
    report = dict(upper=check(), cases=[])
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for result in pool.map(audit, instances):
            print(result, flush=True)
            report["cases"].append(result)
    report["totals"] = dict(sum((Counter({k:v for k,v in case.items()
                                        if k not in ("n","m","lead")})
                                 for case in report["cases"]), Counter()))
    print(report["totals"], round(time.monotonic()-start,2), "seconds")
    if args.max_order == 6:
        Path("results").mkdir(exist_ok=True)
        Path("results/distance_audit.json").write_text(json.dumps(report,indent=2)+"\n")
