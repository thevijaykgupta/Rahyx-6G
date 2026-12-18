# Analysis of c_congested_load (target 0.99)

## Means (sd) per scenario and configuration

### delivery

| scenario | D | U-full | U-noUQ |
|---|---|---|---|
| competing_flows | 0.947 (0.172) | 0.996 (0.017) | 0.983 (0.059) |
| congested | 0.958 (0.126) | 0.988 (0.035) | 0.963 (0.138) |

### energy_j_per_delivered_msg

| scenario | D | U-full | U-noUQ |
|---|---|---|---|
| competing_flows | 1.305 (1.711) | 1.454 (0.112) | 1.119 (0.482) |
| congested | 0.988 (0.631) | 1.414 (0.147) | 1.080 (0.731) |

## Paired comparisons (diff = first - second; 95% CI of the mean paired difference; Holm over scenario x pair within metric)

### delivery

| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |
|---|---|---|---|---|---|---|
| competing_flows | U-full:D | 30 | +0.0486 [-0.0163, +0.1135] | +0.28 | 0.136 (0.545) | 0.137 (0.502) |
| competing_flows | U-noUQ:D | 30 | +0.0361 [-0.0224, +0.0946] | +0.23 | 0.217 (0.622) | 0.125 (0.502) |
| congested | U-full:D | 30 | +0.0292 [-0.0171, +0.0754] | +0.24 | 0.207 (0.622) | 0.326 (0.652) |
| congested | U-noUQ:D | 30 | +0.0042 [-0.0061, +0.0145] | +0.15 | 0.415 (0.622) | 0.38 (0.652) |

### energy_j_per_delivered_msg

| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |
|---|---|---|---|---|---|---|
| competing_flows | U-full:D | 30 | +0.1491 [-0.4861, +0.7843] | +0.09 | 0.635 (1) | 0.00017 (0.000459) |
| competing_flows | U-noUQ:D | 30 | -0.1867 [-0.8178, +0.4444] | -0.11 | 0.55 (1) | 0.000345 (0.000459) |
| congested | U-full:D | 30 | **+0.4260 [+0.2143, +0.6377]** | +0.75 | 0.000292 (0.00117) | 0.000153 (0.000459) |
| congested | U-noUQ:D | 30 | **+0.0915 [+0.0330, +0.1500]** | +0.58 | 0.00332 (0.00997) | 3.73e-09 (1.49e-08) |

### latency_s

| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |
|---|---|---|---|---|---|---|
| competing_flows | U-full:D | 30 | **-0.1048 [-0.1489, -0.0606]** | -0.89 | 3.82e-05 (0.000115) | 3.73e-09 (1.49e-08) |
| competing_flows | U-noUQ:D | 30 | +0.0054 [-0.0411, +0.0518] | +0.04 | 0.815 (0.815) | 0.0667 (0.0667) |
| congested | U-full:D | 30 | **-0.0855 [-0.1307, -0.0403]** | -0.71 | 0.000574 (0.00115) | 2.08e-05 (4.16e-05) |
| congested | U-noUQ:D | 30 | **-0.0233 [-0.0318, -0.0147]** | -1.02 | 5.12e-06 (2.05e-05) | 1.42e-06 (4.26e-06) |
