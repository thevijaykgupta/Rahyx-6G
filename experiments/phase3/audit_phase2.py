"""Phase 3 task 1: independent re-computation of Phase-2 headline numbers from raw CSVs (separate implementation from
experiments/phase2/analyze.py: pandas + own Holm). Writes results/phase3/audit/audit.json and audit.md. Read-only on Phase 2 data."""
import json, math, os, sys
import numpy as np, pandas as pd
from scipy import stats
R = "results/phase2"; OUT = "results/phase3/audit"; os.makedirs(OUT, exist_ok=True)
def holm(p):
    p = np.asarray(p); o = np.argsort(p); m = len(p); adj = np.empty(m); run = 0
    for k, i in enumerate(o): run = max(run, min(1, (m - k) * p[i])); adj[i] = run
    return adj
L = ["# Phase 3 audit: independent recomputation of Phase 2", ""]; J = {}
df = pd.read_csv(f"{R}/e_main/raw.csv"); L.append(f"e_main rows {len(df)}; errors {df['error'].notna().sum()}; "
    f"cells {df.groupby(['scenario','config']).size().unique().tolist()} seeds each; seeds {df.seed.min()}-{df.seed.max()}; targets {df.target.unique().tolist()}")
df = df[df.error.isna()]
mets = ["delivery", "energy_j_per_delivered_msg", "latency_s", "retx", "malicious_exposure", "feedback_bytes", "decide_ms"]
# 1 macro means (mean over seeds, then over scenarios)
mac = df.groupby(["config", "scenario"])[mets].mean().groupby("config").mean()
L += ["", "## Macro means (recomputed)", "", "```", mac.round(3).to_string(), "```", ""]
J["macro"] = mac.round(6).to_dict()
# energy-per-delivered-msg missing values (conditioning)
miss = df[df.energy_j_per_delivered_msg.isna()].groupby("config").size()
L += ["Rows with undefined energy/delivered msg (nothing delivered): " + (miss.to_dict().__repr__() if len(miss) else "none"), ""]
# energy per OFFERED message (unconditional) for comparison
df["e_off"] = df.energy_j_total / df.n_msgs
eo = df.groupby(["config", "scenario"]).e_off.mean().groupby("config").mean()
L += ["Energy per OFFERED message (unconditional, macro): " + ", ".join(f"{k} {v:.3f}" for k, v in eo.items()), ""]
# 2 paired tests vs stored analysis
st_ = json.load(open(f"{R}/e_main/analysis_primary.json"))["paired_tests"]
pairs = ["U-full:D", "U-noUQ:D", "U-full:U-noUQ", "U-full:D+"]; mm = ["delivery", "energy_j_per_delivered_msg", "latency_s", "retx", "malicious_exposure", "overhead_ratio", "energy_j_per_delivered_bit", "loss_rate"]
pv = df.pivot_table(index=["scenario", "seed"], columns="config", values=mm + [])
rows = []
for m in mm:
    fam = []
    for s in sorted(df.scenario.unique()):
        for pr in pairs:
            a, b = pr.split(":"); sub = df[df.scenario == s].pivot(index="seed", columns="config", values=m)[[a, b]].dropna()
            d = sub[a] - sub[b]; n = len(d)
            if n < 3: continue
            sd = d.std(ddof=1); p = 1.0 if sd == 0 and d.mean() == 0 else (0.0 if sd == 0 else stats.ttest_rel(sub[a], sub[b]).pvalue)
            fam.append(dict(metric=m, scenario=s, pair=pr, n=n, diff=d.mean(), p=p, dz=(d.mean() / sd if sd else np.nan)))
    for f, a in zip(fam, holm([f["p"] for f in fam])): f["holm"] = a
    rows += fam
mis = []
for f in rows:
    o = [t for t in st_ if t["metric"] == f["metric"] and t["scenario"] == f["scenario"] and t["pair"] == f["pair"]]
    if not o: mis.append(("missing", f["metric"], f["scenario"], f["pair"])); continue
    o = o[0]
    if abs(o["diff"] - f["diff"]) > 1e-9 or abs(o["holm_p_t"] - f["holm"]) > 1e-6 or o["n"] != f["n"]:
        mis.append((f["metric"], f["scenario"], f["pair"], o["diff"], f["diff"], o["holm_p_t"], f["holm"]))
L += ["## Paired tests: independent vs stored analysis_primary.json", f"{len(rows)} tests recomputed; mismatches (diff>1e-9 or Holm>1e-6 or n): **{len(mis)}**"]
for m in mis[:20]: L.append(f"* {m}")
rr = pd.DataFrame(rows); J["n_tests"] = len(rows); J["mismatches"] = [list(map(str, m)) for m in mis]
for pr in pairs:
    for m in ["delivery", "energy_j_per_delivered_msg", "latency_s", "retx", "malicious_exposure"]:
        x = rr[(rr.pair == pr) & (rr.metric == m)]
        L.append(f"* {pr} {m}: diff range [{x['diff'].min():+.3f}, {x['diff'].max():+.3f}], Holm-significant (<0.05) in {(x.holm < .05).sum()}/{len(x)} scenarios")
# loss_rate validity
neg = df[df.loss_rate < 0].groupby("config").size()
L += ["", f"loss_rate negative in rows: {neg.to_dict()} (invalid; Phase 2 documented this)", f"loss_rate min {df.loss_rate.min():.3f} max {df.loss_rate.max():.3f}"]
# 3 Pareto
p = pd.read_csv(f"{R}/e_pareto/raw.csv"); p = p[p.error.isna()]; p["e_off"] = p.energy_j_total / p.n_msgs
pt = p.groupby(["config", "target", "scenario"])[["delivery", "e_off"]].mean().groupby(["config", "target"]).mean()
pts = {k: tuple(v) for k, v in zip(pt.index, pt.values.tolist())}
dom = lambda a, b: a[0] >= b[0] and a[1] <= b[1] and (a[0] > b[0] or a[1] < b[1])
front = sorted(f"{c}@{t}" for (c, t), v in pts.items() if not any(dom(w, v) for k, w in pts.items() if k != (c, t)))
stored = json.load(open(f"{R}/e_pareto/pareto.json"))["pareto_front"]
L += ["", "## Pareto (delivery vs energy per OFFERED message)", f"recomputed front: {front}", f"stored front: {sorted(stored)}", f"match: {sorted(front) == sorted(stored)}"]
for k in [("D", .99), ("U-full", .99), ("U-noUQ", .99), ("D", .999), ("U-noUQ", .999)]:
    if k in pts: L.append(f"* {k[0]}@{k[1]}: delivery {pts[k][0]:.4f}, energy/offered {pts[k][1]:.3f} J")
# front margin: how close is U-noUQ to being dominated (uncertainty-blind check)
rng = np.random.default_rng(0); scen = sorted(p.scenario.unique()); seeds = sorted(p.seed.unique()); cnt = {}
keys = sorted(pts); A = np.full((len(keys), len(scen), len(seeds), 2), np.nan)
for ki, (c, t) in enumerate(keys):
    for si, s_ in enumerate(scen):
        sub = p[(p.config == c) & (p.target == t) & (p.scenario == s_)].set_index("seed")
        for qi, sd in enumerate(seeds):
            if sd in sub.index: A[ki, si, qi] = sub.loc[sd, ["delivery", "e_off"]].values
for b in range(1000):
    ss = rng.integers(0, len(seeds), len(seeds)); q = A[:, :, ss, :].mean(axis=2).mean(axis=1)
    for ki, k in enumerate(keys):
        v = tuple(q[ki])
        if not any(dom(tuple(q[kj]), v) for kj in range(len(keys)) if kj != ki): cnt[f"{k[0]}@{k[1]}"] = cnt.get(f"{k[0]}@{k[1]}", 0) + 1
L += ["", "Bootstrap (1000 resamples of seeds, same seeds across configs) frequency of front membership:", ", ".join(f"{k}: {v/10:.0f}%" for k, v in sorted(cnt.items()))]
J["front"] = front; J["front_bootstrap"] = cnt
open(f"{OUT}/audit.md", "w").write("\n".join(L)); json.dump(J, open(f"{OUT}/audit.json", "w"), indent=1, default=str)
print("\n".join(L))
