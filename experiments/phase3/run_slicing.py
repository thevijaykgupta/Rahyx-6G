"""S1: slice-aware vs slice-agnostic x controller {D, U-noUQ}, multi-device mMTC fairness. Writes results/phase3/<name>/ only.
usage: python experiments/phase3/run_slicing.py --name s_main --seeds 1000:1030 --procs 3"""
import argparse, json, os, sys, time
from multiprocessing import Pool
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
from modules.rahyx6g.phase3 import slicing_fair as S

def job(a):
    kind, aware, seed, variant = a
    try:
        return {"kind": kind, "aware": aware, "seed": seed, "variant": variant, "res": S.run(variant, seed, kind, aware), "error": ""}
    except Exception as e:
        return {"kind": kind, "aware": aware, "seed": seed, "variant": variant, "error": repr(e)}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--name", required=True); ap.add_argument("--seeds", required=True)
    ap.add_argument("--procs", type=int, default=3); ap.add_argument("--variant", default="mobility_tracking"); a = ap.parse_args()
    out = os.path.join(ROOT, "results", "phase3", a.name)
    if os.path.exists(os.path.join(out, "raw.json")): sys.exit("refusing to overwrite")
    os.makedirs(out, exist_ok=True); lo, hi = map(int, a.seeds.split(":"))
    jobs = [(k, aw, s, a.variant) for s in range(lo, hi) for k in ("D", "U-noUQ") for aw in (False, True)]
    t0 = time.time()
    with Pool(a.procs) as p: rows = p.map(job, jobs, chunksize=2)
    json.dump(rows, open(os.path.join(out, "raw.json"), "w"))
    json.dump({"name": a.name, "variant": a.variant, "seeds": [lo, hi], "n_runs": len(rows), "errors": sum(1 for r in rows if r["error"]),
               "wall_s": round(time.time() - t0), "n_mmtc": S.N_MMTC, "mmtc_interval_s": S.MMTC_INTERVAL_S, "mmtc_nodes": S.MMTC_NODES[:S.N_MMTC]},
              open(os.path.join(out, "config.json"), "w"), indent=1)
    print(len(rows), "runs", sum(1 for r in rows if r["error"]), "errors", round(time.time() - t0), "s")
