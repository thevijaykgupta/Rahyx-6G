#!/bin/bash
# Experiments 8 (scalability/load) and 10 (sensitivity). Writes results/phase2/e_scal_* and e_sens_*.
PY=backend/venv/Scripts/python.exe
S="grey_hole sudden_degradation congested"
for n in 25 36 64; do
  $PY experiments/phase2/run_experiment.py --name e_scal_n$n --split eval --seeds 20 --scenarios $S --configs D D+ U-noUQ U-full --kw "{\"n_nodes\": $n}" --procs 5
done
$PY experiments/phase2/run_experiment.py --name e_load_i1.0 --split eval --seeds 20 --scenarios $S --configs D D+ U-noUQ U-full --kw '{"interval_s": 1.0}' --procs 5
$PY experiments/phase2/run_experiment.py --name e_sens_base --split eval --seeds 20 --scenarios $S --configs D U-noUQ U-full --procs 5
for a in 0.05 0.2; do
  $PY experiments/phase2/run_experiment.py --name e_sens_alpha$a --split eval --seeds 20 --scenarios $S --configs U-full --kw "{\"uq\": {\"alpha\": $a}}" --procs 5
done
for w in 1.0 4.0; do
  $PY experiments/phase2/run_experiment.py --name e_sens_window$w --split eval --seeds 20 --scenarios $S --configs U-full --kw "{\"uq\": {\"window_s\": $w}}" --procs 5
done
for s in 0.1 0.2; do
  $PY experiments/phase2/run_experiment.py --name e_sens_errsigma$s --split eval --seeds 20 --scenarios $S --configs U-full --kw "{\"err_sigma\": $s}" --procs 5
done
for b in -0.1 0.1; do
  $PY experiments/phase2/run_experiment.py --name e_sens_errbias$b --split eval --seeds 20 --scenarios $S --configs U-full --kw "{\"err_bias\": $b}" --procs 5
done
