"""Paired analysis of results/rahyx6g/raw_messages.csv -> results/rahyx6g/paired_comparisons.json.

Unit of analysis: one (scenario, policy, seed) run = mean over its messages. Policies are
compared per scenario with paired differences across seeds (same seed = same topology,
payloads, background arrivals and channel-state trajectory), mean diff +/- 95% paired t CI.
"""
import csv
import json
import math
import os
import statistics
import sys
from collections import defaultdict

from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "rahyx6g")
METRICS = {"e2e": lambda r: r["stage"] == "ok", "net": lambda r: r["net_delivered"] == "True",
           "pdr": lambda r: float(r["pdr"]), "energy_mj": lambda r: 1000 * float(r["energy_j"]),
           "overhead": lambda r: float(r["overhead_ratio"]), "retx": lambda r: float(r["retransmissions"])}
PAIRS = [("B", "A", "trust-aware routing (fixed rel.)"), ("C", "A", "adaptive reliability (shortest)"),
         ("D", "B", "adding adaptive reliability to trust routing"), ("D", "C", "adding trust routing to adaptive"),
         ("D", "A", "joint vs baseline"), ("D+", "D", "predictive twin vs reactive")]


def ci(diffs):
    m = statistics.fmean(diffs)
    if len(diffs) < 2:
        return m, None
    return m, stats.t.ppf(0.975, len(diffs) - 1) * statistics.stdev(diffs) / math.sqrt(len(diffs))


def main(path=os.path.join(OUT, "raw_messages.csv"), out_name="paired_comparisons.json"):
    runs = defaultdict(list)
    with open(path) as f:
        for r in csv.DictReader(f):
            runs[(r["scenario"], r["policy"], int(r["seed"]))].append(r)
    per_run = {}
    for key, rows in runs.items():
        per_run[key] = {m: statistics.fmean(fn(r) for r in rows) for m, fn in METRICS.items()}
        lat = [float(r["latency_s"]) for r in rows if r["stage"] == "ok" and r["latency_s"]]
        per_run[key]["latency_s"] = statistics.fmean(lat) if lat else None
        per_run[key]["n_messages"] = len(rows)
    scenarios = sorted({k[0] for k in runs})
    seeds = sorted({k[2] for k in runs})
    out = {"seeds": seeds, "messages_per_run": sorted({v["n_messages"] for v in per_run.values()}), "comparisons": {}}
    for s in scenarios:
        for a, b, label in PAIRS:
            if (s, a, seeds[0]) not in per_run or (s, b, seeds[0]) not in per_run:
                continue
            res = {}
            for m in list(METRICS) + ["latency_s"]:
                diffs = [per_run[(s, a, sd)][m] - per_run[(s, b, sd)][m] for sd in seeds
                         if per_run[(s, a, sd)][m] is not None and per_run[(s, b, sd)][m] is not None]
                if diffs:
                    mean, h = ci(diffs)
                    res[m] = {"diff": mean, "ci95": h, "n_pairs": len(diffs),
                              "significant": bool(h is not None and abs(mean) > h)}
            out["comparisons"][f"{s}|{a}-{b}"] = {"label": label, **res}
    with open(os.path.join(OUT, out_name), "w") as f:
        json.dump(out, f, indent=2)
    return out


if __name__ == "__main__":
    main(*sys.argv[1:])
