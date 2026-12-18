# RAHYX-6G

**An integrated 6G-inspired wireless communication and network simulation framework** for studying how
routing, relay trust, forward error correction and retransmission should be chosen *together* in
multi-hop, blockage-prone networks, and for evaluating such controllers with statistically careful,
reproducible experiments.

RAHYX-6G is a research simulator. It is **not** a standards-compliant 6G stack, has not been validated
against hardware or ns-3, and every result in this repository is a simulation result (see
[Scope and limitations](#scope-and-limitations)).

---

## Highlights

| Area | What is implemented |
|---|---|
| Physical layer | 28 GHz / 300 GHz link budget, six-line molecular absorption (100-450 GHz), log-normal shadowing, Rician/Rayleigh fading with Doppler (Jakes AR(1)), SINR with interferers, adaptive M-QAM, ULA/UPA beamforming and tracking, RIS cascade, random-waypoint mobility, A3 handover, airtime energy model |
| Network layer | Discrete-event simulator: directed links with Gilbert-Elliott loss, FIFO queues, background traffic, node failure, black/grey-hole relays |
| Reliability layer | CRC32 per packet, XOR-parity FEC, optional Reed-Solomon, selective-repeat ARQ, node-disjoint dual-path transmission, end-to-end SHA-256 check |
| Trust and state estimation | Time-decayed Beta relay trust (watchdog evidence), ACK-based link estimator, windowed trend forecast, Kalman + adaptive-conformal uncertainty margin |
| Controllers | Sequential baseline (D), prediction variant (D+), joint route-and-redundancy selection (U-noUQ, meanTrust), uncertainty-aware variant (U-full), diagnostic oracles, ETX-based baselines |
| Services | eMBB / URLLC / mMTC slicing, admission control, fairness metrics, edge offloading |
| Tooling | FastAPI backend, React/Vite dashboard, 87 automated tests, seeded experiment runners with frozen-protocol hash manifests |

## Architecture

```
frontend (React + Vite, :8081) --HTTP/JSON--> backend/api.py (FastAPI, :8001)
                                                   |
modules/rahyx6g
  scenario.py, wireless.py        scenario and experiment drivers
  controller.py, uadco/           policies: D, D+, joint selection, uncertainty-aware variants
  twin.py, trust.py               state estimators and relay trust
  transport.py                    packets, CRC32, XOR parity, ARQ, dual path, energy
  slicing.py, edge.py             service layer
  sim.py                          discrete-event network core
  phy/                            thz, channel, antenna, ris, mobility, link, fec, world
  phase3/, phase5/, phase6/       instrumented runners, topology generator, baselines
  stego_payload/                  optional payload adapter used by pipeline.py
```

Module-level detail is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Repository layout

| Path | Content |
|---|---|
| `modules/rahyx6g/` | The simulator and all models |
| `backend/api.py` | REST API (`/api/health`, `/api/sim/*`, `/api/phy/*`, `/api/uadco/*`) |
| `frontend/` | Dashboard: wireless, routing, research and UADCO views |
| `experiments/` | Seeded experiment runners and analysis scripts, grouped by study phase |
| `scripts/` | Network, wireless and twin-control experiments; report generation |
| `configs/` | Wireless variant configuration |
| `results/` | Raw per-run data, configurations, analyses and frozen-protocol manifests |
| `tests/` | Unit, integration and API tests |
| `docs/` | Models, protocols, method and reproducibility notes |

## Getting started

Requirements: Python 3.10+, Node 18+ (dashboard only).

```bash
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
```

`requirements-lock.txt` lists the exact versions used for the reported results. The `torch`,
`opencv-python` and `cryptography` packages are needed only by the optional payload adapter.

Run the tests (87 tests, about 75 s on a CPU):

```bash
python -m pytest -q
```

Start the API and dashboard:

```bash
python backend/api.py                 # http://127.0.0.1:8001
cd frontend && npm install && npm run dev   # http://localhost:8081
```

PowerShell helpers `start_backend.ps1`, `start_frontend.ps1` and `run_tests.ps1` (and `.sh`
equivalents for the first and last) wrap these commands. Host, port and API address are configured
through the variables in `.env.example`.

## Reproducing the experiments

Every runner is seeded, writes only to a new results folder and refuses to overwrite existing raw files.
Seeds are never shared between evidence tiers.

| Tier | Seeds | Runner | Analysis |
|---|---|---|---|
| Exploratory (E1) | 400-419 | `experiments/phase3/run_experiment3.py` | `analyze3.py`, `analyze_fallback.py` |
| Selection (E2) | 1000-1029 | `experiments/phase3/run_experiment3.py` | `analyze3.py`, `pareto3.py` |
| Confirmation (E3) | 2000-2029 | `experiments/phase3/run_experiment3.py` | `analyze3.py`, `pareto3.py` |
| Topology generalisation (E5) | 6000-6029 | `experiments/phase5/run_cells.py` | `analyze_confirm.py` |
| Classic-metric baselines (E6) | 7000-7029 | `experiments/phase6/run_cells6.py` | `analyze_phase6.py` |

Example (reduced) run of the baseline comparison, written to a new folder:

```bash
python experiments/phase6/run_cells6.py --name demo --seeds 7000:7003 --cells grid16 \
       --configs D U-noUQ-meanTrust A ETX-ARQ ETX-2P-FEC
```

The analysis scripts read the stored run of their tier (for example `results/phase6/conf6/raw.csv`),
so `analyze_phase6.py` reproduces the reported baseline statistics from the saved raw data directly:

```bash
python experiments/phase6/analyze_phase6.py
```

Full protocols, commands and the freeze procedure are documented in
[docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md), [docs/PHASE5_CONFIRMATORY_PROTOCOL.md](docs/PHASE5_CONFIRMATORY_PROTOCOL.md)
and [docs/PHASE6_CONFIRMATORY_PROTOCOL.md](docs/PHASE6_CONFIRMATORY_PROTOCOL.md). A full 30-seed
run of one tier takes from tens of minutes to a few hours on a CPU.

## Evaluation method

* **Common random numbers.** Controllers see identical topology, traffic and loss processes per seed, so
  differences are paired.
* **Statistics.** Per-seed macro means over 14 scenarios, paired t-tests, 95 % t confidence intervals,
  paired effect size, Wilcoxon robustness check, Holm correction within each declared family, and a
  matched-energy bootstrap that compares controllers at equal energy.
* **Denominators.** Delivery per offered message; energy per offered message is the primary cost.
* **Frozen protocols.** The Phase 5 and Phase 6 protocols were frozen with SHA-256 manifests
  (`results/*/protocol_frozen/MANIFEST.json`) before their runs. These are local freezes, not
  independent registrations.

## Main findings

All values are simulation outcomes, relative to the sequential baseline D unless stated.

* Joint route-and-redundancy selection (meanTrust) raised macro delivery from 0.8955 to 0.9159
  (+0.0204, 95 % CI +0.0135 to +0.0272) on 30 confirmation seeds at +3.3 % energy per offered message.
* The gain is concentrated in poor-link scenarios (+0.071 in a post hoc four-scenario group) and is
  +0.0175 at matched energy. It is absent in the PHY-coupled variants and in random geometric graphs.
* Across topology and load cells, one of eight non-anchor cells met the pre-declared rule.
* Against re-implemented ETX-based baselines, joint selection is clearly better than single-path ETX
  with ARQ, and better than ETX with dual-path FEC in grid topologies at lower energy cost, but
  worse in the 36-node random graph (-0.019 delivery).
* The Kalman/conformal uncertainty extension cost about 48 % more energy without a significant
  delivery gain, because only 8.8 % of decision-time queries met a calibrated link.
* Slice-aware admission improved URLLC delivery and reduced mMTC service.

## Scope and limitations

* Simulation only: no hardware, testbed, ns-3 or 3GPP-conformant stack is involved.
* The PHY model is far-field and narrowband; there is no MAC contention, 3-D geometry or near-field RIS.
* The control plane is idealised (loss-free observation reports).
* ETX baselines re-implement the path metric within this transport; they are not complete routing
  protocols. Other published multipath-with-FEC schemes are not reproduced.
* The meanTrust variant and the poor-link grouping were identified post hoc on the selection tier;
  later tiers are fresh-seed confirmations.
* Topologies are grids and random geometric graphs of up to 64 nodes.

## Citation

See [CITATION.cff](CITATION.cff). Licensed under the MIT License ([LICENSE](LICENSE)).
