"""Macro summary (equal weight per scenario) of a run directory -> summary_macro.md. usage: macro_summary.py <dir>"""
import collections, csv, os, statistics as st, sys
d = sys.argv[1]
rows = [r for r in csv.DictReader(open(os.path.join(d, "raw.csv"))) if not r["error"]]
M = ["delivery", "energy_j_per_delivered_msg", "latency_s", "throughput_bps", "retx", "overhead_ratio", "feedback_bytes",
     "malicious_exposure", "loss_rate", "decide_ms", "infeasible_decisions"]
g = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows:
    g[r["config"]][r["scenario"]].append(r)
L = ["| config | " + " | ".join(M) + " |", "|---|" + "---|" * len(M)]
for c in sorted(g):
    cells = []
    for m in M:
        per = []
        for s, rs in g[c].items():
            v = [float(r[m]) for r in rs if r[m] not in ("", "None")]
            if v: per.append(st.fmean(v))
        cells.append(f"{st.fmean(per):.3f}" if per else "-")
    L.append(f"| {c} | " + " | ".join(cells) + " |")
open(os.path.join(d, "summary_macro.md"), "w").write(f"Macro-mean over scenarios ({len(next(iter(g.values())))} scenarios), mean over seeds per scenario.\n\n" + "\n".join(L) + "\n")
print("\n".join(L))
