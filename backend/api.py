"""FastAPI backend for the RAHYX-6G wireless communication framework.

Standalone application (own entry point, routes, port and configuration). It registers only the
wireless routes: /api/sim/* (discrete-event network simulation and saved experiment results) and
/api/phy/* (THz/mmWave link budget, array pattern, RIS, mobility/handover, saved PHY results),
plus /api/health. The route bodies are unchanged from the combined project's backend/api.py.

Run from backend/:   python api.py        (default http://127.0.0.1:8001)
Environment: RAHYX6G_API_HOST (default 127.0.0.1), RAHYX6G_API_PORT (default 8001).
"""
import os
import random as _random
import sys

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# `modules/` lives at the project root; make it importable when run from backend/
sys.path.insert(0, os.path.dirname(BASE_DIR))

app = FastAPI(title="RAHYX-6G Wireless API")

# CORS for the RAHYX-6G frontend (no cookies/auth are used)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/sim/scenarios")
async def sim_scenarios():
    from modules.rahyx6g import scenario as sc
    return {"scenarios": list(sc.SCENARIOS), "policies": ["A", "B", "C", "D", "D+"],
            "policy_meaning": {"A": "shortest path + fixed reliability", "B": "trust-aware + fixed",
                               "C": "shortest path + adaptive reliability", "D": "trust-aware + adaptive",
                               "D+": "D with predictive digital-twin link estimates"}}


@app.get("/api/sim/run")
async def sim_run(scenario: str = "malicious_relay", policy: str = "D", seed: int = 0, messages: int = 12):
    """One executed RAHYX-6G simulation run (software model, not a real network).
    Payloads are synthetic 9600-byte messages (stego-PNG sized) to keep the call fast."""
    from modules.rahyx6g import scenario as sc
    if scenario not in sc.SCENARIOS or policy not in ("A", "B", "C", "D", "D+") or not 1 <= messages <= 40:
        raise HTTPException(status_code=400, detail="invalid scenario/policy/messages")
    rng = _random.Random(seed)
    r = sc.run(scenario, policy, seed, [rng.randbytes(9600) for _ in range(messages)])
    net, t_end = r["net"], r["net"].events.now
    msgs = [{k: m[k] for k in ("msg_id", "delivered", "latency_s", "pdr", "packets_sent", "retransmissions",
                               "overhead_ratio", "energy_j", "lost", "congestion", "malicious_drop",
                               "corrupt_discarded", "fec_recovered", "route_changes")} | {"route": m["routes"][-1],
            "decision": m["decision"]} for m in r["messages"]]
    delivered = [m for m in msgs if m["delivered"]]
    return {
        "source": "executed RAHYX-6G discrete-event simulation (software model; see docs/RAHYX6G.md)",
        "scenario": scenario, "policy": policy, "seed": seed, "sim_time_s": round(t_end, 2),
        "nodes": [{"id": n, "role": node.role, "energy_spent_mj": round(1000 * node.spent_j, 3),
                   "trust_est": round(r["trust"].trust(n, t_end), 4), "evidence": round(r["trust"].evidence(n, t_end), 2),
                   "flagged": n in r["trust"].flag_time,
                   "down": [list(map(lambda x: None if x == float("inf") else x, iv)) for iv in node.down]}
                  for n, node in net.nodes.items()],
        "links": [{"u": u, "v": v, "true_expected_loss": round(l.expected_loss(t_end), 4), **l.stats}
                  for (u, v), l in net.links.items() if u < v],
        "messages": msgs,
        "decisions": r["log"][:80],
        "detection": r["detection"],
        "truth": {k: v for k, v in r["truth"].items() if k != "ramped_links"},
        "recovery_time_s": r["recovery_time_s"],
        "kpi": {
            "delivery_rate": len(delivered) / len(msgs),
            "pdr": sum(m["pdr"] for m in msgs) / len(msgs),
            "mean_latency_s": sum(m["latency_s"] for m in delivered) / len(delivered) if delivered else None,
            "mean_overhead_ratio": sum(m["overhead_ratio"] for m in msgs) / len(msgs),
            "energy_mj_per_msg": 1000 * sum(m["energy_j"] for m in msgs) / len(msgs),
            "retransmissions": sum(m["retransmissions"] for m in msgs),
        },
    }


@app.get("/api/sim/results")
async def sim_results():
    """Saved experiment outputs (results/rahyx6g/*.json, results/robustness_eval.json)."""
    import json as _json
    root = os.path.join(os.path.dirname(BASE_DIR), "results")
    files = {"summary": "rahyx6g/summary.json", "config": "rahyx6g/config.json", "redundancy": "rahyx6g/redundancy.json",
             "stego_gateway": "rahyx6g/stego_gateway.json", "predictor": "rahyx6g/predictor.json",
             "stego_robustness": "robustness_eval.json"}
    out = {}
    for k, rel in files.items():
        p = os.path.join(root, rel)
        if os.path.exists(p):
            with open(p) as f:
                out[k] = _json.load(f)
    if "summary" not in out:
        raise HTTPException(status_code=404, detail="No experiment results; run scripts/run_rahyx6g_experiments.py")
    out["source"] = "files written by scripts/run_rahyx6g_experiments.py (results/robustness_eval.json is a saved result file)"
    return out


@app.get("/api/phy/linkbudget")
async def phy_linkbudget(f_ghz: float = 140.0, bandwidth_ghz: float = 2.0, tx_dbm: float = 20.0, n_elements: int = 64,
                         d_max_m: float = 200.0, humidity: float = 50.0):
    """THz/mmWave link budget vs distance (computed; Kokkoniemi et al. 2021 six-line absorption, 100-450 GHz)."""
    from modules.rahyx6g.phy import thz
    if not (1 <= f_ghz <= 450 and 0 < bandwidth_ghz <= 50 and 1 <= n_elements <= 4096 and 1 <= d_max_m <= 5000 and 0 <= humidity <= 100):
        raise HTTPException(status_code=400, detail="parameter out of range")
    lb = thz.LinkBudget(f_ghz * 1e9, bandwidth_ghz * 1e9, tx_dbm, rel_humidity_pct=humidity, snr_min_db=10.5)
    g = 10 * np.log10(n_elements)
    pts = [lb.evaluate(float(d), g, g) for d in np.linspace(1, d_max_m, 60)]
    spectrum = [{"f_ghz": f, "absorption_db_per_km": thz.absorption_db(f * 1e9, 1000, rel_humidity_pct=humidity)}
                for f in range(100, 451, 5)]
    return {"source": "computed link budget (software model)", "array_gain_db_each_side": g, "points": pts,
            "max_range_m": lb.max_range_m(g, g), "absorption_spectrum": spectrum}


@app.get("/api/phy/pattern")
async def phy_pattern(n_elements: int = 16, steer_deg: float = 0.0, spacing_wl: float = 0.5):
    from modules.rahyx6g.phy.antenna import ULA
    if not (1 <= n_elements <= 1024 and -90 < steer_deg < 90 and 0.1 <= spacing_wl <= 2):
        raise HTTPException(status_code=400, detail="parameter out of range")
    u = ULA(n_elements, spacing_wl)
    th, g = u.pattern(u.weights(np.radians(steer_deg)), np.radians(np.linspace(-90, 90, 361)))
    return {"source": "computed ULA array factor", "theta_deg": np.degrees(th).round(2).tolist(),
            "gain_db": np.maximum(g, -40).round(2).tolist(), "peak_gain_db": float(10 * np.log10(n_elements)),
            "hpbw_deg": u.hpbw_deg(np.radians(steer_deg))}


@app.get("/api/phy/ris")
async def phy_ris(f_ghz: float = 28.0, link_m: float = 60.0, blockage_db: float = 25.0, bits: int = 2):
    from modules.rahyx6g.phy import ris as R
    if not (1 <= f_ghz <= 450 and 1 <= link_m <= 500 and 0 <= blockage_db <= 80 and 0 <= bits <= 8):
        raise HTTPException(status_code=400, detail="parameter out of range")
    rows = []
    for n in (64, 256, 1024, 4096):
        r = R.RIS((link_m / 2, 3.0), n, f_ghz * 1e9, planar=True)
        c = R.compare((0, 0), (link_m, 0), r, f_ghz * 1e9, blockage_db=blockage_db, bits=bits or None)
        rows.append({"elements": r.n, "no_ris_db": c["no_ris_db"], "random_phase_db": c["random_phase_db"],
                     "optimised_db": c["optimised_db"]})
    r = R.RIS((link_m / 2, 3.0), 256, f_ghz * 1e9, planar=True)
    ph = R.compare((0, 0), (link_m, 0), r, f_ghz * 1e9, blockage_db=blockage_db, bits=bits or None)["phases"]
    return {"source": "computed RIS cascade (simplified far-field model)", "rows": rows,
            "phases_16x16_rad": np.asarray(ph).reshape(16, 16).round(3).tolist()}


@app.get("/api/phy/mobility")
async def phy_mobility(variant: str = "mobility_tracking", seed: int = 0):
    from modules.rahyx6g import wireless as W
    cfg = W.load_config()
    if variant not in cfg["variants"] or not cfg["variants"][variant].get("mobile_ue"):
        raise HTTPException(status_code=400, detail="variant must be a mobile-UE variant")
    tl, events, st = W.ue_link_timeline(variant, seed, cfg, dt=0.25)
    sp = {**cfg["defaults"], **cfg["variants"][variant]}["spacing_m"]
    aps = [{"id": f"n{r}_{c}", "x": c * sp, "y": r * sp} for r in range(4) for c in range(4)]
    return {"source": "executed mobility/handover simulation", "timeline": tl, "handover_events": events,
            "handover_stats": st, "aps": aps}


@app.get("/api/phy/results")
async def phy_results():
    import json as _json
    d = os.path.join(os.path.dirname(BASE_DIR), "results", "rahyx6g_wireless")
    out = {}
    for k in ("summary", "paired", "slicing", "rs_fec", "edge", "run_info"):
        fp = os.path.join(d, f"{k}.json")
        if os.path.exists(fp):
            with open(fp) as f:
                out[k] = _json.load(f)
    if "summary" not in out:
        raise HTTPException(status_code=404, detail="No wireless results; run scripts/run_rahyx6g_wireless.py")
    if "slicing" in out:
        out["slicing"] = {k: v for k, v in out["slicing"].items() if not k.endswith("_raw")}
    out["source"] = "files written by scripts/run_rahyx6g_wireless.py"
    return out


@app.get("/api/uadco/run")
async def uadco_run(scenario: str = "sudden_degradation", seed: int = 0, messages: int = 12, target: float = 0.99):
    """Phase-2 research view: baseline D vs UADCO-6G (uncertainty-aware twin + joint orchestrator) on the same seed.
    Executed simulation (software model); twin forecasts are the policy's own, evaluated at the end of the run."""
    from modules.rahyx6g.uadco import runner as R
    R.register_scenarios()
    from modules.rahyx6g import scenario as sc
    if scenario not in sc.SCENARIOS or not 1 <= messages <= 24 or not 0.5 <= target < 1:
        raise HTTPException(status_code=400, detail="invalid scenario/messages/target")
    out = {"source": "executed UADCO-6G experiment run (software model; docs/UADCO_ALGORITHM.md)", "scenario": scenario,
           "seed": seed, "target": target, "runs": {}}
    for cfg in ("D", "U-noUQ", "U-full"):
        r = R.run_one(scenario, cfg, seed, n_messages=messages, target=target, detail=True)
        d = r.pop("_detail")
        out["runs"][cfg] = {"kpi": {k: r[k] for k in ("delivery", "latency_s", "energy_j_per_delivered_msg", "retx",
                                                         "overhead_ratio", "malicious_exposure", "decide_ms", "infeasible_decisions")},
                            **d}
    return out


@app.get("/api/uadco/results")
async def uadco_results():
    """Saved Phase-2 results (results/phase2/): paired analysis, Pareto points, predictor scores."""
    import json as _json
    root = os.path.join(os.path.dirname(BASE_DIR), "results", "phase2")
    files = {"analysis_primary": "e_main/analysis_primary.json", "pareto": "e_pareto/pareto.json",
             "predictor": "e_predictor/predictor_scores.json", "config": "e_main/config.json"}
    out = {}
    for k, rel in files.items():
        fp = os.path.join(root, rel)
        if os.path.exists(fp):
            with open(fp) as f:
                out[k] = _json.load(f)
    if "analysis_primary" not in out:
        raise HTTPException(status_code=404, detail="No Phase-2 results; see docs/REPRODUCIBILITY.md")
    out["source"] = "files written by experiments/phase2/*.py"
    return out


@app.get("/api/health")
async def health():
    """Service status and availability of the saved experiment results."""
    root = os.path.join(os.path.dirname(BASE_DIR), "results")
    return {
        "project": "RAHYX-6G",
        "status": "ok",
        "results_available": {
            "sim": os.path.exists(os.path.join(root, "rahyx6g", "summary.json")),
            "phy": os.path.exists(os.path.join(root, "rahyx6g_wireless", "summary.json")),
            "uadco": os.path.exists(os.path.join(root, "phase2", "e_main", "analysis_primary.json")),
        },
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("RAHYX6G_API_HOST", "127.0.0.1"),
                port=int(os.environ.get("RAHYX6G_API_PORT", "8001")))
