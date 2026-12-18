"""Task 3 diagnostic (predictor level, no controller change): would calibration POOLED across the links of one run fix the
calibration-data scarcity that leaves per-link ACI in the fixed-margin fallback?
Records come from uadco.predictor_eval.collect (seeds 400-419, 8 evaluation scenarios, horizon 3 s, alpha 0.1, fresh links only).
Bounds compared (all on top of the same Kalman point forecast):
  fixed       : point + 0.05                         (the fallback margin used for most links)
  perlink_aci : the Phase-2 per-link ACI bound
  pooled      : point + conformal quantile of residuals y_obs - point from ALL links of the run whose outcome was already
                observable at forecast time (t_i + H <= t), finite-sample (n+1) rule, min 10 residuals else 0.05.
Metrics: coverage of the observed window loss (target 0.90), mean width. Causal: no future outcome is used."""
import math, sys, statistics as st, json, os
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from modules.rahyx6g.uadco.predictor_eval import collect
from modules.rahyx6g.uadco.runner import EVAL_SCENARIOS
ALPHA, H = 0.1, 3.0

def one(a):
    sc, seed = a
    rec = [r for r in collect(sc, seed) if r["fresh"] and r["y_obs"] is not None]
    rec.sort(key=lambda r: r["t"]); res = []
    out = []
    for r in rec:
        pool = sorted(x["y_obs"] - x["kalman"] for x in rec if x["t"] + H <= r["t"])
        if len(pool) >= 10:
            i = min(len(pool) - 1, max(0, math.ceil((len(pool) + 1) * (1 - ALPHA)) - 1)); m = max(0.0, pool[i])
        else:
            m = 0.05
        out.append({"sc": sc, "t": r["t"], "y": r["y_obs"], "pt": r["kalman"], "fixed": min(1, r["kalman"] + 0.05), "aci": r["aci_ub"],
                    "pooled": min(1, r["kalman"] + m), "npool": len(pool)})
    return out

if __name__ == "__main__":
    jobs = [(s, sd) for s in EVAL_SCENARIOS for sd in range(400, 420)]
    with Pool(4) as p: R = [x for rs in p.map(one, jobs) for x in rs]
    L = [f"# Pooled-calibration diagnostic ({len(R)} scored forecasts, 8 scenarios x 20 seeds, target coverage {1-ALPHA})", "",
         "| bound | coverage (all) | coverage t<=20 s | coverage t>20 s | mean width over point | mean width t<=20 s |", "|---|---|---|---|---|---|"]
    out = {}
    for k in ("fixed", "aci", "pooled"):
        c = lambda rs: st.fmean(1.0 if r["y"] <= r[k] else 0.0 for r in rs) if rs else float("nan")
        w = lambda rs: st.fmean(r[k] - r["pt"] for r in rs) if rs else float("nan")
        e, l = [r for r in R if r["t"] <= 20], [r for r in R if r["t"] > 20]
        out[k] = dict(cov=c(R), cov_early=c(e), cov_late=c(l), width=w(R), width_early=w(e))
        L.append(f"| {k} | {c(R):.3f} | {c(e):.3f} | {c(l):.3f} | {w(R):.3f} | {w(e):.3f} |")
    # per scenario coverage of pooled
    L += ["", "Pooled coverage by scenario: " + ", ".join(f"{s} {st.fmean(1.0 if r['y']<=r['pooled'] else 0.0 for r in R if r['sc']==s):.2f}" for s in EVAL_SCENARIOS)]
    L.append("Fixed coverage by scenario:  " + ", ".join(f"{s} {st.fmean(1.0 if r['y']<=r['fixed'] else 0.0 for r in R if r['sc']==s):.2f}" for s in EVAL_SCENARIOS))
    os.makedirs("results/phase3/d3_pooled", exist_ok=True)
    open("results/phase3/d3_pooled/summary.md", "w").write("\n".join(L)); json.dump(out, open("results/phase3/d3_pooled/summary.json", "w"), indent=1); print("\n".join(L))
