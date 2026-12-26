# The Great Pagoda benchmarks

The geometric counts at orders one through four agree with [Ishino’s table](https://puzzlewillbeplayed.com/GreatPagoda/). Bitsets, dancing links and CP-SAT agree on the sorted rows. BurrTools builds its own placement matrix from the exported grids and gives the same counts. The geometric searches apply no filter based on motion.

## The physical convention

For 9, 19 and 33 bars the table gives zero solutions without rotation. With rotations disabled, BurrTools finds 5, 60 and 960. In the nine-bar example labeled sZ+ in Appendix A of the paper, the inward key slides one voxel along positive z. Both outer x spokes then move one voxel along positive z and exit in opposite directions along x. The complete paths are in anc/paths.txt in the paper’s source package. The program anc/replay_paths.py checks explicit examples. Section 9 proves the construction in general.

At those same orders we find another 5, 60 and 960 arrangements in which no slide is possible initially and the key must turn. The [published nine-bar example](https://puzzlewillbeplayed.com/GreatPagoda/solution9.html) shows a turn. Counting only initially locked starts could explain the positive entries. The table does not say whether the author applied this restriction.

At order one the table reports one turn solution. The key and one other bar have congruent voxel envelopes. Assigning the round pin to either of them gives two physical assignments. Both open in our model even with full caps. Section 15 gives the signed moves and anc/bridges.py checks them.

## Clearance

For the comparison we remove 0.09 voxel from each of the four lateral faces of each cap. The shaft and all other pieces retain their dimensions. This is an explicit modeling assumption. Sections 7 and 8 derive the threshold for the opening turn. The separate fast rotation mode of BurrTools uses a different beveled-cube geometry and returns 0 and 5 for the three- and nine-bar puzzles. It cannot certify the swept volume of a key with a round pin.

Theorem 2 proves the five-site rule for the documented stock under the stated moves. Neither this result nor the software comparisons establish the historical convention or the tolerance of a particular wooden puzzle.
