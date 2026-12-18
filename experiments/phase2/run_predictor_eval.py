"""Experiment 2: predictor comparison (persistence, existing trend twin, Kalman, Kalman+ACI, Kalman+Gaussian) per scenario, seeds 0-29.
Output: results/phase2/e_predictor/{predictor_scores.json, raw_records.json.gz}"""
import gzip, json, os, sys
from multiprocessing import Pool
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from modules.rahyx6g.uadco import predictor_eval as P
from modules.rahyx6g.uadco.runner import EVAL_SCENARIOS, DEV_SCENARIOS


def job(a):
    sc, seed = a
    rec = P.collect(sc, seed)
    for r in rec:
        r["scenario"], r["seed"], r["link"] = sc, seed, "->".join(r["link"])
    return rec


if __name__ == "__main__":
    out = os.path.join(ROOT, "results", "phase2", "e_predictor")
    if os.path.exists(os.path.join(out, "predictor_scores.json")):
        sys.exit("exists")
    os.makedirs(out, exist_ok=True)
    scen = EVAL_SCENARIOS + DEV_SCENARIOS
    with Pool(4) as p:
        res = p.map(job, [(s, sd) for s in scen for sd in range(30)])
    allrec = [r for rr in res for r in rr]
    scores = {"all": P.score([dict(r, link=tuple(r["link"].split("->"))) for r in allrec])}
    for s in scen:
        scores[s] = P.score([dict(r, link=tuple(r["link"].split("->"))) for r in allrec if r["scenario"] == s])
    json.dump({"seeds": list(range(30)), "scenarios": scen, "alpha": 0.1, "horizon_s": 3.0, "scores": scores},
              open(os.path.join(out, "predictor_scores.json"), "w"), indent=1)
    with gzip.open(os.path.join(out, "raw_records.json.gz"), "wt") as f:
        json.dump(allrec, f)
    print({k: v for k, v in scores["all"].items()})
