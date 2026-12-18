# Fallback-margin diagnosis (U-full, UQ_DEFAULT: window 2 s, min_obs 3, min_cal 8, horizon 3 s)

## baseline traffic: 16 msgs x 9.6 kB at 2.5 s (8 eval scenarios, seeds 400-419)
runs 160
* predict() calls made while building decision graphs (decision-weighted): never-observed link (no twin state) **61.9%**, observed but fallback margin (n_cal < 8) **29.3%**, calibrated margin **8.8%**
* directed links in the network: 48 per run; links ever observed by the twin: 18.9 per run (39.5%); of the observed, fallback at end of run: **46.7%**
* per observed link: transmissions p10/p50/p90 = [ 37. 170. 296.]; windows with >= min_obs tx = [ 2. 10. 16.]; scored (calibration) windows = [ 0.  8. 13.]
* observed-link fallback share by scenario: black_hole 62%, competing_flows 29%, congested 36%, good_low 29%, grey_hole 44%, malicious_relay 54%, poor_congested 57%, sudden_degradation 53%
* fallback links with fewer than 10 usable windows (cannot calibrate by construction): 98.1%
* link uses on the routes actually chosen (end-of-run state, upper bound on maturity): no state 0.0%, fallback 19.4%

## 5x traffic rate: interval 0.5 s (4 scenarios, seeds 400-409)
runs 40
* predict() calls made while building decision graphs (decision-weighted): never-observed link (no twin state) **68.0%**, observed but fallback margin (n_cal < 8) **32.0%**, calibrated margin **0.0%**
* directed links in the network: 48 per run; links ever observed by the twin: 12.9 per run (27.0%); of the observed, fallback at end of run: **100.0%**
* per observed link: transmissions p10/p50/p90 = [135.5 215.  240. ]; windows with >= min_obs tx = [4. 5. 5.]; scored (calibration) windows = [1. 2. 2.]
* observed-link fallback share by scenario: congested 100%, good_low 100%, grey_hole 100%, sudden_degradation 100%
* fallback links with fewer than 10 usable windows (cannot calibrate by construction): 100.0%
* link uses on the routes actually chosen (end-of-run state, upper bound on maturity): no state 0.1%, fallback 99.9%

## 4x duration: 64 messages (4 scenarios, seeds 400-409)
runs 40
* predict() calls made while building decision graphs (decision-weighted): never-observed link (no twin state) **55.3%**, observed but fallback margin (n_cal < 8) **13.3%**, calibrated margin **31.4%**
* directed links in the network: 48 per run; links ever observed by the twin: 21.4 per run (44.5%); of the observed, fallback at end of run: **16.2%**
* per observed link: transmissions p10/p50/p90 = [ 103.3  432.  1032.7]; windows with >= min_obs tx = [ 7. 24. 59.]; scored (calibration) windows = [ 5. 22. 56.]
* observed-link fallback share by scenario: congested 14%, good_low 12%, grey_hole 15%, sudden_degradation 24%
* fallback links with fewer than 10 usable windows (cannot calibrate by construction): 98.6%
* link uses on the routes actually chosen (end-of-run state, upper bound on maturity): no state 0.0%, fallback 1.9%
