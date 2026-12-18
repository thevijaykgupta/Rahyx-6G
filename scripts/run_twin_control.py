"""Isolate prediction in the digital-twin comparison: D (decayed estimator), Dtw (twin windows,
horizon 0) and D+ (twin windows, 3 s trend prediction), same seeds/payloads as the main run.
Writes results/rahyx6g/twin_control_raw.csv and twin_control_paired.json."""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import scripts.run_rahyx6g_experiments as ex  # noqa: E402
import scripts.analyze_rahyx6g as an  # noqa: E402
from modules.rahyx6g import scenario as sc  # noqa: E402

SCEN = ["changing_quality", "poor_low", "node_failure", "poor_congested"]


def main(n_seeds=10, n_msgs=16):
    ex.deterministic_urandom()
    keep = {k: sc.SCENARIOS[k] for k in SCEN}
    sc.SCENARIOS.clear(); sc.SCENARIOS.update(keep)
    ex.POLICIES[:] = ["D", "Dtw", "D+"]
    raw = []
    ex.run_network(list(range(n_seeds)), n_msgs, "api", raw, {})
    path = os.path.join(ex.OUT, "twin_control_raw.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(raw[0]))
        w.writeheader(); w.writerows(raw)
    an.PAIRS[:] = [("Dtw", "D", "twin windowed estimator (no prediction) vs decayed estimator"),
                   ("D+", "Dtw", "prediction only (same twin estimator)"), ("D+", "D", "twin + prediction vs reactive")]
    an.main(path, "twin_control_paired.json")


if __name__ == "__main__":
    main()
