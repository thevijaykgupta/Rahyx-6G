# Pre-registered evaluation plan (written 2026-12-04 BEFORE any evaluation-split run)
* Tuning used only dev scenarios {poor_low, changing_quality, node_failure} x dev seeds 100-109
  (`results/phase2/dev/uq_tuning.json`, `control_tuning.json`; rules fixed in the scripts). alpha=0.1, trust quantile 0.1, K=3 fixed a priori.
* Evaluation scenarios: good_low, congested, poor_congested, malicious_relay, competing_flows, sudden_degradation, grey_hole, black_hole;
  seeds 0-29 (n=30 paired runs per cell; common random numbers across policies). Dev scenarios are additionally re-run on seeds 0-29 and labelled "seen-scenario".
* Primary comparisons (per scenario, paired by seed, target 0.99): H1 U-full vs D; H2 U-noUQ vs D; H3 U-full vs U-noUQ (value of calibrated UQ);
  H4 U-full vs D+. Primary metrics: delivery ratio and energy per delivered message. Holm-Bonferroni within each metric over all (scenario x hypothesis) tests, family alpha 0.05.
  Secondary: latency, retransmissions, malicious exposure, overhead. Paired t-test (95% CI), Wilcoxon signed-rank, Cohen's d_z.
* Known pre-evaluation facts disclosed: one single-seed peek at eval scenario sudden_degradation (seed 0) and PHY variants thz_ris/integrated (seed 0) during development;
  the peek on thz_ris exposed a design defect (dead-link exclusion) that was fixed before evaluation. Dev-tuned values were chosen before the dead-link floor and the drift redefinition.
* Negative results are reported.

## Addendum (written after the primary evaluation, before the confirmatory run) - 2026-12-04
Exploratory observation from e_load_i1.0 and e_long60 (20 seeds, not significant after Holm): U-full delivered more than D in `congested`
(+0.07 delivery) and under 2.5x load, at +30-50% energy. Because this was found post hoc it is NOT a confirmed result. Confirmatory test,
fresh seeds 300-329 (never used before), scenarios congested and competing_flows, message interval 1.0 s (high load), 24 messages, target 0.99:
H5: delivery(U-full) - delivery(D) > 0 (two-sided paired t, Holm over 2 scenarios x {U-full:D, U-noUQ:D} = 4 tests). Secondary: energy per delivered message.
