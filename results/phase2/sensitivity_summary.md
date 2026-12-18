# Experiment 10 summary (grey_hole, sudden_degradation, congested; seeds 0-19; target 0.99)

| setting | delivery | energy/deliv. msg [J] | latency [s] | runs |
|---|---|---|---|---|
| D (reference) | 0.976 | 0.947 | 0.179 | 60 |
| U-noUQ (reference) | 0.983 | 1.057 | 0.149 | 60 |
| U-full default (alpha .1, w 2s) | 1.000 | 1.577 | 0.112 | 60 |
| alpha 0.05 | 1.000 | 1.577 | 0.112 | 60 |
| alpha 0.2 | 0.994 | 1.478 | 0.118 | 60 |
| window 1 s | 1.000 | 1.583 | 0.111 | 60 |
| window 4 s | 0.996 | 1.566 | 0.113 | 60 |
| twin error sigma 0.1 | 1.000 | 1.705 | 0.103 | 60 |
| twin error sigma 0.2 | 1.000 | 1.755 | 0.099 | 60 |
| twin bias -0.1 (optimistic) | 0.983 | 1.080 | 0.147 | 60 |
| twin bias +0.1 (pessimistic) | 1.000 | 1.966 | 0.089 | 60 |
