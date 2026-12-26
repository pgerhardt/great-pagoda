"""Independent replay of swept slides and round-key turns. Coordinates in voxels."""

from math import hypot


def indices(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def shifted(c, a, u):
    d = list(c)
    d[a] += u
    return tuple(d)


def tip(p):
    a = p["axis"]
    lo = min(x[a] for x in p["cells"])
    return next(x for x in p["cells"] if x[a] == lo + 2)


def turn(p, sense):
    a = p["axis"]
    b, c = (a + 1) % 3, (a + 2) % 3
    v = tip(p)

    def spin(x):
        y = list(x)
        y[b] = v[b] - sense * (x[c] - v[c])
        y[c] = v[c] + sense * (x[b] - v[b])
        return tuple(y)

    return [spin(x) for x in p["cells"]]


def check_turn(p, others, sense, inset):
    """Sufficient separating plane for every angle, not sample-based.
    Inset on the four longitudinal cap faces, shaft unchanged.
    """
    assert p["name"] == "A-6" and sense in (-1, 1) and 0 <= inset < 0.5
    a = p["axis"]
    v = tip(p)
    cs = p["cells"]
    # Cap axial slabs are invariant. The eccentric circular shaft is invariant.
    slabs = {x[a] for x in cs} - {v[a], v[a] + 1}
    obs = [x for s in others for x in s if x[a] in slabs]
    if not obs:
        return True
    for b in range(3):
        if a == b:
            continue
        c = 3 - a - b
        for sign in (-1, 1):
            # Signed radial coordinate increasing outwards, pivot at 0.
            wall = max(sign * (x[b] - v[b]) + 0.5 for x in obs)
            low = min(sign * (x[b] - v[b]) - 0.5 + inset for x in cs if x[a] in slabs)
            spin = sense * (1 if b == (a + 2) % 3 else -1)
            slope = min(
                sign * spin * (x[c] - v[c]) - 0.5 + inset for x in cs if x[a] in slabs
            )
            # Min over [0,pi/2] of low*cos + slope*sin.
            bound = -hypot(low, slope) if max(low, slope) < 0 else min(low, slope)
            if bound > wall + 1e-10:
                return True
    return False


def replay(rows, steps, spin=0, inset=0):
    ps = [set(map(tuple, row["cells"])) for row in rows]
    assert len(set.union(*ps)) == sum(map(len, ps))
    if spin:
        assert check_turn(rows[0], ps[1:], spin, inset)
        ps[0] = set(turn(rows[0], spin))
        assert len(set.union(*ps)) == sum(map(len, ps))
    groups = {(1 << len(ps)) - 1}
    for active, moving, d, unit in steps:
        assert active in groups and 0 < moving < active and moving & active == moving
        assert 0 <= d < 6 and unit in (0, 1)
        a = d // 2
        sign = 1 - 2 * (d % 2)
        rest = active ^ moving
        static = set().union(*(ps[i] for i in indices(rest)))
        if unit:
            for i in indices(moving):
                ps[i] = {shifted(x, a, sign) for x in ps[i]}
                assert not ps[i] & static
        else:
            # Infinite sweep. In the same projected lane there must be no
            # stationary cell ahead of a moving cell.
            far = {}
            for x in static:
                k = x[:a] + x[a + 1 :]
                far[k] = max(far.get(k, -100000), sign * x[a])
            for i in indices(moving):
                assert all(
                    sign * x[a] > far.get(x[:a] + x[a + 1 :], -100000) for x in ps[i]
                )
            groups.remove(active)
            groups.update((moving, rest))
    assert all(m.bit_count() == 1 for m in groups)
    return True
