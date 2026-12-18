# RAHYX-6G Phase 5 — confirmatory protocol (topology / size / load generalisation of the joint K=3 selection)

Status: **frozen before the confirmatory runs**. The SHA-256 of this file, of the code that will run, and the UTC time of freezing are recorded in `results/phase5/protocol_frozen/MANIFEST.json` (a document cannot contain its own hash). Deviations after freezing are listed in `docs/PHASE5_CONFIRMATORY_RESULTS.md` under "Deviations" and nowhere else.

**What this is not.** It is *not* a preregistration. It was written by the same person/agent who ran the pilots, stored locally, and timestamped by the local clock; it was not deposited with an independent registry (OSF, AsPredicted, ClinicalTrials-style, a pushed Git tag). It is a *frozen analysis plan with a checksum*, which constrains me but is not independently verifiable. The manuscript must call it "a protocol frozen before the confirmatory runs (local timestamp and SHA-256)" and nothing stronger. Simulation only; no hardware or standards validation.

## 1. Question and hypotheses
Earlier evidence (Phases 3–4): on the 4×4 grid, joint K=3 route × redundancy selection with posterior-mean trust (`U-noUQ-meanTrust`, "meanTrust") delivered more messages than the sequential controller D in poor-link scenarios, at a few percent more energy; the variant was selected post hoc and the "poor-link" grouping was post hoc. This protocol tests whether that benefit **replicates on fresh seeds for the same topology and generalises to other topologies, sizes and traffic loads**.

* **H1 (anchor replication).** On the 4×4 grid with new seeds, the delivery of meanTrust exceeds that of D in the poor-link family, with energy per offered message no more than +10% above D's.
* **H2 (generalisation).** The same holds in each of eight other topology/size/load cells (Section 3).
* **Null/alternative statements are not directional for non-primary results.** No claim of benefit outside the poor-link family is hypothesised (expected ≈ 0; Section 4).
The poor-link family is defined **a priori by the link-parameter class, not by outcomes**: the four scenarios whose Gilbert–Elliott parameters are the "poor" set (`poor_low`, `poor_mid`, `poor_congested`, `grey_hole_poor`). It is the same list as in Phase 4 (which was defined post hoc); its use here is a *pre-declared* definition and its independence of outcomes in new cells is the point of the test.

## 2. Configurations and baselines
* **Candidate:** `U-noUQ-meanTrust` (joint K = 3, posterior-mean relay trust, no uncertainty twin). No parameter changes.
* **Baseline:** `D` (the project's sequential controller). **No external baseline** is included: no published algorithm could be reproduced faithfully inside the unchanged transport (`docs/PHASE5_EXTERNAL_BASELINE_REPORT.md`). Conclusions are therefore relative to D only.
* Not run: U-full, U-noUQ, oracles, D+ (not part of the question).
* **No tuning.** Neither configuration is changed, tuned, or selected using any Phase 5 data. The code that runs is frozen by hash (manifest).

## 3. Design: topology cells
Same scenario definitions, link models, traffic payload (16 messages × 9600 B), deadline 6 s and metrics as Phases 3–4. Cells (`modules/rahyx6g/phase5/topo.py`):

| cell | topology | nodes | message interval | role |
|---|---|---|---|---|
| grid16 | grid | 16 | 2.5 s | **anchor** (same as Phases 2–4, new seeds) |
| grid36 | grid | 36 | 2.5 s | size |
| grid64 | grid | 64 | 2.5 s | size |
| rgg36_sparse | random geometric, radius 0.30 | 36 | 2.5 s | sparse random |
| rgg36_mid | random geometric, radius 0.45 | 36 | 2.5 s | medium-density random |
| rgg36_dense | random geometric, radius 0.70 | 36 | 2.5 s | dense random |
| rgg16_mid | random geometric, radius 0.45 | 16 | 2.5 s | alternative node count, random |
| grid36_heavy | grid | 36 | 0.8 s | traffic load ×3.1 |
| grid36_light | grid | 36 | 5.0 s | traffic load ×0.5 |

Random geometric graphs are drawn per seed (unit square, re-drawn until connected); source = node nearest (0,0), destination = node nearest (1,1) (grid: opposite corners). Everything else is identical across cells. **Scenarios:** all 14 Phase 3 scenarios in every cell (the poor-link family is a subset; the other ten are used for secondary outcomes). Adversary placement uses the unchanged Phase 2 rule (relays on the shortest route, skipping the first relay). In dense graphs the route can have only one relay, in which case no malicious node is placed; the effective number of malicious relays is stored per run (`n_malicious_eff`) and such instances are **included and flagged**, not excluded.

## 4. Outcomes
**Primary:** per cell, the paired difference in **delivery** (fraction of the 16 messages delivered intact; denominator = messages offered), meanTrust − D, averaged over the four poor-link scenarios for each seed.
**Co-primary safety constraint:** per cell, the relative energy excess in the poor-link family, (E_meanTrust − E_D)/mean(E_D) with E = total network energy per offered message; **non-inferiority margin +10%** (upper 95% limit of the paired mean difference ÷ mean D energy ≤ 0.10). The margin is taken from the Phase 4 non-inferiority margin (+0.10 J ≈ 8% of D's energy) rounded to 10%; it was **not** adjusted after the pilots (which showed larger relative energy excess in the larger grids; this is a possible and acceptable failure of the constraint).
**Secondary (descriptive; Holm within each metric across cells where a test is reported, otherwise unadjusted and labelled so):** non-poor family delivery (equivalence band ±0.01 on the 95% CI); all-14 macro delivery; energy per offered message (absolute); residual payload-byte loss; retransmitted data packets; latency of delivered messages (conditional on delivery); malicious drops per transmitted copy; copy loss rate; wall-clock decision time (median ratio meanTrust/D; machine-dependent, descriptive only); topology descriptors (nodes, links, mean degree, source–destination hops). Metric definitions: `docs/PHASE3_EXPERIMENT_METHODOLOGY.md` §4 and `modules/rahyx6g/phase3/instrument.py` (unchanged).

## 5. Seeds
* **Confirmatory: 6000–6029** (n = 30), identical seeds for both configs in every cell (common random numbers: the same seed gives both controllers the same channel and topology draw).
* **Pilots (infrastructure checks only): 5000–5005.** Used to verify that the runner works, topologies are connected, runtime is acceptable, and to find a structural defect (below). Pilot outcome numbers were looked at but **no hypothesis, margin, outcome, cell definition (except the RGG source/destination rule) or statistic was altered in response to them**.
* **Disclosed pilot-driven change (made before freezing).** Pilot 1 used the Phase 2 rule "node 0 → farthest node in hops" for random graphs; in the dense cell this gave one-hop pairs and a crash in `node_failure` (IndexError: no relay). I replaced the rule by the corner-to-corner rule above and re-ran a pilot (seeds 5003–5005, 0 errors). Pilot data are kept in `results/phase5/pilot1`, `pilot2` and are **not** part of any confirmatory test.
* Seeds 0–29, 100–109, 300–329, 400–419, 1000–1029, 2000–2029 were used earlier and are not reused. A check that no earlier configuration recorded a seed ≥ 3000 was made before freezing.

## 6. Statistics (specified before the confirmatory data exist)
* Unit of analysis: seed. For each cell and seed, the mean over scenarios of the family (poor four; non-poor ten; all fourteen) per config, then the paired difference.
* Test: two-sided paired t-test; 95% t-interval; Cohen's d_z; Wilcoxon signed-rank as a robustness check (reported, not decision-making).
* **Multiplicity:** the anchor test (H1) is a single pre-specified test at α = 0.05. The eight generalisation tests (H2) use Holm correction across the eight cells (family-wise α = 0.05). Secondary outcomes are not used for any claim of benefit.
* **Decision rule (per non-anchor cell):** *confirmed* iff delivery difference > 0, Holm-adjusted p < 0.05, **and** the energy non-inferiority constraint holds (upper 95% limit ≤ +10%). **Anchor:** confirmed iff difference > 0, unadjusted p < 0.05 (lower 95% limit > 0), and the energy constraint holds.
* **Overall verdict:** *broad generalisation* if ≥ 6 of the 8 non-anchor cells are confirmed (≥ 75%); *partial* if 1–5; *no generalisation* if 0. If the anchor is not confirmed, the earlier Phase 3–4 result is reported as **not replicated** regardless of the other cells.
* Pooled estimate across the nine cells (per-seed mean of the cell differences) is reported with its 95% CI as a summary, not as a decision statistic. A descriptive Spearman correlation between each cell's gain and its hop count, mean degree and D's delivery is reported (n = 9 cells, no inference).
* All results will be reported for **all nine cells, whatever the outcome**, including negative results.

## 7. Exclusion rules, stopping and re-runs
* A run that raises an error is **kept in `raw.csv` with its error string and counted**. A (cell, scenario, seed) pair is dropped from the analysis only if one of its two configs errored; the number of dropped pairs is reported per cell. If a cell loses > 2% of its pairs it is reported as "inconclusive (infrastructure)" and counts as **not confirmed**.
* No run is dropped for its outcome. Degenerate adversary instances are included and flagged (Section 3).
* **Stopping:** fixed sample (30 seeds × 14 scenarios × 2 configs × 9 cells = 7,560 runs), no interim analysis, no optional stopping, no seeds added or removed after seeing results.
* **Re-runs:** if the process crashes or the machine fails before `raw.csv` is written, the identical job list is re-run into a new directory name; both attempts are reported. A re-run for any other reason is not allowed.
* The confirmatory run is executed **once**.

## 8. Analysis code (frozen)
`experiments/phase5/analyze_confirm.py` implements Sections 4 and 6; its hash is in the manifest. It was tested on pilot data only. The run command and the analysis command are:
```powershell
$py = ".\backend\venv\Scripts\python.exe"
& $py experiments\phase5\run_cells.py --name conf1 --seeds 6000:6030 --cells grid16 grid36 grid64 rgg36_sparse rgg36_mid rgg36_dense rgg16_mid grid36_heavy grid36_light --scenarios all14 --configs D U-noUQ-meanTrust --procs 6
& $py experiments\phase5\analyze_confirm.py results\phase5\conf1 --out results\phase5\conf1\analysis
```
Frozen artefacts (manifest): this protocol; `modules/rahyx6g/phase5/topo.py`; `experiments/phase5/run_cells.py`; `experiments/phase5/analyze_confirm.py`; `experiments/phase3/analyze3.py`; `modules/rahyx6g/phase3/runner.py`, `instrument.py`; `modules/rahyx6g/{controller,scenario,sim,transport,trust,twin}.py`; `modules/rahyx6g/uadco/*.py`.

## 9. Interpretation commitments
* A confirmed anchor with partial or no generalisation means: the benefit is specific to the small grid (or to certain cells), and the manuscript must say so; it must not describe the mechanism as general.
* Failure of the energy constraint in a cell means the delivery gain there is reported as costing more than the declared margin.
* Whatever the outcome, the manuscript's statements stay limited to this simulator, these cells and this baseline.
* Differences between the anchor's Phase 4 estimate and the new estimate are reported, since Phase 4's estimate came from the selection pathway.
