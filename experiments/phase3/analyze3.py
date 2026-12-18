"""Phase 3 paired analysis (independent implementation, see audit_phase2.py for the cross-check).
usage: python experiments/phase3/analyze3.py results/phase3/NAME --pairs U-noUQ:D U-full:D --metrics delivery ... [--target 0.99] [--tag analysis]
Per scenario x pair x metric: n, means (sd), mean paired difference with 95% t-interval, Cohen d_z, paired t p, Wilcoxon p, Holm
(over scenario x pair within metric). Plus a MACRO test per pair x metric: per-seed mean over scenarios, then paired t (Holm over
pair x metric within the macro family). Missing values (e.g. latency when nothing delivered) drop that seed from the pair."""
import argparse, json, math, os
import numpy as np, pandas as pd
from scipy import stats

DEFAULT_METRICS = ["delivery", "energy_j_per_offered_msg", "latency_s", "retx", "mal_exposure_copy", "residual_loss",
                   "copy_loss_rate", "malicious_exposure", "energy_j_per_delivered_msg", "decide_ms_all"]

def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); m = len(p); adj = np.empty(m); run = 0.0
    for k, i in enumerate(o):
        run = max(run, min(1.0, (m - k) * p[i])); adj[i] = run
    return adj

def paired(x, y):
    d = (x - y).dropna(); n = len(d)
    if n < 3: return None
    sd = d.std(ddof=1); mean = d.mean()
    if sd == 0:
        return dict(n=n, diff=mean, lo=mean, hi=mean, dz=0.0 if mean == 0 else math.inf, p_t=1.0 if mean == 0 else 0.0, p_w=1.0)
    h = stats.t.ppf(0.975, n - 1) * sd / math.sqrt(n)
    xx, yy = x.loc[d.index], y.loc[d.index]
    try: pw = float(stats.wilcoxon(xx, yy).pvalue)
    except ValueError: pw = 1.0
    return dict(n=n, diff=mean, lo=mean - h, hi=mean + h, dz=mean / sd, p_t=float(stats.ttest_rel(xx, yy).pvalue), p_w=pw)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--pairs", nargs="+", required=True)
    ap.add_argument("--metrics", nargs="+", default=DEFAULT_METRICS); ap.add_argument("--target", type=float, default=0.99)
    ap.add_argument("--tag", default="analysis"); ap.add_argument("--scenarios", nargs="*")
    a = ap.parse_args()
    df = pd.read_csv(os.path.join(a.dir, "raw.csv")); df = df[df.error.isna() & (df.target == a.target)]
    scen = a.scenarios or sorted(df.scenario.unique())
    mets = [m for m in a.metrics if m in df.columns]
    cfgs = sorted(df.config.unique())
    L = [f"# Analysis {os.path.basename(a.dir)} (target {a.target}); seeds {sorted(df.seed.unique())[0]}..{sorted(df.seed.unique())[-1]} (n={df.seed.nunique()})", ""]
    J = {"cells": {}, "tests": [], "macro": []}
    for m in mets[:3]:
        L += [f"## Means (sd) of {m}", "", "| scenario | " + " | ".join(cfgs) + " |", "|---|" + "---|" * len(cfgs)]
        for s in scen:
            row = []
            for c in cfgs:
                v = df[(df.scenario == s) & (df.config == c)][m].dropna()
                row.append(f"{v.mean():.3f} ({v.std(ddof=1):.3f})" if len(v) > 1 else "-")
            L.append(f"| {s} | " + " | ".join(row) + " |")
        L.append("")
    for m in mets:
        for s in scen:
            for c in cfgs:
                v = df[(df.scenario == s) & (df.config == c)][m].dropna()
                if len(v) > 1:
                    h = stats.t.ppf(.975, len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v))
                    J["cells"][f"{s}|{c}|{m}"] = dict(n=len(v), mean=v.mean(), sd=v.std(ddof=1), lo=v.mean() - h, hi=v.mean() + h)
    piv = {m: {} for m in mets}
    for m in mets:
        piv[m] = df.pivot_table(index=["scenario", "seed"], columns="config", values=m, dropna=False)
    for m in mets:
        fam = []
        for s in scen:
            for pr in a.pairs:
                x, y = pr.split(":")
                if x not in cfgs or y not in cfgs: continue
                sub = piv[m].xs(s, level="scenario")
                r = paired(sub[x], sub[y])
                if r: fam.append(dict(metric=m, scenario=s, pair=pr, **r))
        if fam:
            for f, h in zip(fam, holm([f["p_t"] for f in fam])): f["holm_t"] = h
            for f, h in zip(fam, holm([f["p_w"] for f in fam])): f["holm_w"] = h
        J["tests"] += fam
    # macro (per-seed mean over scenarios)
    mac = []
    for m in mets:
        pm = piv[m].groupby(level="seed").mean()
        for pr in a.pairs:
            x, y = pr.split(":")
            if x not in cfgs or y not in cfgs: continue
            r = paired(pm[x], pm[y])
            if r: mac.append(dict(metric=m, pair=pr, mean_x=pm[x].mean(), mean_y=pm[y].mean(), **r))
    for f, h in zip(mac, holm([f["p_t"] for f in mac])): f["holm_t"] = h
    J["macro"] = mac
    L += ["## Macro (mean over scenarios per seed; paired over seeds; Holm over pair x metric)", "",
          "| metric | pair | mean x | mean y | diff [95% CI] | d_z | p_t (Holm) |", "|---|---|---|---|---|---|---|"]
    for f in mac:
        sig = "**" if f["holm_t"] < .05 else ""
        L.append(f"| {f['metric']} | {f['pair']} | {f['mean_x']:.4f} | {f['mean_y']:.4f} | {sig}{f['diff']:+.4f} [{f['lo']:+.4f}, {f['hi']:+.4f}]{sig} | {f['dz']:+.2f} | {f['p_t']:.3g} ({f['holm_t']:.3g}) |")
    L.append("")
    for m in mets:
        L += [f"## Paired per scenario: {m} (Holm over scenario x pair)", "", "| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |", "|---|---|---|---|---|---|---|"]
        for f in [t for t in J["tests"] if t["metric"] == m]:
            sig = "**" if f["holm_t"] < .05 else ""
            L.append(f"| {f['scenario']} | {f['pair']} | {f['n']} | {sig}{f['diff']:+.4f} [{f['lo']:+.4f}, {f['hi']:+.4f}]{sig} | {f['dz']:+.2f} | {f['p_t']:.3g} ({f['holm_t']:.3g}) | {f['p_w']:.3g} ({f['holm_w']:.3g}) |")
        L.append("")
    open(os.path.join(a.dir, a.tag + ".md"), "w").write("\n".join(L))
    json.dump(J, open(os.path.join(a.dir, a.tag + ".json"), "w"), indent=1, default=float)
    print(f"{len(J['tests'])} scenario tests, {len(mac)} macro tests -> {a.tag}.md")

if __name__ == "__main__":
    main()
