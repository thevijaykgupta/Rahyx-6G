# Phase 3 audit: independent recomputation of Phase 2

e_main rows 2640; errors 0; cells [30] seeds each; seeds 0-29; targets [0.99]

## Macro means (recomputed)

```
               delivery  energy_j_per_delivered_msg  latency_s     retx  malicious_exposure  feedback_bytes  decide_ms
config                                                                                                                
A                 0.456                       3.969      0.226  290.179               0.265        1478.908        NaN
B                 0.724                       2.421      0.237  138.625               0.058         829.342        NaN
C                 0.855                       2.011      0.231  131.192               0.252         703.325        NaN
D                 0.933                       1.406      0.219   86.717               0.015         500.683        NaN
D+                0.904                       1.537      0.221  102.029               0.017         548.692        NaN
U-K1              0.923                       2.199      0.154   49.658               0.036         302.300     17.336
U-drift           0.936                       1.610      0.186   66.250               0.016         377.908     25.071
U-full            0.939                       2.094      0.144   40.012               0.040         247.375     33.464
U-noConformal     0.942                       1.528      0.189   69.733               0.016         379.025     30.184
U-noTrustLCB      0.938                       1.933      0.155   44.283               0.038         278.533     24.677
U-noUQ            0.939                       1.502      0.194   73.862               0.013         398.750     30.107
```

Rows with undefined energy/delivered msg (nothing delivered): {'A': 18, 'B': 13}

Energy per OFFERED message (unconditional, macro): A 0.835, B 0.845, C 1.327, D 1.063, D+ 1.072, U-K1 1.527, U-drift 1.241, U-full 1.692, U-noConformal 1.227, U-noTrustLCB 1.538, U-noUQ 1.200

## Paired tests: independent vs stored analysis_primary.json
256 tests recomputed; mismatches (diff>1e-9 or Holm>1e-6 or n): **0**
* U-full:D delivery: diff range [-0.004, +0.023], Holm-significant (<0.05) in 0/8 scenarios
* U-full:D energy_j_per_delivered_msg: diff range [+0.554, +0.944], Holm-significant (<0.05) in 8/8 scenarios
* U-full:D latency_s: diff range [-0.129, -0.044], Holm-significant (<0.05) in 8/8 scenarios
* U-full:D retx: diff range [-181.333, -18.700], Holm-significant (<0.05) in 7/8 scenarios
* U-full:D malicious_exposure: diff range [+0.000, +0.130], Holm-significant (<0.05) in 2/8 scenarios
* U-noUQ:D delivery: diff range [-0.033, +0.062], Holm-significant (<0.05) in 0/8 scenarios
* U-noUQ:D energy_j_per_delivered_msg: diff range [-0.465, +0.511], Holm-significant (<0.05) in 6/8 scenarios
* U-noUQ:D latency_s: diff range [-0.037, -0.006], Holm-significant (<0.05) in 6/8 scenarios
* U-noUQ:D retx: diff range [-56.267, +25.333], Holm-significant (<0.05) in 7/8 scenarios
* U-noUQ:D malicious_exposure: diff range [-0.030, +0.020], Holm-significant (<0.05) in 2/8 scenarios
* U-full:U-noUQ delivery: diff range [-0.065, +0.029], Holm-significant (<0.05) in 0/8 scenarios
* U-full:U-noUQ energy_j_per_delivered_msg: diff range [+0.125, +1.410], Holm-significant (<0.05) in 7/8 scenarios
* U-full:U-noUQ latency_s: diff range [-0.109, -0.024], Holm-significant (<0.05) in 7/8 scenarios
* U-full:U-noUQ retx: diff range [-125.067, -10.467], Holm-significant (<0.05) in 6/8 scenarios
* U-full:U-noUQ malicious_exposure: diff range [+0.000, +0.110], Holm-significant (<0.05) in 2/8 scenarios
* U-full:D+ delivery: diff range [+0.002, +0.100], Holm-significant (<0.05) in 0/8 scenarios
* U-full:D+ energy_j_per_delivered_msg: diff range [+0.164, +0.836], Holm-significant (<0.05) in 5/8 scenarios
* U-full:D+ latency_s: diff range [-0.109, -0.058], Holm-significant (<0.05) in 8/8 scenarios
* U-full:D+ retx: diff range [-185.367, -17.167], Holm-significant (<0.05) in 8/8 scenarios
* U-full:D+ malicious_exposure: diff range [-0.004, +0.104], Holm-significant (<0.05) in 2/8 scenarios

loss_rate negative in rows: {'C': 56, 'D': 39, 'D+': 46, 'U-K1': 176, 'U-drift': 121, 'U-full': 206, 'U-noConformal': 118, 'U-noTrustLCB': 206, 'U-noUQ': 98} (invalid; Phase 2 documented this)
loss_rate min -0.883 max 0.955

## Pareto (delivery vs energy per OFFERED message)
recomputed front: ['D+@0.9', 'D+@0.95', 'D@0.9', 'D@0.95', 'D@0.99', 'D@0.999', 'U-noUQ@0.95', 'U-noUQ@0.99', 'U-noUQ@0.999']
stored front: ['D+@0.9', 'D+@0.95', 'D@0.9', 'D@0.95', 'D@0.99', 'D@0.999', 'U-noUQ@0.95', 'U-noUQ@0.99', 'U-noUQ@0.999']
match: True
* D@0.99: delivery 0.9331, energy/offered 1.063 J
* U-full@0.99: delivery 0.9385, energy/offered 1.692 J
* U-noUQ@0.99: delivery 0.9391, energy/offered 1.200 J
* D@0.999: delivery 0.9393, energy/offered 1.218 J
* U-noUQ@0.999: delivery 0.9490, energy/offered 1.417 J

Bootstrap (1000 resamples of seeds, same seeds across configs) frequency of front membership:
D+@0.9: 95%, D+@0.95: 95%, D+@0.99: 6%, D@0.9: 66%, D@0.95: 99%, D@0.99: 100%, D@0.999: 29%, U-drift@0.9: 6%, U-drift@0.95: 1%, U-drift@0.99: 2%, U-drift@0.999: 1%, U-full@0.9: 0%, U-full@0.99: 0%, U-full@0.999: 0%, U-noUQ@0.9: 13%, U-noUQ@0.95: 85%, U-noUQ@0.99: 55%, U-noUQ@0.999: 97%