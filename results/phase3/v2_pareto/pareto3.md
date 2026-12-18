# Matched-energy comparison U-noUQ-meanTrust vs D (v2_pareto, n=30 seeds, bootstrap 500)

| point | delivery | energy/offered msg [J] | b delivery at same energy | delivery gain [95% CI] | b energy at same delivery | energy saving [95% CI] |
|---|---|---|---|---|---|---|
| U-noUQ-meanTrust@0.9 | 0.8839 | 1.1728 | 0.8772 | +0.0067 [-0.0037, +0.0153] | 1.1861 | +0.013 [-0.008, +0.040] |
| U-noUQ-meanTrust@0.95 | 0.9013 | 1.1979 | 0.8899 | +0.0115 [-0.0008, +0.0202] | 1.3269 | +0.129 [-0.002, +0.163] |
| U-noUQ-meanTrust@0.99 | 0.9159 | 1.2493 | 0.8984 | +0.0175 [+0.0120, +0.0228] | - | out of range |
| U-noUQ-meanTrust@0.999 | 0.9238 | 1.4062 | 0.9060 | +0.0179 [+0.0120, +0.0236] | - | out of range |
| U-noUQ-meanTrust@0.9999 | 0.9243 | 1.5160 | - | out of range | - | out of range |

Targets with a matched-energy delivery gain whose 95% lower bound is > 0: **2** (declared criterion: >= 2 of 5).

Reference points:

* U-noUQ-meanTrust@0.9: delivery 0.8839, energy 1.173 J
* U-noUQ-meanTrust@0.95: delivery 0.9013, energy 1.198 J
* U-noUQ-meanTrust@0.99: delivery 0.9159, energy 1.249 J
* U-noUQ-meanTrust@0.999: delivery 0.9238, energy 1.406 J
* U-noUQ-meanTrust@0.9999: delivery 0.9243, energy 1.516 J
* D@0.9: delivery 0.8656, energy 1.148 J
* D@0.95: delivery 0.8777, energy 1.174 J
* D@0.99: delivery 0.8955, energy 1.209 J
* D@0.999: delivery 0.9060, energy 1.354 J
* D@0.9999: delivery 0.9027, energy 1.450 J