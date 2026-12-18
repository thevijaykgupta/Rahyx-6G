# RAHYX-6G — Final Research Audit (2026-11-11)

Scope: verification of equations against code, recomputation of every reported statistic from raw
files, multiple-comparison control, and preservation. No experiment was rerun; no result file was
edited. RAHYX-6G is a **software simulation**: not standards-compliant, not hardware-validated, not ns-3.

## 1. Modifications made during this audit (complete list)

| File | Change | Reason | Effect on recorded results |
|---|---|---|---|
| `modules/rahyx6g/phy/thz.py` | Replaced the two-line water-vapour absorption coefficients with the published **six-line 100–450 GHz model** (Kokkoniemi, Lehtomäki & Juntti, EURASIP JWCN 2021, doi:10.1186/s13638-021-01974-8, eqs. 5–11, coefficients checked against the paper's printed equations). | The previous code cited a non-existent "EuCNC 2018 100–450 GHz" paper. Its two lines (325/380 GHz) resemble the EuCAP 2018 **275–400 GHz** model (doi:10.1049/cp.2018.0446), but the code applied them over 100–450 GHz, missing the 119 and 183 GHz lines. The new model gives 40.2 dB/km at 183 GHz (old: 1.95). | Wireless experiments used 28 GHz (no absorption modelled) and 300 GHz over 15 m links: absorption changes 0.0405 → 0.0442 dB (Δ < 0.005 dB, vs σ = 4 dB shadowing). **Recorded results are not affected; not rerun.** Dashboard/API link budgets at 100–275 GHz change. |
| `backend/api.py`, `frontend/src/routes/wireless.tsx`, `docs/RAHYX6G_WIRELESS.md` | Citation text updated to the 2021 model. | Same. | None. |
| `modules/rahyx6g/phy/thz.py` (earlier in this final pass) | `LinkBudget.evaluate` returns Python floats/bools. | `/api/phy/linkbudget` raised a serialisation error. | None (types only). |

`tests/test_phy.py`: 26/26 pass after the change.

## 2. Equation-to-code verification

| Quantity | Equation | Code | Status |
|---|---|---|---|
| FSPL | 20·log10(4πdf/c) | `thz.fspl_db` | ✔ (test: +6.02 dB per distance doubling) |
| Absorption | κ = Σᵢ Aᵢ/(Bᵢ+(f/100c − pᵢ)²) + μ/0.0157·(2e-4 + a·f^b); loss = 10·log10(e)·κ·d | `thz.absorption_coeff` | ✔ after fix (§1) |
| Water mixing ratio | μ = (φ/100)·p*_w/p, Buck equation | `water_vapour_mixing_ratio` | ✔ matches paper eqs. 3–4 |
| Noise | kTB + NF | `noise_dbm` | ✔ (−174 dBm/Hz test) |
| Capacity | B·log2(1+SNR) | `LinkBudget.evaluate` | ✔ |
| ULA steering / gain | a(θ)=e^{j2π(d/λ)n sinθ}/√N; G = N·\|wᴴa\|² | `antenna.ULA` | ✔ (10·log10 N; HPBW 6.34° vs theory 6.35° for N=16) |
| UPA | a_x ⊗ a_y with u = sinθcosφ, v = sinθsinφ | `antenna.UPA` | ✔ (gain 64 for 8×8) |
| Fading correlation | ρ = J0(2π f_D Δt), f_D = v·f/c | `channel.FadingProcess` | ✔ AR(1) approximation of Jakes (Baddour & Beaulieu 2005); does not reproduce the full Jakes spectrum |
| Rician | h = √(K/(K+1))·e^{jφ} + √(1/(K+1))·g | same | ✔ (Rayleigh outage MC 0.2715 vs exact 0.2711) |
| BER | BPSK/QPSK Q(√(2γ_b)); M-QAM (4/log2M)(1−1/√M)·Q(√(3γ/(M−1))) | `ber_mqam` | ✔ standard Gray-coded approximation (1e-5 at 9.6 dB) |
| SINR | S·\|h\|² / (N + Σ active Iₖ) | `PhyLink.sinr_db` | ✔; interferers use mean power, sidelobe −13 dB applied at both Tx and Rx (−26 dB), no fading on interferers (simplification) |
| RIS | h = h_d + Σ rₙ·e^{jθₙ}·gₙ; θₙ* = arg h_d − arg(rₙgₙ) | `ris.py` | ✔ closed form optimal for SISO (N² scaling verified: +12.04 dB for 4× elements). Simplified far-field, element gain π, Tx/Rx beams assumed to serve both paths (**optimistic**) |
| Phy-aware link estimate | P(no outage) = exp(−γ_th/γ̄), γ_th = 10.5 dB | `controller.link_success` | ✔ Rayleigh bound; 10.5 dB ≈ BPSK at BER 1e-6 |
| RS(239,223) | t = 8 bytes/block | `fec.py` | ✔ (≤ 8 corrected, 9–30 always detected, 0 miscorrections in 200 trials) |
| Doppler speed | relative speed taken as \|v_u\|+\|v_v\| | `world.relative_speed` | upper bound (simplification) |

## 3. Recomputation of reported statistics (`results/final_stats_recheck.json`)

* **Sample counts confirmed.**
  * Network study: 6400 messages = 8 scenarios × 5 policies × 10 seeds × 16 messages (400 runs).
  * Twin control: 1920 messages.
  * Wireless study: 120 runs = 12 cells × 10 seeds, × 16 messages = 1920 messages.
* **Paired differences and CIs recomputed independently from raw CSVs:** 0 mismatches with `paired_comparisons.json` and `rahyx6g_wireless/paired.json`.
* **Multiple comparisons.** 54 paired end-to-end-recovery tests (48 network + 6 wireless).
  * 32 are nominally significant (paired t, α = 0.05). **25 survive Holm–Bonferroni** across the family.
  * Nominal results that do **not** survive and must be reported as tentative: congested C−A, D−B, D−A; malicious D−B; poor_congested D+−D; poor_low D−C and D+−D.
  * All five headline wireless effects survive: MIMO vs omni, RIS at 28 GHz, RIS at 300 GHz, tracking vs fixed beam, integrated D vs A.
  * Secondary metrics (PDR, energy, latency) were not Holm-corrected and are reported as descriptive.
* **Design.** 10 seeds is a small n. Policies within a seed share geometry, payloads, background arrivals and channel-state trajectories (common random numbers). Per-packet draws still differ with traffic order, so pairing is partial. Experiments are byte-reproducible across processes (verified).

## 4. Metric validity caveats (must accompany any reported number)

1. **SINR survivor bias.** Mean SINR averages only packets for which a modulation could be selected. Example: `phy_omni` reports 10.5 dB with a 98.9% outage fraction. Always report SINR together with the outage fraction.
2. **"Spectral efficiency"** = mean bits/symbol × 0.75 over transmitted packets. It describes the adaptive modulation chosen, not the link's Shannon efficiency, and has the same survivor bias. The Shannon capacity column uses log2(1 + mean SINR), which overstates mean capacity (Jensen).
3. **Goodput (≈ 1–2 Mb/s) is not PHY throughput.** It is limited by the 4 ms application pacing between packets and by ARQ rounds. Physical link rates are 10²–10³ Mb/s.
4. **Energy models (RESOLVED 2026-11, see §9).** All wireless-scenario links now use one airtime model. The integrated D−A energy is +15.5 ± 9.2 mJ/msg (≈3.7×), replacing the artefactual +137 mJ. The Gilbert–Elliott network study still uses the per-bit model and is not energy-comparable with the wireless study.
5. **Detector AUC** (stego study) uses a reconstructed detector whose training data are unknown, so overlap with the evaluation covers cannot be excluded. The robust stego checkpoint (w50) was chosen after viewing test-split results.
6. **Handover measurement** uses noiseless best-beam RSRP (no shadowing or fading in the A3 metric), an idealisation that favours handover success (observed 100%, no ping-pong).

## 5. Status of claims

**Statistically supported in this simulation (Holm-surviving, paired, n = 10):**
* Trust-aware routing under grey-hole relays (B−A +0.81, D−C +0.84 e2e), node failure (B−A +0.21) and link degradation (B−A +0.25).
* Adaptive reliability on poor or degrading channels (D−B +0.24 to +0.26).
* 16-element beamforming vs single antenna at 28 GHz/60 m (+0.95).
* RIS under unavoidable blockage: +0.78 at 28 GHz, +0.81 at 300 GHz.
* Beam tracking vs fixed beam (+0.35).
* Joint controller vs baseline policy in the integrated scenario (+0.39).

**Inconclusive / not supported:**
* Predictive digital twin: forecasting worse than persistence; no delivery gain.
* Slice-aware allocation: no gain for eMBB/URLLC; mMTC worse.
* Congestion-only gains: not Holm-surviving.
* mmWave vs THz with RIS: not paired.
* RS vs XOR parity on the same channel: not run.
* Satellite backup vs terrestrial-only: not ablated.
* Energy in the integrated scenario: corrected (§9); D costs ≈3.7× A.
* Stego covertness: AUC 1.0, so the scheme is detectable.
* Stego robustness: costs about 10 dB PSNR, and the encrypted payload fails JPEG90 at a gateway.

## 6. Existing manuscript (`../files/RAHYX_upgraded_manuscript_part*.tex`)

Contains claims not supported by the audited code or data and **must not be submitted**:
* PSNR 35.55 dB, SSIM 0.9956 and detection risk 0.575 (risk came from an untrained detector with a double sigmoid);
* PDR 0.94 (a hard-coded constant);
* "independent NS-3 validation" (ns-3 was never run here; the existing FlowMonitor file reflects plain AODV);
* blockchain and digital-twin prediction as working features.

`RAHYX6G_IEEE_MANUSCRIPT.md` replaces it.

## 7. Preservation and security

* Backup and integrity verification: see §8 (filled in after creation).
* **Keys:** `key.key` and `backend/key.key` were removed from the git index (removal staged, local files kept). They remain in **published git history** on the GitHub remote, so treat them as compromised. Generate new keys, re-encrypt anything that used the old ones, and do not rewrite history (Lovable sync). No secret values appear in this report.

## 8. Backup

* `C:\My works\Rahyx_backup_2026-11-11.tar.gz`: 30,850 files, 6.1 GB. It contains the whole `C:\My works\Rahyx` tree, including `.git`, datasets, all checkpoints, results, docs and papers. It excludes the regenerable `backend/venv` and `frontend/node_modules`.
* Integrity: `tar --compare` against the live tree, with nothing else touching it, found **0 differences**. SHA-256 is stored in `Rahyx_backup_2026-11-11.tar.gz.sha256` (prefix `dfbaa871edf91cd0`).
* Final test suite after the absorption fix: **136 passed, 4 xfailed**. *(combined-repository figure at that time; the standalone RAHYX-6G suite is 64 passed, see `docs/FINAL_VERIFICATION_REPORT.md`)* Git: 90 uncommitted entries plus the staged key untracking; nothing committed or discarded.

## 9. Critical corrections (2026-11, second pass)

**1. Energy accounting.**
* Changes:
  * Unified airtime model for every wireless-scenario link (`transport.py`, gated by `net.energy_model = "airtime"`, so legacy experiments are unchanged);
  * satellite P_tx = 33 dBm (config);
  * fixed a stale-airtime bug that charged energy for queue-dropped PhyLink packets.
* Checks:
  * the other 9 PHY cells had 0 queue drops, so they were unaffected;
  * only `integrated` A/D was rerun (10 seeds × 16 messages), and all non-energy columns reproduced exactly.
* Updated: `results/rahyx6g_wireless/{raw_runs.csv, summary.json, paired.json}`; the original is in `raw_runs_pre_energyfix.csv`.
* Result: D − A = +15.5 ± 9.2 mJ/msg (significant); D 21.2 ± 9.1 vs A 5.7 ± 2.2 mJ.
* Script: `scripts/rerun_integrated_energy.py`.

**2. Steganography independence.**
* BOSSBase cannot serve as an independent set: the `best_*` training split was unseeded and is unrecorded, and the detector's provenance is unknown.
* CIFAR-10 `test_batch` *is* independent of every repository checkpoint.
* Frozen evaluation (n = 500, no selection; `scripts/eval_independent_cifar.py` → `results/independent_cifar_eval.json`):
  * base coder: clean 0.99, 0 under all attacks;
  * robust coder: 5 B clean 0.87 with partial attack survival (JPEG90 0.49, resize 0.51, median 0.69, noise 0.88); 20 B clean 0.63.
* Detector AUC 0.88–0.93 is not independence-validated.
* All covertness/security claims for the steganographic layer are withdrawn.

**3. ns-3.** Not installed (WSL Ubuntu is available). A faithful cross-check requires porting the trust and reliability controllers to C++, which is out of scope. Documented as a limitation; nothing installed.

**4. Git and keys.**
* Created branch `research/rahyx6g-final`; nothing committed.
* Commit plan and the exact key-rotation procedure are in `COMMIT_PLAN.md`.
* Backup preserved unchanged.
* This pass changed source/results after the backup was made; the backup represents the pre-correction state.
