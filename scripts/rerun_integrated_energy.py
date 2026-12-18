"""Energy-accounting correction (2026-11): rerun ONLY the integrated cells with the unified airtime
energy model, check that every non-energy column reproduces the original rows exactly, then
replace those rows and recompute summary.json / paired.json. The original file is kept as
results/rahyx6g_wireless/raw_runs_pre_energyfix.csv.

python scripts/rerun_integrated_energy.py            # rerun + replace
python scripts/rerun_integrated_energy.py --check     # only count congestion drops in the other PHY cells
"""
import csv
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import scripts.run_rahyx6g_experiments as base  # noqa: E402
import scripts.run_rahyx6g_wireless as wl  # noqa: E402
from modules.rahyx6g import pipeline as pl, wireless as w  # noqa: E402

OUT = os.path.join(ROOT, "results", "rahyx6g_wireless")
TARGET = [("integrated", "A"), ("integrated", "D")]
ENERGY_COLS = {"energy_mj"}
TIMING_COLS = {"sim_wall_ms_per_msg"}


def payloads(seeds, n):
    base.deterministic_urandom()   # identical stream to the original run_cells call
    return {s: pl.make_payloads(s, n, base.PASSWORD, "api") for s in seeds}


def check_congestion(seeds, n):
    cfg = w.load_config()
    pay = payloads(seeds, n)
    tot = {}
    for var, pol in wl.CELLS:
        if var in ("integrated", "ge_baseline"):
            continue
        tot[f"{var}|{pol}"] = sum(sum(m["congestion"] for m in w.run(var, pol, s, pay[s][0], cfg)["messages"]) for s in seeds)
    print(json.dumps(tot, indent=1))
    return tot


def rerun(seeds, n):
    old_path = os.path.join(OUT, "raw_runs.csv")
    old = list(csv.DictReader(open(old_path)))
    cfg = w.load_config()
    base.deterministic_urandom()
    wl.CELLS[:] = TARGET
    new = wl.run_cells(seeds, n, cfg)
    key = lambda r: (r["variant"], r["policy"], str(r["seed"]))
    oldmap = {key(r): r for r in old}
    diffs = []
    for r in new:
        o = oldmap[key(r)]
        for k, v in r.items():
            if k in ENERGY_COLS | TIMING_COLS or k in ("variant", "policy", "seed"):
                continue
            ov = o.get(k, "")
            same = (ov == "" and v is None) or (ov != "" and v is not None and abs(float(ov) - float(v)) < 1e-9)
            if not same:
                diffs.append((key(r), k, ov, v))
    print("non-energy mismatches:", len(diffs), diffs[:5])
    if diffs:
        raise SystemExit("behaviour changed; not replacing results")
    shutil.copyfile(old_path, os.path.join(OUT, "raw_runs_pre_energyfix.csv"))
    newmap = {key(r): r for r in new}
    merged = []
    for r in old:
        k = key(r)
        if k in newmap:
            rr = {**r, **{c: newmap[k][c] for c in ENERGY_COLS | TIMING_COLS}}
            merged.append(rr)
        else:
            merged.append(r)
    fields = list(old[0].keys())
    with open(old_path, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields)
        wr.writeheader(); wr.writerows(merged)
    num = []
    for r in merged:
        d = {}
        for k, v in r.items():
            if k in ("variant", "policy"):
                d[k] = v
            elif k == "seed":
                d[k] = int(v)
            else:
                d[k] = None if v in ("", None) else float(v)
        num.append(d)
    wl.CELLS[:] = sorted({(r["variant"], r["policy"]) for r in num}, key=lambda c: [x for x in wl.CELLS].index(c) if c in wl.CELLS else 0)
    from scripts.run_rahyx6g_wireless import PAIRS  # noqa: F401
    import importlib
    importlib.reload(wl)               # restore the full CELLS list
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump(wl.summarise(num), f, indent=2)
    with open(os.path.join(OUT, "paired.json"), "w") as f:
        json.dump(wl.paired(num), f, indent=2)
    with open(os.path.join(OUT, "energy_fix_note.json"), "w") as f:
        json.dump({"date": "2026-11", "rerun_cells": TARGET, "seeds": seeds, "messages": n,
                   "change": "unified airtime energy model for all links (satellite P_tx 33 dBm); congestion drops cost 0",
                   "non_energy_columns_reproduced_exactly": True}, f, indent=2)
    print("replaced energy columns for", TARGET)


if __name__ == "__main__":
    if "--check" in sys.argv:
        check_congestion(list(range(10)), 16)
    else:
        rerun(list(range(10)), 16)
