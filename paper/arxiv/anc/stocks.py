"""Recover every realizable ordinary inventory from unrestricted voxel exact cover.

No type quotas, length frequencies or spoke rules enter the search. Count
completions by the histogram of (length index, depth) of their chosen rows.
"""

from collections import Counter
from functools import cache

from count import matrix, ones


def recover(n):
    kinds = [(k, t) for k in range(1, n) for t in range(k)]
    types, _, columns, hit, ban = matrix(n, kinds)

    @cache
    def ways(unfilled, live):
        if not unfilled:
            return {(0,) * len(kinds): 1}
        best = None
        for c in ones(unfilled):
            choices = columns[c] & live
            if not choices:
                return {}
            if best is None or choices.bit_count() < best.bit_count():
                best = choices
        answer = Counter()
        for row in ones(best):
            for stock, weight in ways(unfilled & ~hit[row], live & ~ban[row]).items():
                copy = list(stock)
                copy[types[row]] += 1
                answer[tuple(copy)] += weight
        return answer

    census = ways((1 << len(columns)) - 1, (1 << len(types)) - 1)
    ways.cache_clear()
    return kinds, census


def check(n):
    kinds, actual = recover(n)
    predicted = {}
    for m in range(1, n - 1):
        counts = Counter()
        for d in range(1, n):
            k = n - d
            counts[k, min(m, k - 1)] += 2
            counts[k, k - 1 if d > m else 0] += 2
            counts[k, 0] += 4 * d - 2
        key = tuple(counts[t] for t in kinds)
        assert key not in predicted
        predicted[key] = 3 << (4 * n - 8 - 2 * m)
    assert actual == predicted, (n, actual, predicted)
    print(
        n, len(actual), [actual[k] for k in predicted], sum(actual.values()), flush=True
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    for order in range(3, 8):
        check(order)
