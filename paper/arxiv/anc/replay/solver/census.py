"""Partitioned, restartable census. Run from the repository root."""

import gzip
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from multiprocessing import get_context
from pathlib import Path

from geometry.verify import check, digest
from solver.cover import BitSearch, Problem


def gate():
    assert sys.flags.optimize == 0
    for n in range(1, 6):
        assert check(n) == json.loads(Path("results/geometry.json").read_text())[n - 1]
    data = list(
        map(json.loads, Path("benchmarks/search.jsonl").read_text().splitlines())
    )
    bt = list(
        map(json.loads, Path("benchmarks/burrtools.jsonl").read_text().splitlines())
    )
    assert Path("benchmarks/DISCREPANCIES.md").stat().st_size > 500
    for n, total in enumerate([2, 12, 240, 5376], 1):
        group = [r for r in data if r["order"] == n]
        assert {r["engine"] for r in group if not r["raw"]} == {"cp", "bitset", "dlx"}
        assert all(
            r["count"] == total * (24 if r["raw"] else 1) and r["status"] == "OPTIMAL"
            for r in group
        )
        assert {r["sha256"] for r in group if not r["raw"]} == {
            digest(f"datasets/n{n}.csv")
        }
        assert any(
            r["order"] == n and r["mode"] == "geometry" and r["count"] == total
            for r in bt
        )
    assert len(Path("benchmarks/motion.jsonl").read_text().splitlines()) == 4


def atom(path, data):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def execute(task):
    j, state = task
    out = base / f"{j:04}.csv"
    meta = out.with_suffix(".json")
    if meta.exists() and out.exists():
        prev = json.loads(Path(meta).read_text())
        if (
            prev["sha256"] == digest(out)
            and prev["key"] == key
            and out.with_suffix(".basis").exists()
            and prev["basis_sha256"] == digest(out.with_suffix(".basis"))
        ):
            return prev
    t = time.monotonic()
    start = engine.nodes
    tmp = out.with_suffix(".part")
    cnt = 0
    folded = 0
    with tmp.open("w") as f, out.with_suffix(".basis").open("w") as basis:
        for sol in engine.solutions(state):
            basis.write(",".join(map(str, sorted(sol))) + "\n")
            folded += 1
            for full in problem.expand(sol):
                f.write(",".join(map(str, full)) + "\n")
                cnt += 1
    subprocess.run(
        ["sort", "-S", "8M", "-o", out, tmp],
        check=True,
        env=dict(os.environ, LC_ALL="C"),
    )
    tmp.unlink()
    dt = time.monotonic() - t
    entry = dict(
        id=j,
        key=key,
        prefix=state[3],
        nodes=engine.nodes - start,
        folded=folded,
        count=cnt,
        seconds=dt,
        per_second=cnt / dt,
        rss_kib=resource.getrusage(0).ru_maxrss,
        sha256=digest(out),
        basis_sha256=digest(out.with_suffix(".basis")),
    )
    atom(meta, entry)
    return entry


def main(workers=8, n=5):
    global engine, problem, base, key
    gate()
    t = time.monotonic()
    assert n in (5, 6)
    problem = Problem(n)
    problem.export()
    engine = BitSearch(problem)
    frontier = [engine.root]
    dead = 0
    # Root alternatives die at very different depths. Split after 24 bars.
    for _ in range(24):
        next_level = []
        for state in frontier:
            assert state[1] and len(state[3]) < 2 * n * n + 1
            children = list(engine.branch(state))
            dead += not children
            next_level.extend(children)
        frontier = next_level
    assert frontier
    key = hashlib.sha256(
        "".join(
            map(
                digest,
                [
                    "solver/census.py",
                    "geometry/model.py",
                    f"geometry/n{n}.json",
                    "solver/cover.py",
                    f"datasets/placements{n}.json",
                ],
            )
        ).encode()
    ).hexdigest()
    base = Path(".build/census") / key
    base.mkdir(parents=True, exist_ok=True)
    atom(base / "frontier.json", [s[3] for s in frontier])
    record = []
    with get_context("fork").Pool(workers) as pool:
        for r in pool.imap_unordered(execute, enumerate(frontier)):
            record.append(r)
            print(json.dumps(dict(done=len(record), of=len(frontier), **r)), flush=True)
    record.sort(key=lambda x: x["id"])
    assert [r["id"] for r in record] == list(range(len(frontier)))
    # Numeric tuple order for alignment with the benchmark datasets.
    env = dict(os.environ, LC_ALL="C")
    raw = base / "all"
    merged = Path("datasets/n5.csv" if n == 5 else ".build/order/n6.csv")
    merged.parent.mkdir(parents=True, exist_ok=True)
    if n == 6:
        basis = Path("datasets/basis6.csv.gz")
        packed = base / "basis"
        subprocess.run(
            ["sort", "-S", "16M", "-o", packed]
            + [base / f"{r['id']:04}.basis" for r in record],
            check=True,
            env=env,
        )
        with (
            packed.open("rb") as src,
            basis.open("wb") as dest,
            gzip.GzipFile(
                filename="", fileobj=dest, mode="wb", mtime=0, compresslevel=6
            ) as stream,
        ):
            prev = b""
            for line in src:
                assert line > prev
                stream.write(line)
                prev = line
    with open(raw, "wb") as f:
        for r in record:
            with open(base / f"{r['id']:04}.csv", "rb") as src:
                for line in src:
                    f.write(
                        b",".join(part.zfill(5) for part in line.strip().split(b","))
                        + b"\n"
                    )
    subprocess.run(["sort", "-S", "16M", "-o", raw, raw], check=True, env=env)
    prev = b""
    count = 0
    with open(raw, "rb") as fin, open(str(merged) + ".part", "wb") as fout:
        for line in fin:
            assert line > prev
            prev = line
            count += 1
            fout.write(
                b",".join(str(int(x)).encode() for x in line.split(b",")) + b"\n"
            )
    os.replace(str(merged) + ".part", merged)
    assert count == sum(r["count"] for r in record)
    dt = time.monotonic() - t
    info = dict(
        status="exhaustive",
        order=n,
        reduced=count,
        raw=count * 24,
        folded=sum(r["folded"] for r in record),
        sha256=digest(merged),
        placements_sha256=digest(problem.row_path),
        wall_seconds=dt,
        per_second=count / dt,
        workers=workers,
        dead_prefixes=dead,
        partitions=record,
    )
    if n == 6:
        info["basis_sha256"] = digest(basis)
        info["geometry"] = check(n)
    atom("results/census.json" if n == 5 else "results/census6.json", info)
    print({k: v for k, v in info.items() if k != "partitions"})


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
