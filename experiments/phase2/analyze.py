"""Paired statistics for a Phase-2 run: per-cell mean/sd/95% CI, paired t (CI), Wilcoxon, Cohen's d_z, Holm-Bonferroni.
usage: python experiments/phase2/analyze.py <results/phase2/NAME> [--pairs U-full:D U-noUQ:D U-full:U-noUQ U-full:D+] [--metrics ...]
Writes analysis.json and analysis.md next to raw.csv. Missing metric values (e.g. energy per delivered message when nothing was
delivered) drop that seed from the pair; n is reported."""
import argparse, collections, csv, json, math, os, statistics as st
import numpy as np
from scipy import stats

PRIMARY = ["delivery", "energy_j_per_delivered_msg"]
SECONDARY = ["latency_s", "retx", "malicious_exposure", "overhead_ratio", "energy_j_per_delivered_bit", "loss_rate"]


def holm(pvals):
    """Holm step-down adjusted p-values (monotone)."""
    m = len(pvals); order = sorted(range(m), key=lambda i: pvals[i]); adj = [0.0] * m; run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pvals[i])); adj[i] = run
    return adj


def load(path):
    rows = [r for r in csv.DictReader(open(path)) if not r["error"]]
    d = collections.defaultdict(dict)   # (scenario, config, target) -> seed -> row
    for r in rows:
        d[(r["scenario"], r["config"], r["target"])][int(r["seed"])] = r
    return d


def val(r, m):
    v = r.get(m, "")
    return None if v in ("", None, "None") else float(v)


def paired(d, scen, a, b, tgt, m):
    ra, rb = d.get((scen, a, tgt), {}), d.get((scen, b, tgt), {})
    xs, ys = [], []
    for sd in sorted(set(ra) & set(rb)):
        x, y = val(ra[sd], m), val(rb[sd], m)
        if x is not None and y is not None:
            xs.append(x); ys.append(y)
    n = len(xs)
    if n < 3:
        return None
    x, y = np.array(xs), np.array(ys); diff = x - y
    sd = diff.std(ddof=1); mean = diff.mean()
    if sd == 0:
        p_t, ci, dz = (1.0 if mean == 0 else 0.0), (mean, mean), (0.0 if mean == 0 else math.inf)
    else:
        p_t = float(stats.ttest_rel(x, y).pvalue)
        h = stats.t.ppf(0.975, n - 1) * sd / math.sqrt(n); ci = (mean - h, mean + h); dz = mean / sd
    try:
        p_w = float(stats.wilcoxon(x, y).pvalue) if np.any(diff != 0) else 1.0
    except ValueError:
        p_w = 1.0
    return {"n": n, "mean_a": float(x.mean()), "mean_b": float(y.mean()), "diff": float(mean), "ci95": [float(ci[0]), float(ci[1])],
            "cohen_dz": float(dz), "p_t": p_t, "p_wilcoxon": p_w}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--pairs", nargs="+", default=["U-full:D", "U-noUQ:D", "U-full:U-noUQ", "U-full:D+"])
    ap.add_argument("--metrics", nargs="+", default=PRIMARY + SECONDARY)
    ap.add_argument("--target", default="0.99")
    ap.add_argument("--tag", default="analysis", help="output file stem (separate Holm family per run of this script)")
    a = ap.parse_args()
    d = load(os.path.join(a.dir, "raw.csv"))
    scens = sorted({k[0] for k in d}); cfgs = sorted({k[1] for k in d})
    cells = {}
    for (s, c, t), seeds in d.items():
        if t != a.target and a.target != "any":
            continue
        for m in a.metrics:
            v = [val(r, m) for r in seeds.values()]; v = [x for x in v if x is not None]
            if len(v) >= 2:
                sd = st.stdev(v); h = stats.t.ppf(0.975, len(v) - 1) * sd / math.sqrt(len(v))
                cells[f"{s}|{c}|{m}"] = {"n": len(v), "mean": st.fmean(v), "sd": sd, "ci95": [st.fmean(v) - h, st.fmean(v) + h]}
    tests = []
    for m in a.metrics:
        fam = []
        for s in scens:
            for pr in a.pairs:
                x, y = pr.split(":")
                r = paired(d, s, x, y, a.target, m)
                if r:
                    fam.append({"scenario": s, "pair": pr, "metric": m, **r})
        if fam:
            for key, label in (("p_t", "holm_p_t"), ("p_wilcoxon", "holm_p_wilcoxon")):
                for t, ap_ in zip(fam, holm([t[key] for t in fam])):
                    t[label] = ap_
        tests += fam
    json.dump({"target": a.target, "cells": cells, "paired_tests": tests, "holm_family": "per metric over scenario x pair"},
              open(os.path.join(a.dir, f"{a.tag}.json"), "w"), indent=1)
    L = [f"# Analysis of {os.path.basename(a.dir)} (target {a.target})", "",
         "## Means (sd) per scenario and configuration", ""]
    for m in PRIMARY:
        L += [f"### {m}", "", "| scenario | " + " | ".join(cfgs) + " |", "|---|" + "---|" * len(cfgs)]
        for s in scens:
            L.append(f"| {s} | " + " | ".join(
                (f"{cells[f'{s}|{c}|{m}']['mean']:.3f} ({cells[f'{s}|{c}|{m}']['sd']:.3f})" if f"{s}|{c}|{m}" in cells else "-") for c in cfgs) + " |")
        L.append("")
    L += ["## Paired comparisons (diff = first - second; 95% CI of the mean paired difference; Holm over scenario x pair within metric)", ""]
    for m in a.metrics:
        L += [f"### {m}", "", "| scenario | pair | n | diff [95% CI] | d_z | p_t (Holm) | p_wilcoxon (Holm) |", "|---|---|---|---|---|---|---|"]
        for t in [t for t in tests if t["metric"] == m]:
            sig = "**" if t["holm_p_t"] < 0.05 else ""
            L.append(f"| {t['scenario']} | {t['pair']} | {t['n']} | {sig}{t['diff']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}]{sig} | "
                     f"{t['cohen_dz']:+.2f} | {t['p_t']:.3g} ({t['holm_p_t']:.3g}) | {t['p_wilcoxon']:.3g} ({t['holm_p_wilcoxon']:.3g}) |")
        L.append("")
    open(os.path.join(a.dir, f"{a.tag}.md"), "w").write("\n".join(L))
    print("tests", len(tests), f"-> {a.tag}.md")


if __name__ == "__main__":
    main()
