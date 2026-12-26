Counting assemblies and release sites in the Great Pagoda burr
Paul Michael Gerhardt
Version 1.0.0

This supplement contains the short checks and both complete geometric search
programs. Work in a fresh extraction. Commands below assume Linux, CPython
3.12 (tested with 3.12.16), normal assertions and the anc/ working directory.
The paper compiles independently of this directory. No GPU is used.

1. Checking the construction with standard Python

The article proves both the existence of the paths and the obstructions
by hand. No solver, proof trace or finite search is a premise of Theorem 2.
All commands in this section run without third-party packages.

    python3 -S construct.py | diff - paths.txt
    python3 -S replay_paths.py --through 9
    python3 -S witness.py example51.json

construct.py generates the moves of Section 9 directly. In Appendix A a
prefix s or p specifies the outer steps at order two or at larger orders,
respectively. The suffix fs, fx, fy or fz specifies the remaining steps.
The file paths.txt expands these fragments to the 20 complete group paths.
For example xY- joins pY- to fx. A lowercase direction is a unit slide.
An uppercase direction is a separation. The mask convention is in Appendix A.

replay_paths.py builds individual bars with strings.py. It reads paths.txt,
expands the group moves and separates every stack, layer and crossing.
The default check runs through order six. The command through order nine
tests 845 inward starts, 102888 moves and 87400 separations. It tries all
five sites, all leading axes and every m, with the orientation word either
all zeros or all ones. These are sample layouts at each order. The proof
of independence from the orientation bits is in Sections 8 and 9.

For a separate check copy just witness.py and example51.json to an empty
directory and run the third command. Expect 51 bars, 69 moves and 50 splits.
The checker reconstructs ownership one voxel at a time from the stock,
axis and orientation bits, without importing any other file here. It rejects
duplicates, wrong assignments, blocked moves and incomplete paths. In each
lane the rearmost moving voxel must be ahead of every stationary voxel
for a separation. This covers the whole ray. Section 9 explains the
continuous sweep between consecutive integer positions.

To generate and check another witness, use

    python3 -S replay_paths.py --example 5 1 x 173 Y- > trial.json
    python3 -S witness.py trial.json

Arguments are order n, cut depth m, leading axis x/y/z, orientation word
as a decimal integer and key site X+, X-, Y+, Y- or Z+. For n>=3 use
1<=m<=n-2 and 0<=word<2**(4*n-8-2*m). At n=2 use 2 0 s 0 and a site.
Read the bits from least to most significant at positive-depth spokes,
in axis order x,y,z and increasing signed radial coordinate. The bit
specifies the retained half of both arms. Labels x,y,z denote core bars.
X+2 is the spoke at x=2. X+2/-1 denotes its crossing at y=-1.
The key takes the label of the replaced spoke. Each item in cells lists
the lower corners of its initial unit cubes in manuscript coordinates.
Each entry in steps selects a nonempty proper subset of one current part.
Translate by one voxel in direction unless split is true. On a split,
continue separately in each part's frame, retaining its current coordinates.
These Appendix A certificates start at the inward pin. For the other pin substitute
the analytic turn of Sections 7 and 8, subject to the exact cap clearance.

Extremal distances in Section 13 and Appendix B

    python3 -S discover.py | diff - short.txt
    python3 -S short.py
    python3 -S short_replay.py --through 9
    python3 -S short_replay.py --example > trial.json
    python3 -S witness.py trial.json
    python3 -S short_replay.py --turn-example > trial-turn.json
    python3 -S witness.py trial-turn.json

short.txt is the base table in Appendix B. Theorem 3 gives exact extrema
within each stock. For a shortest path from an individual start, apply
the four changes in Section 14.1. The lower bounds use hand proofs. The upper bounds use a finite
certificate of affine inequalities over all orders and cut depths.

discover.py reproduces these paths by breadth-first search at n=2 and
at (n,m)=(4,1) with all orientation bits zero. The search keeps stacks
intact, splits subsets when possible and discards branches with more than
one remaining nonsingleton group of pieces that cannot be split further.
This is a discovery heuristic. The distance lower bounds do not assume
that these choices preserve all solutions.

short.py checks every token in the two versions of each row. The 59351
inward and 60833 outward comparisons are between boxes, with affine
endpoints valid even for unbounded n. The outward check uses the equivalent
key-only slide followed by a slide of the remaining members of the first
group. The continuous turn itself is proved separately in Section 8.

short_replay.py expands the groups and checks 1690 paths through order nine
on the same sample as replay_paths.py. Expect 178909 moves including 174800
splits. It also tests the lower-bound contacts for 57 inward starts and
their corresponding states after the opening turn. These samples do not
establish the general lower bounds. The example option writes short51.json,
the 53-move shortest inward path with x leading, word 173 and site Y+.
The turn-example option writes turn51.json, the 54-move shortest outward
path at the same site. The standalone witness program checks either path
using the standard library. In the outward file inset = [9,100] specifies
the rational cap inset per lateral face. Its first move is the key alone
rotating about the positive coordinate axis through the pin, by the signed
angle in degrees according to the right-hand rule. The stationary voxels
in both cap slabs are checked against the inward plane. Squared distances
bound the entire quarter-turn, with exact rational arithmetic. The program
rotates the key envelope to start the remaining translation checks. The
through-order command repeats this extra check for all 845 outward starts.
The 69-move example51.json instead illustrates the slower hand construction
in Section 9 at a different site.

Individual distances in Section 14 and Theorem 4

From anc/ run

    python3 -S notches.py > pairs.json
    diff -u replay/recorded/notches.json pairs.json
    python3 -S short_search.py > small-search.json
    diff -u replay/recorded/short_search.json small-search.json

The first program uses witness.inventory for the input voxels. It tests
the positive x site with y leading and m=n-3, at orders 4, 5 and 6.
For every word it considers the inward start and the forced turn endpoint.
A vertex kept on the moving side forces all successors in the full contact
graph to move. The transitive closure is computed before dropping bars.
The program uses the same subset for all four pairs of retained halves,
including both first crossings. It allows all projected first motions,
then discards bars separable from the core before the last slide. It
tests whether the remaining rays still lock the x core bar to another
bar. Only 672 out of 2688 starts escape this obstruction. These have
the retained bits 1,0 at signed y levels -1,+1. An open result means
only that this test did not exclude two adjustments. The path in
Section 14.1 establishes that two suffice after any required turn.

The second program checks 2530 finite starts through order four. It uses
the contact and ray routines of notches.py but starts with the full set
of bars and no case-dependent choice of a subset. One positive-axis
slide of a successor-closed subset also represents the opposite slide
of the complement. Before the last adjustment, the test can discard all
parts outside the ray-irreducible part containing the core. Any lock
there survives in the larger assembly. For negative sites it tests only
whether one slide suffices. For positive sites it also tests two, allowing
deletion of the key in place of a further first turn. The program compares
the resulting lower bounds with the formula after all searches finish.
The JSON counts residual adjustments, excluding the mandatory outward
opening turn. Use --jobs 1 to run sequentially.

For the following commands change directory to anc/replay/.

    python3 -S -m motion.distance_certificate
    python3 -S -m scripts.distance_audit
    diff -u recorded/distance_audit.json results/distance_audit.json
    python3 -S -m motion.distance 5 2 y 4 X+ --witness > path.json
    python3 -S ../witness.py path.json
    python3 -S -m motion.distance 6 3 y 24 X+ --pin outward

All these checks work without the large census streams or OR-Tools.
The first command checks the original 20 rows and four extra cases.
For the latter it uses 14825 inward and 15293 outward box comparisons.
The audit uses the formula to select the required lower bounds and
rebuilds contacts on all 69565 layouts at orders two through six. It
checks 1390 legal projected final slides and replays 622 complete paths.
These tests use the geometry from strings.py and the bar-level path
checker in witness.py. No finite search establishes the all-order result.

The calculator uses the bit order defined above. To reproduce Figure 12
use 5 2 y 4 X+ and 5 2 y 12 X+ for the two inward starts, with distances
52 and 53. The corresponding examples at order six are 6 3 y 8 X+ and
6 3 y 24 X+, giving 74 and 75. These stocks differ from the documented
stock at both orders. For an outward pin add --pin outward and optionally
--inset 9/100. A blocked start returns null. Order one uses 1 0 s 0 core-y
or 1 0 s 0 core-z, with the two paths given in Section 15.

The files recorded/distance5.bin.gz and recorded/distance6.bin.gz use
one unsigned byte per assembly in the order of the corresponding
geometric stream at e=0.09. Zero means blocked. Positive values count all
moves including the turn. The field assembled in distance_census.json
counts geometric rows including blocked starts. Hashes use decompressed
bytes. After replay.py both (Section 3 below) run in anc/replay/

    python3 -S -m scripts.distance_census --replay
    python3 -S -m scripts.distance_census --lookup 6 360449 --witness > row.json
    python3 -S ../witness.py row.json

The replay derives each finite distance from the placements and compares
all output bytes and both stream hashes with the records. The lookup
uses one-based row numbers and verifies the bar-to-placement bijection.
Expect 73 bars, 75 moves and 72 separations. The full project also checks
the earlier physical classifications. Those separate upstream verdict
files are not inputs to this compact replay.

Further checks with the standard library

    python3 -S count.py
    python3 -S stocks.py
    python3 -S bridges.py
    python3 -S strings.py
    python3 -S small.py

The first two programs use the complete-chord, core and key-restoration
arguments. They share the routine that forms the matrix of voxel incidences.
Neither uses the leading-axis rule to generate or prune placements.

count.py enforces the documented type quotas. The last column multiplies
the layout count by the number of key positions in Corollary 1.

    n  layouts  geometric assemblies
    2        1       12
    3       12      240
    4      192     5376
    5     3072   110592
    6    49152  2162688

stocks.py instead allows every length index k from 1 through n-1 and
every ordinary depth from zero through k-1, without quotas. It counts
exact covers by their complete multiplicity vectors, then compares the
vectors and counts with Theorem 1 and Corollary 1. The final row for n=7
must give five stocks, with 786432, 196608, 49152, 12288 and 3072 layouts.

bridges.py checks the two signed three-bar paths in the article. It also
tests the induced contact graphs in the hand proof at orders two and three.
It drops all unneeded bars in the exceptional cases and tests both values of
the transverse pin coordinate in all four key orientations. The 20 cases
split as 8, 4 and 8 by leading axis. The proof itself is in the manuscript.

strings.py builds the bars directly for every layout of orders three and
four, then four binary words per stock and leading axis through order seven.
It checks the non-key subsets, the five outward starts and each possible
gap and cap orientation in the selected rows. Expect 396 layouts, 1980
outward starts, 80 affected rows and 370 disjoint endpoints. These finite
checks do not replace the induction in Section 11.

small.py tests the negative cases by an independent graph search. Both small-order checks
use the same voxel constructor. At order two, two excluded starts contain a
rigid subset of non-key bars. At order three there are 100 such starts and
20 closed graphs of three states each. For the latter check every clear
turn endpoint is admitted, even if the intervening sweep would collide.
This relaxation is used only to prove impossibility.

For a longer, optional check, run env/bin/python obstruction.py. It constructs
the selected subsets with separate voxel and graph code and tries every
choice of stock, axis and side bits at orders three through six. The final
totals must include 69564 layouts, 850 affected rows, 3980 gap positions and
4830 disjoint cap footprints among 15920 candidates. It checks the invariant
on the retained bars, not reachability of each position in a complete puzzle.

2. Optional symbolic comparison

    python3 -m venv env
    env/bin/python -m pip install z3-solver==4.15.4.0 cvc5==1.5.0
    env/bin/python verify.py
    env/bin/python pathcheck.py

verify.py checks five order-two paths on explicit voxels and tests ownership
and collisions for the other 15 words at integer n>=3 and 1<=m<=n-2.
Z3 checks 486 moves, 4695 group pairs and 2103 distinct collision queries.
pathcheck.py parses the same paths separately. It uses cvc5 to look for
two blocks and two triples of local bits whose translated voxels coincide.
It tests all 410 order-two pairs and 4695 general pairs without deduplication.
Both programs fail on a satisfiable collision query or an unknown result.
They check the groups until isolation. The subsequent dismantling of each
stack follows Section 9. Neither solver is used in the hand proof.

3. Full enumeration and direct comparison

This is a separate, longer run. Use a writable copy on Linux with GNU sort,
about 5 GiB of free disk and several GiB of RAM. Run one command at a time.
The original runs used Ubuntu 24.04 and up to 12 workers. No network access
is needed after installing dependencies, except for the optional BurrTools
build. In anc/ run

    python3 -m venv env
    env/bin/python -m pip install -r requirements.txt
    cd replay
    ../env/bin/python replay.py benchmarks
    ../env/bin/python replay.py both > census.log 2>&1

Use task 5 or 6 instead of both to run just one order. The script changes
to its own directory. Repeat a command to resume completed partitions under
.build/. A fresh extraction gives a cold run. Do not compare resumed timings
with cold timings. Watch census.log for completed task counts, times,
throughput and worker memory. The script exits nonzero on a failed check.

The original four manifests in recorded/ correspond to the entries of
../runs.json. The driver writes fresh records under results/ and checks
partition identities, counts, completion, the sorted streams and their
digests. The earlier census.json predates per-task layout digests. Task
enumeration order, wall time, memory and source cache keys can differ.
The audit task checks previously generated outputs of both orders without
repeating the searches. Full row comparison runs in solver/independent.py
during tasks 5, 6 and both, not in audit.

geometry/model.py generates the six voxel inventories and BurrTools inputs.
geometry/verify.py independently checks the pieces, target and one filling.
The included small CSV files and benchmark records provide the regression
inputs for solver/census.py. The benchmarks task reruns bitsets, dancing
links, CP-SAT and the fixed-frame count through order four. The original
BurrTools and motion logs serve as prerequisites for the census, not as
oracles for which larger assemblies to accept.

solver/cover.py assigns a placement its zero-based index in the ordered
datasets/placementsN.json array. Its entries record type, orientation,
center, translation and occupied voxel coordinates. Equal occupied sets
of the same type are identified. The first K1 orientation fixes the global
frame. Compared with the paper the stored frame is turned 180 degrees about
z. This changes the signs of x and y, leaving the exceptional ray unchanged.

Each assembly is its strictly increasing tuple of placement indices. Rows
are sorted by numeric tuple order. The byte representation is ASCII decimal
integers separated by commas, without spaces, leading zeros or header, and
terminated by a single LF per row. Identical bars have no serial numbers.
The digest is SHA-256 of the entire uncompressed sorted stream.

solver/census.py restores the ordinary bar, searches by bitsets and expands
each layout at every compatible key site. The outputs are datasets/n5.csv
and .build/order/n6.csv. solver/independent.py generates all rigid poses,
matches occupied sets to the placement library and uses OR-Tools CP-SAT
with an explicit key. It sorts one key partition at a time, checking each
line against the bitset stream and rejecting duplicates or leftover lines.
solver/family.py decodes every layout through order six and checks that each
axis and binary word occurs once. At order six it reads datasets/basis6.csv.gz
and writes the report to results/family.json. Each shortest ordinary bar
has exactly two key replacements, checked by solver/cover.py.

4. Optional upstream comparison

From anc/replay/ use a system with git, curl, bash, tar, GNU coreutils,
CMake, Ninja, a C++20 compiler, Python development headers and zlib headers.

    python3 -m venv .venv
    .venv/bin/python -m pip install pybind11==3.1.0
    bash scripts/build_bt.sh
    .venv/bin/python replay.py burrtools

The build script fetches the cited BurrTools revision and checks the pinned
dependency archives. No upstream sources or binaries are redistributed.
benchmarks/upstream.py loads geometry/nN.xmpuzzle with mirrors retained
and one worker. The translate mode disables rotation. Fast rotations are
also logged for orders one and two. They use a different model and are not
used in the proofs. Compare results/burrtools.jsonl to the recorded
counts in benchmarks/burrtools.jsonl. The 9-, 19- and 33-bar slide counts
are 5, 60 and 960. The discrepancy with the historical labels remains open.
