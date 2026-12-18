"""Phase 5 confirmatory analysis, exactly as specified in docs/PHASE5_CONFIRMATORY_PROTOCOL.md section 8.
  python experiments/phase5/analyze_confirm.py results/phase5/<run> --out results/phase5/<run>/analysis [--label pilot]
Reads raw.csv read-only. Writes analysis.json / analysis.md only into --out (refuses to overwrite)."""
import argparse, json, math, os, sys
import numpy as np, pandas as pd
from scipy import stats
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "experiments", "phase3"))
from analyze3 import paired, holm

POOR4 = ["poor_low", "poor_mid", "poor_congested", "grey_hole_poor"]
A, B = "U-noUQ-meanTrust", "D"
ANCHOR = "grid16"
NI_REL = 0.10          # energy non-inferiority margin (relative to D's mean energy per offered message in the poor family)
EQ_ABS = 0.01          # equivalence band for delivery in non-poor scenarios
SECONDARY = ["energy_j_per_offered_msg", "residual_loss", "retx", "latency_s", "mal_exposure_copy", "copy_loss_rate"]


def seed_means(df, cell, scen, metric):
    d = df[(df.cell == cell) & df.scenario.isin(scen)]
    return d.groupby(["config", "seed", "scenario"])[metric].mean().groupby(["config", "seed"]).mean().unstack("config").dropna()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("run"); ap.add_argument("--out", required=True); ap.add_argument("--label", default="confirmatory")
    a = ap.parse_args()
    raw = pd.read_csv(os.path.join(a.run, "raw.csv"))
    n_err = int(raw.error.notna().sum()); err = raw[raw.error.notna()]
    d = raw[raw.error.isna()].copy()
    # pair exclusion: drop (cell, scenario, seed) cells where either config is missing
    cnt = d.groupby(["cell", "scenario", "seed"]).config.nunique()
    bad = cnt[cnt < 2].index
    excl = len(bad) + len(set(map(tuple, err[["cell", "scenario", "seed"]].values)) - set(bad))
    d = d.set_index(["cell", "scenario", "seed"]).drop(index=bad, errors="ignore").reset_index()
    cells = list(dict.fromkeys(raw.cell))
    all14 = sorted(d.scenario.unique()); nonpoor = [s for s in all14 if s not in POOR4]
    out = {"label": a.label, "n_rows": len(raw), "n_errors": n_err, "excluded_pairs": int(excl), "cells": {}}
    rows = {}
    for c in cells:
        r = {}
        for fam, sc in (("poor4", POOR4), ("nonpoor", nonpoor), ("all14", all14)):
            p = seed_means(d, c, sc, "delivery")
            if len(p) < 3: continue
            t = paired(p[A], p[B]); r[f"delivery_{fam}"] = {k: float(t[k]) for k in ("diff", "lo", "hi", "dz", "p_t", "p_w", "n")} | {"mean_D": float(p[B].mean()), "mean_A": float(p[A].mean())}
            if fam == "poor4":
                e = seed_means(d, c, sc, "energy_j_per_offered_msg"); te = paired(e[A], e[B]); mD = float(e[B].mean())
                r["energy_poor4"] = {k: float(te[k]) for k in ("diff", "lo", "hi", "p_t")} | {"mean_D": mD, "rel": float(te["diff"] / mD), "rel_lo": float(te["lo"] / mD), "rel_hi": float(te["hi"] / mD)}
            if fam == "nonpoor":
                r["equivalent_nonpoor"] = bool(t["lo"] > -EQ_ABS and t["hi"] < EQ_ABS)
        for m in SECONDARY:
            for fam, sc in (("poor4", POOR4), ("all14", all14)):
                p = seed_means(d, c, sc, m)
                if len(p) >= 3:
                    t = paired(p[A], p[B]); r[f"{m}_{fam}"] = {k: float(t[k]) for k in ("diff", "lo", "hi", "p_t")} | {"mean_D": float(p[B].mean()), "mean_A": float(p[A].mean())}
        topo = d[(d.cell == c) & (d.config == B)][["n_nodes", "n_links", "mean_degree", "hops_srcdst", "n_malicious_eff"]].mean()
        r["topology"] = {k: float(v) for k, v in topo.items()}
        r["decide_ms_ratio"] = float(d[(d.cell == c) & (d.config == A)].decide_ms_all.median() / d[(d.cell == c) & (d.config == B)].decide_ms_all.median())
        rows[c] = r
    # primary decision (protocol section 8.1)
    gen_cells = [c for c in cells if c != ANCHOR and "delivery_poor4" in rows[c]]
    ps = [rows[c]["delivery_poor4"]["p_t"] for c in gen_cells]
    for c, h in zip(gen_cells, holm(ps)): rows[c]["delivery_poor4"]["holm_p"] = float(h)
    def ok(c, adj):
        dl, en = rows[c]["delivery_poor4"], rows[c]["energy_poor4"]
        sig = (dl["holm_p"] < 0.05) if adj else (dl["p_t"] < 0.05 and dl["lo"] > 0)
        return bool(dl["diff"] > 0 and sig and en["rel_hi"] <= NI_REL)
    prim = {}
    if ANCHOR in rows and "delivery_poor4" in rows[ANCHOR]:
        prim["anchor_confirmed"] = ok(ANCHOR, False)
    prim["cells_confirmed"] = [c for c in gen_cells if ok(c, True)]
    k = len(prim["cells_confirmed"]); n = len(gen_cells)
    prim["n_cells_tested"] = n; prim["n_confirmed"] = k
    prim["verdict"] = "broad" if n and k >= math.ceil(0.75 * n) else ("partial" if k >= 1 else "none")
    # pooled across all cells (per-seed mean of cell differences)
    per = []
    for c in cells:
        p = seed_means(d, c, POOR4, "delivery")
        if len(p): per.append((p[A] - p[B]).rename(c))
    if per:
        P = pd.concat(per, axis=1).dropna(); pooled = P.mean(axis=1); h = stats.t.ppf(.975, len(pooled) - 1) * pooled.std(ddof=1) / math.sqrt(len(pooled))
        prim["pooled_poor4_delivery_diff"] = {"mean": float(pooled.mean()), "lo": float(pooled.mean() - h), "hi": float(pooled.mean() + h), "n_seeds": len(pooled), "n_cells": P.shape[1]}
    # descriptive heterogeneity (n = number of cells; descriptive only)
    xs = [(rows[c]["topology"]["hops_srcdst"], rows[c]["topology"]["mean_degree"], rows[c]["delivery_poor4"]["diff"], rows[c]["delivery_poor4"]["mean_D"]) for c in cells if "delivery_poor4" in rows[c]]
    if len(xs) >= 4:
        X = np.array(xs)
        prim["spearman_diff_vs"] = {nm: float(stats.spearmanr(X[:, i], X[:, 2])[0]) for i, nm in ((0, "hops_srcdst"), (1, "mean_degree"), (3, "D_delivery_poor4"))}
    out["cells"], out["primary"] = rows, prim
    os.makedirs(a.out, exist_ok=False)
    json.dump(out, open(os.path.join(a.out, "analysis.json"), "w"), indent=1)
    L = [f"# Phase 5 analysis ({a.label}) of {os.path.relpath(a.run, ROOT)}", "", f"rows {len(raw)}, errors {n_err}, excluded (cell,scenario,seed) pairs {excl}", "",
         "## Primary: poor-link family (4 scenarios), delivery, meanTrust - D; energy relative excess", "",
         "| cell | nodes | links | mean deg | hops | D delivery | diff [95% CI] | p | Holm (8 non-anchor cells) | energy rel. excess [95% CI] | confirmed |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in cells:
        r = rows[c]
        if "delivery_poor4" not in r: continue
        dl, en, tp = r["delivery_poor4"], r["energy_poor4"], r["topology"]
        L.append(f"| {c} | {tp['n_nodes']:.0f} | {tp['n_links']:.0f} | {tp['mean_degree']:.1f} | {tp['hops_srcdst']:.1f} | {dl['mean_D']:.3f} | {dl['diff']:+.4f} [{dl['lo']:+.4f}, {dl['hi']:+.4f}] | {dl['p_t']:.2g} | {dl.get('holm_p', float('nan')):.2g} | {en['rel']:+.1%} [{en['rel_lo']:+.1%}, {en['rel_hi']:+.1%}] | {'anchor: ' + str(prim.get('anchor_confirmed')) if c == ANCHOR else ok(c, True)} |")
    L += ["", f"Verdict: **{prim['verdict']}** ({prim['n_confirmed']} of {prim['n_cells_tested']} non-anchor cells confirmed; rule: broad >= 75%, partial 1..., none 0). Anchor confirmed: {prim.get('anchor_confirmed')}.", ""]
    if "pooled_poor4_delivery_diff" in prim:
        q = prim["pooled_poor4_delivery_diff"]; L.append(f"Pooled over {q['n_cells']} cells (per-seed mean of cell differences, {q['n_seeds']} seeds): {q['mean']:+.4f} [{q['lo']:+.4f}, {q['hi']:+.4f}]."); L.append("")
    L += ["## Secondary: non-poor family and all-14 macro delivery; equivalence band +-0.01", "", "| cell | non-poor diff [95% CI] | equivalent | all-14 diff [95% CI] | decision-time ratio (median) |", "|---|---|---|---|---|"]
    for c in cells:
        r = rows[c]
        if "delivery_nonpoor" not in r: continue
        n_, a_ = r["delivery_nonpoor"], r["delivery_all14"]
        L.append(f"| {c} | {n_['diff']:+.4f} [{n_['lo']:+.4f}, {n_['hi']:+.4f}] | {r['equivalent_nonpoor']} | {a_['diff']:+.4f} [{a_['lo']:+.4f}, {a_['hi']:+.4f}] | {r['decide_ms_ratio']:.2f} |")
    L += ["", "## Secondary outcomes, poor-link family (diff meanTrust - D [95% CI]; unadjusted, descriptive)", "", "| cell | " + " | ".join(SECONDARY) + " |", "|---|" + "---|" * len(SECONDARY)]
    for c in cells:
        r = rows[c]
        if "delivery_poor4" not in r: continue
        L.append(f"| {c} | " + " | ".join(f"{r[m + '_poor4']['diff']:+.4g} [{r[m + '_poor4']['lo']:+.3g}, {r[m + '_poor4']['hi']:+.3g}]" for m in SECONDARY) + " |")
    if "spearman_diff_vs" in prim: L += ["", "Descriptive Spearman correlation across cells between the poor-family delivery gain and: " + ", ".join(f"{k} {v:+.2f}" for k, v in prim["spearman_diff_vs"].items()) + f" (n = {len(xs)} cells; no inference)."]
    open(os.path.join(a.out, "analysis.md"), "w", encoding="utf8").write("\n".join(L))
    print("\n".join(L[:30]))


if __name__ == "__main__":
    main()
