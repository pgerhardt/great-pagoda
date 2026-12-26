"""Individual Great Pagoda distances and shortest paths in the manuscript frame.

Run from the project root with python3 -S -m motion.distance --help.
See Section 14 of the article for the proof. No third-party packages are needed.
"""

import argparse
from fractions import Fraction
from functools import cache
import json
from pathlib import Path
import sys

# The paper's programs also run from an unpacked standalone supplement.
ANC = Path(__file__).resolve().parents[1] / "paper/arxiv/anc"
if not ANC.is_dir():  # Ancillary archive has anc/replay/motion/ here.
    ANC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ANC))
import short
from short_replay import example
from witness import inventory, verify

SITES = ("X-", "Y-", "X+", "Y+", "Z+")
# At m=n-3 use M,N for the y spokes at +1,-1 and P,Q for the sets
# of crossings cut into those spokes. E,G start at radius two instead.
SPECIAL = (
    "+xABEFGH +YEF -YGH +YP -YQ -yNz +ZCDIJ +XCD +ZA -ZKL "
    "+ZB +XN +XM +Xz +Zy -XD +ZJ -ZL +YF -YH"
).split()


def check_layout(n, m, lead, word):
    if type(n) is not int or type(m) is not int or type(word) is not int:
        raise ValueError("n, m and word must be integers")
    if n == 2 and (m, lead, word) == (0, "s", 0):
        return
    if not (n >= 3 and 1 <= m <= n-2 and lead in ("x", "y", "z")
            and word >= 0 and word.bit_length() <= 4*n - 8 - 2*m):
        raise ValueError("invalid layout parameters")


def shortcut(n, m, lead, word):
    # With y leading the signed y levels are read from -(n-2) to +(n-2),
    # omitting zero. At -1 keep h_y=1, at +1 keep h_y=0.
    return lead == "y" and n-m == 3 and (word >> (n-3)) & 3 == 1


def adjustments(n, m, lead, word, site):
    """Finite inward cases. Pin and clearance are handled by distance()."""
    check_layout(n, m, lead, word)
    r = n-2-m
    if site == "X-":
        return 1
    if site == "Y-":
        return 1 + int(lead == "y" or (lead == "x" and r > 0))
    if site == "X+":
        return 2 + int(lead == "y" and r > 0 and not shortcut(n, m, lead, word))
    if site == "Y+":
        return 2 + int(lead == "x" or (lead == "z" and r > 0))
    if site == "Z+":
        return 2
    if site in ("Z-", "cross"):
        return None
    raise ValueError("unknown key site")


def can_turn(inset):
    e = Fraction(str(inset))
    if not 0 <= e <= Fraction(9, 100):
        raise ValueError("cap inset must be in [0,0.09]")
    return (3-2*e)**2 + (1-2*e)**2 <= 9


def distance(n, m, lead, word, site, pin="inward", inset="0.09"):
    """Return the shortest distance or None for a blocked start.

    Order one has no m, layout or two-column choice. For it use
    (1, 0, 's', 0, 'core-y' or 'core-z') with the default pin argument.
    """
    clears = can_turn(inset)
    if n == 1 and (m, lead, word, pin) == (0, "s", 0, "inward") and site in ("core-y", "core-z"):
        return 3
    if pin not in ("inward", "outward"):
        raise ValueError("invalid pin")
    if site == "cross" and n < 3:
        raise ValueError("no crossings at this order")
    a = adjustments(n, m, lead, word, site)
    if a is None or (pin == "outward" and not clears):
        return None
    return 2*n*n + a + int(pin == "outward")


@cache
def words():
    return short.read()


def template(n, m, lead, word, site):
    if site == "X+" and shortcut(n, m, lead, word):
        return SPECIAL
    code = lead + site
    if n >= 3 and m == n-2:
        # All off-plane blocks have one owner family. A cyclic predecessor
        # with virtual depth zero supplies a shorter path for these rows.
        code = {"xY-": "zY-", "yX+": "xX+", "zY+": "yY+"}.get(code, code)
    return words()[code]


def special_example(n, word, outward):
    """Expand the extra two-slide row. The sign of a cut locates each crossing."""
    doc = dict(order=n, m=n-3, lead="y", word=word, site="X+",
               pin="outward" if outward else "inward")
    cells, groups = {}, {}
    for p, label in inventory(doc).items():
        cells.setdefault(label, []).append(p)
    inverse = {g: c for c, g in short.LABELS.items()}
    for label in sorted(cells):
        if label in ("x", "y", "z"):
            c = label
        else:
            stem, _, cut = label.partition("/")
            radius = abs(int(stem[1:]))
            if stem[0] == "Y" and radius == 1:
                c = ("PQ" if cut else "MN")[stem[1] == "-"]
            else:
                c = inverse[stem[:2] + ("k" if radius == n-1 else "")]
        groups.setdefault(c, []).append(label)
    steps = []
    for j, token in enumerate(short.opening("yX+", SPECIAL, outward)):
        bars = [label for c in token[2:] for label in groups[c]]
        if outward and j == 0:
            steps.append(dict(bars=bars, axis="y", degrees=-90))
        else:
            steps.append(dict(direction=token[:2].lower(), bars=bars, split=token[1].isupper()))
    # Isolated stacks. Extract their layers from the outside inward.
    for c in "ACEGIK":
        bundle = groups[c]
        levels = sorted({label.split("/")[0] for label in bundle},
                        key=lambda s: -abs(int(s[1:])))
        for j, stem in enumerate(levels):
            layer = [s for s in bundle if s.split("/")[0] == stem]
            axis = stem[0].lower()
            if j+1 < len(levels):
                steps.append(dict(direction=stem[1]+axis, bars=layer, split=True))
            u = "xyz".index(axis)
            for s in layer:
                if "/" in s:
                    h, = {p[u] % 2 for p in cells[s] if p[(u+2) % 3] in (0, 1)}
                    steps.append(dict(direction="-+"[h]+axis, bars=[s], split=True))
    for c in "PQ":
        # Each of these crossings runs along x, at a distinct z level.
        for s in groups[c][:-1]:
            steps.append(dict(direction="+x", bars=[s], split=True))
    doc.update(cells=cells, steps=steps)
    return doc


def witness(n, m, lead, word, site, pin="inward", inset="0.09"):
    d = distance(n, m, lead, word, site, pin, inset)
    if d is None or n < 2:
        raise ValueError("bar-level path generation requires an assemblable start at n>=2")
    row = template(n, m, lead, word, site)
    outward = pin == "outward"
    if row is SPECIAL:
        doc = special_example(n, word, outward)
    else:
        doc = example(n, m, lead, word, site, outward, {lead+site: row})
    if outward:
        e = Fraction(str(inset))
        doc["inset"] = [e.numerator, e.denominator]
    if verify(doc)["moves"] != d:
        raise ArithmeticError("path length differs from the distance")
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("n", type=int)
    parser.add_argument("m", type=int)
    parser.add_argument("lead", choices=list("sxyz"))
    parser.add_argument("word", type=int)
    parser.add_argument("site", choices=[*SITES, "Z-", "cross", "core-y", "core-z"])
    parser.add_argument("--pin", choices=["inward", "outward"], default="inward")
    parser.add_argument("--inset", default="0.09")
    parser.add_argument("--witness", action="store_true")
    a = parser.parse_args()
    params = (a.n, a.m, a.lead, a.word, a.site, a.pin, a.inset)
    result = witness(*params) if a.witness else {"moves": distance(*params)}
    print(json.dumps(result, separators=(",", ":")))
