# Final remaining limitations (2026-12-18)

1. **Simulation only.** RAHYX-6G is a software simulator, not a standards-compliant 6G stack, and no hardware measurements exist or are claimed.
2. **No ns-3 comparison.** ns-3 is not installed in the environment (WSL Ubuntu has cmake and g++ only). Installing it requires downloading and building external source; this was not done. Substitute: analytic cross-checks (see numerical audit). A matched ns-3 scenario remains future work.
3. **Baselines are re-implemented path metrics**, not complete protocols. Hop count and ETX with fixed ARQ, and a static ETX two-path configuration with fixed FEC, were implemented. AODV/OLSR, capillary multipath routing (Gabrielyan) and spread-FEC scheduling (Kurant) were not reproduced because the transport supports one route plus one disjoint route and no fractional splitting (`PHASE5_EXTERNAL_BASELINE_REPORT.md`).
4. **Post hoc elements.** The meanTrust variant and the poor-link grouping were identified on selection-tier data. Confirmation tiers (E3, E5, E6) use fresh seeds with locally frozen, hash-recorded protocols, but none is an independent registration.
5. **Topology dependence.** The joint gain is positive in grid topologies and absent in the random geometric graphs tested; a static two-path fixed-FEC configuration beats the adaptive controllers there at a higher energy.
6. **Uncertainty twin.** U-full costs ~48% more energy with no Holm-significant gain; only 8.8% of decision-time queries met a calibrated link.
7. **Idealised control plane**, 2-D geometry, free-space RIS cascade, no MAC contention, delivery formula assumes independence.
8. **Decision times** are single-machine Python timings.
9. **Citation support** for related work is at metadata/abstract level except one read in full.
10. Journal article type, page limits and quartile data not verified; paper not submitted.
