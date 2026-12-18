# RAHYX-6G Phase 5 — topology / size / load generalisation

Question: does the poor-link benefit of `U-noUQ-meanTrust` over D generalise beyond the 4×4 grid? Design and decision rule: `docs/PHASE5_CONFIRMATORY_PROTOCOL.md`; numbers: `docs/PHASE5_CONFIRMATORY_RESULTS.md`. All outputs are in `results/phase5/` only.

## 1. Topologies actually generated (seed-averaged descriptors, from analysis)
| cell | nodes | links | mean degree | src–dst hops |
|---|---|---|---|---|
| grid16 | 16 | 24 | 3.0 | 6.0 |
| grid36 (also heavy, light) | 36 | 60 | 3.3 | 10.0 |
| grid64 | 64 | 112 | 3.5 | 14.0 |
| rgg36_sparse | 36 | 140 | 7.8 | 5.1 |
| rgg36_mid | 36 | 273 | 15.1 | 3.2 |
| rgg36_dense | 36 | 481 | 26.7 | 2.0 |
| rgg16_mid | 16 | 50 | 6.2 | 3.3 |

Note: the nominal "sparse" random graph (radius 0.30) is not sparse in the sense of low degree (mean degree 7.8), so no *truly* sparse random topology was tested; the closest to grid-like sparsity are the grids.

## 2. Answer
**Partial.** The benefit replicates on the anchor and appears in all five grid cells (size 16/36/64 and load ×3.1/×0.5), but not in any of the four random geometric cells. After the pre-declared energy constraint, one non-anchor cell is confirmed (grid36_heavy); grid36, grid64 and grid36_light show a delivery gain whose energy cost exceeds (or whose CI crosses) the +10% margin.

Gain falls as the grid grows (+0.091 → +0.064 → +0.037) while D's own delivery collapses (0.63 → 0.32 → 0.16): the absolute benefit shrinks and the energy cost rises. Light and heavy load at 36 nodes give similar gains (+0.065, +0.072).

## 3. Caveats
* Random-graph cells use a corner-to-corner source/destination rule adopted after pilot 1 crashed (disclosed in the protocol before freezing). Other rules might give other results.
* In `rgg36_dense` the adversary is frequently degenerate (no malicious relay placed on a 2-hop route); the adversarial scenarios there are weak tests.
* Grid vs random differ in degree, hop count, regularity and baseline delivery at once; with n = 9 cells the Spearman correlations (hops +0.61, degree −0.86, D delivery −0.67) are descriptive only and cannot identify the cause.
* Results are for this simulator only; no ns-3, hardware or standards validation.
* Pilots (seeds 5000–5005; `results/phase5/pilot1`, `pilot2`) were infrastructure checks and are not part of any test.
