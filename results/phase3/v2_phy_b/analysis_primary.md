# Analysis v2_phy_b (target 0.99); seeds 2000..2029 (n=30)

## Means (sd) of delivery

| scenario | D | U-noUQ-meanTrust |
|---|---|---|
| integrated | 0.754 (0.137) | 0.744 (0.151) |
| mobility_tracking | 0.988 (0.030) | 0.990 (0.024) |
| phy_mimo_ris | 0.869 (0.125) | 0.871 (0.114) |
| thz_ris | 0.908 (0.103) | 0.915 (0.104) |

## Means (sd) of energy_j_per_offered_msg

| scenario | D | U-noUQ-meanTrust |
|---|---|---|
| integrated | 0.022 (0.010) | 0.022 (0.009) |
| mobility_tracking | 0.004 (0.001) | 0.004 (0.001) |
| phy_mimo_ris | 0.006 (0.002) | 0.006 (0.002) |
| thz_ris | 0.000 (0.000) | 0.000 (0.000) |

## Means (sd) of latency_s

| scenario | D | U-noUQ-meanTrust |
|---|---|---|
| integrated | 0.403 (0.330) | 0.377 (0.318) |
| mobility_tracking | 0.113 (0.020) | 0.111 (0.019) |
| phy_mimo_ris | 0.160 (0.177) | 0.156 (0.186) |
| thz_ris | 0.109 (0.095) | 0.110 (0.089) |

## Macro (mean over scenarios per seed; paired over seeds; Holm over pair x metric)

| metric | pair | mean x | mean y | diff [95% CI] | d_z | p_t (Holm) |
|---|---|---|---|---|---|---|
| delivery | U-noUQ-meanTrust:D | 0.8797 | 0.8797 | +0.0000 [-0.0055, +0.0055] | +0.00 | 1 (1) |
| energy_j_per_offered_msg | U-noUQ-meanTrust:D | 0.0081 | 0.0080 | +0.0001 [-0.0007, +0.0008] | +0.03 | 0.868 (1) |
| latency_s | U-noUQ-meanTrust:D | 0.1886 | 0.1961 | -0.0075 [-0.0212, +0.0062] | -0.20 | 0.272 (1) |
| retx | U-noUQ-meanTrust:D | 102.2083 | 107.8333 | **-5.6250 [-9.3850, -1.8650]** | -0.56 | 0.00474 (0.0237) |
| malicious_exposure | U-noUQ-meanTrust:D | 0.0157 | 0.0161 | -0.0005 [-0.0033, +0.0023] | -0.06 | 0.736 (1) |

## Paired per scenario: delivery (Holm over scenario x pair)

| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |
|---|---|---|---|---|---|---|
| integrated | U-noUQ-meanTrust:D | 30 | -0.0104 [-0.0267, +0.0059] | -0.24 | 0.202 (0.807) | 0.19 (0.759) |
| mobility_tracking | U-noUQ-meanTrust:D | 30 | +0.0021 [-0.0022, +0.0063] | +0.18 | 0.326 (0.807) | 0.317 (0.771) |
| phy_mimo_ris | U-noUQ-meanTrust:D | 30 | +0.0021 [-0.0135, +0.0177] | +0.05 | 0.787 (0.807) | 0.725 (0.771) |
| thz_ris | U-noUQ-meanTrust:D | 30 | +0.0063 [-0.0050, +0.0175] | +0.21 | 0.264 (0.807) | 0.257 (0.771) |

## Paired per scenario: energy_j_per_offered_msg (Holm over scenario x pair)

| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |
|---|---|---|---|---|---|---|
| integrated | U-noUQ-meanTrust:D | 30 | +0.0002 [-0.0028, +0.0031] | +0.02 | 0.906 (1) | 0.91 (1) |
| mobility_tracking | U-noUQ-meanTrust:D | 30 | **-0.0001 [-0.0002, -0.0000]** | -0.55 | 0.00515 (0.0206) | 0.00521 (0.0209) |
| phy_mimo_ris | U-noUQ-meanTrust:D | 30 | +0.0002 [-0.0000, +0.0004] | +0.31 | 0.101 (0.302) | 0.0479 (0.144) |
| thz_ris | U-noUQ-meanTrust:D | 30 | -0.0000 [-0.0000, +0.0000] | -0.02 | 0.901 (1) | 0.929 (1) |

## Paired per scenario: latency_s (Holm over scenario x pair)

| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |
|---|---|---|---|---|---|---|
| integrated | U-noUQ-meanTrust:D | 30 | -0.0259 [-0.0794, +0.0276] | -0.18 | 0.33 (0.871) | 0.639 (0.639) |
| mobility_tracking | U-noUQ-meanTrust:D | 30 | -0.0019 [-0.0039, +0.0002] | -0.34 | 0.0744 (0.298) | 0.109 (0.438) |
| phy_mimo_ris | U-noUQ-meanTrust:D | 30 | -0.0037 [-0.0108, +0.0033] | -0.20 | 0.29 (0.871) | 0.122 (0.438) |
| thz_ris | U-noUQ-meanTrust:D | 30 | +0.0015 [-0.0021, +0.0051] | +0.15 | 0.407 (0.871) | 0.169 (0.438) |

## Paired per scenario: retx (Holm over scenario x pair)

| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |
|---|---|---|---|---|---|---|
| integrated | U-noUQ-meanTrust:D | 30 | -9.7000 [-21.5497, +2.1497] | -0.31 | 0.105 (0.315) | 0.107 (0.322) |
| mobility_tracking | U-noUQ-meanTrust:D | 30 | -3.2333 [-6.0202, -0.4465] | -0.43 | 0.0245 (0.098) | 0.00582 (0.0233) |
| phy_mimo_ris | U-noUQ-meanTrust:D | 30 | -4.7000 [-11.8141, +2.4141] | -0.25 | 0.187 (0.374) | 0.247 (0.494) |
| thz_ris | U-noUQ-meanTrust:D | 30 | -4.8667 [-12.4363, +2.7030] | -0.24 | 0.199 (0.374) | 0.374 (0.494) |

## Paired per scenario: malicious_exposure (Holm over scenario x pair)

| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |
|---|---|---|---|---|---|---|
| integrated | U-noUQ-meanTrust:D | 30 | -0.0019 [-0.0131, +0.0094] | -0.06 | 0.736 (1) | 0.823 (1) |
| mobility_tracking | U-noUQ-meanTrust:D | 30 | +0.0000 [+0.0000, +0.0000] | +0.00 | 1 (1) | 1 (1) |
| phy_mimo_ris | U-noUQ-meanTrust:D | 30 | +0.0000 [+0.0000, +0.0000] | +0.00 | 1 (1) | 1 (1) |
| thz_ris | U-noUQ-meanTrust:D | 30 | +0.0000 [+0.0000, +0.0000] | +0.00 | 1 (1) | 1 (1) |
