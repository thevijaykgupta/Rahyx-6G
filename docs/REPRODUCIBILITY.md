# Experiment methodology and reproducibility

**Method.** Each experiment is a seeded discrete-event simulation. Policies are compared *paired by seed*
(mean difference with 95% paired-t CI, `scripts/analyze_rahyx6g.py`). Protocol details and results interpretation:
`docs/RAHYX6G.md` §10 and `docs/RAHYX6G_WIRELESS.md` §2-4; tables: `docs/RAHYX6G_RESULTS.md`.

**Seeds / configuration recorded with the results**
* `results/rahyx6g/config.json` - seeds 0-9, 16 messages/run, 2.5 s interval, policies, per-scenario link parameters.
* `results/rahyx6g_wireless/config_used.json`, `run_info.json` - wireless variants, seeds, versions.
* Wireless variants are defined in `configs/rahyx6g_wireless.json`.
* Stego payload encryption (Fernet) uses a random salt/IV, so payload *bit patterns* are not seeded; network-level
  results do not depend on them (the simulator moves opaque bytes).

**Commands** (run from the project root; use the venv interpreter `python`)
```powershell
# Tests (64)
.\run_tests.ps1
# Network experiments - write to a scratch dir, NOT over the saved results
python scripts\run_rahyx6g_experiments.py --seeds 10 --messages 16 --out scratch\rahyx6g
python scripts\run_twin_control.py            # digital-twin control comparison
python scripts\run_rahyx6g_wireless.py --seeds 10 --messages 16 --out scratch\rahyx6g_wireless
python scripts\analyze_rahyx6g.py             # paired comparisons
python scripts\make_rahyx6g_report.py         # regenerates docs/RAHYX6G_RESULTS.md from results/rahyx6g
```
Omitting `--out` overwrites `results/...`. Scripts `analyze_rahyx6g.py`, `run_twin_control.py`,
`make_rahyx6g_report.py` and `rerun_integrated_energy.py` read/write `results/` directly: run them on a copy of
the project if you need to preserve the saved files. Full 10-seed runs take tens of minutes on a CPU.

**Reproduction check performed 2026-12-04:** see `docs/FINAL_VERIFICATION_REPORT.md` §4.

## Phase 2 (UADCO-6G) experiments
All write to `results/phase2/<name>/` only and refuse to overwrite an existing `raw.csv`. Run from the project root with the venv python.
```powershell
$py = "python"
& $py experiments\phase2\dev_tune_uq.py                      # dev-only tuning (seeds 100-109)
& $py experiments\phase2\dev_tune_control.py
& $py experiments\phase2\run_experiment.py --name e_main --split eval --seeds 30 --configs A B C D D+ U-full U-noUQ U-noConformal U-noTrustLCB U-K1 U-drift --targets 0.99
& $py experiments\phase2\analyze.py results\phase2\e_main --tag analysis_primary --pairs U-full:D U-noUQ:D U-full:U-noUQ U-full:D+
& $py experiments\phase2\analyze.py results\phase2\e_main --tag analysis_ablation --pairs U-full:U-K1 U-full:U-noTrustLCB U-full:U-noConformal U-drift:U-noUQ D:A D+:D
& $py experiments\phase2\run_experiment.py --name e_pareto --split eval --seeds 30 --configs D D+ U-full U-noUQ U-drift --targets 0.9 0.95 0.99 0.999
& $py experiments\phase2\pareto.py results\phase2\e_pareto
& $py experiments\phase2\run_predictor_eval.py
& $py experiments\phase2\run_experiment.py --name e_phy --split eval --seeds 20 --phy --scenarios integrated thz_ris phy_mimo_ris mobility_tracking --configs D D+ U-full U-noUQ U-K1 --procs 2
bash experiments/phase2/run_scal_sens.sh                      # scalability, load, sensitivity
```
Use a new `--name` to repeat a run. Seeds: dev 100-109, evaluation 0-29 (0-19 for scalability/sensitivity/PHY), confirmatory 300-329. Every `config.json` records scenarios, seeds, configs, targets, extra kwargs and the UQ defaults; `PREREGISTERED_PLAN.md` records the hypotheses and the one-seed peeks. Full evaluation: ~10 min (e_main), ~10 min (e_pareto) on 8 processes; PHY runs need <= 2-3 processes (memory).
Interpretation caveats: `docs/PHASE2_RESULTS.md` section 9.
