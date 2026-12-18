# Pooled-calibration diagnostic (25172 scored forecasts, 8 scenarios x 20 seeds, target coverage 0.9)

| bound | coverage (all) | coverage t<=20 s | coverage t>20 s | mean width over point | mean width t<=20 s |
|---|---|---|---|---|---|
| fixed | 0.882 | 0.877 | 0.888 | 0.050 | 0.050 |
| aci | 0.885 | 0.877 | 0.894 | 0.065 | 0.050 |
| pooled | 0.897 | 0.888 | 0.908 | 0.104 | 0.093 |

Pooled coverage by scenario: good_low 0.90, congested 0.91, poor_congested 0.86, malicious_relay 0.92, competing_flows 0.92, sudden_degradation 0.90, grey_hole 0.90, black_hole 0.90
Fixed coverage by scenario:  good_low 0.94, congested 0.94, poor_congested 0.62, malicious_relay 0.95, competing_flows 0.94, sudden_degradation 0.92, grey_hole 0.93, black_hole 0.94