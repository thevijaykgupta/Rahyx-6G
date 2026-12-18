"""S1 analysis: slice-aware minus slice-agnostic and U-noUQ minus D, paired over seeds; Holm over (contrast x slice x metric)."""
import json, math, os, sys
import numpy as np
from scipy import stats
d = sys.argv[1]; rows = [r for r in json.load(open(os.path.join(d, "raw.json"))) if not r["error"]]
by = {(r["kind"], r["aware"], r["seed"]): r["res"] for r in rows}; seeds = sorted({k[2] for k in by})
def val(res, slice_, metric):
    v = res[slice_].get(metric); return v
M = {"eMBB": ["qos_success_rate", "energy_j"], "URLLC": ["qos_success_rate", "energy_j", "rejected"], "mMTC": ["qos_success_rate", "jain", "min_share", "rejected", "energy_j"]}
def holm(p):
    p = np.asarray(p); o = np.argsort(p); m = len(p); adj = np.empty(m); run = 0
    for k, i in enumerate(o): run = max(run, min(1, (m - k) * p[i])); adj[i] = run
    return adj
contrasts = {"aware-agnostic (D)": (("D", True), ("D", False)), "aware-agnostic (U-noUQ)": (("U-noUQ", True), ("U-noUQ", False)),
             "U-noUQ-D (agnostic)": (("U-noUQ", False), ("D", False)), "U-noUQ-D (aware)": (("U-noUQ", True), ("D", True))}
T = []
for cn, (a, b) in contrasts.items():
    for sl, ms in M.items():
        for m in ms:
            x = [val(by[(a[0], a[1], s)], sl, m) for s in seeds]; y = [val(by[(b[0], b[1], s)], sl, m) for s in seeds]
            pr = [(u, v) for u, v in zip(x, y) if u is not None and v is not None]
            if len(pr) < 3: continue
            u = np.array([p[0] for p in pr]); v = np.array([p[1] for p in pr]); df_ = u - v; n = len(df_); sd = df_.std(ddof=1)
            if sd == 0: p_t, lo, hi, dz = 1.0, df_.mean(), df_.mean(), 0.0
            else:
                h = stats.t.ppf(.975, n - 1) * sd / math.sqrt(n); lo, hi, dz = df_.mean() - h, df_.mean() + h, df_.mean() / sd; p_t = float(stats.ttest_rel(u, v).pvalue)
            T.append(dict(contrast=cn, slice=sl, metric=m, n=n, mean_a=float(u.mean()), mean_b=float(v.mean()), diff=float(df_.mean()), lo=float(lo), hi=float(hi), dz=float(dz), p=p_t))
for t, h in zip(T, holm([t["p"] for t in T])): t["holm"] = float(h)
L = [f"# Slicing + mMTC fairness (n={len(seeds)} seeds {seeds[0]}-{seeds[-1]}; 8 mMTC devices; Holm over {len(T)} contrasts)", "",
     "Means (all seeds):", "", "| controller | mode | eMBB QoS | URLLC QoS | mMTC QoS | mMTC Jain | mMTC min share | URLLC rejected | mMTC rejected |", "|---|---|---|---|---|---|---|---|---|"]
for k in ("D", "U-noUQ"):
    for aw in (False, True):
        R = [by[(k, aw, s)] for s in seeds]; f = lambda sl, m: np.nanmean([np.nan if r[sl][m] is None else r[sl][m] for r in R])
        L.append(f"| {k} | {'slice-aware' if aw else 'agnostic'} | {f('eMBB','qos_success_rate'):.3f} | {f('URLLC','qos_success_rate'):.3f} | {f('mMTC','qos_success_rate'):.3f} | {f('mMTC','jain'):.3f} | {f('mMTC','min_share'):.3f} | {f('URLLC','rejected'):.1f} | {f('mMTC','rejected'):.1f} |")
L += ["", "| contrast | slice | metric | a | b | diff [95% CI] | d_z | p (Holm) |", "|---|---|---|---|---|---|---|---|"]
for t in T:
    sig = "**" if t["holm"] < .05 else ""
    L.append(f"| {t['contrast']} | {t['slice']} | {t['metric']} | {t['mean_a']:.3f} | {t['mean_b']:.3f} | {sig}{t['diff']:+.3f} [{t['lo']:+.3f}, {t['hi']:+.3f}]{sig} | {t['dz']:+.2f} | {t['p']:.3g} ({t['holm']:.3g}) |")
open(os.path.join(d, "analysis.md"), "w").write("\n".join(L)); json.dump(T, open(os.path.join(d, "analysis.json"), "w"), indent=1); print("\n".join(L))
