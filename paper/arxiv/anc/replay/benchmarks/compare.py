import hashlib
import json
import resource
import sys
from pathlib import Path
from time import perf_counter

from solver.cover import BitSearch, Problem


def record(engine, p, raw=False):
    start = perf_counter()
    found = []
    status = "OPTIMAL"

    def emit(sol):
        found.extend(p.expand(sol))

    if engine == "cp":
        status, nodes = p.cp(emit)
    elif engine == "dlx":
        from solver.dlx import search

        nodes = search(p, emit)
    else:
        s = BitSearch(p)
        for sol in s.solutions():
            emit(sol)
        nodes = s.nodes
    dt = perf_counter() - start
    found.sort()
    assert all(a != b for a, b in zip(found, found[1:]))
    lines = "".join(",".join(map(str, t)) + "\n" for t in found)
    if not raw and engine == "bitset":
        p.export()
        Path(f"datasets/n{p.n}.csv").write_text(lines)
    return dict(
        order=p.n,
        engine=engine,
        folded=p.fold,
        raw=raw,
        count=len(found),
        sha256=hashlib.sha256(lines.encode()).hexdigest(),
        status=status,
        seconds=dt,
        nodes=nodes,
        per_second=len(found) / dt,
        rss_kib=resource.getrusage(0).ru_maxrss,
    )


if __name__ == "__main__":
    for n in range(1, 5):
        for e in sys.argv[1:] or ["bitset", "dlx", "cp", "raw"]:
            raw = e == "raw"
            p = Problem(n, fold=e != "cp", fix=not raw)
            print(json.dumps(record("bitset" if raw else e, p, raw)), flush=True)
