"""Evaluate the closed form on every recorded placement tuple at n=5,6."""

import argparse
from collections import Counter
from itertools import islice, repeat
from hashlib import sha256
from pathlib import Path
import gzip
import json

from motion.distance import distance, witness
from motion.family import classify

DATA = Path("datasets")


def cuts(n, rows):
    # Determine the retained side geometrically using the first cut.
    # The stored frame is rotated through 180 degrees around z.
    found = {}
    for i, row in enumerate(rows):
        if not row["name"].startswith("P") or row["name"].startswith("P0"):
            continue
        v = row["axis"]
        u = (v-1) % 3
        b = row["b"]
        if not b[u] or sum(map(bool, b)) != 1:
            continue  # unused, off-axis placement candidates
        sign = 1 if u == 2 else -1
        values = {p[u] % 2 for p in row["cells"] if p[v] // 2 == n+1}
        if len(values) != 1:
            continue
        side, = values
        found[i] = u, sign*b[u], side ^ int(sign == -1)
    return found


def reference(n, path):
    if n == 6:
        yield from gzip.decompress((DATA / "physical6.bin.gz").read_bytes())
    else:
        with gzip.open(DATA / "verdicts5.csv.gz") as verdicts, path.open("rb") as source:
            for row, verdict in zip(source, verdicts, strict=True):
                digest, slide, _, relieved, _ = verdict.split(b",")
                assert digest.decode() == sha256(row).hexdigest()
                yield ord("S" if slide == b"proven" else "T" if relieved == b"proven" else "B")


def decode(n, flags, rest, kind):
    active = sorted(flags[j] for j in map(int, rest.split(b",")) if j in flags)
    assert len(active) == 4*n-10
    axis, = {u for u, a, _ in active if abs(a) == 1}
    lead = "xyz"[axis]
    word = sum(s << j for j, (_, _, s) in enumerate(active))
    pin = "outward" if kind == "turn" else "inward"
    return lead, word, pin


def placements(n):
    if n == 5:
        return (DATA / "n5.csv").open("rb")
    if (DATA / "n6.csv.gz").exists():
        return gzip.open(DATA / "n6.csv.gz")
    return Path(".build/order/n6.csv").open("rb")


def lookup(n, line_number, show_path=False):
    """Look up one geometric row. Verify the bar-to-placement bijection for a path."""
    if n not in (5, 6) or line_number < 1:
        raise ValueError("choose order 5 or 6 and a one-based row number")
    rows = json.loads((DATA / f"placements{n}.json").read_text())
    with placements(n) as f:
        line = next(islice(f, line_number-1, None), None)
    if line is None:
        raise ValueError("row number exceeds assembly count")
    key, rest = line.split(b",", 1)
    site, kind = classify(n, rows[int(key)])
    with gzip.open(DATA / f"distance{n}.bin.gz") as stream:
        stream.seek(line_number-1)
        value, = stream.read(1)
    info = dict(order=n, m=1, line=line_number, sha256=sha256(line).hexdigest(),
                site=site, moves=value or None)
    if kind == "blocked":
        assert value == 0
        return info
    lead, word, pin = decode(n, cuts(n, rows), rest, kind)
    args = n, 1, lead, word, site, pin
    assert value == distance(*args)
    info.update(lead=lead, word=word, pin=pin)
    if show_path:
        doc = witness(*args)
        # Undo the half-turn and the origin shift of the stored placement library.
        library = {frozenset((2*n+1-x, 2*n+1-y, z-2*n) for x,y,z in rows[j]["cells"]):j
                   for j in map(int, line.split(b","))}
        ids = {label: library[frozenset(body)] for label, body in doc["cells"].items()}
        assert sorted(ids.values()) == list(map(int, line.split(b",")))
        info.update(doc, placement_ids=ids)
    return info


def census(n, replay=False):
    rows = json.loads((DATA / f"placements{n}.json").read_text())
    flags = cuts(n, rows)
    keys = {j: classify(n, r) for j, r in enumerate(rows) if r["name"] == "A-6" and r["b"][r["axis"]-1]}
    # A compact replay carries the recorded distance
    # bytes, without the full project's earlier physical classification files.
    checks = repeat(None, 3*(2*n-1)*16**(n-2)) if replay else reference(n, DATA / "n5.csv")
    out = bytearray()
    seen = set()
    digest = sha256()
    pins = {k: Counter() for k in ("inward", "outward")}
    with placements(n) as f:
        for line, check in zip(f, checks, strict=True):
            digest.update(line)
            key, rest = line.split(b",", 1)
            site, kind = keys[int(key)]
            if check is not None:
                assert ord(dict(blocked="B", slide="S", turn="T")[kind]) == check
            if kind == "blocked":
                out.append(0)
                continue
            lead, word, pin = decode(n, flags, rest, kind)
            value = distance(n, 1, lead, word, site, pin)
            assert value and (lead, word, site, pin) not in seen
            seen.add((lead, word, site, pin))
            pins[pin][value] += 1
            out.append(value)
    assert len(seen) == 30 * 2**(4*n-10)
    assert len(out) == 3*(2*n-1)*16**(n-2)
    data = DATA / f"distance{n}.bin.gz"
    if replay:
        assert out == gzip.decompress((Path("recorded") / data.name).read_bytes())
    data.write_bytes(gzip.compress(bytes(out), mtime=0))
    assert gzip.decompress(data.read_bytes()) == out
    return dict(order=n, m=1, assembled=len(out), blocked=out.count(0),
                distances={k: dict(sorted(v.items())) for k, v in pins.items()},
                counts=dict(sorted(Counter(out).items())),
                placement_sha256=digest.hexdigest(), distance_sha256=sha256(out).hexdigest())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lookup", nargs=2, type=int, metavar=("ORDER", "LINE"))
    parser.add_argument("--witness", action="store_true")
    parser.add_argument("--replay", action="store_true",
                        help="compare regenerated rows with recorded distance bytes in anc/replay")
    args = parser.parse_args()
    if args.lookup:
        print(json.dumps(lookup(*args.lookup, args.witness), separators=(",", ":")))
        raise SystemExit
    if args.witness:
        parser.error("--witness requires --lookup ORDER LINE")
    report = [census(n, args.replay) for n in (5, 6)]
    data = json.dumps(report, indent=2)
    if args.replay:
        assert json.loads(data) == json.loads(Path("recorded/distance_census.json").read_text())
    Path("results").mkdir(exist_ok=True)
    Path("results/distance_census.json").write_text(data+"\n")
    print(data)
