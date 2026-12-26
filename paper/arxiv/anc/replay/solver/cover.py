"""Full-shell placement library, bit-parallel Algorithm X and independent CP-SAT."""

import json
from collections import defaultdict
from pathlib import Path
from time import perf_counter

from geometry.model import blocks, expand, inventory, length, positions, target
from geometry.verify import check


class Problem:
    def __init__(self, n, fold=True, fix=True):
        check(n)
        self.n = n
        self.fold = fold and n > 1
        self.inv = inventory(n)
        quota = {k: v["count"] for k, v in self.inv.items()}
        if self.fold:
            quota["P0-6"] += quota.pop("A-6")
        self.quota = quota
        self.rows = []
        self.names = []
        self.vox = defaultdict(list)
        self.types = defaultdict(list)
        self.centre = expand(n, [(0, 0, 0)])
        for name in self.inv:
            for axis in range(3):
                radius = n - (length(name) - 2) // 4
                for b in blocks(radius, True):
                    if b[axis]:
                        continue
                    for p in positions(n, name, axis, b):
                        i = len(self.rows)
                        self.rows.append(p)
                        self.names.append(name)
                        if name.startswith("K1") and fix and self.types[name]:
                            continue
                        if name not in quota:
                            continue
                        self.types[name].append(i)
                        for c in p["cells"]:
                            self.vox[c].append(i)
        self.required = (
            target(n) - self.centre if self.fold else expand(n, blocks(n, True))
        )
        self.expand_map = {}
        if self.fold:
            by_pos = defaultdict(list)
            for i, p in enumerate(self.rows):
                if p["name"] == "A-6":
                    by_pos[p["axis"], p["b"]].append(i)
            for i in self.types["P0-6"]:
                p = self.rows[i]
                cs = set(p["cells"])
                self.expand_map[i] = [
                    j
                    for j in by_pos[p["axis"], p["b"]]
                    if cs.issuperset(self.rows[j]["cells"])
                ]
                assert len(self.expand_map[i]) == 2
        self.row_path = Path(f"datasets/placements{n}.json")

    def export(self):
        self.row_path.write_text(json.dumps(self.rows, separators=(",", ":")) + "\n")

    def expand(self, sol):
        if not self.fold:
            yield tuple(sorted(sol))
            return
        for i in sol:
            for j in self.expand_map.get(i, ()):
                yield tuple(sorted(j if k == i else k for k in sol))

    def cp(self, callback, limit=90):
        from ortools.sat.python import cp_model

        model = cp_model.CpModel()
        var = {
            i: model.new_bool_var(str(i)) for ids in self.types.values() for i in ids
        }
        for k, q in self.quota.items():
            model.add(sum(var[i] for i in self.types[k]) == q)
        constraints = set()
        for cell in sorted(target(self.n)):
            ids = tuple(self.vox[cell])
            needed = cell in self.required
            if (ids, needed) in constraints:
                continue
            constraints.add((ids, needed))
            (model.add_exactly_one if needed else model.add_at_most_one)(
                [var[i] for i in ids]
            )

        class Out(cp_model.CpSolverSolutionCallback):
            def on_solution_callback(self):
                callback(tuple(i for i, b in var.items() if self.value(b)))

        s = cp_model.CpSolver()
        s.parameters.enumerate_all_solutions = True
        s.parameters.num_search_workers = 1
        s.parameters.max_time_in_seconds = limit
        status = s.solve(model, Out())
        return s.status_name(status), s.num_branches


def bits(indices):
    return sum(1 << i for i in indices)


def members(m):
    while m:
        b = m & -m
        yield b.bit_length() - 1
        m ^= b


class BitSearch:
    def __init__(self, p):
        self.p = p
        self.nodes = 0
        self.start = perf_counter()
        self.type = {k: bits(ids) for k, ids in p.types.items()}
        self.live = bits(i for ids in p.types.values() for i in ids)
        vox = {c: bits(ids) for c, ids in p.vox.items()}
        self.cols = sorted(
            {vox.get(c, 0) for c in p.required}, key=lambda x: (x.bit_count(), x)
        )
        self.cover = [0] * len(p.rows)
        self.ban = [0] * len(p.rows)
        for ids in set(vox.values()):
            for i in members(ids):
                self.ban[i] |= ids
        for j, ids in enumerate(self.cols):
            for i in members(ids):
                self.cover[i] |= 1 << j
        self.root = (self.live, (1 << len(self.cols)) - 1, p.quota.copy(), ())

    def branch(self, state):
        live, cols, q, path = state
        best = 1 << 30
        chosen = 0
        for j in members(cols):
            mask = self.cols[j] & live
            count = mask.bit_count()
            if count < best:
                best = count
                chosen = mask
                if count <= 1:
                    break
        for i in members(chosen):
            rem = q.copy()
            k = self.p.names[i]
            rem[k] -= 1
            available = live & ~self.ban[i]
            if not rem[k]:
                available &= ~self.type[k]
            yield available, cols & ~self.cover[i], rem, path + (i,)

    def solutions(self, state=None):
        state = self.root if state is None else state
        self.nodes += 1
        if state[1] == 0:
            if not any(state[2].values()):
                yield state[3]
            return
        for child in self.branch(state):
            yield from self.solutions(child)
