# Phase 3 - research-direction decision

Evidence: `docs/PHASE3_DIAGNOSTIC_RESULTS.md`, `docs/PHASE3_AUDIT.md`, `results/phase3/**`. Literature: `results/phase3/literature/VERIFICATION_LOG.md` (abstract pages of 11 papers read, 2 unreadable, plus snippet-only searches). Nothing below is a verified-novelty claim.

## Evidence summary
1. The uncertainty margin does not pay (U-full vs D on fresh seeds: delivery n.s., energy +48%, residual loss worse, exposure +0.017). Its calibration is data-starved by construction (62% of queries hit unobserved links, 9% are calibrated; limiting resource = time windows).
2. The one component with a confirmed benefit is **joint K=3 route x redundancy selection** (V3: +0.020 delivery vs K=1). With posterior-mean trust it is confirmed on independent seeds (V6: +0.0204 [+0.0135, +0.0272], energy +0.040 J [+0.031, +0.050]; V7: matched-energy criterion met at 2/5 targets; dominates D's whole target sweep at 0.99-0.9999). Mechanism: it finds route pairs that make the dual-path option usable in poor-link conditions (dual used 94% vs 54%).
3. The trust credible bound adds +0.11 J for no delivery gain (26 ms latency).
4. The gain exists only where delivery < ~0.97 (poor-link scenarios, +0.08 to +0.11 in 3 of 4); it is absent in the PHY-coupled variants (diff 0.0000).
5. A nowcast channel-state oracle would cut energy 21% (via less redundancy) and raise poor-link delivery from 0.65 to 0.89, but is blind to congestion: estimation quality, not margin padding, is where headroom exists - and the headroom is measured only against the simulator's own channel model.
6. Slicing: slice-aware admission helps URLLC (+0.021) and hurts mMTC (-0.027, min device share -0.056); Jain index saturates (>=0.993). Controller choice is irrelevant there.
7. Multipath + FEC/ARQ redundancy is an established area (search snippets, not opened); no novelty is claimed for the mechanism.

## Directions compared (task 6)
| | Direction | Supported by | Against | Verdict |
|---|---|---|---|---|
| A | Improved uncertainty-aware digital twin | oracle headroom (energy); pooled conformal fixes poor_congested coverage | U-full replicated negative; pooled bound 2x wider; oracle is model-matched and congestion-blind; D+ twin hurts delivery (-0.021) | **Not supported now.** Only a *state-estimation* study (not margins) could be defended, and it risks circularity with the simulator's Gilbert-Elliott model. |
| B | Simpler predictive cross-layer controller without the margin | V6/V7 confirmed on fresh seeds, cheap (+3% energy, no parameters beyond K=3), decomposed mechanism | Gain confined to poor-link regime; no PHY transfer; mechanism not novel; "predictive" element is not what helps | **Supported as a modest, bounded result** (name it for what it is: joint multi-route x redundancy selection). |
| C | Trust-aware joint PHY/network adaptation | trust LCB gives -26 ms latency | no delivery gain; PHY runs show no benefit; beam/RIS not co-optimised | Not supported. |
| D | Multi-objective reliability-energy-latency-security optimisation | Pareto/matched-energy framework is informative; exposure re-measured | existing controller already constrained-optimisation; no new optimiser | Useful as the **evaluation lens**, not as a contribution. |
| E | Honest empirical study of limits/trade-offs of uncertainty-aware orchestration | audit, calibration diagnosis, replicated negative result, oracle bound, measurement corrections, slicing/fairness, PHY non-transfer | modest novelty for top venues; simulation-only | **Strongest overall**, with B as its one positive component. |

## Decision
**Direction E, carrying B as the single positive finding.** Remove the conformal uncertainty margin and the trust credible bound from the proposed controller; do not present U-full/UADCO as a contribution. Report: (i) when uncertainty margins fail (data scarcity measured; padding is dominated by raising the target), (ii) the confirmed gain of joint multi-route x redundancy selection in poor-link regimes with its cost and its absence in PHY-coupled runs, (iii) measurement pitfalls (invalid loss rate, per-packet denominators that depend on policy, saturated Jain index, conditional energy metrics), (iv) the nowcast-oracle bound.
Not decided / out of scope: any estimator that exploits the Gilbert-Elliott structure (would need non-circular channel models); learning-based controllers (no evidence supports adding them).

## Journal-level assessment (honest)
This is a Q2/Q3-plausible empirical-study paper if framed as above and if (a) a full-text related-work review is done, (b) results are cross-validated in an independent simulator or with measured traces, and (c) venue quartiles are verified on SCImago/JCR (not done). It is **not** a Q1 algorithmic-novelty paper on current evidence.
