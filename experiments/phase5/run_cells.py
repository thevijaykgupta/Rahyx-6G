"""Phase 5 runner (writes ONLY to results/phase5/<name>/, refuses to overwrite).
  python experiments/phase5/run_cells.py --name pilot1 --seeds 5000:5003 --cells grid16 grid36 ... --scenarios all14 --configs D U-noUQ-meanTrust
Scenario groups: all14 (the 14 Phase 3 scenarios), poor4 (poor_low poor_mid poor_congested grey_hole_poor)."""
import argparse, csv, hashlib, json, os, platform, sys, time
from multiprocessing import Pool
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from modules.rahyx6g.phase5 import topo as T
from modules.rahyx6g.phase3 import runner as P

ALL14 = P.EVAL8 + P.DEV3 + list(P.HELD_OUT)
POOR4 = ["poor_low", "poor_mid", "poor_congested", "grey_hole_poor"]


def job(a):
    cell, sc, cfg, seed = a
    try:
        r = T.run_cell(cell, sc, cfg, seed); r["error"] = ""
    except Exception as e:
        r = {"cell": cell, "scenario": sc, "config": cfg, "seed": seed, "error": repr(e)}
    return r


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True); ap.add_argument("--seeds", required=True)
    ap.add_argument("--cells", nargs="+", required=True); ap.add_argument("--scenarios", nargs="+", default=["all14"])
    ap.add_argument("--configs", nargs="+", required=True); ap.add_argument("--procs", type=int, default=6)
    a = ap.parse_args()
    out = os.path.join(ROOT, "results", "phase5", a.name)
    if os.path.exists(os.path.join(out, "raw.csv")):
        sys.exit(f"refusing to overwrite {out}/raw.csv")
    os.makedirs(out, exist_ok=True)
    lo, hi = map(int, a.seeds.split(":")); seeds = list(range(lo, hi))
    scen = []
    for s in a.scenarios:
        scen += {"all14": ALL14, "poor4": POOR4}.get(s, [s])
    jobs = [(c, s, cfg, sd) for c in a.cells for s in scen for cfg in a.configs for sd in seeds]
    t0 = time.time()
    with Pool(a.procs) as p:
        rows = p.map(job, jobs, chunksize=4)
    keys = sorted({k for r in rows for k in r})
    with open(os.path.join(out, "raw.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    code = {p: sha(os.path.join(ROOT, p)) for p in ("modules/rahyx6g/phase5/topo.py", "experiments/phase5/run_cells.py", "modules/rahyx6g/phase3/runner.py")}
    json.dump({"name": a.name, "cells": a.cells, "cell_specs": {c: T.CELLS[c] for c in a.cells}, "scenarios": scen, "seeds": seeds, "configs": a.configs,
               "n_runs": len(rows), "errors": sum(1 for r in rows if r["error"]), "wall_s": round(time.time() - t0, 1),
               "code_sha256": code, "python": platform.python_version(), "argv": sys.argv}, open(os.path.join(out, "config.json"), "w"), indent=1)
    print(f"{len(rows)} runs, {sum(1 for r in rows if r['error'])} errors, {time.time()-t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
