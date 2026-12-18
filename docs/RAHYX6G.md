# RAHYX-6G — software-only, 6G-inspired simulation prototype

> **Separation note (2026-12-04).** RAHYX-6G is now a standalone project. This document was written when it
> lived inside the combined `AI-Steganography-Project/` repository. Changes that matter when reading it:
> the steganographic payload code, `best_*` / `robust_w50 epoch 4` checkpoints and the BOSSBase test covers
> 9001-10000 now live in `modules/rahyx6g/stego_payload/` (own copies, bit-identical outputs);
> training/evaluation of the CNN (`scripts/train_robust.py`, `evaluate_*.py`, `checkpoints/`,
> `backend/data/`) belongs to the separate AI Steganography project and is not part of this directory; its saved
> outputs `results/robustness_*.json` are kept here as historical data. Wireless API: `backend/api.py` (port 8001).
> Commands below that name removed scripts are historical; see `README.md` for current commands.

**Scope.** RAHYX-6G is a custom discrete-event simulator plus a cross-layer controller,
written for this project. It is **not** ns-3. It is **not** a 5G/6G implementation and makes
no standards-compliance claim. Its numbers are simulation outputs, not wireless measurements.
"6G-inspired" refers only to the research questions: joint adaptation of routing and
reliability, trust under attack, and predictive network state.

Code: `modules/rahyx6g/` · experiments: `scripts/run_rahyx6g_experiments.py` ·
results: `results/rahyx6g/` · report: `docs/RAHYX6G_RESULTS.md` · tests: `tests/test_rahyx6g.py`.

## 1. Network and channel model (`sim.py`)

| Element | Model | Assumption / limitation |
|---|---|---|
| Topology | 4×4 grid (default) or random geometric graph; bidirectional links | Static positions. "Mobility" is represented only through time-varying link quality (ramps) and node outages. |
| Link channel | Two-state Gilbert-Elliott Markov chain per directed link; exponential holding times (mean GOOD/BAD). Each state has a packet-loss probability and a bit-error rate. | The state process has its own RNG stream, so all policies see the same state trajectory for a given seed (common random numbers). Loss is i.i.d. within a state. |
| Time-varying quality | `ramps`: loss and BER multiplied by a factor that rises linearly from t0 to t1 | Deterministic degradation, used for the "changing route quality" and prediction scenarios. |
| Delay | propagation (2 ms) + size/bandwidth (2 Mb/s) + FIFO queueing (busy-until) | No MAC contention, interference or hidden terminals. |
| Congestion | Queueing delay above `max_queue_s` (0.25 s) drops the packet | Single FIFO per link; background traffic shares it. |
| Competing traffic | Poisson background flows on fixed shortest paths | Background packets are not acknowledged or retransmitted. |
| Energy | `e_tx = 1 µJ/bit`, `e_rx = 0.5 µJ/bit`, 50 J budget per node; a depleted node is down | Radio energy only; no idle or listening cost. |
| Node roles | benign; **unreliable** (outgoing links lossy 15%/60% plus two short outages); **malicious** (grey hole: drops each RAHYX data/parity packet it should forward with p = 0.9, from `attack_start`) | Malicious nodes behave correctly toward background traffic and forward everything before the attack starts. |
| Failures | Scheduled node down intervals | Links can be scheduled down (`Link.down`) but no scenario uses this yet. |

## 2. Transport (`transport.py`)

* **Packetisation:** 20-byte header (message id, sequence, count, group, CRC32) plus payload chunk.
* **Corruption:** the channel's bit errors flip actual payload bits. The receiver checks the CRC32 and discards a corrupted packet; this is counted as `corrupt_discarded`, separately from losses.
* **FEC (packet-level, conventional baseline):** one XOR parity packet per group of k data packets. It rebuilds exactly one missing packet per group.
* **ARQ:** selective repeat in rounds. After each round the source learns the missing sequence numbers after one route RTT. **Assumption:** the feedback path is reliable; feedback bytes are counted in the overhead.
* **Duplicates** are ignored. **Reordering** is harmless (indexed by sequence number).
* **Success:** all data packets present **and** SHA-256 of the reassembled message equals the sender's hash. A transfer that misses its deadline or rounds is a failure; nothing partial is ever reported as delivered.
* **Failure reasons** are counted separately: channel loss, congestion drop, node down, link down, malicious drop, corruption.

## 3. Trust and link estimation (`trust.py`)

* **Watchdog assumption:** the upstream hop learns from the link-layer ACK whether a relay *received* a packet. It overhears with p = 0.95 whether the relay *re-transmitted* it. Observations reach the source through an idealised control plane.
* **Misbehaviour vs. link failure:** received but not forwarded counts against the relay's **trust**. Transmitted but not received counts against the **link** estimate. A node that is down never received the packet, so it lowers the link estimate, not trust.
* **Trust:** Beta reputation, prior Beta(9, 1), exponential forgetting (half-life 30 s). Stale evidence decays to the prior. A node is **flagged** when its decayed evidence is at least 5 and trust is below 0.5.
* **Link estimate:** time-decayed success ratio (half-life 5 s, prior 0.9).
* Trust is behavioural evidence only. It is not identity, authentication or cryptographic integrity.

## 4. Policies and controller (`controller.py`)

All policies exclude links whose estimate is below 0.15 (failure knowledge is equal for all).

| | Routing | Reliability |
|---|---|---|
| A | hop count (BFS) | fixed: 512 B packets, no FEC, 3 ARQ rounds |
| B | trust-aware: Dijkstra on −log(link estimate) − log(relay trust); flagged nodes excluded | fixed |
| C | hop count | adaptive |
| D | trust-aware | adaptive (**proposed**) |
| D+ | trust-aware, using the twin's *predicted* link success | adaptive (**proposed + prediction**) |

**Adaptive reliability** solves, per message, by enumerating options
(s ∈ {256, 512, 1024} B, k ∈ {0, 8, 4, 2}, R ∈ {1, 2, 3, 4}):

```
minimise   E[bytes on air](s, k, R)                       (energy and overhead proxy)
subject to P_msg(s, k, R) >= 0.99
           E[latency](s, k, R) <= 6 s
p      = prod(link estimates) * prod(trust of relays with evidence >= 5) * (1 - BER_est)^(8(s+20))
p_eff  = p                     (k = 0)
       = p + (1 - p) p^k       (lost packet rebuilt from its group's parity)
P_msg  = (1 - (1 - p_eff)^R)^n,   n = ceil(payload / s)
```

If no option satisfies the constraints, the most reliable option is used and the decision is
logged with `flag = delivery_unlikely`. The constraint-based formulation avoids an arbitrary
weighted score. The independence approximation is a known limitation (Gilbert-Elliott losses
are bursty). Every decision is logged with its inputs, the chosen action and the reason.
Image quality and detectability are **not** controller inputs: the stego coder is fixed per
experiment (§7).

## 5. Predictive digital twin (`twin.py`)

* **State:** per link, per 1-s window, the observed transmissions and failures.
* **Target:** the link's loss probability 3 s ahead.
* **Predictor:** least-squares linear trend over the last 6 windows (at least 3 observations per window), clipped to [0, 1].
* **Baseline:** persistence (the last window's loss).
* **Evaluation:** mean absolute error against the simulator's ground-truth expected loss at t + 3 s, on held-out seeds 100+; plus warning lead time (first predicted-loss > 0.3 vs. true-loss > 0.3).
* D+ routes and sizes redundancy on predicted success.

## 6. Metrics (per message unless noted)

| Metric | Definition | Boundary |
|---|---|---|
| e2e success | SHA-256-verified delivery **and** stego extraction CRC-ok **and** decryption/MAC ok **and** plaintext equals the original | sender plaintext → receiver plaintext |
| net delivery | SHA-256-verified reassembly | packets in → bytes out |
| PDR | packets received intact at the destination / packets sent by the source (data + parity + retransmissions) | end-to-end, packet level |
| packet corrupt rate | CRC-discarded / (intact + CRC-discarded) arrivals at the destination | |
| latency | first transmission → last needed packet received (delivered messages only) | |
| goodput | payload bits / latency | |
| overhead ratio | (all bytes transmitted on every hop + feedback bytes) / payload bytes | |
| energy | Σ tx + rx radio energy of this message on all nodes | |
| retransmissions | data packets re-sent after round 1 | |
| route changes | changes of route between rounds of one message | |
| recovery time | completion of the first delivered message that started at or after (failure − one interval), minus failure time | node-failure scenario |
| detection | precision, recall, F1, FPR over observed benign nodes, delay = flag time − attack start | malicious scenario |

Uncertainty: mean ± 95% t-interval over seeds (per-seed means are the samples).

## 7. Steganography and crypto in the pipeline (`pipeline.py`)

* The plaintext is encrypted (Fernet, PBKDF2-SHA256, random salt), framed (length + CRC32), whitened, embedded with `best_*` (`api` coder) and saved as PNG.
* The receiver checks the PNG, extracts, verifies the CRC, decrypts and verifies the MAC. Each failure is recorded as its own stage.
* `robust` coder: attack-aware fine-tuned checkpoints (`checkpoints/robust_w50`, epoch 4) with the block-2 repetition code. It is robust to some image transforms, at about 22 dB PSNR (see `docs/AUDIT_REPORT.md`).
* The network carries the PNG losslessly. Image-domain distortion occurs only in the separate gateway experiment.
* Packet-level FEC/ARQ and image-level block repetition act at different layers and are not interchangeable.

## 8. Threat model (simulation)

* **In scope:** grey/black-hole relays dropping RAHYX traffic; unreliable relays; node failures; congestion; bursty channels; gateway image transformations; tampering with the encrypted body (detected by the MAC).
* **Out of scope:** colluding watchdogs, false accusations, Sybil identities, attacks on the control plane, traffic analysis, and a steganalyst with a better detector. The shipped detector already separates stego from cover with AUC 1.0, so the scheme is **not** covert against it.
* ML-KEM is not part of the pipeline. The native liboqs library is absent and it has not been validated.

## 9. Reproduce

```bash
python -m pytest
python scripts/run_rahyx6g_experiments.py --seeds 10 --messages 16 --out scratch/rahyx6g   # omit --out to overwrite results/
```
(CNN training/evaluation scripts `train_robust.py` / `evaluate_robustness.py` belong to the separate AI
Steganography project; `results/robustness_*.json` are their saved outputs. See `docs/REPRODUCIBILITY.md`.)

Seeds are fixed in each script. Dataset split by BOSSBase file number: 1–8000 train, 8001–9000 val,
9001–10000 test. The test covers are used only by evaluation and the pipeline.

## 10. Experimental protocol, results and limitations

* **Protocol:** 8 scenarios × policies A/B/C/D/D+ × 10 seeds × 16 messages (6400 messages). The twin control adds D/Dtw/D+ on 4 scenarios (1920 messages). The predictor is evaluated on held-out seeds 100–109. Comparisons are paired by seed (mean ± 95% paired-t CI) via `scripts/analyze_rahyx6g.py`.
* **Results:** `docs/RAHYX6G_RESULTS.md`, generated from `results/rahyx6g/` by `scripts/make_rahyx6g_report.py`.
* **Limitations:**
  * The simulator is simplified: static topology, no MAC contention or interference, an idealised reliable control plane for feedback and watchdog reports, and an independence approximation in the controller.
  * Trust-aware routing ignores congestion (congestion drops are not link evidence).
  * Trust-aware policies avoid grey holes without flagging them.
  * The 3 s trend forecast is less accurate than persistence and adds no measurable delivery benefit; the gain of D+ comes from the windowed estimator.
  * Adaptive reliability roughly doubles energy on poor channels.
  * Stego robustness costs about 10 dB PSNR, detectability is unchanged (AUC 1.0), and the encrypted ~90 B body fails JPEG90 and median at a gateway.
  * The robust checkpoint was selected after viewing test-split results.
  * ML-KEM is unvalidated (no native liboqs).
  * No ns-3 cross-validation.
