"""Development-only control-level tuning of the UQ twin (dev scenarios x dev seeds 100-109).
Pre-specified rule (fixed before looking at results): among grid points whose mean dev delivery >= policy D's mean dev
delivery - 0.01, choose the one with minimum mean energy per delivered message; if none qualifies, the highest delivery.
alpha=0.1, trust quantile 0.1, K=3 are not tuned."""
import itertools, json, os, statistics as st, sys
from multiprocessing import Pool
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from modules.rahyx6g.uadco import runner as R


def job(a):
    sc, seed, cfg, uq = a
    r = R.run_one(sc, cfg, seed, uq=uq)
    return r["delivery"], r["energy_j_per_delivered_msg"]


if __name__ == "__main__":
    grid = [dict(min_obs=m, window_s=w, fallback_width=f) for m, w, f in itertools.product((3, 8), (1.0, 2.0), (0.02, 0.05, 0.10))]
    with Pool(8) as p:
        base = p.map(job, [(s, sd, "D", None) for s in R.DEV_SCENARIOS for sd in R.DEV_SEEDS])
        bd = st.fmean(x[0] for x in base)
        rows = []
        for gp in grid:
            res = p.map(job, [(s, sd, "U-full", gp) for s in R.DEV_SCENARIOS for sd in R.DEV_SEEDS])
            rows.append({"params": gp, "delivery": st.fmean(x[0] for x in res),
                         "energy": st.fmean(x[1] for x in res if x[1] is not None)})
            print(rows[-1], flush=True)
    ok = [r for r in rows if r["delivery"] >= bd - 0.01]
    best = min(ok, key=lambda r: r["energy"]) if ok else max(rows, key=lambda r: r["delivery"])
    os.makedirs(os.path.join(ROOT, "results", "phase2", "dev"), exist_ok=True)
    json.dump({"rule": __doc__, "baseline_D_dev_delivery": bd, "grid": rows, "selected": best},
              open(os.path.join(ROOT, "results", "phase2", "dev", "control_tuning.json"), "w"), indent=1)
    print("D dev delivery", bd, "SELECTED", best)
