# RAHYX-6G architecture and module guide

RAHYX-6G is a **6G-inspired software simulation framework**. It is not standards-compliant (no 3GPP
conformance), not hardware-validated and not an ns-3 replacement. Every number it produces comes from the
simplified models described here and in `docs/RAHYX6G.md` / `docs/RAHYX6G_WIRELESS.md`.

## Layers

```
frontend (React/Vite :8081)  --HTTP/JSON-->  backend/api.py (FastAPI :8001)
                                                  |
                                                  v
modules/rahyx6g:  scenario.py / wireless.py  (per-run drivers, configs/rahyx6g_wireless.json)
                      |
        controller.py (policies A-D+, adaptive reliability)   twin.py (digital twin)   slicing.py   edge.py
                      |
        transport.py (packets, CRC32, XOR-parity FEC, selective repeat)   trust.py (trust + link estimator)
                      |
        sim.py (discrete-event network: links, nodes, failures, queues, background traffic)
                      |
        phy/  (thz, channel, antenna, ris, mobility, world, link, fec)
```

## Modules

| Module | What it implements |
|---|---|
| `phy/thz.py` | Free-space path loss, six-line water-vapour absorption (100-450 GHz), noise, SNR, Shannon capacity, link budget and maximum range (28 GHz and 300 GHz used in experiments). |
| `phy/channel.py` | Large-scale loss, log-normal shadowing, Rayleigh/Rician small-scale fading with Doppler, SINR with interference, SNR-dependent bit/packet error. |
| `phy/antenna.py` | ULA/UPA arrays, steering vectors, beamforming weights, array patterns, half-power beamwidth. Narrowband, far-field, isotropic elements. |
| `phy/ris.py` | RIS cascade channel, phase optimisation, phase quantisation, blockage mitigation. Simplified far-field model, single-antenna Tx/Rx. |
| `phy/mobility.py` | UE mobility, beam tracking, handover (hysteresis/time-to-trigger style logic), ping-pong and interruption metrics. |
| `phy/world.py`, `phy/link.py` | Node geometry, beam trackers and interference feeding a `PhyLink` whose per-packet behaviour comes from the PHY models. |
| `phy/fec.py` | Reed-Solomon RS(n,k) over GF(2^8), errors-only decoding (Berlekamp-Massey, Chien, Forney). |
| `sim.py` | Discrete-event simulator: event queue, Gilbert-Elliott-style links, nodes, node failures, malicious relays, queueing/congestion, competing flows. |
| `transport.py` | Packetisation, CRC32 integrity, XOR-parity FEC groups, selective-repeat ARQ, reassembly. |
| `trust.py` | Observation-based relay trust and a separate link-quality estimator (inputs to Dijkstra routing). |
| `controller.py` | Policies A (shortest path + fixed reliability), B (trust-aware routing), C (adaptive reliability), D (both), D+ (twin-informed); chooses route, packet size, FEC group, ARQ rounds. |
| `twin.py` | Digital twin: time-indexed link-state history and short-horizon loss predictor. |
| `slicing.py` | eMBB / URLLC / mMTC slices with deadlines sharing one network. |
| `edge.py` | Edge offloading model (measured receiver task cost, nominal CPU cycles) and satellite-backup route. |
| `scenario.py`, `wireless.py` | Scenario definitions and per-run drivers (seeded). |
| `pipeline.py` + `stego_payload/` | Optional payload workload: encrypt -> steganographic embed -> PNG -> network -> extract -> decrypt. A local adapter with its own codec, CNN checkpoints and 1000 BOSSBase test covers; imports nothing from other projects. |

## Evidence levels

* **Implemented and unit-tested:** all modules above (`tests/`).
* **Experimentally evaluated (saved in `results/`):** policies A-D+ over 8 scenarios x 10 seeds; wireless variants
  (28/300 GHz, MIMO, RIS, mobility, interference); slicing; RS-FEC Monte-Carlo; edge offloading model; twin predictor.
* **Simplifying assumptions:** 2-D geometry; no MAC contention/scheduling; idealised control plane; i.i.d. errors
  within an SINR draw; simplified RIS far-field model; CPU-measured coding latency; no LDPC/Polar.
* **Future work / not done:** hardware or ns-3 validation, standards-conformant waveforms/MAC, PQC key exchange.

## Phase 2 addition (UADCO-6G research prototype)
```
backend/api.py  /api/uadco/run  /api/uadco/results  <--  frontend /uadco (research view)
                       |
modules/rahyx6g/uadco/
   uq.py            UncertainTwin: Kalman point forecast + ACI conformal upper bound + drift warning; UQLinkView
   orchestrator.py  UADCOPolicy(controller.Policy): robust link success, Beta credible trust bound (TrustLCB), joint K-route x option choice
   runner.py        experiment driver (network + PHY-coupled), extra stress scenarios, metrics
   predictor_eval.py  Experiment 2 harness
experiments/phase2/ run_experiment.py, analyze.py (paired stats, Holm), pareto.py, dev_tune_*.py, run_predictor_eval.py, run_scal_sens.sh, macro_summary.py
results/phase2/      raw CSV + config + analyses per experiment (never written into pre-existing result dirs)
```
Existing controller/twin/scenario modules are unchanged; U-variants subclass `Policy` and reuse the transport, trust and simulator layers.
Evidence level of the new part: implemented + unit-tested (`tests/test_uadco.py`) + evaluated in simulation (`docs/PHASE2_RESULTS.md`); the proposed benefit was **not** confirmed.
