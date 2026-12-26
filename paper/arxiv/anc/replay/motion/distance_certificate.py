"""Check the four extra optimal paths by exact affine interval comparisons.

The 20 base rows are verified by Appendix B. For each new row the only
parameter is t=n-n0 >= 0. Endpoint (a,b) means a+b*t. Boxes are supersets.
"""
from collections import Counter
from functools import cache
from itertools import product
import json

from motion.distance import SPECIAL, short, words


def inc(p, d):
    return p[0]+d, p[1]


def span(a, b, sign="+"):
    if isinstance(a, int):
        a = a, 0
    if isinstance(b, int):
        b = b, 0
    if sign == "+":
        return a, b
    return (1-b[0], -b[1]), (1-a[0], -a[1])


def separated(a, b):
    return a[0] < b[0] and a[1] <= b[1]


@cache
def boxes(code, letter):
    # XYZ ordering. Special X+ has n>=4, m=n-3. The other three
    # cases have n>=3, m=n-2 and only the leading family off the planes.
    special = code == "pair"
    lead = "y" if special else code[0]
    site = "X+" if special else code[1:]
    N = (8 if special else 6, 2)  # 2n
    R = inc(N, -2)
    A = inc(N, -3)  # 2(n-2)+1
    M = inc(N, -5)  # 2(n-3)+1
    U, L, H = span(0, 1), span(0, 0), span(1, 1)
    ans = []
    if letter in "MNPQ":
        assert special
        side = "+" if letter in "MP" else "-"
        if letter in "MN":
            # Uncut middle, inner half on cut arms and solid tips.
            ans.append((H, span(2, 3, side), U))
            for s in "+-":
                ans.append((U, span(2, 2, side), span(2, M, s)))
                ans.append((U, span(2, 3, side), span(inc(N, -4), inc(N, -1), s)))
        else:
            for s in "+-":
                ans.append((U, span(3, 3, side), span(2, M, s)))
                for sign in "+-":
                    ans.append((span(2, A, sign), span(2, 3, side), span(2, M, s)))
        return ans

    name = short.LABELS[letter]
    u = "xyz".index(name[0].lower())

    def put(a, b, c):
        box = a, b, c
        ans.append(box[-u:] + box[:-u])

    if len(name) == 1:
        for q in short.CORE[name]:
            ans.append(tuple(span(int(h), int(h)) for h in q))
        for s in "+-":
            put(span(2, inc(N, -1), s), U, L)
            put(span(N, inc(N, 1), s), U, U)
        return ans

    outer = len(name) == 3
    sign = name[1]
    radial = (span(R, inc(N, -1), sign) if outer else
              span(4 if special and u == 1 else 2, A, sign))
    put(span(R, R, sign) if name == site+"k" else radial, U, H)
    for s in "+-":
        put(radial, span(2, 3 if outer else inc(N, -1), s), U)
        if not outer:
            for w in "+-":
                if name[0].lower() == lead:
                    put(radial, span(2, M if special else A, s), span(2, A, w))
                if special and u == 2:
                    # z owns only the two radial levels |b_z|=n-2.
                    put(span(inc(N, -4), A, sign), span(2, 3, s), span(2, 3, w))
    return ans


def certify(code, outward):
    special = code == "pair"
    source = {"xY-": "zY-", "yX+": "xX+", "zY+": "yY+"}
    row = SPECIAL if special else words()[source[code]]
    steps = short.opening("yX+" if special else code, row, outward)
    labels = set(short.LABELS) | (set("MNPQ") if special else set())
    parts = [labels]
    offsets = {g: [0, 0, 0] for g in labels}
    counts = Counter()
    for token in steps:
        sign, axis, *group = token
        assert sign in "+-" and axis in "xyzXYZ"
        moving = set(group)
        assert moving and len(group) == len(moving)
        parent, = [p for p in parts if moving < p]
        h = 1 if sign == "+" else -1
        d = "xyz".index(axis.lower())
        split = axis.isupper()
        for a, b in product(sorted(moving), sorted(parent - moving)):
            counts["group_pairs"] += 1
            for left, right in product(boxes(code, a), boxes(code, b)):
                counts["box_pairs"] += 1
                for j, ((lo, hi), (low, high)) in enumerate(zip(left, right)):
                    step = h * (j == d)
                    shift = offsets[a][j] + step - offsets[b][j]
                    if (not split or step <= 0) and separated(inc(hi, shift), low):
                        break
                    if (not split or step >= 0) and separated(high, inc(lo, shift)):
                        break
                else:
                    raise AssertionError((code, token, a, b, left, right, offsets[a], offsets[b]))
        if split:
            parts.remove(parent)
            parts.extend((moving, parent - moving))
        else:
            for a in moving:
                offsets[a][d] += h
            counts["adjustments"] += 1
    assert all(len(p) == 1 for p in parts)
    assert counts["adjustments"] == (1 if code == "xY-" else 2) + outward
    return dict(counts)


def check():
    return dict(appendix_B=short.check(), extra={
        pin: {code: certify(code, outward) for code in ("xY-", "yX+", "zY+", "pair")}
        for outward, pin in enumerate(["inward", "outward"])
    })


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    print(json.dumps(check(), indent=2))
