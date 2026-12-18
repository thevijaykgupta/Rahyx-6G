"""V4: matched-energy comparison of U-noUQ against the D target sweep (declared in PHASE3_EXPERIMENT_METHODOLOGY.md).
usage: python experiments/phase3/pareto3.py results/phase3/v_pareto [--a U-noUQ --b D]
Per seed: macro (mean over scenarios) delivery and energy-per-offered-message for every (config, target). For each point of config a, the
delivery of config b at the same macro energy is linearly interpolated on b's curve (only inside b's energy range) and the gain is bootstrapped
over seeds (2000 resamples). Also the energy saving at matched delivery (interpolating b's energy as a function of delivery)."""
import argparse, json, os, sys
import numpy as np, pandas as pd
ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--a", default="U-noUQ"); ap.add_argument("--b", default="D")
ap.add_argument("--boot", type=int, default=2000); a = ap.parse_args()
df = pd.read_csv(os.path.join(a.dir, "raw.csv")); df = df[df.error.isna()]
m = df.groupby(["config", "target", "seed", "scenario"])[["delivery", "energy_j_per_offered_msg"]].mean().groupby(["config", "target", "seed"]).mean()
seeds = sorted(df.seed.unique()); T = {c: sorted(df[df.config == c].target.unique()) for c in (a.a, a.b)}
def curve(cfg, idx):
    pts = np.array([m.loc[(cfg, t)].loc[idx].mean().values for t in T[cfg]])   # rows: (delivery, energy)
    return pts
def interp_delivery(pts_b, e):   # b's delivery at energy e (None outside range); curve made monotone by sorting on energy
    o = np.argsort(pts_b[:, 1]); en, de = pts_b[o, 1], np.maximum.accumulate(pts_b[o, 0])
    return float(np.interp(e, en, de)) if en[0] <= e <= en[-1] else None
def interp_energy(pts_b, d):
    o = np.argsort(pts_b[:, 0]); de, en = pts_b[o, 0], np.minimum.accumulate(pts_b[o, 1][::-1])[::-1]
    return float(np.interp(d, de, en)) if de[0] <= d <= de[-1] else None
rng = np.random.default_rng(12345); out = {"points": {}, "matched": []}
idx_all = seeds
pa, pb = curve(a.a, idx_all), curve(a.b, idx_all)
for cfg, pts in ((a.a, pa), (a.b, pb)):
    for t, (d, e) in zip(T[cfg], pts): out["points"][f"{cfg}@{t}"] = {"delivery": d, "energy_per_offered_msg": e}
for k, t in enumerate(T[a.a]):
    gains, saves = [], []
    for _ in range(a.boot):
        ss = list(rng.choice(seeds, len(seeds)))
        # bootstrap over seeds: build curves from the resample (duplicates allowed through loc on a list)
        def pts_for(cfg):
            return np.array([np.mean([m.loc[(cfg, tt, s)].values for s in ss], axis=0) for tt in T[cfg]])
        A, B = pts_for(a.a), pts_for(a.b)
        d, e = A[k]
        g = interp_delivery(B, e); s_ = interp_energy(B, d)
        if g is not None: gains.append(d - g)
        if s_ is not None: saves.append(s_ - e)       # positive = a uses less energy than b at the same delivery
    d, e = pa[k]; g0 = interp_delivery(pb, e); s0 = interp_energy(pb, d)
    row = {"point": f"{a.a}@{t}", "delivery": d, "energy": e, "b_delivery_at_same_energy": g0, "delivery_gain": None if g0 is None else d - g0,
           "gain_ci95": None if len(gains) < 100 else [float(np.percentile(gains, 2.5)), float(np.percentile(gains, 97.5))], "n_boot_inside_range": len(gains),
           "b_energy_at_same_delivery": s0, "energy_saving_at_matched_delivery": None if s0 is None else s0 - e,
           "saving_ci95": None if len(saves) < 100 else [float(np.percentile(saves, 2.5)), float(np.percentile(saves, 97.5))], "n_boot_saving": len(saves)}
    out["matched"].append(row)
useful = sum(1 for r in out["matched"] if r["gain_ci95"] and r["gain_ci95"][0] > 0)
out["n_targets_with_gain_ci_lower_gt0"] = useful
json.dump(out, open(os.path.join(a.dir, "pareto3.json"), "w"), indent=1)
L = [f"# Matched-energy comparison {a.a} vs {a.b} ({os.path.basename(a.dir)}, n={len(seeds)} seeds, bootstrap {a.boot})", "", "| point | delivery | energy/offered msg [J] | b delivery at same energy | delivery gain [95% CI] | b energy at same delivery | energy saving [95% CI] |", "|---|---|---|---|---|---|---|"]
f = lambda x: "-" if x is None else f"{x:.4f}"
for r in out["matched"]:
    gc = "out of range" if (r["gain_ci95"] is None or r["delivery_gain"] is None) else f"{r['delivery_gain']:+.4f} [{r['gain_ci95'][0]:+.4f}, {r['gain_ci95'][1]:+.4f}]"
    sc = "out of range" if (r["saving_ci95"] is None or r["energy_saving_at_matched_delivery"] is None) else f"{r['energy_saving_at_matched_delivery']:+.3f} [{r['saving_ci95'][0]:+.3f}, {r['saving_ci95'][1]:+.3f}]"
    L.append(f"| {r['point']} | {f(r['delivery'])} | {f(r['energy'])} | {f(r['b_delivery_at_same_energy'])} | {gc} | {f(r['b_energy_at_same_delivery'])} | {sc} |")
L += ["", f"Targets with a matched-energy delivery gain whose 95% lower bound is > 0: **{useful}** (declared criterion: >= 2 of {len(T[a.a])}).", "", "Reference points:", ""]
for k, v in out["points"].items(): L.append(f"* {k}: delivery {v['delivery']:.4f}, energy {v['energy_per_offered_msg']:.3f} J")
open(os.path.join(a.dir, "pareto3.md"), "w").write("\n".join(L)); print("\n".join(L))
