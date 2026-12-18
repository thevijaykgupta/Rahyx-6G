"""RAHYX-6G wireless experiments (software simulation; docs/RAHYX6G_WIRELESS.md).

python scripts/run_rahyx6g_wireless.py [--seeds 10] [--messages 16] [--out results/rahyx6g_wireless]
Writes raw_runs.csv, summary.json, paired.json, slicing.json, rs_fec.json, edge.json, config_used.json.
"""
import argparse
import csv
import json
import math
import os
import random
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from scipy import stats  # noqa: E402

import scripts.run_rahyx6g_experiments as base  # noqa: E402  (deterministic_urandom, PASSWORD)
from modules.rahyx6g import edge, slicing, wireless as w  # noqa: E402
from modules.rahyx6g import pipeline as pl  # noqa: E402
from modules.rahyx6g.phy import fec  # noqa: E402

CELLS = [("ge_baseline", "D"), ("phy_omni", "D"), ("phy_mimo", "D"), ("phy_mimo_blocked", "D"), ("phy_mimo_ris", "D"),
         ("thz_noris", "D"), ("thz_ris", "D"), ("mobility_fixed_beam", "D"), ("mobility_tracking", "D"),
         ("mobility_ideal", "D"), ("integrated", "A"), ("integrated", "D")]
PAIRS = [("phy_mimo|D", "phy_omni|D", "MIMO beamforming vs single antenna"),
         ("phy_mimo_ris|D", "phy_mimo_blocked|D", "RIS vs no RIS (28 GHz, blocked cut)"),
         ("thz_ris|D", "thz_noris|D", "RIS vs no RIS (300 GHz, blocked cut)"),
         ("mobility_tracking|D", "mobility_fixed_beam|D", "beam tracking vs fixed beam"),
         ("mobility_ideal|D", "mobility_tracking|D", "genie beams vs tracking (tracking loss)"),
         ("integrated|D", "integrated|A", "joint controller vs baseline policy, integrated wireless")]


def ci(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not xs:
        return {"mean": None, "ci95": None, "n": 0}
    m = statistics.fmean(xs)
    h = stats.t.ppf(0.975, len(xs) - 1) * statistics.stdev(xs) / math.sqrt(len(xs)) if len(xs) > 1 else None
    return {"mean": m, "ci95": h, "n": len(xs)}


def run_cells(seeds, n_msgs, cfg):
    rows = []
    payloads = {s: pl.make_payloads(s, n_msgs, base.PASSWORD, "api") for s in seeds}
    for var, pol in CELLS:
        v = {**cfg["defaults"], **cfg["variants"][var]}
        for s in seeds:
            pngs, msgs, _ = payloads[s]
            t0 = time.perf_counter()
            r = w.run(var, pol, s, pngs, cfg)
            wall = time.perf_counter() - t0
            e2e = []
            for m, msg in zip(r["messages"], msgs):
                stage = "network"
                if m["delivered"]:
                    stage, rx, _ = pl.receiver(m["data"], base.PASSWORD, "api")
                    stage = stage if rx == msg or stage != "ok" else "mismatch"
                e2e.append(stage == "ok")
            ms = r["messages"]
            ph = r["phy"]
            dl = [m for m in ms if m["delivered"]]
            sinr = ph["mean_sinr_db"]
            bw = v["bandwidth_hz"] if v.get("channel") != "gilbert_elliott" else None
            row = {"variant": var, "policy": pol, "seed": s,
                   "e2e": statistics.fmean(e2e), "net_delivery": statistics.fmean(m["delivered"] for m in ms),
                   "pdr": statistics.fmean(m["pdr"] for m in ms),
                   "latency_ms": 1000 * statistics.fmean(m["latency_s"] for m in dl) if dl else None,
                   "goodput_mbps": statistics.fmean(m["goodput_bps"] for m in dl) / 1e6 if dl else None,
                   "energy_mj": 1000 * statistics.fmean(m["energy_j"] for m in ms),
                   "overhead": statistics.fmean(m["overhead_ratio"] for m in ms),
                   "mean_sinr_db": sinr, "raw_ber": ph["raw_ber"],
                   "spectral_eff_bps_hz": (ph["mean_bits_per_symbol"] * (1 - 0.25)) if ph["mean_bits_per_symbol"] else None,
                   "shannon_capacity_gbps": (bw * math.log2(1 + 10 ** (sinr / 10)) / 1e9) if (bw and sinr is not None) else None,
                   "outage_frac": ph["outage_tx"] / ph["tx"] if ph["tx"] else None,
                   "rs_used_frac": statistics.fmean(bool(m["decision"].get("rs_nsym")) for m in ms),
                   "dual_used_frac": statistics.fmean(bool(m["decision"].get("dual")) for m in ms),
                   "sat_route_frac": statistics.fmean(any("sat" in (rt or []) for rt in m["routes"]) for m in ms),
                   "sim_wall_ms_per_msg": 1000 * wall / len(ms)}
            mob = r.get("mobility")
            if mob:
                row.update({"handovers": mob["handovers"], "ho_failures": mob["failures"],
                            "ho_success_rate": mob["handover_success_rate"], "ping_pong": mob["ping_pong"],
                            "interruption_s": mob["interruption_s"], "availability": mob["availability"],
                            "beam_alignment": mob["beam_alignment_rate"]})
            rows.append(row)
        print(var, pol, "e2e", round(statistics.fmean(r_["e2e"] for r_ in rows if r_["variant"] == var and r_["policy"] == pol), 3), flush=True)
    return rows


def summarise(rows):
    keys = [k for k in rows[0] if k not in ("variant", "policy", "seed")] + \
           ["handovers", "ho_failures", "ho_success_rate", "ping_pong", "interruption_s", "availability", "beam_alignment"]
    keys = list(dict.fromkeys(keys))
    out = {}
    for var, pol in CELLS:
        rs = [r for r in rows if r["variant"] == var and r["policy"] == pol]
        out[f"{var}|{pol}"] = {k: ci([r.get(k) for r in rs]) for k in keys}
    return out


def paired(rows):
    by = {(f"{r['variant']}|{r['policy']}", r["seed"]): r for r in rows}
    seeds = sorted({r["seed"] for r in rows})
    out = {}
    for a, b, label in PAIRS:
        res = {"label": label}
        for m in ("e2e", "pdr", "energy_mj", "latency_ms", "mean_sinr_db", "goodput_mbps"):
            d = [by[(a, s)][m] - by[(b, s)][m] for s in seeds
                 if by[(a, s)].get(m) is not None and by[(b, s)].get(m) is not None]
            if len(d) > 1:
                mean = statistics.fmean(d)
                h = stats.t.ppf(0.975, len(d) - 1) * statistics.stdev(d) / math.sqrt(len(d))
                res[m] = {"diff": mean, "ci95": h, "n_pairs": len(d), "significant": bool(abs(mean) > h)}
        out[f"{a} - {b}"] = res
    return out


def run_slicing(seeds, cfg):
    res = {}
    for aware in (False, True):
        runs = [slicing.run("mobility_tracking", s, aware, 30.0, cfg) for s in seeds]
        res["aware" if aware else "agnostic"] = {
            sl: {k: ci([r[sl][k] for r in runs]) for k in ("qos_success_rate", "delivered_rate", "mean_latency_s",
                                                           "energy_j", "rejected", "offered", "dual_used", "rs_used")}
            for sl in runs[0]}
        res[("aware" if aware else "agnostic") + "_raw"] = runs
    diffs = {}
    for sl in res["aware_raw"][0]:
        d = [a[sl]["qos_success_rate"] - g[sl]["qos_success_rate"] for a, g in zip(res["aware_raw"], res["agnostic_raw"])]
        mean = statistics.fmean(d)
        h = stats.t.ppf(0.975, len(d) - 1) * statistics.stdev(d) / math.sqrt(len(d)) if len(d) > 1 else None
        diffs[sl] = {"diff_qos_success": mean, "ci95": h, "n_pairs": len(d), "significant": bool(h is not None and abs(mean) > h)}
    res["paired_aware_minus_agnostic"] = diffs
    return res


def run_rs(n_packets=400, size=1024, seed=0):
    rng = random.Random(seed)
    out = []
    data = rng.randbytes(size)
    t0 = time.perf_counter()
    for _ in range(20):
        enc = fec.encode(data, 16)
    enc_ms = (time.perf_counter() - t0) / 20 * 1000
    for ber in (1e-6, 1e-5, 1e-4, 3e-4, 1e-3, 3e-3):
        ok_plain = ok_rs = 0
        dec_t = 0.0
        for _ in range(n_packets):
            def corrupt(b):
                b = bytearray(b)
                for i in range(len(b) * 8):
                    if rng.random() < ber:
                        b[i // 8] ^= 1 << (i % 8)
                return bytes(b)
            ok_plain += corrupt(data) == data
            c = corrupt(enc)
            t1 = time.perf_counter()
            try:
                ok_rs += fec.decode(c, 16)[0] == data
            except ValueError:
                pass
            dec_t += time.perf_counter() - t1
        out.append({"ber": ber, "packet_success_uncoded": ok_plain / n_packets, "packet_success_rs": ok_rs / n_packets,
                    "decode_ms": dec_t / n_packets * 1000})
    return {"code": "RS(239,223) blocks, nsym=16 (t=8 bytes/block)", "packet_bytes": size,
            "coded_bytes": fec.coded_len(size, 16), "overhead_pct": 100 * (fec.coded_len(size, 16) / size - 1),
            "encode_ms": enc_ms, "n_packets_per_point": n_packets, "results": out}


def run_edge(seed=0):
    """Receiver task cost measured here; cycles = measured seconds x nominal 3.0 GHz (documented)."""
    png, _ = pl.sender(pl.load_cover(9300), "edge task", base.PASSWORD, "api")
    t0 = time.perf_counter()
    for _ in range(5):
        pl.receiver(png, base.PASSWORD, "api")
    task_s = (time.perf_counter() - t0) / 5
    cycles = task_s * 3.0e9
    rng = random.Random(seed)
    devices = {"IoT (mMTC, 0.1 GHz)": 1e8, "smartphone (2 GHz)": 2e9}
    out = {"measured_task_s": task_s, "task_cycles": cycles, "input_bits": len(png) * 8, "scenarios": []}
    for dname, f_loc in devices.items():
        for up_mbps in (5, 50, 500):
            for rho in (0.0, 0.5, 0.9):
                edges = [edge.EdgeNode("edge-near", 2e10, 0.004, rho), edge.EdgeNode("edge-far", 5e10, 0.020, 0.3)]
                opts = edge.options(cycles, len(png) * 8, up_mbps * 1e6, f_loc, edges)
                best = edge.select(opts)
                local = opts[0]
                out["scenarios"].append({"device": dname, "uplink_mbps": up_mbps, "near_edge_load": rho,
                                         "choice": best["where"], "latency_s": best["latency_s"],
                                         "local_latency_s": local["latency_s"], "energy_j": best["energy_j"],
                                         "local_energy_j": local["energy_j"]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--messages", type=int, default=16)
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "rahyx6g_wireless"))
    a = ap.parse_args()
    base.deterministic_urandom()
    os.makedirs(a.out, exist_ok=True)
    cfg = w.load_config()
    seeds = list(range(a.seeds))
    t0 = time.time()
    rows = run_cells(seeds, a.messages, cfg)
    with open(os.path.join(a.out, "raw_runs.csv"), "w", newline="") as f:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        wr = csv.DictWriter(f, fieldnames=keys)
        wr.writeheader(); wr.writerows(rows)
    outputs = {"summary.json": summarise(rows), "paired.json": paired(rows), "slicing.json": run_slicing(seeds, cfg),
               "rs_fec.json": run_rs(), "edge.json": run_edge(), "config_used.json": cfg}
    for k, v in outputs.items():
        with open(os.path.join(a.out, k), "w") as f:
            json.dump(v, f, indent=2, default=str)
    with open(os.path.join(a.out, "run_info.json"), "w") as f:
        json.dump({"seeds": seeds, "messages_per_run": a.messages, "cells": CELLS, "elapsed_s": round(time.time() - t0, 1),
                   "payload": "password-encrypted text, CNN-embedded (best_*) in BOSSBase test covers, PNG"}, f, indent=2)
    print("done", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
