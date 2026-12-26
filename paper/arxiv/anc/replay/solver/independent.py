"""Independent count. No model/cover imports. Full A assignment, no decoration lemma."""

import hashlib
import json
import os
import resource
import sys
import time
from collections import defaultdict
from itertools import permutations, product
from multiprocessing import get_context
from pathlib import Path

from ortools.sat.python import cp_model


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def placements(doc, lib):
    L = doc["size"]
    shell = set(map(tuple, doc["shell"]))
    t = set(map(tuple, doc["target"]))
    index = {
        (p["name"], frozenset(map(tuple, p["cells"]))): i for i, p in enumerate(lib)
    }
    assert len(index) == len(lib)
    got = set()
    fits = 0
    upper = 0
    for k, record in doc["types"].items():
        forms = set()
        for i, j, h in permutations(range(3)):
            perm = 1 if (j - i) % 3 == 1 else -1
            for u, v in product((-1, 1), repeat=2):
                coords = [
                    (x[i] * u, x[j] * v, x[h] * perm * u * v) for x in record["cells"]
                ]
                a, b, c = map(min, zip(*coords))
                forms.add(frozenset((x - a, y - b, z - c) for x, y, z in coords))
        for form in forms:
            size = [max(d) + 1 for d in zip(*form)]
            corners = list(product(*[(0, d - 1) for d in size]))
            for a, b, c in product(*(range(L + 1 - d) for d in size)):
                # The target is coordinatewise monotone toward its center.
                if not all((x + a, y + b, z + c) in t for x, y, z in corners):
                    continue
                fits += 1
                cs = frozenset((x + a, y + b, z + c) for x, y, z in form)
                ns = len(shell & cs)
                upper = max(ns, upper)
                if ns == 16:
                    got.add(index[k, cs])
    assert (
        upper == 16
        and got == set(range(len(lib)))
        and len(shell) == 16 * sum(v["count"] for v in doc["types"].values())
    )
    return dict(translated_poses=fits, saturated=len(got), max_shell=upper)


def task(a):
    out = base / f"{a}.csv"
    meta = out.with_suffix(".json")
    if (
        meta.exists()
        and out.exists()
        and json.loads(Path(meta).read_text())["sha256"] == sha(out)
    ):
        return json.loads(Path(meta).read_text())
    start = time.monotonic()
    m = cp_model.CpModel()
    blocked = sets[a] | sets[anchor]
    valid = [
        i
        for i, p in enumerate(lib)
        if i in (a, anchor)
        or (
            p["name"][0] != "A"
            and not p["name"].startswith("K1")
            and not sets[i] & blocked
        )
    ]
    vs = {i: m.new_bool_var(str(i)) for i in valid}
    occ = defaultdict(list)
    for i in valid:
        for c in sets[i]:
            occ[c].append(i)
    for k, v in doc["types"].items():
        m.add(sum(vs[i] for i in valid if lib[i]["name"] == k) == v["count"])
    # Equalities include every shell cell. Interior holes float freely.
    for ids, eq in sorted({(tuple(occ[c]), c in outer) for c in target}):
        if len(ids) > 1 or eq:
            (m.add_exactly_one if eq else m.add_at_most_one)([vs[i] for i in ids])

    class Sink(cp_model.CpSolverSolutionCallback):
        def on_solution_callback(self):
            f.write(",".join(str(i) for i, x in vs.items() if self.value(x)) + "\n")

    solver = cp_model.CpSolver()
    solver.parameters.enumerate_all_solutions = True
    solver.parameters.num_workers = 1
    with open(str(out) + ".part", "w") as f:
        status = solver.solve(m, Sink())
    assert status in (cp_model.OPTIMAL, cp_model.INFEASIBLE)
    os.replace(str(out) + ".part", out)
    ct = sum(1 for _ in open(out))
    dt = time.monotonic() - start
    rec = dict(
        A=a,
        status=solver.status_name(status),
        count=ct,
        seconds=dt,
        per_second=ct / dt,
        branches=solver.num_branches,
        rss_kib=resource.getrusage(0).ru_maxrss,
        sha256=sha(out),
    )
    meta.write_text(json.dumps(rec))
    return rec


def main(workers=10, n=5):
    global base, doc, lib, sets, anchor, target, outer
    if not __debug__ or n not in (5, 6):
        raise ValueError("Use order 5 or 6 with assertions enabled")
    t = time.monotonic()
    geom = f"geometry/n{n}.json"
    rows = f"datasets/placements{n}.json"
    doc = json.loads(Path(geom).read_text())
    lib = json.loads(Path(rows).read_text())
    base = Path(".build/independent") / (
        sha(__file__) + sha(geom) + sha(rows)
    )
    base.mkdir(parents=True, exist_ok=True)
    audit = placements(doc, lib)
    print(audit, flush=True)
    sets = [set(map(tuple, p["cells"])) for p in lib]
    anchor = next(i for i, p in enumerate(lib) if p["name"].startswith("K1"))
    target = set(map(tuple, doc["target"]))
    outer = set(map(tuple, doc["shell"]))
    indices = [
        i
        for i, p in enumerate(lib)
        if p["name"] == "A-6" and not sets[i] & sets[anchor]
    ]
    records = []
    with get_context("fork").Pool(workers) as pool:
        for r in pool.imap_unordered(task, indices):
            records.append(r)
            print(len(records), len(indices), r, flush=True)
    assert sorted(r["A"] for r in records) == indices
    digest = hashlib.sha256()
    ct = 0
    reference = f"datasets/n{n}.csv" if n == 5 else ".build/order/n6.csv"
    with open(reference, "rb") as ref:
        for i in indices:
            # At most a single key partition in memory. First row ID is always A.
            prev = None
            for line in sorted(
                open(base / f"{i}.csv", "rb"),
                key=lambda x: tuple(map(int, x.split(b","))),
            ):
                assert line != prev and line == ref.readline()
                prev = line
                ct += 1
                digest.update(line)
        assert not ref.read()
    info = dict(
        engine="CP-SAT",
        audit=audit,
        workers=workers,
        count=ct,
        sha256=digest.hexdigest(),
        seconds=time.monotonic() - t,
        status="exhaustive",
        partitions=sorted(records, key=lambda r: r["A"]),
    )
    out = "results/independent.json" if n == 5 else "results/independent6.json"
    Path(out).write_text(json.dumps(info, indent=2) + "\n")
    print(ct, digest.hexdigest())


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
