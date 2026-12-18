"""Phase 3 task 3: where do the 'fallback margin' decisions come from? Aggregates d1_fallback* diag.jsonl."""
import json, sys, collections
import numpy as np
MIN_CAL = 8
def load(n):
    return [json.loads(l) for l in open(f"results/phase3/{n}/diag.jsonl")]
L = ["# Fallback-margin diagnosis (U-full, UQ_DEFAULT: window 2 s, min_obs 3, min_cal 8, horizon 3 s)", ""]
for name, title in [("d1_fallback", "baseline traffic: 16 msgs x 9.6 kB at 2.5 s (8 eval scenarios, seeds 400-419)"),
                    ("d1_fallback_dense", "5x traffic rate: interval 0.5 s (4 scenarios, seeds 400-409)"),
                    ("d1_fallback_long", "4x duration: 64 messages (4 scenarios, seeds 400-409)")]:
    R = load(name)
    pr = collections.Counter()
    for r in R: pr.update(r["probe"])
    tot = pr["calls"]
    L += [f"## {title}", f"runs {len(R)}",
          f"* predict() calls made while building decision graphs (decision-weighted): never-observed link (no twin state) **{pr['none']/tot:.1%}**, "
          f"observed but fallback margin (n_cal < {MIN_CAL}) **{pr['fallback']/tot:.1%}**, calibrated margin **{pr['calibrated']/tot:.1%}**"]
    links = [l for r in R for l in r["links"]]; nl = sum(r["n_links_total"] for r in R)
    obs = len(links); fb = [l for l in links if l["n_cal"] < MIN_CAL]
    L.append(f"* directed links in the network: {nl/len(R):.0f} per run; links ever observed by the twin: {obs/len(R):.1f} per run ({obs/nl:.1%}); "
             f"of the observed, fallback at end of run: **{len(fb)/obs:.1%}**")
    q = lambda k: np.percentile([l[k] for l in links], [10, 50, 90])
    L.append(f"* per observed link: transmissions p10/p50/p90 = {q('tx')}; windows with >= min_obs tx = {q('windows_ge_min_obs')}; scored (calibration) windows = {q('scored')}")
    # per-scenario link-level fallback share
    by = collections.defaultdict(list)
    for r in R:
        o = r["links"]; by[r["scenario"]].append((sum(1 for l in o if l["n_cal"] < MIN_CAL), len(o)))
    L.append("* observed-link fallback share by scenario: " + ", ".join(f"{s} {sum(a for a,_ in v)/sum(b for _,b in v):.0%}" for s, v in sorted(by.items())))
    # root cause for fallback links
    low_w = sum(1 for l in fb if l["windows_ge_min_obs"] < MIN_CAL + 2)
    L.append(f"* fallback links with fewer than {MIN_CAL+2} usable windows (cannot calibrate by construction): {low_w/max(1,len(fb)):.1%}")
    # on-route links: links used by decisions' routes
    onroute = collections.Counter()
    for r in R:
        names = {l["link"]: l for l in r["links"]}
        for d in r["decisions"]:
            if d.get("route"):
                for u, v in zip(d["route"], d["route"][1:]):
                    l = names.get(f"{u}->{v}")
                    onroute["onroute_links"] += 1
                    if l is None: onroute["no_state"] += 1
                    elif l["n_cal"] < MIN_CAL: onroute["fallback_end"] += 1
    L.append(f"* link uses on the routes actually chosen (end-of-run state, upper bound on maturity): no state {onroute['no_state']/onroute['onroute_links']:.1%}, "
             f"fallback {onroute['fallback_end']/onroute['onroute_links']:.1%}")
    L.append("")
open("results/phase3/d1_fallback/diagnosis.md", "w").write("\n".join(L)); print("\n".join(L))
