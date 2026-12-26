import json
import resource
import sys
import time

sys.path.insert(0, ".build")
import burrtools

from geometry.verify import check


def run(n, mode):
    check(n)
    p = burrtools.Puzzle.load(f"geometry/n{n}.xmpuzzle")
    t = time.monotonic()
    it = p.problem(0).solve(
        disassemble=mode != "geometry",
        keep_mirror=True,
        threads=1,
        rotations=mode if mode in ("fast", "balanced", "slow") else "off",
    )
    count = sum(1 for _ in it)
    return dict(
        engine="burrtools",
        order=n,
        mode=mode,
        count=count,
        seconds=time.monotonic() - t,
        iterations=it.iterations,
        rss_kib=resource.getrusage(0).ru_maxrss,
    )


if __name__ == "__main__":
    for i in range(1, 5):
        for mode in ["geometry", "translate"] + (["fast"] if i <= 2 else []):
            print(json.dumps(run(i, mode)), flush=True)
