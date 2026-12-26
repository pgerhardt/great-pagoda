"""Regenerate Appendix B by a small heuristic search. No optimality inference.

Find paths for inward starts on two representative puzzles. Keep each
stack intact, split whenever possible and try up to three unit slides.
Only short.py and the arguments in the paper extend them to all orders.
"""

from collections import defaultdict, deque
from itertools import product

from short import LABELS, SITES
from strings import filling

AXES = "xyz"


def puzzle(lead, site):
    n, m = (2, 0) if lead == "s" else (4, 1)
    bars, _ = filling(n, m, AXES.find(lead), 0)
    groups = defaultdict(set)
    for label, body in bars.items():
        if isinstance(label, str):
            name = label
        else:
            i, a = label[:2]
            name = AXES[i].upper() + ("+" if a > 0 else "-")
            if abs(a) == n - 1:
                if name == site:
                    j = (i + 1) % 3
                    body = {p for p in body if p[j] not in (0, 1) or p[i] % 2 == int(a < 0)}
                name += "k"
        groups[name].update(body)
    return groups


def graphs(group, cells, pos):
    adj, rays = [], []
    for axis in range(3):
        lanes = defaultdict(list)
        for i in group:
            for p in cells[i]:
                q = tuple(a + b for a, b in zip(p, pos[i]))
                lanes[q[axis-2], q[axis-1]].append((q[axis], i))
        near, far = ({i: {i} for i in group} for _ in range(2))
        for lane in lanes.values():
            lane.sort()
            # Preserve non-adjacent edges when an intervening group leaves.
            ahead = set()
            for _, i in reversed(lane):
                far[i].update(ahead)
                ahead.add(i)
            for (x, i), (y, j) in zip(lane, lane[1:]):
                assert x < y
                if y == x + 1:
                    near[i].add(j)
        adj.append(near)
        rays.append(far)
    return adj, rays


def closure(edges, group, i):
    reached = {i}
    while True:
        more = set().union(*(edges[j] for j in reached)) & group
        if more <= reached:
            return frozenset(reached)
        reached.update(more)


def split(group, rays, path):
    if len(group) == 1:
        return []
    for axis, edges in enumerate(rays):
        for i in sorted(group):
            subset = closure(edges, group, i)
            if subset != group:
                path.append(token(group, subset, axis, True))
                return split(subset, rays, path) + split(group-subset, rays, path)
    return [group]


def slides(group, adj):
    for axis, edges in enumerate(adj):
        rev = {j: {i for i in group if j in edges[i]} for j in group}

        def choose(yes, no):
            rest = group - yes - no
            if not rest:
                if yes and no:
                    yield yes
                return
            i = min(rest)
            yield from choose(yes | closure(edges, group, i), no)
            yield from choose(yes, no | closure(rev, group, i))

        for subset in choose(frozenset(), frozenset()):
            yield axis, subset


def token(group, subset, axis, ray):
    sign = "+"
    if 2 * len(subset) > len(group):
        subset, sign = group - subset, "-"
    direction = AXES[axis].upper() if ray else AXES[axis]
    return sign + direction + "".join(c for c, g in LABELS.items() if g in subset)


def search(cells):
    group = frozenset(cells)
    queue = deque([(group, dict.fromkeys(group, (0, 0, 0)), [], 0)])
    seen = set()
    while queue:
        group, pos, path, depth = queue.popleft()
        anchor = pos[min(group)]
        signature = tuple((i, tuple(x-y for x, y in zip(pos[i], anchor))) for i in sorted(group))
        if signature in seen:
            continue
        seen.add(signature)
        adj, rays = graphs(group, cells, pos)
        rest = split(group, rays, path)
        if not rest:
            return path
        if len(rest) > 1 or depth == 3:
            continue  # Discovery heuristic. A discarded branch proves nothing.
        group, = rest
        for axis, subset in slides(group, adj):
            new = pos.copy()
            for i in subset:
                new[i] = tuple(x + (j == axis) for j, x in enumerate(pos[i]))
            queue.append((group, new, path + [token(group, subset, axis, False)], depth+1))
    raise RuntimeError("no path found by the heuristic")


if __name__ == "__main__":
    for lead, site in product("sxyz", SITES):
        print(lead + site, *search(puzzle(lead, site)))
