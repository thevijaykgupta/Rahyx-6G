# Phase 3 experiment methodology (declared BEFORE the validation runs)

Status of this file: written after the diagnostic runs (`results/phase3/d1_*`, `d2_diag`, seeds 400-419) and **before** any run with the
validation seeds (1000-1029). Anything below marked *post-hoc* was added later and is labelled as such in the result documents.

## 1. Seed policy
| use | seeds | rule |
|---|---|---|
| Phase 2 development | 100-109 | never reused |
| Phase 2 evaluation | 0-29 | **not** reused for any Phase 3 selection decision (the Phase 2 data were only audited) |
| Phase 3 diagnostics | 400-419 | may inform which hypotheses are stated; no number from these seeds is a confirmatory result |
| Phase 3 confirmatory validation | **1000-1029** (n = 30) | run once per experiment, nothing tuned on them; a run that errors is reported, never dropped silently |
Common random numbers: the same seed gives identical channel/mobility trajectories to every policy (inherited from Phase 2, re-verified in Phase 3: the Phase 3 runner reproduces Phase 2 rows bit-for-bit for 5 spot-checked cells).

## 2. Scenarios (14)
8 Phase-2 evaluation scenarios (good_low, congested, poor_congested, malicious_relay, competing_flows, sudden_degradation, grey_hole, black_hole), 3 Phase-2 development scenarios (poor_low, changing_quality, node_failure), 3 Phase-3 held-out scenarios defined in `modules/rahyx6g/phase3/runner.py` (poor_mid, grey_hole_poor, malicious_congested).
Disclosure: the held-out scenarios were first executed in the diagnostic run `d2_diag` (seeds 400-419). No parameter was tuned on them or on any other data; "held-out" therefore means *not used to design anything*, not *never executed*.
Network layer only (Gilbert-Elliott links, 16-node grid, 16 messages x 9600 B every 2.5 s, deadline 6 s, dual-path option allowed for all policies). Slicing runs use the wireless variant `mobility_tracking` (as the original slicing study).

## 3. Configurations
D (existing controller), D+ (D + trend twin), U-full (Phase-2 UADCO, unchanged parameters), U-noUQ (K=3 joint route x option selection + Beta credible trust bound q=0.1, **no** uncertainty twin), U-noUQ-K1, U-noUQ-meanTrust (decomposition). D-oracle / J-oracle are diagnostic references (not deployable) and are excluded from every confirmatory test.
Parameters of U-noUQ are the Phase-2 values (K=3, q=0.1). No Phase-3 parameter search was run.

## 4. Metrics and denominators (verified against simulation events by `tests/test_phase3_metrics.py`)
* `delivery` = fraction of offered **messages** delivered intact (SHA-256) before the run ended. Denominator: messages offered.
* `energy_j_per_offered_msg` = total network energy / messages offered. **Primary energy metric** (unconditional). `energy_j_per_delivered_msg` (Phase-2 metric) is conditional on delivery, is undefined when nothing is delivered, and is only secondary.
* `latency_s` = mean over **delivered** messages (conditional; reported with that caveat). `retx` = data packets re-sent in rounds >= 2 (parity not counted).
* `residual_loss` = 1 - delivered payload bytes / offered payload bytes (end-to-end, after ARQ/FEC; method-independent denominator; counts bytes present at the destination when the transfer ended).
* `copy_loss_rate` = 1 - accepted copies / transmitted copies, where a *copy* is one packet leaving the source on one route (dual-path duplicates count separately); in [0,1].
* `mal_exposure_copy` = copies dropped by malicious relays / transmitted copies. (Phase 2's `malicious_exposure` divided per-copy drops by logical packets; kept in the CSV as `malicious_exposure`, secondary.)
* Offered/transmitted/delivered/dropped/retransmitted packet counts are stored as `offered_pkts, tx_pkts, tx_copies, copies_dropped, delivered_pkts, retx_pkts`. `offered_pkts` depends on the packet size chosen by the policy and is **not** used as a cross-policy denominator.
* Phase 2 `loss_rate` (1 - received_ok/packets_sent) is **invalid** (received copies include dual-path duplicates, so it can be negative; min observed -0.88). It is not reported in Phase 3.
* Decision time = wall-clock seconds spent inside `policy.decide` (perf_counter wrapper, every policy identically), per call, split first-decision vs retransmission decisions; simulated time is never mixed with it. Parallel runs are noisy, so the headline timing comes from a single-process benchmark (`experiments/phase3/bench_decide.py`).
* mMTC fairness (slicing study): Jain index over per-device throughput (bytes delivered within the slice deadline per second), N = 8 devices, identical offered load; also min/mean share. See `modules/rahyx6g/phase3/slicing_fair.py`.

## 5. Confirmatory hypotheses and decision rules (declared)
Paired tests over seeds (n = 30); 95% t-interval of the paired difference; Cohen's d_z; Wilcoxon as robustness check. Two-sided, alpha = 0.05 after Holm.
* **V1 (U-noUQ vs D, macro).** Per-seed mean over the 14 scenarios. Metrics: delivery, energy_per_offered_msg, latency, retx, residual_loss, mal_exposure_copy. Holm family = 2 pairs x 6 metrics (U-noUQ:D, U-full:D). Diagnostic prior (seeds 400-419): delivery +0.02, energy +13%.
* **V2 (per scenario).** Same pairs, Holm over scenario x pair within each metric (28 tests/metric).
* **V3 (decomposition).** U-noUQ vs U-noUQ-K1 (value of joint K=3 routes) and vs U-noUQ-meanTrust (value of trust credible bound), macro delivery and energy; Holm family of its own.
* **V4 (operating point, the decisive test).** Pareto sweep over reliability targets {0.9, 0.95, 0.99, 0.999, 0.9999} for D and U-noUQ (`v_pareto`, seeds 1000-1029, 14 scenarios). For every U-noUQ point the delivery of D at the **same macro energy per offered message** is obtained by linear interpolation of D's curve (only inside D's energy range); the gain is bootstrapped over seeds (2000 resamples, same seeds for both). *U-noUQ is called useful only if the lower 95% bound of the matched-energy delivery gain is > 0 at >= 2 of the 5 targets and the macro energy gain at matched delivery is not negative.* Otherwise its extra delivery is judged to be a different operating point of the same trade-off curve.
* **V5 (U-full).** U-full vs D, same metrics: replication of the Phase-2 negative result on fresh seeds.
* **S1 (slicing).** Slice-aware vs slice-agnostic, controllers D and U-noUQ, 30 seeds: per-slice QoS success, mMTC Jain index and min share, rejected-message counts. Holm over (controller x slice x metric) paired contrasts.
* **T1 (decision time).** Single-process benchmark (96 runs); medians and IQR of ms per first decision.
Decision rule for the research direction (task 6) is in `docs/PHASE3_NOVELTY_DECISION.md`; it will be applied to these results as stated and any deviation must be labelled post-hoc.

## 6. Reproduce
```powershell
$py = "python"
& $py experiments\phase3\audit_phase2.py
& $py experiments\phase3\run_experiment3.py --name d1_fallback --seeds 400:420 --scenarios eval8 --configs U-full --diag
& $py experiments\phase3\analyze_fallback.py
& $py experiments\phase3\run_experiment3.py --name d2_diag --seeds 400:420 --scenarios eval8 dev3 held --configs D D+ U-noUQ U-noUQ-meanTrust U-noUQ-K1 U-noUQ-K2 U-noUQ-K5 U-noUQ-q05 U-noUQ-q25 U-full D-oracle J-oracle --diag
& $py experiments\phase3\run_experiment3.py --name v_main --seeds 1000:1030 --scenarios eval8 dev3 held --configs D D+ U-noUQ U-noUQ-K1 U-noUQ-meanTrust U-full D-oracle
& $py experiments\phase3\run_experiment3.py --name v_pareto --seeds 1000:1030 --scenarios eval8 dev3 held --configs D U-noUQ --targets 0.9 0.95 0.99 0.999 0.9999
```

## 7. Addendum A (declared after the first validation run, BEFORE the confirmation run; seeds 2000-2029)
**Post-hoc observation (v_main, seeds 1000-1029):** the pre-declared decomposition (V3) showed that the trust credible bound adds energy (+0.112 J) without a delivery gain (U-noUQ vs U-noUQ-meanTrust: -0.002 delivery, n.s.), so the joint K=3 selection *with posterior-mean trust* (`U-noUQ-meanTrust`) has delivery 0.9076 at 1.2525 J versus D 0.8876 at 1.2218 J. That comparison against D was **not** a declared test. Because choosing the best variant after seeing the data inflates results, it is treated as a hypothesis and confirmed on fresh seeds:
* **V6.** Seeds 2000-2029, the same 14 scenarios, configs D, U-noUQ-meanTrust, U-noUQ. Macro paired tests (Holm over 2 pairs x 3 metrics: delivery, energy_per_offered_msg, residual_loss): U-noUQ-meanTrust vs D. Confirmed only if (a) the delivery gain is Holm-significant and positive and (b) the 95% upper bound of the energy excess is below **+0.10 J** per offered message (non-inferiority margin ~8% of D's energy, fixed here).
* **V7.** Matched-energy criterion V4 repeated for U-noUQ-meanTrust vs D on seeds 2000-2029 (`v2_pareto`).
Phase-3 results will report V1-V5 (seeds 1000-1029) and V6-V7 (seeds 2000-2029) separately; V6-V7 are the only results on which a claim about `meanTrust` rests.
* **V8 (PHY check of the confirmed variant, declared before running).** `v2_phy`: wireless variants integrated, thz_ris, phy_mimo_ris, mobility_tracking, seeds 2000-2029, D vs U-noUQ-meanTrust, macro paired delivery and energy; exploratory (no confirmatory claim for PHY-coupled runs). The earlier `v_phy` (seeds 1000-1029, D / U-noUQ / U-full) was declared as part of the validation plan.
