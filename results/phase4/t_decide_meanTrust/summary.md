# Decision time (wall clock, single process, ms per FIRST decision of a message; includes twin/estimator calls made inside decide)

| config | median | IQR | max | n runs |
|---|---|---|---|---|
| D | 1.04 | 0.94-1.20 | 1.48 | 24 |
| U-noUQ-meanTrust | 2.92 | 2.64-3.31 | 3.99 | 24 |
| U-noUQ | 4.54 | 3.70-5.06 | 6.40 | 24 |

Caveat: machine-dependent wall-clock; 16-node grid; relative ordering is the meaningful part.