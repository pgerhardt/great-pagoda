"""Generate the disassembly words of Section 9 using only the standard library."""

ORDER = "X+ X+k X- X-k Y+ Y+k Y- Y-k Z+ Z+k Z- Z-k x y z".split()
SITES = "X+ X- Y+ Y- Z+".split()


def following(a):
    return dict(X="Y", Y="Z", Z="X")[a]


def encode(large, sign, axis, *group, split=False):
    labels = ORDER if large else [s for s in ORDER if len(s) != 2]
    assert group and len(set(group)) == len(group)
    mask = sum(1 << labels.index(g) for g in group)
    return sign + (axis if split else axis.lower()) + f"{mask:04x}"


def outer(large, site):
    """Remove three outer pairs and undo the temporary shifts after each pair."""
    u, sign = site
    for stage in range(3):
        v = following(u)
        shift = []
        if stage == 0:
            shift.append(u + sign + "k")
        if large:
            shift.append(u + sign)
        if sign == "-":
            shift.append(v.lower())
        for g in shift:
            yield encode(large, sign, u, g)
        if sign == "+":
            yield encode(large, "+", u, v + "+k", v + "-k")
        for t in "+-":
            yield encode(large, t, v, v + t + "k", split=True)
        for g in reversed(shift):
            yield encode(large, "-" if sign == "+" else "+", u, g)
        u, sign = v, "+"


def finish(lead):
    """Separate the stacks, if present, then separate the three core bars."""
    large = lead != "s"
    if large:
        a = lead.upper()
        b = following(a)
        c = following(b)
        for i, j in [(a, b), (c, a)]:
            yield encode(True, "+", i, i + "+")
            yield encode(True, "+", i, j + "+", j + "-")
            for t in "+-":
                yield encode(True, t, j, j + t, split=True)
            yield encode(True, "-", i, i + "+")
        for t in "+-":
            yield encode(True, "+", b, c + t, split=True)
    yield encode(large, "-", "X", "y")
    yield encode(large, "-", "Y", "z", split=True)
    yield encode(large, "+", "Z", "y", split=True)


def fragments():
    return {
        **{
            size + site: list(outer(size == "p", site))
            for size in "sp"
            for site in SITES
        },
        **{"f" + lead: list(finish(lead)) for lead in "sxyz"},
    }


def words():
    parts = fragments()
    return {
        lead + site: parts[("s" if lead == "s" else "p") + site] + parts["f" + lead]
        for lead in "sxyz"
        for site in SITES
    }


def printed():
    lines = []
    for label, steps in fragments().items():
        for i in range(0, len(steps), 9):
            lines.append(f"{label if not i else '':<4} " + " ".join(steps[i : i + 9]))
    return "\n".join(lines)


def parse_printed(text):
    """Reassemble all 20 words from the actual text extracted from the PDF."""
    parts = {}
    for token in text.split():
        if len(token) < 6:
            assert token not in parts
            parts[token] = []
            current = token
        else:
            assert len(token) == 6
            parts[current].append(token)
    assert set(parts) == set(fragments())
    answer = []
    for axis in "sxyz":
        for site in SITES:
            answer.extend(
                [
                    axis + site,
                    *parts[("s" if axis == "s" else "p") + site],
                    *parts["f" + axis],
                ]
            )
    return answer


if __name__ == "__main__":
    for code, steps in words().items():
        print(code, *steps)
