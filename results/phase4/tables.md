### Table 1. Confirmatory experiment (seeds 2000-2029, 14 scenarios): macro means and paired differences vs D

| metric | D | meanTrust | meanTrust - D [95% CI] | d_z | p (Holm, declared family) | U-noUQ - D [95% CI] |
|---|---|---|---|---|---|---|
| delivery (fraction of messages) | 0.8955 | 0.9159 | +0.0204 [+0.0135, +0.0272] | +1.11 | 1.3e-06 (3.9e-06) | +0.0210 [+0.0125, +0.0294] |
| energy per offered message [J] | 1.209 | 1.249 | +0.040 [+0.031, +0.050] | +1.61 | 1.1e-09 (5.3e-09) | +0.148 [+0.131, +0.165] |
| energy per delivered message [J] (conditional) | 1.683 | 1.567 | -0.116 [-0.201, -0.031] | -0.51 | 0.0093 (not in declared family) | +0.030 [-0.054, +0.115] |
| latency of delivered messages [s] | 0.2420 | 0.2405 | -0.0015 [-0.0057, +0.0026] | -0.14 | 0.46 (not in declared family) | -0.0259 [-0.0328, -0.0190] |
| retransmitted data packets per run | 118.3 | 105.4 | -12.9 [-16.9, -9.0] | -1.22 | 2.6e-07 (not in declared family) | -23.3 [-29.8, -16.8] |
| residual payload-byte loss | 0.0287 | 0.0182 | -0.0106 [-0.0135, -0.0076] | -1.33 | 4.8e-08 (1.9e-07) | -0.0089 [-0.0123, -0.0055] |
| copy loss rate | 0.2648 | 0.2636 | -0.0012 [-0.0031, +0.0008] | -0.23 | 0.22 (not in declared family) | +0.0016 [-0.0056, +0.0089] |
| malicious drops per transmitted copy | 0.0116 | 0.0121 | +0.0005 [-0.0001, +0.0012] | +0.30 | 0.11 (not in declared family) | +0.0013 [-0.0012, +0.0038] |

### Table 2. Per scenario, meanTrust - D (seeds 2000-2029; Holm over the stored 28-test family per metric (2 pairs x 14 scenarios))

| scenario | D delivery | delivery diff [95% CI] | Holm p | energy/offered msg diff [J, 95% CI] | Holm p |
|---|---|---|---|---|---|
| black_hole | 0.998 | +0.000 [+0.000, +0.000] | 1 | +0.000 [+0.000, +0.000] | 1 |
| changing_quality | 0.983 | +0.000 [+0.000, +0.000] | 1 | +0.000 [+0.000, +0.000] | 1 |
| competing_flows | 0.981 | +0.000 [+0.000, +0.000] | 1 | +0.000 [+0.000, +0.000] | 1 |
| congested | 0.994 | +0.000 [+0.000, +0.000] | 1 | +0.000 [+0.000, +0.000] | 1 |
| good_low | 0.998 | +0.000 [+0.000, +0.000] | 1 | +0.000 [+0.000, +0.000] | 1 |
| grey_hole | 0.996 | +0.000 [+0.000, +0.000] | 1 | +0.000 [+0.000, +0.000] | 1 |
| grey_hole_poor (poor-link) | 0.552 | +0.110 [+0.044, +0.177] | 0.054 | +0.144 [+0.085, +0.203] | 0.00037 |
| malicious_congested | 0.954 | +0.000 [+0.000, +0.000] | 1 | +0.000 [+0.000, +0.000] | 1 |
| malicious_relay | 0.992 | +0.000 [+0.000, +0.000] | 1 | +0.002 [-0.002, +0.005] | 1 |
| node_failure | 0.994 | +0.000 [+0.000, +0.000] | 1 | +0.000 [+0.000, +0.000] | 1 |
| poor_congested (poor-link) | 0.583 | +0.081 [+0.037, +0.126] | 0.021 | +0.218 [+0.136, +0.300] | 0.00013 |
| poor_low (poor-link) | 0.592 | +0.081 [+0.038, +0.125] | 0.018 | +0.101 [+0.044, +0.158] | 0.012 |
| poor_mid (poor-link) | 0.938 | +0.013 [-0.012, +0.037] | 1 | +0.096 [+0.056, +0.136] | 0.00046 |
| sudden_degradation | 0.983 | +0.000 [+0.000, +0.000] | 1 | +0.002 [-0.002, +0.007] | 1 |

### Table 3. Exploratory selection data (seeds 1000-1029, 14 scenarios): macro means; differences vs D are descriptive (variant chosen from these data)

| config | delivery | energy/offered msg [J] | latency [s] | retx | residual loss | malicious drops/copy | decide ms (parallel run) |
|---|---|---|---|---|---|---|---|
| D | 0.8876 (0.8751-0.9002) | 1.222 (1.202-1.241) | 0.2481 (0.2394-0.2568) | 125.0 (114.6-135.3) | 0.0305 (0.0249-0.0361) | 0.0108 (0.0085-0.0131) | 1.9 (1.8-1.9) |
| D+ | 0.8664 (0.8531-0.8796) | 1.185 (1.167-1.204) | 0.2469 (0.2382-0.2555) | 125.5 (116.1-134.9) | 0.0498 (0.0440-0.0557) | 0.0143 (0.0127-0.0159) | 2.2 (2.2-2.3) |
| U-noUQ-K1 | 0.8857 (0.8742-0.8973) | 1.320 (1.302-1.337) | 0.2229 (0.2136-0.2322) | 111.6 (101.4-121.7) | 0.0354 (0.0291-0.0417) | 0.0095 (0.0078-0.0111) | 5.2 (4.9-5.4) |
| U-noUQ-meanTrust | 0.9076 (0.8957-0.9195) | 1.253 (1.233-1.272) | 0.2464 (0.2373-0.2554) | 111.0 (100.8-121.1) | 0.0206 (0.0164-0.0248) | 0.0107 (0.0084-0.0130) | 4.7 (4.5-4.8) |
| U-noUQ | 0.9055 (0.8933-0.9177) | 1.364 (1.347-1.382) | 0.2205 (0.2114-0.2295) | 99.7 (90.0-109.3) | 0.0214 (0.0176-0.0251) | 0.0106 (0.0091-0.0120) | 8.1 (8.0-8.3) |
| U-full | 0.9019 (0.8915-0.9124) | 1.805 (1.783-1.827) | 0.1687 (0.1618-0.1756) | 58.9 (54.0-63.7) | 0.0409 (0.0352-0.0465) | 0.0274 (0.0249-0.0299) | 11.0 (10.8-11.2) |
| D-oracle | 0.9326 (0.9155-0.9497) | 0.959 (0.937-0.981) | 0.2118 (0.2019-0.2216) | 67.2 (54.9-79.4) | 0.0239 (0.0193-0.0284) | 0.0016 (0.0012-0.0020) | 1.7 (1.7-1.8) |

### Table 4. Ablation / decomposition (paired macro differences, 95% CI)

| contrast | data | delivery | energy/offered msg [J] | latency [s] | status |
|---|---|---|---|---|---|
| joint K=3 vs K=1 (trust LCB on) | seeds 1000-1029 | +0.0198 [+0.0123, +0.0273] | +0.045 [+0.035, +0.054] | -0.0025 [-0.0067, +0.0018] | pre-declared decomposition (V3) |
| trust credible bound vs posterior mean (K=3) | seeds 1000-1029 | -0.0021 [-0.0105, +0.0063] | +0.112 [+0.100, +0.123] | -0.0259 [-0.0318, -0.0200] | pre-declared decomposition (V3) |
| U-full (+uncertainty margin) - D | seeds 1000-1029 | +0.0143 [+0.0030, +0.0256] | +0.583 [+0.561, +0.605] | -0.0794 [-0.0850, -0.0739] | pre-declared V5 |
| D+ (trend twin) - D | seeds 1000-1029 | -0.0213 [-0.0329, -0.0096] | -0.037 [-0.051, -0.022] | -0.0012 [-0.0072, +0.0047] | reference |
| D-oracle (nowcast oracle) - D | seeds 1000-1029 | +0.0449 [+0.0297, +0.0601] | -0.263 [-0.278, -0.248] | -0.0363 [-0.0436, -0.0290] | diagnostic bound, not deployable |
| U-noUQ-K1 - D | seeds 400-419 | +0.0016 [-0.0082, +0.0114] | +0.104 [+0.084, +0.125] | -0.0273 [-0.0353, -0.0193] | diagnostic sweep (no selection from it) |
| U-noUQ-K2 - D | seeds 400-419 | +0.0150 [+0.0027, +0.0272] | +0.145 [+0.124, +0.166] | -0.0307 [-0.0389, -0.0224] | diagnostic sweep (no selection from it) |
| U-noUQ - D | seeds 400-419 | +0.0225 [+0.0112, +0.0339] | +0.155 [+0.135, +0.175] | -0.0283 [-0.0391, -0.0176] | diagnostic sweep (no selection from it) |
| U-noUQ-K5 - D | seeds 400-419 | +0.0268 [+0.0166, +0.0370] | +0.158 [+0.138, +0.177] | -0.0266 [-0.0373, -0.0159] | diagnostic sweep (no selection from it) |
| U-noUQ-q05 - D | seeds 400-419 | +0.0196 [+0.0090, +0.0303] | +0.199 [+0.177, +0.222] | -0.0381 [-0.0484, -0.0277] | diagnostic sweep (no selection from it) |
| U-noUQ-q25 - D | seeds 400-419 | +0.0147 [+0.0045, +0.0249] | +0.080 [+0.067, +0.093] | -0.0070 [-0.0156, +0.0015] | diagnostic sweep (no selection from it) |
| U-noUQ-meanTrust - D | seeds 400-419 | +0.0190 [+0.0110, +0.0270] | +0.044 [+0.032, +0.056] | -0.0023 [-0.0078, +0.0033] | diagnostic sweep (no selection from it) |

### Table 5. Matched-energy comparison (macro delivery of the candidate minus delivery of D at the same energy, interpolated on D's target-sweep curve; bootstrap over seeds)

| candidate | target | candidate delivery | energy [J] | D delivery at same energy | gain [95% bootstrap CI] |
|---|---|---|---|---|---|
| U-noUQ-meanTrust (seeds 2000-2029) | 0.9 | 0.8839 | 1.173 | 0.8772 | +0.0067 [-0.0037, +0.0153] |
| U-noUQ-meanTrust (seeds 2000-2029) | 0.95 | 0.9013 | 1.198 | 0.8899 | +0.0115 [-0.0008, +0.0202] |
| U-noUQ-meanTrust (seeds 2000-2029) | 0.99 | 0.9159 | 1.249 | 0.8984 | +0.0175 [+0.0120, +0.0228] |
| U-noUQ-meanTrust (seeds 2000-2029) | 0.999 | 0.9238 | 1.406 | 0.9060 | +0.0179 [+0.0120, +0.0236] |
| U-noUQ-meanTrust (seeds 2000-2029) | 0.9999 | 0.9243 | 1.516 | - | outside D's energy range |
| U-noUQ (seeds 1000-1029) | 0.9 | 0.8897 | 1.266 | 0.8892 | +0.0006 [-0.0104, +0.0120] |
| U-noUQ (seeds 1000-1029) | 0.95 | 0.8967 | 1.308 | 0.8906 | +0.0061 [-0.0038, +0.0139] |
| U-noUQ (seeds 1000-1029) | 0.99 | 0.9055 | 1.364 | 0.8923 | +0.0132 [+0.0042, +0.0205] |
| U-noUQ (seeds 1000-1029) | 0.999 | 0.9094 | 1.562 | - | outside D's energy range |
| U-noUQ (seeds 1000-1029) | 0.9999 | 0.9125 | 1.694 | - | outside D's energy range |

### Table 6. PHY-coupled runs (macro of 4 variants; delivery; 30 seeds each)

| experiment | seeds | contrast | delivery diff [95% CI] | p (unadjusted) | energy per offered msg diff [J] |
|---|---|---|---|---|---|
| v2_phy_b | 2000-2029 | U-noUQ-meanTrust - D | +0.0000 [-0.0055, +0.0055] | 1 | +0.00006 [-0.00068, +0.00080] |
| v_phy | 1000-1029 | U-noUQ - D | +0.0016 [-0.0075, +0.0107] | 0.73 | +0.00026 [-0.00013, +0.00065] |
| v_phy | 1000-1029 | U-full - D | +0.0130 [-0.0014, +0.0275] | 0.076 | +0.00038 [+0.00000, +0.00077] |

PHY per variant, v2_phy_b (delivery, D mean / meanTrust - D [95% CI]):

* integrated: D 0.754; -0.0104 [-0.0267, +0.0059]
* mobility_tracking: D 0.988; +0.0021 [-0.0022, +0.0063]
* phy_mimo_ris: D 0.869; +0.0021 [-0.0135, +0.0177]
* thz_ris: D 0.908; +0.0063 [-0.0050, +0.0175]

### Table 7. Slicing and mMTC fairness (mobility_tracking, seeds 1000-1029, 8 mMTC devices): mean over seeds [95% CI]

| controller | mode | URLLC QoS | mMTC QoS | mMTC min device share | mMTC Jain | URLLC rejected / run | mMTC rejected / run |
|---|---|---|---|---|---|---|---|
| D | agnostic | 0.789 [0.764, 0.814] | 0.998 [0.996, 1.000] | 0.960 [0.948, 0.971] | 0.997 [0.996, 0.997] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| D | slice-aware | 0.810 [0.784, 0.836] | 0.971 [0.960, 0.982] | 0.904 [0.873, 0.935] | 0.993 [0.990, 0.997] | 0.30 [0.13, 0.47] | 0.17 [0.03, 0.31] |
| U-noUQ | agnostic | 0.793 [0.768, 0.819] | 0.997 [0.994, 0.999] | 0.957 [0.941, 0.973] | 0.997 [0.996, 0.997] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| U-noUQ | slice-aware | 0.816 [0.789, 0.842] | 0.974 [0.965, 0.982] | 0.874 [0.839, 0.908] | 0.993 [0.990, 0.995] | 0.30 [0.13, 0.47] | 0.17 [0.03, 0.31] |

Slice-aware minus slice-agnostic, paired over seeds (Holm over the declared 40-contrast S1 family, taken from results/phase3/s_main/analysis.json; point estimates and CIs recomputed here and asserted equal to the stored values):

| controller | slice | metric | diff [95% CI] | p unadjusted | p (Holm, 40) |
|---|---|---|---|---|---|
| D | URLLC | qos_success_rate | +0.021 [+0.013, +0.029] | 1.1e-05 | 0.00036 |
| D | mMTC | qos_success_rate | -0.027 [-0.038, -0.016] | 2.7e-05 | 0.00081 |
| D | mMTC | min_share | -0.056 [-0.087, -0.024] | 0.0011 | 0.029 |
| D | mMTC | jain | -0.003 [-0.007, +0.000] | 0.052 | 0.85 |
| U-noUQ | URLLC | qos_success_rate | +0.022 [+0.014, +0.031] | 4.4e-06 | 0.00015 |
| U-noUQ | mMTC | qos_success_rate | -0.023 [-0.032, -0.014] | 1.6e-05 | 0.00048 |
| U-noUQ | mMTC | min_share | -0.083 [-0.121, -0.046] | 9.1e-05 | 0.0026 |
| U-noUQ | mMTC | jain | -0.004 [-0.007, -0.001] | 0.0079 | 0.17 |

### Table 8. Controller decision time (wall clock inside `policy.decide`, single process, ms per first decision, median of 24 runs; separate benchmarks, absolute values machine/load dependent)

| config | benchmark A (Phase 3) | benchmark B (Phase 4) |
|---|---|---|
| D | 1.68 | 1.04 |
| D+ | 1.95 | - |
| U-noUQ-meanTrust | - | 2.92 |
| U-noUQ | 6.08 | 4.54 |
| U-full | 7.30 | - |
