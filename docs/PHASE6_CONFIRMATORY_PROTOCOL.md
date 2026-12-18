# Phase 6 confirmatory protocol (frozen locally before the run; NOT an independent registration)

Written 2026-12-18 before any Phase 6 run. Files listed in `results/phase6/protocol_frozen/MANIFEST.json` are hashed (SHA-256).

## Purpose
Compare the joint controller (meanTrust = `U-noUQ-meanTrust`) and the sequential controller D with **classic-metric baselines** on fresh seeds, over topology size, topology kind and offered load.

## Baselines (re-implementations of published path metrics on the unchanged transport; see `modules/rahyx6g/phase6/baselines.py`)
* `A` – hop-count routing, fixed transport (pre-existing in-house policy).
* `ETX-ARQ` – minimum-path-ETX routing (ETX = 1/link delivery estimate), fixed 512 B packets, no FEC, 3 ARQ rounds, one path, no relay trust.
* `ETX-2P-FEC` – ETX route + node-disjoint ETX second route, every packet on both, fixed XOR group k = 4, 3 rounds.
These are not complete published protocols (AODV, OLSR, ETX-based routing stacks) and are not called such.

## Design
Seeds 7000–7029 (30, disjoint from all earlier tiers). Cells: grid16, grid36, grid36_heavy (3.1x load), grid36_light (0.5x load), rgg36_mid. Scenarios: all 14. Configs: D, U-noUQ-meanTrust, A, ETX-ARQ, ETX-2P-FEC. Runs = 5 x 14 x 5 x 30 = 10,500. Common random numbers.

## Confirmatory hypotheses
* H6a: per cell, macro (mean over 14 scenarios) delivery of meanTrust exceeds each of A, ETX-ARQ, ETX-2P-FEC (one-sided direction, paired t, two-sided p reported). Holm over 5 cells x 3 baselines = 15 tests.
* H6b: same for D versus the three baselines (15 tests, separate Holm family).
* H6c (descriptive, no test of superiority): meanTrust − D delivery and energy per offered message per cell; poor-link family (poor_low, poor_mid, poor_congested, grey_hole_poor) reported separately and labelled post hoc grouping.
* Energy per offered message differences are reported descriptively; no non-inferiority claim is made against the fixed-transport baselines.

## Rules
No change to any controller, scenario or parameter after seeing Phase 6 data. Errors are counted, never dropped silently. Results go to `results/phase6/conf6/` (new directory). Outcomes are reported whatever they are.
