"""Repeat the article's recorded experiments from the extracted anc/replay directory."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


def read(source):
    return json.loads(source.read_text())


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(module, *args):
    command = [sys.executable, "-B", "-m", module, *map(str, args)]
    print("Running", " ".join(command), flush=True)
    subprocess.run(command, check=True)


def main():
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "task", choices=["5", "6", "both", "benchmarks", "burrtools", "audit"]
    )
    args = parser.parse_args()
    os.chdir(Path(__file__).resolve().parent)
    for d in ("datasets", "results", ".build"):
        Path(d).mkdir(exist_ok=True)
    run("geometry.model", *range(1, 7))
    run("geometry.verify")
    if args.task in ("burrtools", "benchmarks"):
        bt = args.task == "burrtools"
        module = "benchmarks.upstream" if bt else "benchmarks.compare"
        log = "burrtools" if bt else "search"
        result = Path("results", log + ".jsonl")
        with result.open("w") as out:
            subprocess.run([sys.executable, "-B", "-m", module], stdout=out, check=True)

        def records(p):
            return [json.loads(line) for line in p.read_text().splitlines()]

        def signature(r):
            fields = ("order", "engine", "mode", "raw", "count", "sha256", "status")
            return [r.get(k) for k in fields]

        assert list(map(signature, records(result))) == list(
            map(signature, records(Path("benchmarks", result.name)))
        )
        print("Benchmark records agree:", result)
        return
    for n in (5, 6):
        if args.task not in (str(n), "both", "audit"):
            continue
        suffix = "" if n == 5 else "6"
        if args.task != "audit":
            run("solver.census", 8 if n == 5 else 10, n)
            run("solver.independent", 10 if n == 5 else 12, n)
        for engine in ("census", "independent"):
            fn = engine + suffix + ".json"
            expected = read(Path("recorded", fn))
            new = read(Path("results", fn))
            assert new["status"] == expected["status"] == "exhaustive"
            assert new["sha256"] == expected["sha256"]
            # Compare structural partitions. Enumeration order within CP-SAT tasks
            # and machine-dependent times are not part of the certificate.
            keys = (
                ("id", "prefix", "folded", "count", "sha256", "basis_sha256")
                if engine == "census"
                else ("A", "status", "count")
            )
            if engine == "census" and n == 5:
                # The earlier order-five run predates per-task basis digests.
                keys = keys[:-1]
            for a, b in zip(expected["partitions"], new["partitions"], strict=True):
                assert all(a[k] == b[k] for k in keys)
            if engine == "census":
                assert (
                    new["placements_sha256"]
                    == expected["placements_sha256"]
                    == digest(Path(f"datasets/placements{n}.json"))
                )
            else:
                assert expected["audit"] == new["audit"]
            merged = Path("datasets/n5.csv" if n == 5 else ".build/order/n6.csv")
            assert digest(merged) == expected["sha256"]
            print("Verified", fn, expected["sha256"], flush=True)
        if n == 6:
            run("solver.family", "--audit")


if __name__ == "__main__":
    main()
