"""Generic Phase-3 runner (writes ONLY to results/phase3/<name>/, refuses to overwrite).
  python experiments/phase3/run_experiment3.py --name v_main --seeds 1000:1030 --scenarios eval8 dev3 held --configs D D+ U-noUQ U-full
--seeds a:b = range(a,b). Scenario groups: eval8, dev3, held (Phase-3 held-out), or explicit names.
--kw JSON of extra run_one3 kwargs (e.g. '{"interval_s": 0.625}'). --diag stores per-run diagnostics in diag.jsonl."""
import argparse, csv, json, os, platform, sys, time
from multiprocessing import Pool
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from modules.rahyx6g.phase3 import runner as P


def job(a):
    sc, cfg, seed, target, kw, diag, phy = a
    try:
        P.register()   # Phase-3 configurations/scenarios (needed by the PHY path too)
        if phy:   # PHY-coupled variants use the Phase-2 runner (network-layer Transfer counters only; its loss_rate is invalid and is dropped)
            r = P.R.run_phy(sc, cfg, seed, target=target, **kw); r.pop("loss_rate", None)
            r["energy_j_per_offered_msg"] = r["energy_j_total"] / r["n_msgs"]
        else:
            r = P.run_one3(sc, cfg, seed, target=target, diag=diag, **kw)
        r["error"] = ""
    except Exception as e:
        r = {"scenario": sc, "config": cfg, "seed": seed, "target": target, "error": repr(e)}
    r["extra"] = json.dumps(kw, sort_keys=True)
    return r


def groups(names):
    g = {"eval8": P.EVAL8, "dev3": P.DEV3, "held": list(P.HELD_OUT)}
    out = []
    for n in names:
        out += g.get(n, [n])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True); ap.add_argument("--seeds", required=True)
    ap.add_argument("--scenarios", nargs="+", default=["eval8"]); ap.add_argument("--configs", nargs="+", required=True)
    ap.add_argument("--targets", nargs="+", type=float, default=[0.99]); ap.add_argument("--kw", default="{}")
    ap.add_argument("--procs", type=int, default=8); ap.add_argument("--diag", action="store_true"); ap.add_argument("--phy", action="store_true", help="scenarios are wireless.py variants")
    a = ap.parse_args()
    out = os.path.join(ROOT, "results", "phase3", a.name)
    if os.path.exists(os.path.join(out, "raw.csv")):
        sys.exit(f"refusing to overwrite {out}/raw.csv")
    os.makedirs(out, exist_ok=True)
    lo, hi = map(int, a.seeds.split(":")); seeds = list(range(lo, hi))
    scen = groups(a.scenarios); kw = json.loads(a.kw)
    jobs = [(s, c, sd, t, kw, a.diag, a.phy) for s in scen for c in a.configs for sd in seeds for t in a.targets]
    t0 = time.time()
    with Pool(a.procs) as p:
        rows = p.map(job, jobs, chunksize=4)
    if a.diag:
        with open(os.path.join(out, "diag.jsonl"), "w") as f:
            for r in rows:
                d = r.pop("_diag", None)
                if d is not None:
                    f.write(json.dumps({"scenario": r["scenario"], "config": r["config"], "seed": r["seed"], **d}) + "\n")
    keys = sorted({k for r in rows for k in r})
    with open(os.path.join(out, "raw.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    json.dump({"name": a.name, "scenarios": scen, "seeds": seeds, "configs": a.configs, "targets": a.targets, "extra_kwargs": kw,
               "diag": a.diag, "phy": a.phy, "n_runs": len(rows), "errors": sum(1 for r in rows if r["error"]), "wall_s": round(time.time() - t0, 1),
               "uq_default": P.R.UQ_DEFAULT, "python": platform.python_version(), "argv": sys.argv},
              open(os.path.join(out, "config.json"), "w"), indent=1)
    print(f"{len(rows)} runs, {sum(1 for r in rows if r['error'])} errors, {time.time()-t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
