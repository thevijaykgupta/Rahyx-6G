"""Analysis of results/phase6/conf6 exactly as pre-declared in docs/PHASE6_CONFIRMATORY_PROTOCOL.md. Writes results/phase6/conf6/analysis.json"""
import json, os, sys
import numpy as np, pandas as pd
from scipy import stats
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
d = pd.read_csv(os.path.join(ROOT, "results", "phase6", "conf6", "raw.csv"))
POOR = ["poor_low", "poor_mid", "poor_congested", "grey_hole_poor"]
BASE = ["A", "ETX-ARQ", "ETX-2P-FEC"]

def paired(a, b):
    x = np.asarray(a) - np.asarray(b); n = len(x); m = x.mean(); sd = x.std(ddof=1)
    if sd == 0: return dict(diff=m, lo=m, hi=m, p=1.0 if m == 0 else 0.0, dz=0.0, n=n)
    se = sd / np.sqrt(n); tc = stats.t.ppf(0.975, n - 1)
    return dict(diff=m, lo=m - tc * se, hi=m + tc * se, p=float(stats.ttest_1samp(x, 0).pvalue), dz=m / sd, n=n)

def holm(ps):
    o = np.argsort(ps); m = len(ps); adj = np.empty(m); run = 0
    for r, i in enumerate(o):
        run = max(run, (m - r) * ps[i]); adj[i] = min(1, run)
    return adj

def macro(cell, cfg, metric, scen=None):
    s = d[(d.cell == cell) & (d.config == cfg)]
    if scen is not None: s = s[s.scenario.isin(scen)]
    return s.groupby("seed")[metric].mean().sort_index()

out = {"n_runs": int(len(d)), "errors": int(d.error.fillna("").ne("").sum()), "seeds": [int(d.seed.min()), int(d.seed.max())],
       "cells": sorted(d.cell.unique()), "configs": sorted(d.config.unique()), "cell_table": {}}
for fam in ("U-noUQ-meanTrust", "D"):
    keys, res = [], []
    for c in out["cells"]:
        for b in BASE:
            r = paired(macro(c, fam, "delivery"), macro(c, b, "delivery"))
            r["energy"] = paired(macro(c, fam, "energy_j_per_offered_msg"), macro(c, b, "energy_j_per_offered_msg"))
            keys.append((c, b)); res.append(r)
    adj = holm([r["p"] for r in res])
    for (c, b), r, a in zip(keys, res, adj):
        r["holm_p"] = float(a)
        out["cell_table"].setdefault(c, {}).setdefault(fam, {})[b] = r
for c in out["cells"]:
    t = out["cell_table"][c]
    t["delivery_levels"] = {cfg: float(macro(c, cfg, "delivery").mean()) for cfg in out["configs"]}
    t["energy_levels"] = {cfg: float(macro(c, cfg, "energy_j_per_offered_msg").mean()) for cfg in out["configs"]}
    t["poor_family_delivery"] = {cfg: float(macro(c, cfg, "delivery", POOR).mean()) for cfg in out["configs"]}
    t["joint_minus_D"] = {"delivery": paired(macro(c, "U-noUQ-meanTrust", "delivery"), macro(c, "D", "delivery")),
                          "energy": paired(macro(c, "U-noUQ-meanTrust", "energy_j_per_offered_msg"), macro(c, "D", "energy_j_per_offered_msg")),
                          "poor_family_delivery": paired(macro(c, "U-noUQ-meanTrust", "delivery", POOR), macro(c, "D", "delivery", POOR))}
json.dump(out, open(os.path.join(ROOT, "results", "phase6", "conf6", "analysis.json"), "w"), indent=1, default=float)
print("ok")
