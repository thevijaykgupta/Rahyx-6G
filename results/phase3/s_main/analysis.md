# Slicing + mMTC fairness (n=30 seeds 1000-1029; 8 mMTC devices; Holm over 40 contrasts)

Means (all seeds):

| controller | mode | eMBB QoS | URLLC QoS | mMTC QoS | mMTC Jain | mMTC min share | URLLC rejected | mMTC rejected |
|---|---|---|---|---|---|---|---|---|
| D | agnostic | 0.997 | 0.789 | 0.998 | 0.997 | 0.960 | 0.0 | 0.0 |
| D | slice-aware | 0.980 | 0.810 | 0.971 | 0.993 | 0.904 | 0.3 | 0.2 |
| U-noUQ | agnostic | 0.997 | 0.793 | 0.997 | 0.997 | 0.957 | 0.0 | 0.0 |
| U-noUQ | slice-aware | 0.997 | 0.816 | 0.974 | 0.993 | 0.874 | 0.3 | 0.2 |

| contrast | slice | metric | a | b | diff [95% CI] | d_z | p (Holm) |
|---|---|---|---|---|---|---|---|
| aware-agnostic (D) | eMBB | qos_success_rate | 0.980 | 0.997 | -0.017 [-0.033, -0.001] | -0.41 | 0.0335 (0.604) |
| aware-agnostic (D) | eMBB | energy_j | 0.033 | 0.036 | **-0.003 [-0.003, -0.002]** | -1.14 | 8.31e-07 (2.99e-05) |
| aware-agnostic (D) | URLLC | qos_success_rate | 0.810 | 0.789 | **+0.021 [+0.013, +0.029]** | +0.97 | 1.14e-05 (0.000364) |
| aware-agnostic (D) | URLLC | energy_j | 0.007 | 0.004 | **+0.003 [+0.003, +0.004]** | +3.81 | 5.33e-19 (2.13e-17) |
| aware-agnostic (D) | URLLC | rejected | 0.300 | 0.000 | **+0.300 [+0.126, +0.474]** | +0.64 | 0.00143 (0.0371) |
| aware-agnostic (D) | mMTC | qos_success_rate | 0.971 | 0.998 | **-0.027 [-0.038, -0.016]** | -0.91 | 2.69e-05 (0.000808) |
| aware-agnostic (D) | mMTC | jain | 0.993 | 0.997 | -0.003 [-0.007, +0.000] | -0.37 | 0.052 (0.852) |
| aware-agnostic (D) | mMTC | min_share | 0.904 | 0.960 | **-0.056 [-0.087, -0.024]** | -0.66 | 0.00106 (0.0285) |
| aware-agnostic (D) | mMTC | rejected | 0.167 | 0.000 | +0.167 [+0.025, +0.308] | +0.44 | 0.0226 (0.452) |
| aware-agnostic (D) | mMTC | energy_j | 0.001 | 0.002 | **-0.001 [-0.001, -0.000]** | -1.39 | 2.26e-08 (8.37e-07) |
| aware-agnostic (U-noUQ) | eMBB | qos_success_rate | 0.997 | 0.997 | +0.000 [-0.008, +0.009] | +0.01 | 0.952 (1) |
| aware-agnostic (U-noUQ) | eMBB | energy_j | 0.034 | 0.038 | **-0.004 [-0.005, -0.002]** | -1.00 | 6.28e-06 (0.000207) |
| aware-agnostic (U-noUQ) | URLLC | qos_success_rate | 0.816 | 0.793 | **+0.022 [+0.014, +0.031]** | +1.03 | 4.35e-06 (0.000148) |
| aware-agnostic (U-noUQ) | URLLC | energy_j | 0.007 | 0.004 | **+0.003 [+0.002, +0.003]** | +3.07 | 1.64e-16 (6.41e-15) |
| aware-agnostic (U-noUQ) | URLLC | rejected | 0.300 | 0.000 | **+0.300 [+0.126, +0.474]** | +0.64 | 0.00143 (0.0371) |
| aware-agnostic (U-noUQ) | mMTC | qos_success_rate | 0.974 | 0.997 | **-0.023 [-0.032, -0.014]** | -0.94 | 1.56e-05 (0.000483) |
| aware-agnostic (U-noUQ) | mMTC | jain | 0.993 | 0.997 | -0.004 [-0.007, -0.001] | -0.52 | 0.00793 (0.174) |
| aware-agnostic (U-noUQ) | mMTC | min_share | 0.874 | 0.957 | **-0.083 [-0.121, -0.046]** | -0.83 | 9.08e-05 (0.00263) |
| aware-agnostic (U-noUQ) | mMTC | rejected | 0.167 | 0.000 | +0.167 [+0.025, +0.308] | +0.44 | 0.0226 (0.452) |
| aware-agnostic (U-noUQ) | mMTC | energy_j | 0.001 | 0.002 | **-0.001 [-0.001, -0.001]** | -1.99 | 8.76e-12 (3.33e-10) |
| U-noUQ-D (agnostic) | eMBB | qos_success_rate | 0.997 | 0.997 | +0.000 [+0.000, +0.000] | +0.00 | 1 (1) |
| U-noUQ-D (agnostic) | eMBB | energy_j | 0.038 | 0.036 | +0.002 [+0.001, +0.003] | +0.57 | 0.00425 (0.102) |
| U-noUQ-D (agnostic) | URLLC | qos_success_rate | 0.793 | 0.789 | +0.004 [-0.006, +0.014] | +0.15 | 0.415 (1) |
| U-noUQ-D (agnostic) | URLLC | energy_j | 0.004 | 0.004 | **+0.000 [+0.000, +0.001]** | +0.74 | 0.000354 (0.00991) |
| U-noUQ-D (agnostic) | URLLC | rejected | 0.000 | 0.000 | +0.000 [+0.000, +0.000] | +0.00 | 1 (1) |
| U-noUQ-D (agnostic) | mMTC | qos_success_rate | 0.997 | 0.998 | -0.002 [-0.005, +0.001] | -0.20 | 0.275 (1) |
| U-noUQ-D (agnostic) | mMTC | jain | 0.997 | 0.997 | -0.000 [-0.001, +0.000] | -0.07 | 0.723 (1) |
| U-noUQ-D (agnostic) | mMTC | min_share | 0.957 | 0.960 | -0.003 [-0.022, +0.016] | -0.05 | 0.767 (1) |
| U-noUQ-D (agnostic) | mMTC | rejected | 0.000 | 0.000 | +0.000 [+0.000, +0.000] | +0.00 | 1 (1) |
| U-noUQ-D (agnostic) | mMTC | energy_j | 0.002 | 0.002 | **+0.000 [+0.000, +0.000]** | +1.06 | 2.6e-06 (9.11e-05) |
| U-noUQ-D (aware) | eMBB | qos_success_rate | 0.997 | 0.980 | +0.018 [+0.004, +0.031] | +0.49 | 0.0117 (0.246) |
| U-noUQ-D (aware) | eMBB | energy_j | 0.034 | 0.033 | +0.001 [-0.001, +0.003] | +0.24 | 0.199 (1) |
| U-noUQ-D (aware) | URLLC | qos_success_rate | 0.816 | 0.810 | +0.006 [-0.000, +0.012] | +0.35 | 0.0669 (1) |
| U-noUQ-D (aware) | URLLC | energy_j | 0.007 | 0.007 | -0.000 [-0.000, +0.000] | -0.22 | 0.228 (1) |
| U-noUQ-D (aware) | URLLC | rejected | 0.300 | 0.300 | +0.000 [+0.000, +0.000] | +0.00 | 1 (1) |
| U-noUQ-D (aware) | mMTC | qos_success_rate | 0.974 | 0.971 | +0.002 [-0.006, +0.010] | +0.11 | 0.56 (1) |
| U-noUQ-D (aware) | mMTC | jain | 0.993 | 0.993 | -0.001 [-0.002, +0.001] | -0.12 | 0.507 (1) |
| U-noUQ-D (aware) | mMTC | min_share | 0.874 | 0.904 | -0.030 [-0.061, +0.000] | -0.37 | 0.0501 (0.852) |
| U-noUQ-D (aware) | mMTC | rejected | 0.167 | 0.167 | +0.000 [+0.000, +0.000] | +0.00 | 1 (1) |
| U-noUQ-D (aware) | mMTC | energy_j | 0.001 | 0.001 | -0.000 [-0.000, -0.000] | -0.55 | 0.00551 (0.127) |