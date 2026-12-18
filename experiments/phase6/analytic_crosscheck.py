"""Independent analytic cross-checks (no ns-3 available in this environment; see docs/FINAL_REMAINING_LIMITATIONS.md).
Writes results/phase6/crosscheck/crosscheck.json. Each check compares the simulator against a closed-form or independently coded value."""
import json, math, os, random, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np
from modules.rahyx6g import sim, controller as C
from modules.rahyx6g.phy import thz

out = {}
# 1. Gilbert-Elliott long-run loss: simulated Link vs eq. (1) of the paper, GOOD and POOR profiles
prof = {"GOOD": dict(loss_good=0.005, loss_bad=0.05, mean_good_s=8.0, mean_bad_s=1.0),
        "POOR": dict(loss_good=0.04, loss_bad=0.45, mean_good_s=4.0, mean_bad_s=1.5)}
out["gilbert_elliott"] = {}
for name, kw in prof.items():
    rates, bad_frac = [], []
    for seed in range(20):
        lk = sim.Link("a", "b", random.Random(seed), **kw)
        lost = n = bad = 0
        t = 0.0
        while t < 20000.0:
            lk.busy_until = 0.0
            arr, oc, _ = lk.transmit(t, 100)
            n += 1; lost += (oc == "lost"); bad += (lk.state == "bad"); t += 0.5
        rates.append(lost / n); bad_frac.append(bad / n)
    pg = kw["mean_good_s"] / (kw["mean_good_s"] + kw["mean_bad_s"])
    ana = pg * kw["loss_good"] + (1 - pg) * kw["loss_bad"]
    out["gilbert_elliott"][name] = {"analytic_loss": ana, "analytic_pi_bad": 1 - pg, "sim_loss_mean": float(np.mean(rates)),
        "sim_loss_sd_over_20_runs": float(np.std(rates, ddof=1)), "sim_pi_bad": float(np.mean(bad_frac)),
        "abs_error": abs(float(np.mean(rates)) - ana)}
# 2. Free-space and absorption: module vs direct formulas
chk = {}
for f, d in ((28e9, 10.0), (28e9, 100.0), (300e9, 10.0), (300e9, 50.0)):
    fs = 20 * math.log10(4 * math.pi * d * f / 299792458.0)
    chk[f"{f/1e9:.0f}GHz_{d:.0f}m"] = {"fspl_formula": fs, "fspl_module": thz.fspl_db(f, d), "abs_error_dB": abs(fs - thz.fspl_db(f, d)),
                                      "absorption_dB_module": thz.absorption_db(f, d)}
out["free_space"] = chk
# 3. Thermal noise floor: -174 dBm/Hz + 10log10(B) + NF
out["noise"] = {"formula_dbm": -174 + 10 * math.log10(10e9) + 10, "module_dbm": thz.noise_dbm(10e9, 10.0)}
# 4. P(message) formula vs independent Monte-Carlo with i.i.d. packet loss (the formula's own assumption)
rng = random.Random(1)
def mc(p, n, k, rounds, trials=40000):
    ok = 0
    for _ in range(trials):
        got = [False] * n
        for _r in range(rounds):
            miss = [i for i in range(n) if not got[i]]
            if not miss: break
            for i in miss:
                if rng.random() > p: got[i] = True
            if k:   # parity group of k data packets repairs one loss when its parity arrived
                for g in range(0, n, k):
                    grp = [i for i in range(g, min(n, g + k)) if not got[i]]
                    if len(grp) == 1 and rng.random() > p: got[grp[0]] = True
        ok += all(got)
    return ok / trials
rows = []
for p, n, k, r in ((0.2, 10, 0, 2), (0.2, 10, 0, 3), (0.3, 19, 0, 3), (0.1, 19, 4, 2), (0.3, 19, 4, 3), (0.5, 10, 2, 3)):
    f = C.Policy.p_message(1 - p, n, k, r)       # formula takes SUCCESS probability
    m = mc(p, n, k, r)
    rows.append({"loss": p, "n": n, "k": k, "rounds": r, "formula": f, "monte_carlo": m, "diff": f - m})
out["p_message_vs_montecarlo"] = rows
os.makedirs(os.path.join(ROOT, "results", "phase6", "crosscheck"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "results", "phase6", "crosscheck", "crosscheck.json"), "w"), indent=1)
print(json.dumps(out, indent=1)[:3500])
