"""Pareto analysis over (delivery maximise, energy per OFFERED message minimise) for a target-sweep run.
Each point = (config, target) averaged over seeds, then over scenarios (equal weight per scenario).
usage: python experiments/phase2/pareto.py results/phase2/<name>"""
import collections, csv, json, os, statistics as st, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

d = sys.argv[1]
rows = [r for r in csv.DictReader(open(os.path.join(d, "raw.csv"))) if not r["error"]]
per = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows:
    per[(r["config"], float(r["target"]))][r["scenario"]].append((float(r["delivery"]), float(r["energy_j_total"]) / float(r["n_msgs"]), float(r["latency_s"] or 0)))
pts = {}
for k, sc in per.items():
    cell = [(st.fmean(x[0] for x in v), st.fmean(x[1] for x in v)) for v in sc.values()]
    pts[k] = (st.fmean(c[0] for c in cell), st.fmean(c[1] for c in cell))
dom = lambda a, b: a[0] >= b[0] and a[1] <= b[1] and (a[0] > b[0] or a[1] < b[1])
front = sorted(k for k, v in pts.items() if not any(dom(w, v) for kk, w in pts.items() if kk != k))
out = {"points": {f"{c}@{t}": {"delivery": v[0], "energy_per_offered_msg_j": v[1]} for (c, t), v in pts.items()},
       "pareto_front": [f"{c}@{t}" for c, t in front]}
# per-scenario fronts
for s in sorted({s for sc in per.values() for s in sc}):
    sp = {k: (st.fmean(x[0] for x in sc[s]), st.fmean(x[1] for x in sc[s])) for k, sc in per.items() if s in sc}
    out.setdefault("per_scenario_front", {})[s] = [f"{c}@{t}" for (c, t), v in sorted(sp.items())
                                                    if not any(dom(w, v) for kk, w in sp.items() if kk != (c, t))]
json.dump(out, open(os.path.join(d, "pareto.json"), "w"), indent=1)
fig, ax = plt.subplots(figsize=(7, 5)); colors = {}
for (c, t), v in sorted(pts.items()):
    col = colors.setdefault(c, f"C{len(colors)}")
    ax.scatter(v[1], v[0], color=col, label=c if c not in ax.get_legend_handles_labels()[1] else None, s=40, edgecolor="k" if (c, t) in front else "none")
    ax.annotate(str(t), (v[1], v[0]), fontsize=6, xytext=(3, 3), textcoords="offset points")
fp = sorted(front, key=lambda k: pts[k][1]); ax.step([pts[k][1] for k in fp], [pts[k][0] for k in fp], where="post", color="k", lw=0.8, ls="--")
ax.set_xlabel("energy per offered message [J] (lower is better)"); ax.set_ylabel("delivery ratio (higher is better)")
ax.set_title("Pareto view, mean over evaluation scenarios (labels = reliability target)"); ax.legend(fontsize=7)
fig.tight_layout(); fig.savefig(os.path.join(d, "pareto.png"), dpi=150)
print("front:", out["pareto_front"])
