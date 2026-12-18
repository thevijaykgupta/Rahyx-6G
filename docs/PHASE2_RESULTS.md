# Phase 2 results (UADCO-6G): what was measured

All numbers come from `results/phase2/` (raw CSVs, configs, analyses). Simulation only; Gilbert-Elliott links unless "PHY". Primary protocol:
`results/phase2/PREREGISTERED_PLAN.md` (written before the evaluation split was run). Seeds 0-29 (n = 30 paired runs per cell, common random numbers).
With n = 30 a paired test detects d_z ~ 0.5 at 80% power (alpha 0.05, unadjusted); after Holm over 32 tests (alpha_adj ~ 0.0016) only d_z >~ 0.75.
Absence of significance is therefore *not* evidence of equivalence for delivery, which is near its ceiling (1.0) in most scenarios.

Configurations: A shortest+fixed; D existing adaptive controller; D+ existing trend-twin; U-full = Kalman twin + ACI upper bound + trust credible
bound + joint K=3 routes; U-noUQ = U-full without the twin (ACK estimate only); U-noConformal = Kalman point forecast, no margin; U-noTrustLCB; U-K1 (sequential
route-then-reliability); U-drift (margin only while drift warning). All use the same option set (dual path allowed) so baselines are not handicapped.

## 1. Main evaluation (`e_main`, 8 evaluation scenarios x 11 configs x 30 seeds = 2640 runs, 0 errors)
Macro mean over scenarios (`e_main/summary_macro.md`):

| config | delivery | energy / delivered msg [J] | latency [s] | retransmissions | malicious exposure | control feedback [B] | decision time [ms] |
|---|---|---|---|---|---|---|---|
| A | 0.456 | 3.969 | 0.226 | 290 | 0.265 | 1479 | - |
| D | 0.933 | 1.406 | 0.219 | 87 | 0.015 | 501 | not logged |
| D+ | 0.904 | 1.537 | 0.221 | 102 | 0.017 | 549 | not logged |
| U-noUQ | 0.939 | 1.502 | 0.194 | 74 | 0.013 | 399 | 30 |
| U-noConformal | 0.942 | 1.528 | 0.189 | 70 | 0.016 | 379 | 30 |
| U-drift | 0.936 | 1.610 | 0.186 | 66 | 0.016 | 378 | 25 |
| U-K1 | 0.923 | 2.199 | 0.154 | 50 | 0.036 | 302 | 17 |
| U-noTrustLCB | 0.938 | 1.933 | 0.155 | 44 | 0.038 | 279 | 25 |
| **U-full** | 0.939 | 2.094 | 0.144 | 40 | 0.040 | 247 | 33 |

Primary paired tests (`e_main/analysis_primary.md`, Holm within metric over scenario x {U-full:D, U-noUQ:D, U-full:U-noUQ, U-full:D+}):
* **Delivery: no Holm-significant difference in any scenario** for any primary pair (largest raw effects: poor_congested U-noUQ:D +0.063, p_adj 0.30).
* **Energy per delivered message: U-full costs +0.55 to +0.94 J more than D** (8/8 scenarios significant, d_z 0.7-7.0). U-noUQ costs +0.09 to +0.17 J more (6/8 significant).
* **Latency: U-full is 0.04-0.13 s faster than D** (8/8 significant); U-noUQ 0.03 s faster in 6/8.
* **Retransmissions are 19-181 fewer per run** for U-full (significant in most scenarios), but **malicious exposure rises** (e.g. black_hole +0.13): extra redundancy puts more packets through attackers.
* H1 (U-full better than D in delivery/energy): **not supported**. H3 (value of calibrated UQ, U-full vs U-noUQ): the UQ buys latency/retransmissions at a large energy price and no significant delivery gain. H2 (joint routing + trust bound alone): small latency/retx gains for ~7% energy, no significant delivery gain in the evaluation scenarios.

Ablations (`analysis_ablation.md`, exploratory family): removing the conformal margin (U-noConformal) saves 0.46-1.19 J in congested/grey-hole/malicious/poor_congested scenarios (Holm p < 0.01) and *improves* poor_congested delivery (+0.073); the margin is the dominant energy cost. K=1 (sequential) vs K=3 (joint) and trust credible bound vs mean: smaller effects (energy +0.14-0.26 J for U-full over those ablations; poor_congested delivery K3 vs K1 +0.10, p_adj 0.018).

## 2. Seen scenarios on fresh seeds (`e_seen_scenarios`, dev scenarios, seeds 0-29)
poor_low: U-noUQ delivers **+0.088** over D (CI [+0.048, +0.127], d_z 0.84, Holm p 0.001) at lower energy (3.80 vs 4.12 J); U-full is -0.077 vs U-noUQ (Holm p 0.036). These scenarios were used for tuning (seeds 100-109 only), so this is weaker evidence than section 1.

## 3. Experiment 2 - predictors (`e_predictor`; 10 scenarios x 30 seeds, 92,948 scored forecasts, horizon 3 s, alpha 0.1)
| predictor | MAE vs observed window loss | MAE vs simulator expected loss | coverage of observed | coverage of true mean | mean width |
|---|---|---|---|---|---|
| persistence (ACK decayed) | 0.058 | **0.041** | - | - | - |
| existing trend twin (D+) | 0.091 | 0.108 | - | - | - |
| Kalman (point) | **0.055** | 0.055 | - | - | - |
| Kalman + ACI upper bound | - | - | 0.858 | 0.771 | **0.086** |
| Kalman + Gaussian upper bound | - | - | 0.943 | 0.991 | 0.230 |
Findings: the Kalman filter is *not* a convincing improvement over persistence (slightly better vs observed, worse vs true loss); the existing linear-trend twin is worst; the ACI bound under-covers the 0.90 target (0.858) but is 2.7x narrower than a Gaussian bound that over-covers; coverage of the *true* mean loss is only 0.77 (the guarantee is for observed windows). Drift flag rate 2.6%.
Dev tuning (`dev/uq_tuning.json`) was nearly flat; coverage never reached 0.88 on dev.

## 4. Experiment 5 - Pareto (`e_pareto`: 5 configs x 4 targets {0.9,0.95,0.99,0.999} x 8 scenarios x 30 seeds = 4800 runs)
Figure: `results/phase2/e_pareto/pareto.png`; data `pareto.json`. Axes: delivery vs energy per *offered* message, mean over scenarios.
Front: D@0.9, D@0.95, D@0.99, D@0.999, D+@0.9, D+@0.95, U-noUQ@0.95, U-noUQ@0.99, U-noUQ@0.999. **U-full and U-drift are never on the front** (U-full@0.99: 0.939 delivery at 1.69 J vs D@0.99: 0.933 at 1.06 J). U-noUQ extends the front at the high-reliability end (0.949 at 1.42 J vs D@0.999 0.939 at 1.22 J).

## 5. Experiment 8 - scalability and load (20 seeds; grey_hole, sudden_degradation, congested; exploratory)
* Nodes 25/36/64: delivery ~1.0 for all; U-full energy is +60-85% (n=25), +60-75% (n=36), +27-33% (n=64) over D; decision time grows with graph size (see `decide_ms`).
* 2.5x offered load (interval 1.0 s, 16 nodes): U-full delivery 0.997/1.000/1.000 vs D 0.925/0.984/0.953 (congested, grey_hole, sudden_degradation); only sudden_degradation significant after Holm (+0.047, p_adj 4e-4). Energy +45-60%.
* 60-message runs (`e_long60`): congested 0.990 vs 0.920 (n.s.), energy +0.3 J (n.s.); grey_hole/sudden_degradation +0.6 J.

## 6. Confirmatory test of the post-hoc load observation (`c_congested_load`, fresh seeds 300-329, pre-registered addendum)
Delivery U-full - D: competing_flows +0.049 [-0.016, +0.113]; congested +0.029 [-0.017, +0.075]; Holm p_adj 0.55 / 0.62. **H5 not confirmed.** Energy: congested U-full +0.43 J (p_adj 0.001).

## 7. Experiment 10 - sensitivity (20 seeds, 3 scenarios; `results/phase2/sensitivity_summary.md`)
alpha 0.05/0.1 give *identical* results; alpha 0.2, window 1/4 s change little; optimistic twin bias (-0.1) gives D-like behaviour (delivery 0.983, 1.08 J); pessimistic bias (+0.1) gives 1.000 delivery at 1.97 J; additive twin noise sigma 0.1/0.2 raises energy (1.71/1.76 J) with delivery unchanged.
Diagnosis (measured): at the end of 16-message runs 28-64% of links still use the fixed fallback margin and the rest have <= 15 calibration residuals, so the "calibrated" margin is mostly a constant pessimism plus a small-sample extreme quantile, which explains the alpha-insensitivity. Conformal calibration is not mature in this traffic regime.

## 8. PHY-coupled runs (`e_phy_merged`; 4 variants x 5 configs x 20 seeds; `thz_ris` rerun with 2 processes after memory errors, see NOTE.md)
Delivery U-full - D: phy_mimo_ris **+0.053** [+0.024, +0.082] (Holm p 0.022); integrated +0.013, thz_ris +0.019, mobility_tracking +0.003 (all n.s.). D+ is best on thz_ris (0.928 vs D 0.847, U-full 0.866). Small study; no conclusions about beam/RIS co-optimisation (not implemented).

## 9. Not done / not measurable here
Experiment 6 (adaptive vs static slicing) and the mMTC-fairness metric: the new controller does not modify slicing and the network-layer runs carry a single traffic class. Per-bit energy is in the raw CSV (`energy_j_per_delivered_bit`) but not analysed. `loss_rate` in the CSV is **invalid** (it divides hop-level received counts by sent counts and goes negative with dual-path/FEC duplicates); packet loss should be read from `retx`/delivery. Decision time of D/D+ was not instrumented.
