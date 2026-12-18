# RAHYX-6G HTTP API (FastAPI, `backend/api.py`, default `http://127.0.0.1:8001`)

All endpoints are `GET` and return JSON. Invalid parameters return `400 {"detail": ...}`; missing saved results
return `404`. CORS allows any origin (local research tool, no authentication - do not expose publicly).
Interactive OpenAPI docs: `http://127.0.0.1:8001/docs`.

| Endpoint | Parameters (defaults) | Returns |
|---|---|---|
| `/api/health` | - | `{project, status, results_available{sim, phy}}` |
| `/api/sim/scenarios` | - | scenario names, policies A/B/C/D/D+ and their meaning |
| `/api/sim/run` | `scenario`(malicious_relay) `policy`(D) `seed`(0) `messages`(12, 1-40) | One executed run: nodes (trust, energy, failures), links, per-message results, controller decisions, detection, KPIs. Payloads are synthetic 9600-byte messages. |
| `/api/sim/results` | - | Saved results from `results/rahyx6g/` and `results/robustness_eval.json` |
| `/api/phy/linkbudget` | `f_ghz`(140; 1-450) `bandwidth_ghz`(2) `tx_dbm`(20) `n_elements`(64) `d_max_m`(200) `humidity`(50) | SNR/capacity/FSPL/absorption vs distance, max range, absorption spectrum |
| `/api/phy/pattern` | `n_elements`(16) `steer_deg`(0) `spacing_wl`(0.5) | ULA pattern, peak gain, HPBW |
| `/api/phy/ris` | `f_ghz`(28) `link_m`(60) `blockage_db`(25) `bits`(2) | No-RIS / random / optimised gain for 64-4096 elements, 16x16 phase map |
| `/api/phy/mobility` | `variant`(mobility_tracking) `seed`(0) | Executed mobility/handover timeline (SINR, serving AP), handover events and stats |
| `/api/phy/results` | - | Saved results from `results/rahyx6g_wireless/` |

Every computed response carries a `source` field stating that it is a software model.
Environment: `RAHYX6G_API_HOST`, `RAHYX6G_API_PORT`. Frontend finds the API through `VITE_API_URL` (`frontend/.env`).
