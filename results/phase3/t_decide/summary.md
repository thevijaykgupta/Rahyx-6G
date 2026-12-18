# Decision time (wall clock, single process, ms per FIRST decision of a message; includes twin/estimator calls made inside decide)

| config | median | IQR | max | n runs |
|---|---|---|---|---|
| D | 1.68 | 1.49-1.78 | 3.04 | 24 |
| D+ | 1.95 | 1.68-2.05 | 4.18 | 24 |
| U-noUQ | 6.08 | 5.59-6.50 | 8.80 | 24 |
| U-full | 7.30 | 6.35-7.67 | 8.32 | 24 |

Caveat: machine-dependent wall-clock; 16-node grid; relative ordering is the meaningful part.