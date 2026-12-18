"""Development-only tuning of the uncertainty twin (dev scenarios x dev seeds 100-109; never the evaluation set).
Pre-specified rule: pick the grid point with minimum mean width subject to coverage_obs >= 0.88 (alpha = 0.1 fixed a priori);
if none qualifies, the highest coverage. alpha, trust quantile and K are NOT tuned."""
import itertools, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from modules.rahyx6g.uadco import predictor_eval as P
from modules.rahyx6g.uadco.runner import DEV_SCENARIOS, DEV_SEEDS

OUT = os.path.join("results", "phase2", "dev")
os.makedirs(OUT, exist_ok=True)
grid = [dict(q=q, gamma=g, cal_window=w) for q, g, w in itertools.product((0.0005, 0.002, 0.01), (0.01, 0.05), (30, 60))]
rows = []
for gp in grid:
    rec = []
    for sc_name in DEV_SCENARIOS:
        for seed in DEV_SEEDS:
            rec += P.collect(sc_name, seed, uq_params=gp)
    s = P.score(rec)
    a = s["kalman+ACI upper bound"]
    rows.append({"params": gp, "coverage_obs": a["coverage_obs"], "mean_width": a["mean_width"], "n": a["n"],
                 "kalman_mae_obs": s["kalman"]["mae_obs"]})
    print(rows[-1], flush=True)
ok = [r for r in rows if r["coverage_obs"] is not None and r["coverage_obs"] >= 0.88]
best = min(ok, key=lambda r: r["mean_width"]) if ok else max(rows, key=lambda r: r["coverage_obs"] or 0)
json.dump({"rule": __doc__, "grid": rows, "selected": best, "scenarios": DEV_SCENARIOS, "seeds": DEV_SEEDS},
          open(os.path.join(OUT, "uq_tuning.json"), "w"), indent=1)
print("SELECTED", best)
