# Matched-energy comparison U-noUQ vs D (v_pareto, n=30 seeds, bootstrap 500)

| point | delivery | energy/offered msg [J] | b delivery at same energy | delivery gain [95% CI] | b energy at same delivery | energy saving [95% CI] |
|---|---|---|---|---|---|---|
| U-noUQ@0.9 | 0.8897 | 1.2659 | 0.8892 | +0.0006 [-0.0104, +0.0120] | 1.2827 | +0.017 [-0.068, +0.127] |
| U-noUQ@0.95 | 0.8967 | 1.3077 | 0.8906 | +0.0061 [-0.0038, +0.0139] | - | out of range |
| U-noUQ@0.99 | 0.9055 | 1.3642 | 0.8923 | +0.0132 [+0.0042, +0.0205] | - | out of range |
| U-noUQ@0.999 | 0.9094 | 1.5615 | - | out of range | - | out of range |
| U-noUQ@0.9999 | 0.9125 | 1.6944 | - | out of range | - | out of range |

Targets with a matched-energy delivery gain whose 95% lower bound is > 0: **1** (declared criterion: >= 2 of 5).

Reference points:

* U-noUQ@0.9: delivery 0.8897, energy 1.266 J
* U-noUQ@0.95: delivery 0.8967, energy 1.308 J
* U-noUQ@0.99: delivery 0.9055, energy 1.364 J
* U-noUQ@0.999: delivery 0.9094, energy 1.562 J
* U-noUQ@0.9999: delivery 0.9125, energy 1.694 J
* D@0.9: delivery 0.8512, energy 1.146 J
* D@0.95: delivery 0.8682, energy 1.171 J
* D@0.99: delivery 0.8876, energy 1.222 J
* D@0.999: delivery 0.8923, energy 1.357 J
* D@0.9999: delivery 0.8927, energy 1.450 J