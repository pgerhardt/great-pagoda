"""Optional cross-check of the constructed paths. Needs z3-solver. No solver code from the census."""

from collections import Counter
from functools import cache
from pathlib import Path
from itertools import product
import z3 as z
import small

N, M, D, X, Y, Z = z.Ints("order depth distance x y z")
P = (X, Y, Z)
AX = range(3)
LABELS = sorted(
    ["x", "y", "z"] + [a + s + t for a in "XYZ" for s in "+-" for t in ("", "k")]
)
ZERO = ((0, 0),) * 3


@cache
def contains(lead, key, name, delta):
    q = [p + c + d * D for p, (c, d) in zip(P, delta)]
    b = [p / 2 for p in q]  # Z3 integer division, rounded down
    h = [p % 2 for p in q]
    i = "xyz".index(name[0].lower())
    j, k = (i + 1) % 3, (i + 2) % 3
    depth = sum(z.Abs(t) for t in b)
    if len(name) == 1:
        central = z.Or(
            *(
                z.And(*(q[a] == cell[a] for a in AX))
                for cell, bar in small.CORE.items()
                if bar == name
            )
        )
        arm = z.And(b[j] == 0, b[k] == 0, b[i] != 0, z.Or(depth == N, h[k] == 0))
        return z.And(depth <= N, z.Or(central, arm))
    radius = b[i] if name[1] == "+" else -b[i]
    band = radius == N - 1 if len(name) == 3 else z.And(radius >= 1, radius < N - 1)
    axis = z.And(b[j] == 0, b[k] == 0, h[k] == 1)
    if name == key + "k":
        axis = z.And(axis, h[i] == int(name[1] == "-"))
    plane = z.And(b[j] != 0, b[k] == 0)
    off = z.And(
        b[j] != 0,
        b[k] != 0,
        z.Or(
            z.And(i == lead, z.Abs(b[j]) <= M), z.And(i == (lead + 1) % 3, radius > M)
        ),
    )
    return z.And(depth <= N, band, z.Or(axis, plane, off))


def refute(*formula):
    solver.push()
    solver.add(*formula)
    r = solver.check()
    if r != z.unsat:
        raise ValueError(solver.model() if r == z.sat else r)
    solver.pop()


def check_cover(lead, key):
    # The only holes are voxel (1,1,1) and the outer column in the key middle.
    i = "XYZ".index(key[0])
    high = 2 * N - 1 if key[1] == "+" else 2 - 2 * N
    void = z.Or(
        z.And(X == 1, Y == 1, Z == 1),
        z.And(P[i] == high, P[(i - 1) % 3] == 1, P[(i + 1) % 3] / 2 == 0),
    )
    target = z.And(sum(z.Abs(v / 2) for v in P) <= N, z.Not(void))
    volume = z.Sum([z.If(contains(lead, key, label, ZERO), 1, 0) for label in LABELS])
    refute(volume != z.If(target, 1, 0))


def parse(code, steps):
    key = code[1:]
    names = [x for x in LABELS if len(x) != 2] if code[0] == "s" else LABELS
    active = [set(names)]
    pos = {name: [0, 0, 0] for name in names}
    assert steps[0] == key[1] + key[0].lower() + format(
        1 << names.index(key + "k"), "04x"
    )
    for word in steps:
        assert len(word) == 6 and word[0] in "+-" and word[1] in "xyzXYZ"
        axis = "xyz".index(word[1].lower())
        sign = 1 if word[0] == "+" else -1
        mask = int(word[2:], 16)
        assert 0 < mask < 1 << len(names)
        move = {s for j, s in enumerate(names) if mask >> j & 1}
        parents = [s for s in active if move < s]
        assert len(parents) == 1
        parent = parents[0]
        ray = word[1].isupper()
        for a, b in product(sorted(move), sorted(parent - move)):
            delta = tuple((pos[a][j] - pos[b][j], sign if j == axis else 0) for j in AX)
            yield a, b, delta, ray
        if ray:
            active.remove(parent)
            active.extend([move, parent - move])
        else:
            for s in move:
                pos[s][axis] += sign
    assert len(active) == len(names)


def nine(key, steps):
    bars = small.build(2, 0, 0)
    for name, a, pin, parts in small.key_options(bars):
        if name == key + "k" and pin[(a - 1) % 3] % 2 == int(key[1] == "-"):
            bars[name] = parts[0]
            break
    else:
        raise ValueError(key)
    for i, j, delta, ray in parse("s" + key, steps):
        for p, q in product(bars[i], bars[j]):
            diff = [q[t] - p[t] - delta[t][0] for t in AX]
            axis = next(t for t in AX if delta[t][1])
            if all(diff[t] == 0 for t in AX if t != axis):
                d = diff[axis] * delta[axis][1]
                assert d != 1 and not (ray and d > 0)


def main():
    if not __debug__:
        raise RuntimeError("enable Python assertions")
    global solver
    solver = z.SolverFor("QF_LIA")
    solver.add(N >= 3, M >= 1, M <= N - 2, D >= 1)
    small.main()
    data = Path(__file__).with_name("paths.txt").read_text().splitlines()
    paths = {line.split()[0]: line.split()[1:] for line in data}
    assert len(data) == 20 and set(paths) == {
        i + k for i in "sxyz" for k in small.SITES
    }
    tests = Counter()
    for code, steps in paths.items():
        if code[0] == "s":
            nine(code[1:], steps)
            continue
        lead = "xyz".index(code[0])
        key = code[1:]
        check_cover(lead, key)
        for i, j, delta, ray in parse(code, steps):
            relevant = key if key + "k" in (i, j) else ""
            tests[lead, relevant, i, j, delta, ray] += 1
    assert sum(len(v) for k, v in paths.items() if k[0] != "s") == 486
    assert sum(tests.values()) == 4695 and len(tests) == 2103
    for lead, site, i, j, delta, ray in tests:
        refute(
            D >= 1 if ray else D == 1,
            contains(lead, site, i, ZERO),
            contains(lead, site, j, delta),
        )
    print(
        "Checked all 20 words,",
        sum(tests.values()),
        "symbolic pairs,",
        len(tests),
        "unique. All 1 <= m <= n-2. Z3",
        z.get_version_string(),
    )


if __name__ == "__main__":
    main()
