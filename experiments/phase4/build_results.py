"""Phase 4: recompute every number, table and figure used in RAHYX6G_FINAL_MANUSCRIPT_DRAFT.md directly from the raw CSV/JSON of
Phase 2/3 (read-only). Outputs: results/phase4/numbers.json, tables.md, figures/*.png|pdf. No data are fabricated or smoothed."""
import json, math, os, sys
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase3"))
from analyze3 import paired, holm
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
OUT = "results/phase4"; FIG = f"{OUT}/figures"; os.makedirs(FIG, exist_ok=True)
N = {}; T = []
POOR = ["poor_low", "poor_mid", "poor_congested", "grey_hole_poor"]
def load(p):
    d = pd.read_csv(p); return d[d.error.isna()]
def macro(df, m, scen=None):
    d = df if scen is None else df[df.scenario.isin(scen)]
    return d.groupby(["config", "seed", "scenario"])[m].mean().groupby(["config", "seed"]).mean().unstack("config")
def ci(v):
    v = pd.Series(v).dropna(); n = len(v); h = stats.t.ppf(.975, n - 1) * v.std(ddof=1) / math.sqrt(n); return v.mean(), v.mean() - h, v.mean() + h
def pair(df, m, a, b, scen=None):
    p = macro(df, m, scen); return paired(p[a], p[b])
def fmt(r, d=4): return f"{r['diff']:+.{d}f} [{r['lo']:+.{d}f}, {r['hi']:+.{d}f}]"
METS = [("delivery", "delivery (fraction of messages)", 4), ("energy_j_per_offered_msg", "energy per offered message [J]", 3),
        ("energy_j_per_delivered_msg", "energy per delivered message [J] (conditional)", 3), ("latency_s", "latency of delivered messages [s]", 4),
        ("retx", "retransmitted data packets per run", 1), ("residual_loss", "residual payload-byte loss", 4),
        ("copy_loss_rate", "copy loss rate", 4), ("mal_exposure_copy", "malicious drops per transmitted copy", 4)]

# ---------------- confirmatory V6 (v2_main) ----------------
v2 = load("results/phase3/v2_main/raw.csv"); N["v2_n_seeds"] = int(v2.seed.nunique()); N["v2_n_scen"] = int(v2.scenario.nunique())
rows = []
for m, lab, dd in METS:
    for a in ("U-noUQ-meanTrust", "U-noUQ"):
        r = pair(v2, m, a, "D"); p = macro(v2, m)
        rows.append(dict(metric=m, label=lab, dd=dd, pair=f"{a} - D", mean_a=p[a].mean(), mean_D=p["D"].mean(), **r))
fam = [r for r in rows if r["metric"] in ("delivery", "energy_j_per_offered_msg", "residual_loss")]   # declared V6 family (2 pairs x 3 metrics)
for r, h in zip(fam, holm([r["p_t"] for r in fam])): r["holm_declared"] = h
N["V6"] = {f"{r['metric']}|{r['pair']}": {k: (float(v) if isinstance(v, (int, float, np.floating)) else v) for k, v in r.items() if k in ("mean_a", "mean_D", "diff", "lo", "hi", "dz", "p_t", "p_w", "holm_declared", "n")} for r in rows}
tab = ["### Table 1. Confirmatory experiment (seeds 2000-2029, 14 scenarios): macro means and paired differences vs D", "",
       "| metric | D | meanTrust | meanTrust - D [95% CI] | d_z | p (Holm, declared family) | U-noUQ - D [95% CI] |", "|---|---|---|---|---|---|---|"]
for m, lab, dd in METS:
    a = [r for r in rows if r["metric"] == m and r["pair"].startswith("U-noUQ-meanTrust")][0]; b = [r for r in rows if r["metric"] == m and r["pair"].startswith("U-noUQ -")][0]
    hp = f"{a['p_t']:.2g} ({a['holm_declared']:.2g})" if "holm_declared" in a else f"{a['p_t']:.2g} (not in declared family)"
    tab.append(f"| {lab} | {a['mean_D']:.{dd}f} | {a['mean_a']:.{dd}f} | {fmt(a, dd)} | {a['dz']:+.2f} | {hp} | {fmt(b, dd)} |")
T += tab + [""]
# per-scenario confirmatory delivery & energy
p_del, p_en = macro(v2, "delivery"), None
sc_rows = []
for s in sorted(v2.scenario.unique()):
    sub = v2[v2.scenario == s]
    for m in ("delivery", "energy_j_per_offered_msg"):
        pv = sub.pivot_table(index="seed", columns="config", values=m)
        r = paired(pv["U-noUQ-meanTrust"], pv["D"]); sc_rows.append(dict(scenario=s, metric=m, mean_D=pv["D"].mean(), **r))
AP = {(t["metric"], t["scenario"], t["pair"]): t for t in json.load(open("results/phase3/v2_main/analysis_primary.json"))["tests"]}   # declared family: 2 pairs x 14 scenarios per metric (28 tests)
for r in sc_rows:
    st = AP[(r["metric"], r["scenario"], "U-noUQ-meanTrust:D")]; assert abs(st["diff"] - r["diff"]) < 1e-9; r["holm14"] = st["holm_t"]
T += ["### Table 2. Per scenario, meanTrust - D (seeds 2000-2029; Holm over the stored 28-test family per metric (2 pairs x 14 scenarios))", "", "| scenario | D delivery | delivery diff [95% CI] | Holm p | energy/offered msg diff [J, 95% CI] | Holm p |", "|---|---|---|---|---|---|"]
for s in sorted(v2.scenario.unique()):
    a = [r for r in sc_rows if r["scenario"] == s and r["metric"] == "delivery"][0]; b = [r for r in sc_rows if r["scenario"] == s and r["metric"] == "energy_j_per_offered_msg"][0]
    T.append(f"| {s}{' (poor-link)' if s in POOR else ''} | {a['mean_D']:.3f} | {fmt(a, 3)} | {a['holm14']:.2g} | {fmt(b, 3)} | {b['holm14']:.2g} |")
T.append("")
N["scen_conf"] = {f"{r['scenario']}|{r['metric']}": dict(diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]), holm=float(r["holm14"]), mean_D=float(r["mean_D"])) for r in sc_rows}
# poor vs other
grp = {}
for g, sc in (("poor-link (4)", POOR), ("other (10)", [s for s in v2.scenario.unique() if s not in POOR])):
    for m in ("delivery", "energy_j_per_offered_msg"):
        r = pair(v2, m, "U-noUQ-meanTrust", "D", sc); grp[f"{g}|{m}"] = dict(diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]), dz=float(r["dz"]))
N["groups_v2"] = grp
# ---------------- exploratory / selection (v_main) ----------------
v1 = load("results/phase3/v_main/raw.csv")
T += ["### Table 3. Exploratory selection data (seeds 1000-1029, 14 scenarios): macro means; differences vs D are descriptive (variant chosen from these data)", "",
      "| config | delivery | energy/offered msg [J] | latency [s] | retx | residual loss | malicious drops/copy | decide ms (parallel run) |", "|---|---|---|---|---|---|---|---|"]
for c in ("D", "D+", "U-noUQ-K1", "U-noUQ-meanTrust", "U-noUQ", "U-full", "D-oracle"):
    vals = []
    for m, dd in (("delivery", 4), ("energy_j_per_offered_msg", 3), ("latency_s", 4), ("retx", 1), ("residual_loss", 4), ("mal_exposure_copy", 4), ("decide_ms_all", 1)):
        mu, lo, hi = ci(macro(v1, m)[c]); vals.append(f"{mu:.{dd}f} ({lo:.{dd}f}-{hi:.{dd}f})")
    T.append(f"| {c} | " + " | ".join(vals) + " |")
T.append("")
sel = {}
for a in ("U-noUQ", "U-noUQ-meanTrust", "U-noUQ-K1", "U-full", "D+", "D-oracle"):
    for m in ("delivery", "energy_j_per_offered_msg", "residual_loss", "latency_s", "mal_exposure_copy"):
        r = pair(v1, m, a, "D"); sel[f"{a}|{m}"] = dict(diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]), dz=float(r["dz"]), p=float(r["p_t"]))
for a, b in (("U-noUQ", "U-noUQ-K1"), ("U-noUQ", "U-noUQ-meanTrust")):
    for m in ("delivery", "energy_j_per_offered_msg", "latency_s", "retx"):
        r = pair(v1, m, a, b); sel[f"{a}-vs-{b}|{m}"] = dict(diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]), dz=float(r["dz"]), p=float(r["p_t"]))
N["selection_v1"] = sel
# ablation table
T += ["### Table 4. Ablation / decomposition (paired macro differences, 95% CI)", "",
      "| contrast | data | delivery | energy/offered msg [J] | latency [s] | status |", "|---|---|---|---|---|---|"]
def row(lbl, key_a, d, status):
    g = lambda m, dd: f"{d[f'{key_a}|{m}']['diff']:+.{dd}f} [{d[f'{key_a}|{m}']['lo']:+.{dd}f}, {d[f'{key_a}|{m}']['hi']:+.{dd}f}]"
    return f"| {lbl} | {status[0]} | {g('delivery', 4)} | {g('energy_j_per_offered_msg', 3)} | {g('latency_s', 4)} | {status[1]} |"
S1 = ("seeds 1000-1029", "pre-declared decomposition (V3)")
T.append(row("joint K=3 vs K=1 (trust LCB on)", "U-noUQ-vs-U-noUQ-K1", sel, S1))
T.append(row("trust credible bound vs posterior mean (K=3)", "U-noUQ-vs-U-noUQ-meanTrust", sel, S1))
T.append(row("U-full (+uncertainty margin) - D", "U-full", sel, ("seeds 1000-1029", "pre-declared V5")))
T.append(row("D+ (trend twin) - D", "D+", sel, ("seeds 1000-1029", "reference")))
T.append(row("D-oracle (nowcast oracle) - D", "D-oracle", sel, ("seeds 1000-1029", "diagnostic bound, not deployable")))
d2 = load("results/phase3/d2_diag/raw.csv"); dd2 = {}
for a in ("U-noUQ-K1", "U-noUQ-K2", "U-noUQ", "U-noUQ-K5", "U-noUQ-q05", "U-noUQ-q25", "U-noUQ-meanTrust"):
    for m in ("delivery", "energy_j_per_offered_msg", "latency_s"):
        r = pair(d2, m, a, "D"); dd2[f"{a}|{m}"] = dict(diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]))
N["diag_variants"] = dd2
for a in ("U-noUQ-K1", "U-noUQ-K2", "U-noUQ", "U-noUQ-K5", "U-noUQ-q05", "U-noUQ-q25", "U-noUQ-meanTrust"):
    T.append(row(f"{a} - D", a, dd2, ("seeds 400-419", "diagnostic sweep (no selection from it)")))
T.append("")
# Phase-2 historical ablation (margin)
p2 = pd.read_csv("results/phase2/e_main/raw.csv"); p2 = p2[p2.error.isna()]
h = {}
for a, b in (("U-noConformal", "U-full"), ("U-noUQ", "U-full")):
    for m in ("delivery", "energy_j_per_delivered_msg", "latency_s"):
        pv = p2.groupby(["config", "seed", "scenario"])[m].mean().groupby(["config", "seed"]).mean().unstack("config"); r = paired(pv[a], pv[b]); h[f"{a}-{b}|{m}"] = dict(diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]))
N["phase2_margin_ablation"] = h
# ---------------- Pareto ----------------
fig, ax = plt.subplots(figsize=(6.2, 4.4)); par = {}
for name, path, cfgs, mk in (("v2_pareto", "results/phase3/v2_pareto/raw.csv", ("D", "U-noUQ-meanTrust"), ("o", "s")), ("v_pareto", "results/phase3/v_pareto/raw.csv", ("U-noUQ",), ("^",))):
    pdf = load(path)
    for c, m_ in zip(cfgs, mk if len(cfgs) > 1 else mk):
        xs, ys, xe, ye, tg = [], [], [], [], []
        for t in sorted(pdf.target.unique()):
            sub = pdf[(pdf.config == c) & (pdf.target == t)]
            e = sub.groupby(["seed", "scenario"]).energy_j_per_offered_msg.mean().groupby("seed").mean(); d = sub.groupby(["seed", "scenario"]).delivery.mean().groupby("seed").mean()
            em, el, eh = ci(e); dm, dl, dh = ci(d); xs.append(em); ys.append(dm); xe.append(eh - em); ye.append(dh - dm); tg.append(t)
            par[f"{name}|{c}|{t}"] = dict(delivery=float(dm), d_lo=float(dl), d_hi=float(dh), energy=float(em), e_lo=float(el), e_hi=float(eh))
        lab = {"D": "D (existing controller)", "U-noUQ-meanTrust": "joint K=3, mean trust (seeds 2000-2029)", "U-noUQ": "U-noUQ, credible trust bound (seeds 1000-1029)"}[c]
        ax.errorbar(xs, ys, xerr=xe, yerr=ye, marker=m_, ls="-" if c != "U-noUQ" else ":", lw=1, ms=5, capsize=2, label=lab + (" [different seeds]" if name == "v_pareto" else ""))
        if c in ("D", "U-noUQ-meanTrust"):
            for x_, y_, t_ in zip(xs, ys, tg): ax.annotate(str(t_), (x_, y_), fontsize=6, xytext=(3, -8), textcoords="offset points")
ax.set_xlabel("energy per offered message [J]  (macro mean, 14 scenarios)"); ax.set_ylabel("delivery ratio  (macro mean)")
ax.set_title("Delivery vs energy over the reliability-target sweep\n(labels = target; bars = 95% CI over 30 seeds)", fontsize=9); ax.legend(fontsize=6.5, loc="lower right"); ax.grid(alpha=.3)
fig.tight_layout(); fig.savefig(f"{FIG}/fig3_delivery_vs_energy.png", dpi=300); fig.savefig(f"{FIG}/fig3_delivery_vs_energy.pdf"); plt.close(fig)
N["pareto_points"] = par
pj = json.load(open("results/phase3/v2_pareto/pareto3.json")); N["v7_matched"] = pj["matched"]; N["v7_n_targets"] = pj["n_targets_with_gain_ci_lower_gt0"]
pj1 = json.load(open("results/phase3/v_pareto/pareto3.json")); N["v4_matched"] = pj1["matched"]; N["v4_n_targets"] = pj1["n_targets_with_gain_ci_lower_gt0"]
T += ["### Table 5. Matched-energy comparison (macro delivery of the candidate minus delivery of D at the same energy, interpolated on D's target-sweep curve; bootstrap over seeds)", "",
      "| candidate | target | candidate delivery | energy [J] | D delivery at same energy | gain [95% bootstrap CI] |", "|---|---|---|---|---|---|"]
for nm, mt in (("U-noUQ-meanTrust (seeds 2000-2029)", pj["matched"]), ("U-noUQ (seeds 1000-1029)", pj1["matched"])):
    for r in mt:
        g = "outside D's energy range" if r["gain_ci95"] is None or r["delivery_gain"] is None else f"{r['delivery_gain']:+.4f} [{r['gain_ci95'][0]:+.4f}, {r['gain_ci95'][1]:+.4f}]"
        T.append(f"| {nm} | {r['point'].split('@')[1]} | {r['delivery']:.4f} | {r['energy']:.3f} | {'-' if r['b_delivery_at_same_energy'] is None else format(r['b_delivery_at_same_energy'], '.4f')} | {g} |")
T.append("")
# ---------------- Fig 4 latency ----------------
fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.2))
for k, (df, cfgs, ttl) in enumerate(((v2, ("D", "U-noUQ-meanTrust", "U-noUQ"), "confirmation seeds 2000-2029"), (v1, ("D", "U-noUQ", "U-full"), "selection seeds 1000-1029"))):
    mm = macro(df, "latency_s"); ms = [ci(mm[c]) for c in cfgs]
    ax[k].bar(range(len(cfgs)), [m[0] * 1000 for m in ms], yerr=[[ (m[0] - m[1]) * 1000 for m in ms], [(m[2] - m[0]) * 1000 for m in ms]], capsize=3, color=["#888", "#2a7", "#58b"][:len(cfgs)])
    ax[k].set_xticks(range(len(cfgs))); ax[k].set_xticklabels([c.replace("U-noUQ-meanTrust", "joint K=3\nmean trust").replace("U-noUQ", "U-noUQ\n(trust LCB)") for c in cfgs], fontsize=7); ax[k].set_title(ttl, fontsize=8)
    ax[k].set_ylabel("latency of delivered messages [ms]", fontsize=7); ax[k].grid(axis="y", alpha=.3)
fig.suptitle("Latency (macro mean over 14 scenarios, 95% CI over 30 seeds; delivered messages only)", fontsize=8); fig.tight_layout(); fig.savefig(f"{FIG}/fig4_latency.png", dpi=300); fig.savefig(f"{FIG}/fig4_latency.pdf"); plt.close(fig)
# ---------------- Fig 5 poor vs other vs PHY ----------------
ph2 = load("results/phase3/v2_phy_b/raw.csv"); ph1 = load("results/phase3/v_phy/raw.csv")
labels, mus, los, his = [], [], [], []
def add(lbl, d):
    labels.append(lbl); mus.append(d["diff"]); los.append(d["lo"]); his.append(d["hi"])
for g, sc in (("poor-link\nscenarios (4)", POOR), ("other network\nscenarios (10)", [s for s in v2.scenario.unique() if s not in POOR])):
    r = pair(v2, "delivery", "U-noUQ-meanTrust", "D", sc); add(g, r)
phy_tab = {}
for s in sorted(ph2.scenario.unique()):
    pv = ph2[ph2.scenario == s].pivot_table(index="seed", columns="config", values="delivery"); r = paired(pv["U-noUQ-meanTrust"], pv["D"]); add("PHY: " + s.replace("_", "\n", 1) if len(s) > 10 else "PHY: " + s, r)
    phy_tab[s] = dict(D=float(pv["D"].mean()), diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]))
r = pair(ph2, "delivery", "U-noUQ-meanTrust", "D"); add("PHY macro (4)", r); N["phy_macro_v2b"] = dict(diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]), p=float(r["p_t"]))
N["phy_v2b"] = phy_tab
fig, ax = plt.subplots(figsize=(7.4, 3.6)); x = np.arange(len(labels)); col = ["#2a7"] * 2 + ["#c63"] * (len(labels) - 2)
ax.bar(x, mus, yerr=[np.array(mus) - np.array(los), np.array(his) - np.array(mus)], color=col, capsize=3); ax.axhline(0, color="k", lw=.8)
ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=6.5); ax.set_ylabel("delivery difference, joint K=3 mean trust - D", fontsize=7.5); ax.grid(axis="y", alpha=.3)
ax.set_title("Network-layer gain (green) is concentrated in poor-link scenarios and absent in PHY-coupled runs (orange)\nseeds 2000-2029; bars = 95% CI of the paired difference", fontsize=8); fig.tight_layout()
fig.savefig(f"{FIG}/fig5_poorlink_vs_phy.png", dpi=300); fig.savefig(f"{FIG}/fig5_poorlink_vs_phy.pdf"); plt.close(fig)
T += ["### Table 6. PHY-coupled runs (macro of 4 variants; delivery; 30 seeds each)", "", "| experiment | seeds | contrast | delivery diff [95% CI] | p (unadjusted) | energy per offered msg diff [J] |", "|---|---|---|---|---|---|"]
for nm, df, a, sd in (("v2_phy_b", ph2, "U-noUQ-meanTrust", "2000-2029"), ("v_phy", ph1, "U-noUQ", "1000-1029"), ("v_phy", ph1, "U-full", "1000-1029")):
    r = pair(df, "delivery", a, "D"); e = pair(df, "energy_j_per_offered_msg", a, "D")
    T.append(f"| {nm} | {sd} | {a} - D | {fmt(r, 4)} | {r['p_t']:.2g} | {fmt(e, 5)} |"); N[f"phy|{nm}|{a}"] = dict(diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]), p=float(r["p_t"]))
T.append("")
T += ["PHY per variant, v2_phy_b (delivery, D mean / meanTrust - D [95% CI]):", ""] + [f"* {s}: D {v['D']:.3f}; {v['diff']:+.4f} [{v['lo']:+.4f}, {v['hi']:+.4f}]" for s, v in phy_tab.items()] + [""]
# ---------------- slicing ----------------
sl = json.load(open("results/phase3/s_main/raw.json")); sl = [r for r in sl if not r["error"]]; by = {(r["kind"], r["aware"], r["seed"]): r["res"] for r in sl}; seeds = sorted({k[2] for k in by})
def sv(k, aw, sl_, m): return np.array([by[(k, aw, s)][sl_][m] for s in seeds], float)
T += ["### Table 7. Slicing and mMTC fairness (mobility_tracking, seeds 1000-1029, 8 mMTC devices): mean over seeds [95% CI]", "", "| controller | mode | URLLC QoS | mMTC QoS | mMTC min device share | mMTC Jain | URLLC rejected / run | mMTC rejected / run |", "|---|---|---|---|---|---|---|---|"]
SL = {}
for k in ("D", "U-noUQ"):
    for aw in (False, True):
        cells = []
        for sl_, m, dd in (("URLLC", "qos_success_rate", 3), ("mMTC", "qos_success_rate", 3), ("mMTC", "min_share", 3), ("mMTC", "jain", 3), ("URLLC", "rejected", 2), ("mMTC", "rejected", 2)):
            mu, lo, hi = ci(sv(k, aw, sl_, m)); cells.append(f"{mu:.{dd}f} [{lo:.{dd}f}, {hi:.{dd}f}]"); SL[f"{k}|{aw}|{sl_}|{m}"] = (float(mu), float(lo), float(hi))
        T.append(f"| {k} | {'slice-aware' if aw else 'agnostic'} | " + " | ".join(cells) + " |")
T.append("")
cont = []
S40 = {(r["contrast"], r["slice"], r["metric"]): r for r in json.load(open("results/phase3/s_main/analysis.json"))}   # declared S1 family (40 contrasts, Holm)
for k in ("D", "U-noUQ"):
    for sl_, m in (("URLLC", "qos_success_rate"), ("mMTC", "qos_success_rate"), ("mMTC", "min_share"), ("mMTC", "jain")):
        r = paired(pd.Series(sv(k, True, sl_, m)), pd.Series(sv(k, False, sl_, m)))
        st = S40[(f"aware-agnostic ({k})", sl_, m)]; assert abs(st["diff"] - r["diff"]) < 1e-9, (k, sl_, m)   # recomputed == stored
        cont.append((k, sl_, m, r, st["holm"]))
for k, sl_, m, r, h40 in cont: SL[f"aware-agn|{k}|{sl_}|{m}"] = dict(diff=float(r["diff"]), lo=float(r["lo"]), hi=float(r["hi"]), p=float(r["p_t"]), holm40=float(h40))
N["slicing"] = SL
T += ["Slice-aware minus slice-agnostic, paired over seeds (Holm over the declared 40-contrast S1 family, taken from results/phase3/s_main/analysis.json; point estimates and CIs recomputed here and asserted equal to the stored values):", "", "| controller | slice | metric | diff [95% CI] | p unadjusted | p (Holm, 40) |", "|---|---|---|---|---|---|"]
for k, sl_, m, r, h40 in cont: T.append(f"| {k} | {sl_} | {m} | {fmt(r, 3)} | {r['p_t']:.2g} | {h40:.2g} |")
T.append("")
fig, ax = plt.subplots(figsize=(7, 3.4)); metrics = [("URLLC", "qos_success_rate", "URLLC QoS"), ("mMTC", "qos_success_rate", "mMTC QoS"), ("mMTC", "min_share", "mMTC min\ndevice share"), ("mMTC", "jain", "mMTC Jain\nindex")]
w = .35
for j, k in enumerate(("D", "U-noUQ")):
    ds = [SL[f"aware-agn|{k}|{a}|{b}"] for a, b, _ in metrics]
    ax.bar(np.arange(4) + (j - .5) * w, [d["diff"] for d in ds], w, yerr=[[d["diff"] - d["lo"] for d in ds], [d["hi"] - d["diff"] for d in ds]], capsize=3, label=f"controller {k}", color=["#58b", "#c63"][j])
ax.axhline(0, color="k", lw=.8); ax.set_xticks(range(4)); ax.set_xticklabels([m[2] for m in metrics], fontsize=8); ax.set_ylabel("slice-aware minus slice-agnostic", fontsize=8); ax.legend(fontsize=7); ax.grid(axis="y", alpha=.3)
ax.set_title("Slicing trade-off: URLLC gains, mMTC loses (30 seeds, 8 mMTC devices; bars = 95% CI)", fontsize=8); fig.tight_layout(); fig.savefig(f"{FIG}/fig6_slicing_mmtc.png", dpi=300); fig.savefig(f"{FIG}/fig6_slicing_mmtc.pdf"); plt.close(fig)
# ---------------- ablation forest ----------------
items = [("joint K=3 vs K=1", "U-noUQ-vs-U-noUQ-K1"), ("trust credible bound vs mean", "U-noUQ-vs-U-noUQ-meanTrust")]
fig, ax = plt.subplots(1, 2, figsize=(7.4, 3.2))
ent = [("K=3 vs K=1 (trust LCB)", sel["U-noUQ-vs-U-noUQ-K1|"]) if False else None]
rowsf = [("K=3 joint vs K=1", "U-noUQ-vs-U-noUQ-K1"), ("trust bound vs mean", "U-noUQ-vs-U-noUQ-meanTrust"), ("U-full - D", "U-full"), ("D+ - D", "D+"), ("D-oracle - D\n(bound)", "D-oracle")]
for k, m in enumerate(("delivery", "energy_j_per_offered_msg")):
    ys = np.arange(len(rowsf))[::-1]
    for y, (lbl, key) in zip(ys, rowsf):
        d = sel[f"{key}|{m}"]; ax[k].errorbar(d["diff"], y, xerr=[[d["diff"] - d["lo"]], [d["hi"] - d["diff"]]], fmt="o", color="k", capsize=3)
    ax[k].axvline(0, color="k", lw=.8); ax[k].set_yticks(ys); ax[k].set_yticklabels([r[0] for r in rowsf] if k == 0 else [], fontsize=7); ax[k].set_xlabel(["delivery difference", "energy per offered msg difference [J]"][k], fontsize=8); ax[k].grid(alpha=.3)
fig.suptitle("Ablation (seeds 1000-1029, macro over 14 scenarios, 95% CI)", fontsize=8); fig.tight_layout(); fig.savefig(f"{FIG}/fig8_ablation.png", dpi=300); fig.savefig(f"{FIG}/fig8_ablation.pdf"); plt.close(fig)
# ---------------- decision time ----------------
td = pd.read_csv("results/phase3/t_decide/raw.csv"); td2 = pd.read_csv("results/phase4/t_decide_meanTrust/raw.csv")
N["decide_ms"] = {f"phase3|{c}": float(td[td.config == c].decide_ms_first.median()) for c in td.config.unique()} | {f"phase4|{c}": float(td2[td2.config == c].decide_ms_first.median()) for c in td2.config.unique()}
T += ["### Table 8. Controller decision time (wall clock inside `policy.decide`, single process, ms per first decision, median of 24 runs; separate benchmarks, absolute values machine/load dependent)", "", "| config | benchmark A (Phase 3) | benchmark B (Phase 4) |", "|---|---|---|"]
for c in ("D", "D+", "U-noUQ-meanTrust", "U-noUQ", "U-full"):
    a = N["decide_ms"].get(f"phase3|{c}"); b = N["decide_ms"].get(f"phase4|{c}"); T.append(f"| {c} | {'-' if a is None else format(a, '.2f')} | {'-' if b is None else format(b, '.2f')} |")
T.append("")
# ---------------- fallback + audit numbers (from d1 diag) ----------------
def jl(n): return [json.loads(l) for l in open(f"results/phase3/{n}/diag.jsonl")]
fb = {}
for n in ("d1_fallback", "d1_fallback_dense", "d1_fallback_long"):
    R = jl(n); pr = {k: sum(r["probe"].get(k, 0) for r in R) for k in ("calls", "none", "fallback", "calibrated")}; links = [l for r in R for l in r["links"]]
    fb[n] = dict(runs=len(R), none=pr["none"] / pr["calls"], fallback=pr["fallback"] / pr["calls"], calibrated=pr["calibrated"] / pr["calls"], obs_links_fallback=sum(1 for l in links if l["n_cal"] < 8) / len(links))
N["fallback"] = fb
json.dump(N, open(f"{OUT}/numbers.json", "w"), indent=1, default=float); open(f"{OUT}/tables.md", "w").write("\n".join(T)); print("ok", len(T))
