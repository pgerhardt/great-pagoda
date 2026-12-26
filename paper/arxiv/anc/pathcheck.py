"""Independent replay using cvc5==1.5.0. The only input is Appendix A.

Two symbolic blocks and two triples of bits describe a pair of original
voxels. Check their world coordinates directly, without division, remainder,
query deduplication, the first checker's parser or its construction routines.
"""

from itertools import product
from pathlib import Path

from cvc5.pythonic import And, Or, If, Ints, SolverFor, Sum, unsat

n, m, d = Ints("n m distance")
axes = range(3)
names = "X+ X+k X- X-k Y+ Y+k Y- Y-k Z+ Z+k Z- Z-k x y z".split()
cores = ("000 010 110", "001 011", "100 101")


def point(solver, variables, key, lead):
    b, h = variables[:3], variables[3:]
    for t in h:
        solver.add(t >= 0, t <= 1)
    length = [If(x < 0, -x, x) for x in b]
    solver.add(sum(length) <= n)
    q = [2 * x + y for x, y in zip(b, h)]
    regions = {}
    for u in axes:
        v, w = (u + 1) % 3, (u + 2) % 3
        # The center is a separate seven-cell pattern. Only axis blocks
        # can also belong to a core bar away from the origin.
        center = Or(
            *[And(*[q[i] == int(cell[i]) for i in axes]) for cell in cores[u].split()]
        )
        radial = And(b[v] == 0, b[w] == 0)
        regions["xyz"[u]] = Or(
            center, And(radial, b[u] != 0, Or(length[u] == n, h[w] == 0))
        )
        # Use the two signed cut-depth formulas. A spoke owns its plane
        # together with the crossings rooted in its notches.
        limit = n - 1 - length[u]
        depth = 0
        if u == lead:
            depth = If(m < limit, m, limit)
        if lead >= 0 and u == (lead + 1) % 3:
            depth = If(length[u] <= m, 0, limit)
        arms = And(b[v] != 0, Or(b[w] == 0, length[v] <= depth))
        middle = And(radial, h[w] == 1)
        for sign in "+-":
            label = "XYZ"[u] + sign
            r = b[u] if sign == "+" else -b[u]
            regions[label] = And(r >= 1, r <= n - 2, Or(middle, arms))
            pin = And(middle, h[u] == int(sign == "-")) if label == key else middle
            regions[label + "k"] = And(r == n - 1, Or(pin, arms))
    assert set(regions) == set(names)
    # Vacancies in an inward start. Check directly in voxel coordinates.
    u = "XYZ".index(key[0])
    v, w = (u + 1) % 3, (u + 2) % 3
    empty = Or(
        And(q[0] == 1, q[1] == 1, q[2] == 1),
        And(
            q[u] == (2 * n - 1 if key[1] == "+" else 2 - 2 * n),
            q[v] >= 0,
            q[v] <= 1,
            q[w] == 1,
        ),
    )
    return q, regions, empty


def exclude(solver, *constraints):
    solver.push()
    solver.add(*constraints)
    answer = solver.check()
    if answer != unsat:
        raise ValueError(
            answer, solver.model() if str(answer) == "sat" else "undecided"
        )
    solver.pop()


def check(code, moves):
    lead = "xyz".find(code[0])
    key = code[1:]
    solver = SolverFor("QF_LIA")
    if lead < 0:
        solver.add(n == 2, m == 0)
        labels = [s for s in names if len(s) != 2]
    else:
        solver.add(n >= 3, 1 <= m, m + 2 <= n)
        labels = names
    solver.add(d >= 1)
    q, A, hole = point(solver, Ints("a b c i j k"), key, lead)
    r, B, _ = point(solver, Ints("x y z l o p"), key, lead)
    # Also check that each named group can occur. An empty group would
    # otherwise trivially pass every separation check.
    for name in labels:
        solver.push()
        solver.add(A[name])
        assert str(solver.check()) == "sat"
        solver.pop()
    exclude(solver, Sum([If(test, 1, 0) for test in A.values()]) != If(hole, 0, 1))
    parts = [(1 << len(labels)) - 1]
    translation = [[0] * 3 for _ in labels]
    pairs = 0
    for index, move in enumerate(moves):
        axis = "xyz".index(move[1].lower())
        direction = {"+": 1, "-": -1}[move[0]]
        split = move[1].isupper()
        mask = int(move[2:], 16)
        if index == 0:
            assert not split and mask == 1 << labels.index(key + "k")
            assert move[:2] == key[1] + key[0].lower()
        assert len(move) == 6 and mask > 0
        (parent,) = [value for value in parts if mask & value == mask]
        assert parent != mask
        rest = parent ^ mask
        for i, j in product(range(len(labels)), repeat=2):
            if mask >> i & 1 and rest >> j & 1:
                same = []
                for k in axes:
                    step = direction * d if k == axis else 0
                    same.append(
                        q[k] + translation[i][k] + step == r[k] + translation[j][k]
                    )
                exclude(
                    solver,
                    A[labels[i]],
                    B[labels[j]],
                    d >= 1 if split else d == 1,
                    *same
                )
                pairs += 1
        if split:
            parts.remove(parent)
            parts.extend([mask, rest])
        else:
            for i in range(len(labels)):
                if mask >> i & 1:
                    translation[i][axis] += direction
    assert sorted(parts) == [1 << i for i in range(len(labels))]
    return pairs


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    pending = {a + b for a in "sxyz" for b in ("X+", "X-", "Y+", "Y-", "Z+")}
    totals = [0, 0]
    for row in Path(__file__).with_name("paths.txt").read_text().splitlines():
        code, *moves = row.split()
        pending.remove(code)
        pairs = check(code, moves)
        totals[int(code[0] != "s")] += pairs
        print(code, len(moves), "moves,", pairs, "pairs", flush=True)
    assert not pending and totals == [410, 4695]
    print("cvc5 verified all 20 paths, group pairs:", totals)
