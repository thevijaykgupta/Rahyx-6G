# PHY rerun audit (v2_phy vs v2_phy_b)

v2_phy: 240 rows, 120 errors; error strings: ["KeyError('U-noUQ-meanTrust')"]; errors by config: {'U-noUQ-meanTrust': 120}
v2_phy_b: 240 rows, 0 errors

D rows present in both: 120; identical on ['delivery', 'energy_j_total', 'retx', 'latency_s', 'malicious_exposure', 'feedback_bytes']: {'delivery': True, 'energy_j_total': True, 'retx': True, 'latency_s': True, 'malicious_exposure': True, 'feedback_bytes': True}
Interpretation: simulation is deterministic per (variant, config, seed); the 120 valid D rows of v2_phy duplicate 120 rows of v2_phy_b exactly, so they carry no independent information.

Valid dataset: **v2_phy_b** (240 rows, 0 errors, both configs, identical seeds 2000-2029). v2_phy is excluded from all statistics; its D rows are duplicates, its U-noUQ-meanTrust rows are failures (KeyError, config not registered in the PHY code path).
No dataset was pooled across experiments: v_phy (seeds 1000-1029; D, U-noUQ, U-full) and v2_phy_b (seeds 2000-2029; D, U-noUQ-meanTrust) use different seeds and configurations and are reported separately.

File timestamps (filesystem mtimes; not tamper-proof):
* docs/PHASE3_EXPERIMENT_METHODOLOGY.md: 2026-12-04T22:07:37
* results/phase3/v_main/raw.csv: 2026-12-04T21:50:19
* results/phase3/v_main/analysis_decomp.md: 2026-12-04T21:50:51
* results/phase3/v2_main/raw.csv: 2026-12-04T22:02:47
* results/phase3/v2_pareto/raw.csv: 2026-12-04T22:07:26
* results/phase3/v2_phy/raw.csv: 2026-12-04T22:08:55
* results/phase3/v2_phy_b/raw.csv: 2026-12-04T22:12:37
* results/phase3/d2_diag/raw.csv: 2026-12-04T21:43:42