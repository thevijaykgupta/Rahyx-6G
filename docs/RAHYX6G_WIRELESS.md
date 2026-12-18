# RAHYX-6G wireless / physical layer

> **Separation note (2026-12-04).** RAHYX-6G is now a standalone project. This document was written when it
> lived inside the combined `AI-Steganography-Project/` repository. Changes that matter when reading it:
> the steganographic payload code, `best_*` / `robust_w50 epoch 4` checkpoints and the BOSSBase test covers
> 9001-10000 now live in `modules/rahyx6g/stego_payload/` (own copies, bit-identical outputs);
> training/evaluation of the CNN (`scripts/train_robust.py`, `evaluate_*.py`, `checkpoints/`,
> `backend/data/`) belongs to the separate AI Steganography project and is not part of this directory; its saved
> outputs `results/robustness_*.json` are kept here as historical data. Wireless API: `backend/api.py` (port 8001).
> Commands below that name removed scripts are historical; see `README.md` for current commands.


**Scope.** RAHYX-6G is a software-based, 6G-inspired simulation. It is **not** a standards-compliant or
hardware-validated 6G system, not ns-3, and its numbers are not radio measurements. LDPC and Polar codes
are **not** implemented. Raw data: `results/rahyx6g_wireless/`. Configuration: `configs/rahyx6g_wireless.json`.

## 1. Models (`modules/rahyx6g/phy/`)

| Module | Model and assumptions |
|---|---|
| `thz.py` | Friis FSPL = 20·log10(4πdf/c). Water-vapour absorption: six-line model of Kokkoniemi et al., EURASIP JWCN 2021, doi:10.1186/s13638-021-01974-8, 100–450 GHz (lines 119, 183, 325, 380, 439, 448 GHz; no O₂/rain loss; nothing below 100 GHz). Experiments ran with an earlier two-line form; difference at 300 GHz / 15 m < 0.005 dB. Noise = kTB + NF. SNR, Shannon capacity B·log2(1+SNR), bisection range. |
| `antenna.py` | Narrowband far-field ULA/UPA, isotropic elements, no coupling. Steering a(θ) = e^{j2π(d/λ)n·sinθ}/√N. Beam gain N·\|wᴴa\|². Matched beams, DFT codebook, exhaustive beam sweep. Checked: 10·log10 N gain; HPBW matches 0.886·2/N. |
| `channel.py` | Rician/Rayleigh fading, Gauss-Markov with ρ = J0(2πf_D·Δt) (Jakes), log-normal shadowing (σ = 4 dB, 5 s blocks), M-QAM BER (Gray, AWGN at the instantaneous SINR), adaptive modulation to BER ≤ 1e-6, outage when nothing fits. Interferers are co-channel with sidelobe attenuation and Bernoulli activity. |
| `ris.py` | SISO cascade h = h_d + Σ r_n·e^{jθ_n}·g_n with two-hop free-space element amplitudes (element gain π) and exact element distances. Closed-form co-phasing, b-bit quantisation, linear or planar layout. **Limitations:** simplified far-field with N² scaling; no near-field, element pattern or angle-dependent reflection; Tx/Rx beams assumed to serve both direct and RIS paths (optimistic). |
| `mobility.py` | Random waypoint (5–15 m/s). Beam tracker: ideal, local ±1-beam sweep every 0.1 s with a 20 ms full re-sweep when > 3 dB below peak, or fixed. A3 handover: 3 dB hysteresis, 160 ms TTT, 30 ms interruption, radio-link failure below Q_out (0.5 s recovery), ping-pong within 2 s. |
| `fec.py` | Textbook RS(239,223) over GF(2⁸): Berlekamp-Massey / Chien / Forney, t = 8 byte errors per block; not a specific standard's RS. |
| `link.py`, `world.py` | `PhyLink` subclasses the simulator's `Link`. Per packet: geometry → path gain (+RIS) − absorption − shadowing + beam gains + fading → SINR → modulation/rate (25% PHY overhead, rate cap) → outage or Binomial bit errors applied to real bytes. Energy model: (P_tx/0.3 + 0.2 W)·airtime, plus 0.2 W·airtime at the receiver. Access links are usable only via the serving AP. |
| controller / transport | Optional (defaults reproduce the original): SNR-aware link estimate (Rayleigh no-outage bound, control plane uses best-beam measurements), per-packet RS, node-disjoint dual-path duplication, route latency weight, no-route retry (0.1 s). |
| `slicing.py` | eMBB / URLLC / mMTC with per-slice target and deadline; admission control for URLLC/mMTC. |
| `edge.py` | Local vs edge latency/energy (M/M/1 wait, κ·C·f² CMOS energy); task cycles derived from the measured receiver time. |

## 2. Experimental protocol

* 12 cells (variant × policy) × 10 seeds (0–9) × 16 messages = **1920 messages**. Each payload is a password-encrypted message embedded by the `best_*` CNN in a BOSSBase test cover and sent as PNG.
* e2e = SHA-256-verified delivery + stego CRC + decryption + plaintext match.
* Paired by seed (same geometry, blockage, interferers, mobility and payloads). Mean ± 95% t-CI over per-seed means; differences use the paired-t CI (n = 10). No multiple-comparison correction.
* Variants:
  * 28 GHz, 400 MHz, 20 dBm, 60 m AP spacing, 3 interferers.
  * Blocked "cut": every link between grid rows 1 and 2 gets +25 dB loss, so no route avoids it.
  * RIS: 1024-element planar surface at 28 GHz; 16384 elements at 300 GHz (10 GHz bandwidth, 15 m spacing, 256-element arrays, 30 dB blockage).
  * Mobility: a UE moving among 16 APs, 16-element APs and 4-element UE.
  * Integrated: mobility + RIS + cut + malicious relay n1_1 + node failure n2_2 at 25 s + LEO-like satellite backup (4 ms one-way, 8 s outage every 20 s) + RS/dual options + latency-weighted routing.

## 3. Results (`results/rahyx6g_wireless/summary.json`, `paired.json`)

### 3.1 Per-cell means (± 95% CI, n = 10 seeds)

| cell | e2e recovery | PDR | mean SINR (dB)* | spectral eff. (b/s/Hz) | latency (ms) | energy (mJ/msg)** | outage frac. | beam align | handovers |
|---|---|---|---|---|---|---|---|---|---|
| ge_baseline / D | 0.96 ± 0.03 | 0.901 ± 0.027 | — | — | 149 ± 18 | 778 ± 44 (bit model) | — | — | — |
| phy_omni / D | 0.00 ± 0.00 | 0.000 | 10.5 | 0.75 | — | 0.2 | 0.989 ± 0.025 | — | — |
| phy_mimo / D | 0.95 ± 0.03 | 0.963 ± 0.031 | 24.1 ± 0.9 | 3.19 ± 0.21 | 53 ± 9 | 3.7 ± 0.3 | 0.009 ± 0.008 | — | — |
| phy_mimo_blocked / D | 0.04 ± 0.07 | 0.021 ± 0.035 | 24.3 ± 1.2 | 3.22 ± 0.28 | (1 delivered run) | 5.6 ± 0.7 | 0.269 ± 0.015 | — | — |
| phy_mimo_ris / D | 0.82 ± 0.07 | 0.656 ± 0.092 | 22.7 ± 0.8 | 2.89 ± 0.18 | 111 ± 26 | 5.6 ± 0.6 | 0.094 ± 0.030 | — | — |
| thz_noris / D | 0.00 ± 0.00 | 0.000 | 17.3 ± 0.7 | 1.72 ± 0.16 | — | 0.3 | 0.304 ± 0.015 | — | — |
| thz_ris / D | 0.81 ± 0.06 | 0.740 ± 0.114 | 17.1 ± 0.5 | 1.69 ± 0.12 | 81 ± 31 | 0.3 | 0.096 ± 0.041 | — | — |
| mobility_fixed_beam / D | 0.61 ± 0.09 | 0.520 ± 0.067 | 23.9 ± 1.0 | 3.13 ± 0.24 | 748 ± 407 | 6.4 ± 2.1 | 0.152 ± 0.024 | 0.24 ± 0.06 | 7.2 ± 1.4 |
| mobility_tracking / D | 0.96 ± 0.02 | 0.791 ± 0.035 | 24.2 ± 0.8 | 3.19 ± 0.20 | 99 ± 11 | 4.2 ± 1.1 | 0.056 ± 0.010 | 0.95 ± 0.02 | 7.2 ± 1.4 |
| mobility_ideal / D | 0.96 ± 0.03 | 0.951 ± 0.031 | 24.3 ± 0.8 | 3.24 ± 0.19 | 58 ± 10 | 3.0 ± 0.7 | 0.014 ± 0.009 | 1.00 | 7.2 ± 1.4 |
| integrated / A | 0.39 ± 0.12 | 0.407 ± 0.099 | 23.4 ± 0.8 | 3.01 ± 0.19 | 138 ± 17 | 5.7 ± 2.2 | 0.086 ± 0.032 | 0.97 ± 0.03 | 7.2 ± 1.4 |
| integrated / D | 0.78 ± 0.07 | 0.596 ± 0.077 | 23.1 ± 0.8 | 2.95 ± 0.20 | 348 ± 156 | 21.2 ± 9.1 | 0.075 ± 0.019 | 0.96 ± 0.03 | 7.2 ± 1.4 |

\* SINR is averaged over packets that were transmitted with a modulation; outage packets are excluded (survivor bias).
\*\* The GE baseline uses the original per-bit energy model; PhyLink cells use the PA airtime model. **The two are not comparable.**
Mobility runs: handover success 1.00, ping-pong 0, availability 0.9958 ± 0.0008 (interruptions only).
Raw channel BER after adaptive modulation: about 0.01–0.14 × 10⁻⁶ in all PHY cells. Simulator cost: 11–250 ms of wall time per message.

### 3.2 Paired comparisons (difference ± 95% CI, n = 10 pairs; * = CI excludes 0)

| comparison | Δ e2e | Δ PDR | Δ energy (mJ) | Δ latency (ms) |
|---|---|---|---|---|
| 16-element MIMO − single antenna | +0.950 ± 0.028* | +0.963 ± 0.031* | +3.45 ± 0.26* | — |
| RIS − no RIS, 28 GHz blocked cut | +0.781 ± 0.125* | +0.635 ± 0.096* | +0.04 ± 0.69 | n.s. |
| RIS − no RIS, 300 GHz blocked cut | +0.806 ± 0.058* | +0.740 ± 0.114* | +0.00 ± 0.06 | — |
| beam tracking − fixed beam | +0.350 ± 0.087* | +0.271 ± 0.070* | −2.19 ± 1.23* | −649 ± 410* |
| genie beams − tracking | +0.000 ± 0.021 | +0.161 ± 0.024* | −1.27 ± 0.47* | −41 ± 8* |
| joint controller D − baseline A (integrated) | +0.394 ± 0.114* | +0.188 ± 0.082* | +15.5 ± 9.2* | +211 ± 161* |

### 3.3 Slicing (mobility_tracking, 30 s, 10 seeds; QoS success = delivered within slice deadline)

| slice | agnostic | aware | paired Δ |
|---|---|---|---|
| eMBB (9 kB, 1 s) | 0.99 ± 0.02 | 1.00 ± 0.00 | +0.008 ± 0.019 (n.s.) |
| URLLC (200 B, 50 ms) | 0.76 ± 0.04 | 0.77 ± 0.04 | +0.012 ± 0.021 (n.s.) |
| mMTC (64 B, 10 s) | 1.00 ± 0.01 | 0.96 ± 0.02 | **−0.041 ± 0.023*** (admission rejections) |

### 3.4 Reed-Solomon FEC (1024-byte packets, 400 packets per point, Monte-Carlo i.i.d. bit errors)

Overhead 7.8% (1072 B). Encode 2.5 ms; decode 1.9–5.9 ms (pure Python).

| BER | 1e-6 | 1e-5 | 1e-4 | 3e-4 | 1e-3 | 3e-3 |
|---|---|---|---|---|---|---|
| packet success, uncoded | 0.99 | 0.93 | 0.43 | 0.08 | 0.00 | 0.00 |
| packet success, RS | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.57 |

### 3.5 Edge offloading (model; task = measured receiver pipeline 0.119 s on this CPU → 3.6e8 cycles at a nominal 3 GHz)

* Local latency: 3.57 s on a 0.1 GHz IoT device, 0.179 s on a 2 GHz phone.
* Edge choice: 22–43 ms. The near edge is chosen when idle; the far edge when the near edge's load is ≥ 0.5.
* Energy: for the IoT device, offloading over 5 Mb/s costs more radio energy than local compute (1.1e-2 vs 3.6e-3 J). The latency-first rule still offloads. This is a policy choice, not a universal win.

## 4. Conclusions (within this simulation)

**Supported:**
* Beamforming is necessary at 28 GHz / 60 m: no single-antenna link closes.
* RIS restores delivery across unavoidable blockage at both 28 and 300 GHz (+0.78, +0.81 e2e).
* Beam tracking beats fixed beams (+0.35 e2e, −649 ms). Tracking costs PDR and latency against genie beams, but not e2e recovery.
* The joint controller beats the baseline policy in the integrated scenario (+0.39 e2e) **at ≈3.7× the energy (21.2 vs 5.7 mJ/msg, unified airtime model) and +211 ms latency**.
* RS corrects bit errors up to BER ≈ 1e-3 for 1 kB packets at 7.8% overhead.

**Not supported / not measured:**
* **Slicing:** slice-aware control did not improve eMBB or URLLC, and it hurt mMTC through admission rejections.
* **Not run as paired experiments:**
  * mmWave vs THz with RIS (different geometry and bandwidth; descriptive only);
  * RS vs XOR parity on the same channel;
  * satellite backup vs terrestrial-only (the integrated D routed 36% of messages via the satellite, A 11%, with no controlled ablation).
* **Wireless-aware routing alone:** not isolated from the other integrated changes.

**Limitations:** 2-D geometry; no MAC contention or scheduling; idealised control plane; simplified RIS far-field model; i.i.d. errors within an SINR draw; CPU-measured coding latency; LDPC/Polar absent; no hardware or ns-3 validation.

## 5. Reproduce (from the RAHYX-6G project root)

```bash
python -m pytest
python scripts/run_rahyx6g_wireless.py --seeds 10 --messages 16 --out scratch/rahyx6g_wireless
cd frontend && node ./node_modules/vite/bin/vite.js build
```

## 6. Energy-accounting correction (2026-11)

Before the correction, the satellite links in `integrated` used the legacy per-bit energy model while
PhyLinks used the PA-airtime model. A transport bug also charged the previous packet's airtime when a
PhyLink dropped a packet at its queue.

Fix:
* All links in wireless scenarios now use E_tx = (P_tx/0.3 + 0.2 W)·airtime and E_rx = 0.2 W·airtime.
* The satellite ground terminal has P_tx = 33 dBm (2 W, an assumption).
* Queue drops cost 0.

Verification:
* A replay of the other 9 PHY cells with identical seeded payloads found **0 queue drops**, so their energy values were unaffected.
* Only `integrated` (A and D, 10 seeds) was rerun. Every non-energy column reproduced exactly.
* The old file is kept as `raw_runs_pre_energyfix.csv`; the note is in `energy_fix_note.json`.

Result: integrated D − A energy is +15.5 ± 9.2 mJ/msg (was +137 ± 94).
The `ge_baseline` cell still uses the legacy per-bit model and is not energy-comparable to PHY cells.
