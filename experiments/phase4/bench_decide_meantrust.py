"""T1: single-process decision-time benchmark (wall clock inside policy.decide, all policies measured identically).
usage: python experiments/phase3/bench_decide.py  -> results/phase3/t_decide/{raw.csv,summary.md}"""
import os, sys, csv, statistics as st
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
from modules.rahyx6g.phase3.runner import run_one3, EVAL8
out = os.path.join(ROOT, "results", "phase4", "t_decide_meanTrust"); os.makedirs(out, exist_ok=True)
if os.path.exists(os.path.join(out, "raw.csv")): sys.exit("refusing to overwrite")
rows = []
for sc in EVAL8:
    for seed in (1000, 1001, 1002):
        for cfg in ("D", "U-noUQ-meanTrust", "U-noUQ"):
            r = run_one3(sc, cfg, seed)
            rows.append({k: r[k] for k in ("scenario", "config", "seed", "decide_ms_first", "decide_ms_retx", "decide_calls_first", "decide_calls_retx")})
with open(os.path.join(out, "raw.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
L = ["# Decision time (wall clock, single process, ms per FIRST decision of a message; includes twin/estimator calls made inside decide)", "", "| config | median | IQR | max | n runs |", "|---|---|---|---|---|"]
for c in ("D", "U-noUQ-meanTrust", "U-noUQ"):
    v = sorted(r["decide_ms_first"] for r in rows if r["config"] == c); q = lambda p: v[int(p * (len(v) - 1))]
    L.append(f"| {c} | {st.median(v):.2f} | {q(.25):.2f}-{q(.75):.2f} | {v[-1]:.2f} | {len(v)} |")
L.append("\nCaveat: machine-dependent wall-clock; 16-node grid; relative ordering is the meaningful part.")
open(os.path.join(out, "summary.md"), "w").write("\n".join(L)); print("\n".join(L))
