# RAHYX-6G Phase 5 — confirmatory results (seeds 6000–6029)

Run once, as specified in `docs/PHASE5_CONFIRMATORY_PROTOCOL.md`. Raw data: `results/phase5/conf1/raw.csv` (7,560 runs, **0 errors, 0 excluded pairs**). Analysis: `results/phase5/conf1/analysis/analysis.{md,json}` produced by the frozen `experiments/phase5/analyze_confirm.py`.

## 1. Integrity
* Protocol frozen 2026-12-05T03:55:37+00:00 (local clock) with git HEAD `cb15562` and an uncommitted working tree; manifest SHA-256 `56cb277b02caf78f49e92b7bdb09881cae6a0902f65e07d402ab89b2ae36bc09` (`results/phase5/protocol_frozen/`).
* Before analysis, all 20 hashed files were re-hashed: **none changed since the freeze**; the manifest checksum matched.
* This is **not an independent preregistration**: it is a locally timestamped, checksummed analysis plan written by the same agent that ran the pilots; nothing was deposited with a registry or pushed to a remote.
* **Deviations from the protocol after freezing: none.** The only pilot-driven change (random-graph source/destination rule) was made and disclosed before freezing.

## 2. Primary result — poor-link family (4 scenarios), meanTrust − D
| cell | D delivery | Δ delivery [95% CI] | Holm p (8 cells) | energy excess vs D [95% CI] | decision |
|---|---|---|---|---|---|
| grid16 (anchor) | 0.629 | +0.0911 [+0.0641, +0.1182] | (single test, p = 1.4e-07) | +5.9% [+4.1, +7.7] | **confirmed** |
| grid36 | 0.324 | +0.0641 [+0.0415, +0.0867] | 2.2e-05 | +11.4% [+9.4, +13.5] | not confirmed (energy margin exceeded) |
| grid64 | 0.159 | +0.0365 [+0.0186, +0.0543] | 0.0013 | +10.9% [+8.8, +13.0] | not confirmed (energy margin exceeded) |
| rgg36_sparse | 0.759 | +0.0052 [−0.0173, +0.0277] | 1 | +0.3% [−1.4, +2.0] | not confirmed (no delivery gain) |
| rgg36_mid | 0.915 | −0.0078 [−0.0227, +0.0071] | 1 | −1.0% [−4.2, +2.2] | not confirmed |
| rgg36_dense | 0.899 | +0.0057 [−0.0147, +0.0262] | 1 | −8.1% [−11.2, −5.0] | not confirmed |
| rgg16_mid | 0.830 | +0.0047 [−0.0099, +0.0192] | 1 | −2.1% [−4.5, +0.4] | not confirmed |
| grid36_heavy | 0.321 | +0.0719 [+0.0460, +0.0977] | 2.6e-05 | +5.5% [+3.4, +7.5] | **confirmed** |
| grid36_light | 0.329 | +0.0651 [+0.0403, +0.0899] | 5.5e-05 | +8.6% [+6.7, +10.5] | not confirmed (upper limit 10.5% > 10%) |

**Verdict (pre-declared rule): PARTIAL generalisation** — 1 of 8 non-anchor cells met the full decision rule; the anchor **replicated** on fresh seeds. Pooled over the nine cells: +0.0374 [+0.0299, +0.0448] (summary only).

## 3. What the numbers do and do not say
* **Anchor replicated** (H1). The effect on fresh seeds (+0.091) is of the same sign and similar size to the earlier confirmation; the energy cost (+5.9%) is within the margin.
* **Delivery gains also appear in all five grid cells** (+0.037 to +0.072, each with a CI excluding 0). Under the pre-declared rule, three of these (grid36, grid64, grid36_light) are **not confirmed because the energy non-inferiority margin of +10% was exceeded or its upper limit crossed it**. Their delivery gain is real in this simulator but costs more energy than the declared margin. The margin was fixed before the runs and not adjusted.
* **No delivery gain in any of the four random-geometric cells** (all CIs include 0; one point estimate is negative). In these cells D already delivers 0.76–0.92 of the poor-link traffic, and route diversity is high (mean degree 6–27), so a conclusion of "benefit confined to sparse-grid-like topologies" is consistent with the data, but **the mechanism was not tested**, so this is a description of where the effect appeared, not an explanation.
* The grid cells differ from the RGG cells in several ways simultaneously (degree, hop count, regularity, baseline delivery); the experiment cannot separate them. Spearman correlations across the 9 cells (descriptive, n = 9, no inference): gain vs hops +0.61, vs mean degree −0.86, vs D delivery −0.67.
* **Non-poor scenarios**: equivalent within ±0.01 (95% CI) in all nine cells.
* **All-14 macro delivery** gain is +0.013 to +0.026 in grid cells and ≈ 0 (−0.002 to +0.002) in RGG cells.
* **Secondary, poor family (unadjusted, descriptive)**: absolute energy per offered message is higher in the grid cells (+0.12 J in grid16, +0.43 J grid36, +0.56 J grid64) and lower or unchanged in RGG cells; residual payload loss falls in grid cells (−0.044 to −0.069); latency of delivered messages shows no clear difference; malicious exposure per copy shows no clear difference (all CIs include 0).
* **Decision time** of meanTrust is about 2.2–2.8× that of D (machine-dependent, descriptive).
* In `rgg36_dense` the adversary is degenerate in many instances (2-hop routes have no eligible relay; `n_malicious_eff = 0`). They are included and flagged per the protocol, so the dense cell tests little about malicious relays.

## 4. Limits
Simulation only; one baseline (D, the authors' own controller); no independent external baseline (`docs/PHASE5_EXTERNAL_BASELINE_REPORT.md`); no hardware or standards validation; 9 cells and 30 seeds; the poor-link family and the variant were selected in earlier phases (this run tests them but does not remove the earlier selection history); RGG results depend on the chosen source/destination rule.
