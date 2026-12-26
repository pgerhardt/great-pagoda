"""Closed count and constructive check of the spoke bijection. See Corollary 1 of the article."""

import argparse
import gzip
import json
from pathlib import Path


def counts(n):
    """Geometric counts only. A remains distinguishable even at order one."""
    if type(n) is not int or n < 1:
        raise ValueError("order must be a positive integer")
    branches = 3 if n >= 3 else 1
    bits = 4 * n - 10 if n >= 3 else 0
    layouts = branches << bits if n > 1 else None
    choices = 8 * n - 4 if n > 1 else None
    reduced = 3 * (2 * n - 1) * 16 ** (n - 2) if n >= 3 else (2 if n == 1 else 12)
    if n > 1:
        assert reduced == layouts * choices
    return dict(
        order=n,
        pieces=2 * n * n + 1,
        patterns=branches if n > 1 else None,
        bits=bits if n > 1 else None,
        folded=layouts,
        key_choices=choices,
        reduced=reduced,
        raw=24 * reduced,
    )


def patterns(n, rows):
    """Yield fixed placements and pairs of alternative bundles as row masks.

    In the stored K1 frame, the three K arms have normals Z, X, Y and
    retain the low, high, high halves respectively. No search is used.
    """
    assert n >= 2
    core = 0
    index = {}
    for i, r in enumerate(rows):
        a, b, rot = r["axis"], tuple(r["b"]), tuple(r["rotation"])
        f = r["name"].split("-")[0]
        if f.startswith("K"):
            if rot == ((-1, -2, 3), (-3, -1, 2), (-2, -3, 1))[a] and (
                f == ("K1" if a == 0 else "K2")
            ):
                core |= 1 << i
        elif f.startswith("P"):
            # A signed face is (normal axis, retained unit layer).
            def face(local, layer):
                world = next(j for j in range(3) if abs(rot[j]) == local)
                return (world, layer ^ (rot[world] < 0))

            mid, side = (face(3, 0), None) if f == "P0" else (face(2, 1), face(3, 0))
            key = (a, b, int(f[1:]), mid, side)
            assert key not in index
            index[key] = 1 << i
    assert core.bit_count() == 3
    for lead in range(3 if n >= 3 else 1):
        fixed = core
        pairs = []
        for u in range(3):
            v, w = (u + 1) % 3, (u + 2) % 3
            for s in range(1 - n, n):
                if s == 0:
                    continue
                b = [0] * 3
                b[u] = s
                mid = (w, (1, 0, 0)[u])
                d = abs(s)
                t = 0
                if u == lead and d <= n - 2:
                    t = 1
                if u == (lead + 1) % 3 and d >= 2:
                    t = n - 1 - d
                if t == 0:
                    fixed |= index[v, tuple(b), 0, mid, None]
                    continue
                alternatives = []
                for side in range(2):
                    bundle = index[v, tuple(b), t, mid, (u, side)]
                    for j in range(1, t + 1):
                        for signed in (j, -j):
                            pos = b.copy()
                            pos[v] = signed
                            bundle |= index[w, tuple(pos), 0, (u, 1 - side), None]
                    alternatives.append(bundle)
                pairs.append(tuple(alternatives))
        yield fixed, pairs


def decode(mask, templates):
    """Recover the branch and binary choices, rejecting incomplete bundles."""
    for lead, (fixed, pairs) in enumerate(templates):
        if fixed & mask != fixed:
            continue
        reconstructed = fixed
        word = 0
        for j, (low, high) in enumerate(pairs):
            if high & mask == high:
                word |= 1 << j
                reconstructed |= high
            else:
                reconstructed |= low
        if reconstructed == mask:
            return lead, word
    raise ValueError("layout does not match the spoke construction")


def audit(n):
    """Check a bijection on all folded solutions. One byte per predicted code."""
    from solver.cover import Problem, BitSearch, bits

    stats = counts(n)
    p = Problem(n)
    templates = list(patterns(n, p.rows))
    assert len(templates) == stats["patterns"]
    assert all(len(pairs) == stats["bits"] for _, pairs in templates)
    seen = [bytearray(1 << len(pairs)) for _, pairs in templates]

    def mark(sol):
        assert len(sol) == stats["pieces"]
        mask = bits(sol)
        assert mask.bit_count() == len(sol)
        lead, word = decode(mask, templates)
        assert not seen[lead][word]
        seen[lead][word] = 1

    if n == 6:
        with gzip.open("datasets/basis6.csv.gz", "rb") as f:
            for line in f:
                mark(tuple(map(int, line.split(b","))))
    else:
        for sol in BitSearch(p).solutions():
            mark(sol)
    assert all(all(group) for group in seen)
    stats["verified_per_pattern"] = list(map(sum, seen))
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("orders", nargs="*", type=int, default=list(range(1, 8)))
    parser.add_argument(
        "--audit", action="store_true", help="check orders 2–6 against exact cover"
    )
    args = parser.parse_args()
    if args.audit:
        if not __debug__:
            raise RuntimeError("enable assertions to audit")
        data = [audit(n) for n in range(2, 7)]
        Path("results/family.json").write_text(json.dumps(data, indent=2) + "\n")
    else:
        data = [counts(n) for n in args.orders]
    for row in data:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
