"""Generic Phase-2 experiment runner. Writes ONLY to results/phase2/<name>/ (never to existing result dirs).

  python experiments/phase2/run_experiment.py --name pilot_dev --split dev --seeds 10 \
      --configs A D D+ U-full U-noUQ --targets 0.99
Splits: dev = dev scenarios x seeds 100..; eval = eval scenarios x seeds 0..; (--scenarios overrides).
"""
import argparse, csv, json, os, platform, sys, time
from multiprocessing import Pool
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from modules.rahyx6g.uadco import runner as R


def job(a):
    sc, cfg, seed, target, kw, phy = a
    try:
        r = (R.run_phy if phy else R.run_one)(sc, cfg, seed, target=target, **kw)
        r["error"] = ""
    except Exception as e:  # recorded, never silently dropped
        r = {"scenario": sc, "config": cfg, "seed": seed, "target": target, "error": repr(e)}
    r["extra"] = json.dumps(kw, sort_keys=True)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--split", choices=["dev", "eval"], default="eval")
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--scenarios", nargs="*")
    ap.add_argument("--configs", nargs="+", default=["A", "D", "D+", "U-full"])
    ap.add_argument("--targets", nargs="+", type=float, default=[0.99])
    ap.add_argument("--kw", default="{}", help="JSON of extra run_one kwargs, e.g. '{\"uq\": {\"alpha\": 0.2}}'")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--phy", action="store_true", help="scenarios are wireless.py variants (PHY-coupled runs)")
    ap.add_argument("--seed-base", type=int)
    a = ap.parse_args()
    out = os.path.join(ROOT, "results", "phase2", a.name)
    if os.path.exists(os.path.join(out, "raw.csv")):
        sys.exit(f"refusing to overwrite {out}/raw.csv")
    os.makedirs(out, exist_ok=True)
    scen = a.scenarios or (R.DEV_SCENARIOS if a.split == "dev" else R.EVAL_SCENARIOS)
    base = a.seed_base if a.seed_base is not None else (100 if a.split == "dev" else 0)
    seeds = list(range(base, base + a.seeds))
    kw = json.loads(a.kw)
    jobs = [(s, c, sd, t, kw, a.phy) for s in scen for c in a.configs for sd in seeds for t in a.targets]
    t0 = time.time()
    with Pool(a.procs) as p:
        rows = p.map(job, jobs, chunksize=4)
    keys = sorted({k for r in rows for k in r})
    with open(os.path.join(out, "raw.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    json.dump({"name": a.name, "split": a.split, "scenarios": scen, "seeds": seeds, "configs": a.configs,
               "targets": a.targets, "phy": a.phy, "extra_kwargs": kw, "uq_default": R.UQ_DEFAULT, "n_runs": len(rows),
               "errors": sum(1 for r in rows if r["error"]), "wall_s": round(time.time() - t0, 1),
               "python": platform.python_version(), "argv": sys.argv}, open(os.path.join(out, "config.json"), "w"), indent=1)
    print(f"{len(rows)} runs, {sum(1 for r in rows if r['error'])} errors, {time.time()-t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
