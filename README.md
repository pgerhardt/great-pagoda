# The Great Pagoda burr

**[Read the paper (PDF)](https://github.com/pgerhardt/great-pagoda/releases/download/v1.0.0/great-pagoda-1.0.0.pdf)** · [Shortest paths (PDF)](paper/distance.pdf) · [LaTeX](paper/arxiv/main.tex) · [Reproduce the results](paper/arxiv/anc/README.txt) · [Release 1.0.0](https://github.com/pgerhardt/great-pagoda/releases/tag/v1.0.0)

In each layout of the 51-bar Great Pagoda, the key fits in 18 places. If you’d like to take the puzzle apart again, only five will do.

![The Great Pagoda with 3, 9, 19, 33 and 51 bars. Below each puzzle are the same bars, grouped by direction.](paper/arxiv/fig/progression.png)

*Counting assemblies and release sites in the Great Pagoda burr* is a research preprint by [Paul Michael Gerhardt](https://pmg.dev) about the wooden puzzle also known as the Japanese Crystal. It describes which sets of bars fit the puzzle, which assemblies come apart, and how many moves each takes.

## How many come apart?

Replace the key with an ordinary short bar and the documented set of 51 bars gives **3,072 layouts**. Put the key back in any of 18 places, with the pin in either of two positions, and we get **110,592 assemblies** up to rotation.

At each of the five release sites, the inward pin allows slides alone. The outward pin needs room for a quarter-turn first. The table uses the paper’s model with 0.09 voxel removed from each lateral face of the key caps.

| Bars | Geometric assemblies | Slides alone | Require a turn | Total that come apart |
|---:|---:|---:|---:|---:|
| 51 | 110,592 | 15,360 | 15,360 | 30,720 |
| 73 | 2,162,688 | 245,760 | 245,760 | 491,520 |

Groups may slide along the coordinate axes. Only the key may turn. Other pivots, fractional slides and the fit of a particular wooden puzzle fall outside the model. Section 15 discusses the [differences from historical solution counts](paper/arxiv/anc/replay/benchmarks/DISCREPANCIES.md).

Two independent searches agree on every placement. The count of 110,592 was known to the author before the searches. Section 2 describes the earlier record in a comment in [Ishino’s HTML](https://puzzlewillbeplayed.com/GreatPagoda/).

## Check two paths from the same start

Appendix A takes 69 moves to separate one 51-bar assembly. Appendix B takes **52**, the minimum for this start by Theorem 4. Both paths need 50 separations. Moving several groups together reduces the number of slides from 19 to two.

Run these commands from the repository root on Linux using Python 3.12. They require only the standard library.

```sh
cd paper/arxiv/anc
python3 -S witness.py example51.json
cd replay
python3 -S -m motion.distance 5 1 x 173 Y- --witness | python3 -S ../witness.py /dev/stdin
```

The checker reports 51 bars and 50 separations both times. For a pair of starts where one reversed cut changes the answer, see Figure 12 in [Section 14](paper/distance.pdf).

## Reproduce the paper

- [Verification guide](paper/arxiv/anc/README.txt) covers the proof certificates, the exceptional notch pair, and both full enumerations. The full runs use OR-Tools and require about 5 GiB of free disk space.
- [Recorded results](paper/arxiv/anc/replay/recorded) include partition manifests, distance data for both puzzles and checksums of the sorted placement streams.
- [Source archive](https://github.com/pgerhardt/great-pagoda/releases/download/v1.0.0/great-pagoda-source-1.0.0.zip) contains the article, figures and verification programs. The [release checksums](https://github.com/pgerhardt/great-pagoda/releases/download/v1.0.0/SHA256SUMS) cover both PDFs and the archive.

To typeset the paper from a fresh clone, run the following with pdfLaTeX and the packages listed in [the source](paper/arxiv/main.tex). The release used TeX Live 2025 and pdfTeX 1.40.28.

```sh
cd paper/arxiv
export SOURCE_DATE_EPOCH=1798156800 FORCE_SOURCE_DATE=1 TZ=UTC
for pass in 1 2 3
do
  pdflatex -no-shell-escape -halt-on-error main.tex || exit 1
done
```

## Citation

Paul Michael Gerhardt. *Counting assemblies and release sites in the Great Pagoda burr*. Preprint, December 25, 2026. [Version 1.0.0](https://github.com/pgerhardt/great-pagoda/releases/tag/v1.0.0).
