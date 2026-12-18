"""RAHYX-6G experiments (software simulation; see docs/RAHYX6G.md).

python scripts/run_rahyx6g_experiments.py [--seeds 5] [--messages 16]
Writes results/rahyx6g/: config.json, raw_messages.csv, summary.json/.csv, decisions_sample.json,
redundancy.json, stego_gateway.json, predictor.json, figures/*.png
"""
import argparse
import csv
import json
import math
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

from modules.rahyx6g import pipeline as pl  # noqa: E402
from modules.rahyx6g import scenario as sc  # noqa: E402
from modules.rahyx6g import controller as ctl  # noqa: E402

OUT = os.path.join(ROOT, "results", "rahyx6g")


def deterministic_urandom(seed=20261029):
    """EXPERIMENTS ONLY: make salts/IVs reproducible so encrypted payload sizes (and thus packet
    counts) are identical across processes. Never used by the API, where randomness is required."""
    import random as _r
    rng = _r.Random(seed)
    os.urandom = lambda n: bytes(rng.getrandbits(8) for _ in range(n))
    import types
    import cryptography.fernet as _fernet  # Fernet tokens also embed the current time
    _fernet.time = types.SimpleNamespace(time=lambda: 1_700_000_000)
POLICIES = ["A", "B", "C", "D", "D+"]
PASSWORD = "rahyx6g-experiment"


def ci95(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not xs:
        return {"mean": None, "ci95": None, "n": 0}
    m = statistics.fmean(xs)
    if len(xs) < 2:
        return {"mean": m, "ci95": None, "n": len(xs)}
    h = stats.t.ppf(0.975, len(xs) - 1) * statistics.stdev(xs) / math.sqrt(len(xs))
    return {"mean": m, "ci95": h, "n": len(xs)}


def run_network(seeds, n_msgs, coder, raw_rows, decisions):
    summary = {}
    payload_cache = {s: pl.make_payloads(s, n_msgs, PASSWORD, coder) for s in seeds}
    for name in sc.SCENARIOS:
        for pol in POLICIES:
            per_seed = []
            for s in seeds:
                pngs, msgs, _ = payload_cache[s]
                r = sc.run(name, pol, s, pngs)
                e2e, lat, gp, retx, ovh, energy, pdr, net_ok, corrupt = [], [], [], [], [], [], [], [], []
                for m, msg in zip(r["messages"], msgs):
                    stage = "network"
                    if m["delivered"]:
                        stage, rx, _ = pl.receiver(m["data"], PASSWORD, coder)
                        stage = stage if rx == msg or stage != "ok" else "mismatch"
                    ok = stage == "ok"
                    raw_rows.append({"scenario": name, "policy": pol, "seed": s, "msg": m["msg_id"], "stage": stage,
                                     "net_delivered": m["delivered"], "latency_s": m["latency_s"], "pdr": m["pdr"],
                                     "packets_sent": m["packets_sent"], "lost": m["lost"], "congestion": m["congestion"],
                                     "node_down": m["node_down"], "link_down": m["link_down"],
                                     "malicious_drop": m["malicious_drop"], "corrupt_discarded": m["corrupt_discarded"],
                                     "retransmissions": m["retransmissions"], "fec_recovered": m["fec_recovered"],
                                     "overhead_ratio": m["overhead_ratio"], "energy_j": m["energy_j"],
                                     "route_changes": m["route_changes"], "packet_size": m["decision"]["packet_size"],
                                     "fec_k": m["decision"]["fec_k"], "max_rounds": m["decision"]["max_rounds"]})
                    e2e.append(ok); net_ok.append(m["delivered"]); pdr.append(m["pdr"])
                    retx.append(m["retransmissions"]); ovh.append(m["overhead_ratio"]); energy.append(m["energy_j"])
                    arrived = m["packets_received_ok"] + m["corrupt_discarded"]
                    corrupt.append(m["corrupt_discarded"] / arrived if arrived else None)
                    if ok:
                        lat.append(m["latency_s"]); gp.append(m["goodput_bps"])
                if s == seeds[0]:
                    decisions[f"{name}|{pol}"] = r["log"][:40]
                per_seed.append({
                    "e2e_success": statistics.fmean(e2e), "net_delivery": statistics.fmean(net_ok),
                    "pdr": statistics.fmean(pdr), "latency_s": statistics.fmean(lat) if lat else None,
                    "goodput_kbps": statistics.fmean(gp) / 1000 if gp else None,
                    "retransmissions": statistics.fmean(retx), "overhead_ratio": statistics.fmean(ovh),
                    "energy_mj_per_msg": 1000 * statistics.fmean(energy),
                    "packet_corrupt_rate": statistics.fmean([c for c in corrupt if c is not None]) if any(c is not None for c in corrupt) else None,
                    "route_changes": statistics.fmean([m["route_changes"] for m in r["messages"]]),
                    "recovery_time_s": r["recovery_time_s"], **{f"det_{k}": v for k, v in r["detection"].items()}})
            summary[f"{name}|{pol}"] = {k: ci95([p[k] for p in per_seed]) for k in per_seed[0]}
            print(name, pol, "e2e", round(summary[f"{name}|{pol}"]["e2e_success"]["mean"], 3), flush=True)
    return summary


def run_redundancy(seeds, n_msgs):
    """Packet-level reliability baselines on the poor channel, trust-aware routing, fixed settings."""
    variants = {"none": (0, 1), "fec_k4": (4, 1), "arq_3": (0, 3), "fec_k4+arq_3": (4, 3), "adaptive(D)": None}
    out = {}
    payloads = {s: pl.make_payloads(s, n_msgs, PASSWORD, "api")[0] for s in seeds}
    for vname, v in variants.items():
        rows = []
        for s in seeds:
            if v is None:
                r = sc.run("poor_low", "D", s, payloads[s])
            else:
                saved = dict(ctl.FIXED)
                ctl.FIXED.update({"fec_k": v[0], "max_rounds": v[1]})
                try:
                    r = sc.run("poor_low", "B", s, payloads[s])
                finally:
                    ctl.FIXED.clear(); ctl.FIXED.update(saved)
            ms = r["messages"]
            rows.append({"delivery": statistics.fmean(m["delivered"] for m in ms),
                         "overhead_ratio": statistics.fmean(m["overhead_ratio"] for m in ms),
                         "energy_mj_per_msg": 1000 * statistics.fmean(m["energy_j"] for m in ms),
                         "latency_s": statistics.fmean([m["latency_s"] for m in ms if m["delivered"]] or [float("nan")])})
        out[vname] = {k: ci95([r[k] for r in rows]) for k in rows[0]}
    return out


def run_stego_gateway(n=50):
    """Image-domain distortion at a gateway (lossless network): current API coder vs robust coder."""
    import cv2
    out = {}
    gw = {"none": None, "jpeg90": ("jpeg", 90), "resize50": "resize", "median3": "median"}
    for coder in ("api", "robust"):
        pngs, msgs, infos = pl.make_payloads(0, n, PASSWORD, coder, cover_start=9201)
        for gname, g in gw.items():
            ok = 0
            for png, msg in zip(pngs, msgs):
                data = png
                if g == "resize" or g == "median":
                    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
                    img = cv2.resize(cv2.resize(img, (32, 32)), (64, 64)) if g == "resize" else cv2.medianBlur(img, 3)
                    data = cv2.imencode(".png", img)[1].tobytes()
                stage, rx, _ = pl.receiver(data, PASSWORD, coder, transcode_quality=g[1] if isinstance(g, tuple) else None)
                ok += stage == "ok" and rx == msg
            out[f"{coder}|{gname}"] = ok / n
        out[f"{coder}|psnr_db"] = statistics.fmean(i["psnr_db"] for i in infos)
        out[f"{coder}|embed_ms"] = 1000 * statistics.fmean(i["embed_s"] for i in infos)
        out[f"{coder}|crypto_ms"] = 1000 * statistics.fmean(i["crypto_s"] for i in infos)
        out[f"{coder}|png_bytes"] = statistics.fmean(i["png_bytes"] for i in infos)
    out["n_covers"] = n
    out["covers"] = "BOSSBase 9201..9250 (test split)"
    return out


def run_predictor(seeds, n_msgs, horizon_s=3.0):
    """Held-out seeds of 'changing_quality': twin linear-trend prediction vs persistence."""
    import random
    err_pred, err_pers, lead = [], [], []
    for s in seeds:
        payloads = [random.Random(i).randbytes(9600) for i in range(n_msgs)]
        r = sc.run("changing_quality", "D+", s, payloads)
        twin, net, truth = r["twin"], r["net"], r["truth"]
        from modules.rahyx6g.trust import LinkEstimator  # persistence = decayed current estimate
        for link in truth["ramped_links"]:
            if link not in twin.win:
                continue
            first_pred = first_true = None
            for t10 in range(20, int(10 * (1 + n_msgs * 2.5))):
                t = t10 / 10
                p = twin.predict_loss(link, t, horizon_s)
                pts = twin.series(link, t)
                if p is None or not pts:
                    continue
                true_future = net.links[link].expected_loss(t + horizon_s)
                err_pred.append(abs(p - true_future))
                err_pers.append(abs(pts[-1][1] - true_future))
                if first_pred is None and p > 0.3:
                    first_pred = t
                if first_true is None and net.links[link].expected_loss(t) > 0.3:
                    first_true = t
            if first_pred is not None and first_true is not None:
                lead.append(first_true - first_pred)
    return {"seeds": seeds, "horizon_s": horizon_s, "n_predictions": len(err_pred),
            "mae_trend": statistics.fmean(err_pred) if err_pred else None,
            "mae_persistence": statistics.fmean(err_pers) if err_pers else None,
            "warning_lead_s": ci95(lead), "target": "link loss probability at t+horizon (simulator ground truth)"}


def figures(summary):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(os.path.join(OUT, "figures"), exist_ok=True)
    scen = list(sc.SCENARIOS)
    for metric, label in [("e2e_success", "End-to-end payload recovery rate"), ("energy_mj_per_msg", "Energy per message (mJ)"),
                          ("overhead_ratio", "Bytes on air / payload bytes")]:
        fig, ax = plt.subplots(figsize=(11, 4))
        w = 0.16
        for j, pol in enumerate(POLICIES):
            ms = [summary[f"{s}|{pol}"][metric]["mean"] or 0 for s in scen]
            es = [summary[f"{s}|{pol}"][metric]["ci95"] or 0 for s in scen]
            ax.bar(np.arange(len(scen)) + (j - 2) * w, ms, w, yerr=es, label=pol, capsize=2)
        ax.set_xticks(np.arange(len(scen)), scen, rotation=20)
        ax.set_ylabel(label)
        ax.legend(ncol=5)
        ax.set_title(f"{label} (mean ± 95% CI over seeds; simulated)")
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, "figures", f"{metric}.png"), dpi=150)
        plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--messages", type=int, default=16)
    ap.add_argument("--out", type=str, default=OUT)
    a = ap.parse_args()
    globals()["OUT"] = a.out
    deterministic_urandom()
    seeds = list(range(a.seeds))
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    raw, decisions = [], {}
    summary = run_network(seeds, a.messages, "api", raw, decisions)
    redundancy = run_redundancy(seeds, a.messages)
    gateway = run_stego_gateway()
    predictor = run_predictor(list(range(100, 100 + a.seeds)), a.messages)
    with open(os.path.join(OUT, "raw_messages.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(raw[0]))
        w.writeheader(); w.writerows(raw)
    for fname, obj in [("summary.json", summary), ("decisions_sample.json", decisions), ("redundancy.json", redundancy),
                       ("stego_gateway.json", gateway), ("predictor.json", predictor)]:
        with open(os.path.join(OUT, fname), "w") as f:
            json.dump(obj, f, indent=2, default=str)
    with open(os.path.join(OUT, "summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        keys = list(next(iter(summary.values())))
        w.writerow(["scenario", "policy"] + [f"{k}_{x}" for k in keys for x in ("mean", "ci95")])
        for key, v in summary.items():
            w.writerow(key.split("|") + [v[k][x] for k in keys for x in ("mean", "ci95")])
    with open(os.path.join(OUT, "config.json"), "w") as f:
        json.dump({"seeds": seeds, "messages_per_run": a.messages, "interval_s": 2.5, "policies": POLICIES,
                   "scenarios": sc.SCENARIOS, "topology": "4x4 grid, src n0_0 -> dst n3_3",
                   "stego_coder": "api (backend best_*), password-encrypted body", "covers": "BOSSBase test split 9001-10000",
                   "predictor_seeds": list(range(100, 100 + a.seeds)), "elapsed_s": round(time.time() - t0, 1)}, f, indent=2)
    figures(summary)
    print("done in", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
