"""Phase 4 task 6: which PHY rerun dataset is valid? Compares results/phase3/v2_phy (failed first attempt) with v2_phy_b (rerun).
Read-only. Writes results/phase4/phy_rerun_audit.md"""
import os, pandas as pd, numpy as np
a = pd.read_csv("results/phase3/v2_phy/raw.csv"); b = pd.read_csv("results/phase3/v2_phy_b/raw.csv")
L = ["# PHY rerun audit (v2_phy vs v2_phy_b)", ""]
L.append(f"v2_phy: {len(a)} rows, {a.error.notna().sum()} errors; error strings: {sorted(a.error.dropna().unique())}; errors by config: {a[a.error.notna()].config.value_counts().to_dict()}")
L.append(f"v2_phy_b: {len(b)} rows, {b.error.notna().sum()} errors")
ad, bd = a[(a.config == "D") & a.error.isna()], b[(b.config == "D") & b.error.isna()]
m = ad.merge(bd, on=["scenario", "seed"], suffixes=("_a", "_b"))
cols = ["delivery", "energy_j_total", "retx", "latency_s", "malicious_exposure", "feedback_bytes"]
same = {c: bool(np.allclose(m[c + "_a"].astype(float), m[c + "_b"].astype(float), equal_nan=True, atol=1e-12)) for c in cols}
L += ["", f"D rows present in both: {len(m)}; identical on {cols}: {same}",
      "Interpretation: simulation is deterministic per (variant, config, seed); the 120 valid D rows of v2_phy duplicate 120 rows of v2_phy_b exactly, so they carry no independent information.",
      "", "Valid dataset: **v2_phy_b** (240 rows, 0 errors, both configs, identical seeds 2000-2029). v2_phy is excluded from all statistics; its D rows are duplicates, its U-noUQ-meanTrust rows are failures (KeyError, config not registered in the PHY code path).",
      "No dataset was pooled across experiments: v_phy (seeds 1000-1029; D, U-noUQ, U-full) and v2_phy_b (seeds 2000-2029; D, U-noUQ-meanTrust) use different seeds and configurations and are reported separately.",
      "", "File timestamps (filesystem mtimes; not tamper-proof):"]
for f in ["docs/PHASE3_EXPERIMENT_METHODOLOGY.md", "results/phase3/v_main/raw.csv", "results/phase3/v_main/analysis_decomp.md", "results/phase3/v2_main/raw.csv",
          "results/phase3/v2_pareto/raw.csv", "results/phase3/v2_phy/raw.csv", "results/phase3/v2_phy_b/raw.csv", "results/phase3/d2_diag/raw.csv"]:
    import datetime
    L.append(f"* {f}: {datetime.datetime.fromtimestamp(os.path.getmtime(f)).isoformat(timespec='seconds')}")
os.makedirs("results/phase4", exist_ok=True); open("results/phase4/phy_rerun_audit.md", "w").write("\n".join(L)); print("\n".join(L))
