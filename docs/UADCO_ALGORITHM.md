# UADCO-6G algorithm (provisional name) - formulation, pseudocode, complexity

Implementation: `modules/rahyx6g/uadco/{uq.py, orchestrator.py, runner.py, predictor_eval.py}`. Baselines (policies A-D+) are unchanged.
Status: a *research prototype on a simplified simulator*; claims are limited to the experiments in `results/phase2/`.

## 1. Scope actually implemented
Decision variables: route r (from K cheapest simple paths), packet size s in {256,512,1024} B, XOR-FEC group k in {0,8,4,2},
ARQ rounds R in {1..4}, dual-path flag d (node-disjoint second path), RS parity n_sym (only when enabled by the variant).
Not decided by this controller: beam selection, RIS configuration, slice admission, edge offload, satellite fallback (existing mechanisms
remain; PHY enters only through the SNR-capped link estimate when `phy_aware` is on). See `NOVELTY_GAP_ANALYSIS.md` for why.

## 2. Uncertainty-aware twin
Per directed link l, window loss y_k = failures_k / n_k (windows with n_k >= m skipped; window length w = 2 s after dev tuning, m = 3).
* Point forecast: local-level Kalman filter x_k = x_{k-1} + eta, eta ~ N(0, q); update with measurement y_k, noise
  r_k = (y_k(1-y_k)+0.02)/n_k. Forecast for window k+H (H = 3 s / w windows): x_hat = x, variance P + qH.
* Calibrated upper bound (one-sided split conformal with ACI):
  ub = min(1, x_hat + Q_{1-alpha_t}({y_j - x_hat_j}_{j in last W})),   Q = ceil((n+1)(1-alpha_t))-th order statistic,
  alpha_{t+1} = clip(alpha_t + gamma(alpha - 1[y_t > ub_t]), 0.005, 0.5); with fewer than 8 scored residuals the margin is a fixed w0.
  Guarantee (Gibbs & Candes 2021): long-run average of 1[y_t > ub_t] -> alpha for the **observed window loss**; no guarantee for the
  simulator's true mean loss, for the future packets of a specific message, or for finite samples with horizon-delayed feedback.
* Drift warning: >= 3 of the last 10 scored windows above the bound.
* Dev-tuned (dev scenarios, seeds 100-109): q = 0.01, gamma = 0.01, W = 30 (the grid was nearly flat), w = 2 s, m = 3, w0 = 0.05.
  Fixed a priori: alpha = 0.1, H = 3 s.

## 3. Robust quantities used by the controller
* Link success: s_l = max( min(b_l, d_dead + 0.01),  min(b_l, 1 - ub_l) ), where b_l is the ACK-decayed (and, if phy_aware, SNR-capped)
  estimate and d_dead = 0.15 the existing dead-link threshold (the floor prevents a pessimistic bound from deleting a link the evidence shows alive).
* Relay trust: lower credible bound tau_n = Beta^{-1}_{0.1}(g_n + a0, b_n + b0) of the decayed Beta posterior (prior Beta(9,1)); flagged relays are excluded as in D.
* Route weight: w(u,v) = -ln s_uv - ln tau_v (+ latency term); route delivery p(r) = prod s_l * prod_{relays with evidence} tau_n.

## 4. Optimisation problem (epsilon-constraint, single main approach)
For a message of N bytes and service target (pi, D):
  minimise over (r, s, k, R, d):   E_bytes(r, s, k, R, d)                          (energy / overhead proxy, objective)
  subject to  P_msg(p(r), s, k, R, d) >= pi            (chance constraint on delivery, evaluated with the robust p)
              E_latency(r, s, k, R, d) <= D           (hard latency constraint)
              r in K-best simple paths of the robust graph  (feasibility, includes trust exclusion)
with P_msg = (1 - (1 - p_eff)^R)^{ceil(N/s)}, p_eff = p + (1-p)p^k (XOR parity), unchanged from `controller.Policy`.
Ties: smaller expected latency. If infeasible, the option with maximum P_msg is used and the decision is flagged `delivery_unlikely`.
**Why epsilon-constraint rather than a weighted sum / NSGA-II / RL:** reliability and latency are service requirements (hard constraints),
energy is the quantity being minimised, so no arbitrary weights are needed; the candidate set (K x ~100 options) is enumerated exactly, so a
heuristic search (NSGA-II) adds nothing; RL would need a training/evaluation protocol and has no demonstrated advantage here. The Pareto
frontier is traced by sweeping pi (Experiment 5), not by a scalarisation.
Objectives not folded in: latency (constraint), trust risk (enters through tau and flagging), control overhead (reported, not optimised).

## 5. Pseudocode
```
observe(link, ack, t):  ACK estimator.update ; twin.window[link, floor(t/w)].count(ack)
decide(message, t):
    G <- graph of available links with robust success s_l >= d_dead, relays not flagged, weight -ln s_l - ln tau_v
    P <- first K simple shortest paths in G                                     # K = 3
    best <- none
    for r in P:
        r2 <- node-disjoint second path (if dual allowed);  p, p2 <- robust route success
        for (s,k,R,rs,d) in options:  compute P_msg, E_bytes, E_latency
        o* <- argmin E_bytes over feasible options (P_msg >= pi, E_latency <= D)  else argmax P_msg
        keep (feasibility, cost) lexicographically best across r
    return (r, s, k, R, d); retransmission rounds keep the previous decision (sticky)
```

## 6. Complexity and measured cost
Per decision: K * |options| * O(n) with |options| = 3 sizes * 2 dual * 4 FEC * 4 rounds (= 96), plus K shortest simple paths (Yen) on a
graph with E edges: O(K V (E + V log V)); twin query O(W log W) per link (sorting W <= 30 residuals); Beta quantile per relay.
Measured mean decision time and control overhead are reported in `results/phase2/` (`decide_ms`, `feedback_bytes`) - see the report.
Space: O(links * (W + 64 snapshots)).

## 7. Expected limitations (stated before evaluation)
1. Independence approximation inside P_msg is unchanged, so the chance constraint is approximate even with a calibrated p.
2. The conformal guarantee is on observed window losses, whereas decisions need the loss of the next packets; sampling noise of small windows widens
   the margin and can make the controller over-protective (extra FEC energy).
3. Only links carrying traffic are observed; unobserved links fall back to w0 and the ACK prior.
4. Trust is observation-based with an idealised reporting plane (existing assumption); it does not prevent all attacks (e.g. on-off, collusion are untested).
5. Network-layer experiments use Gilbert-Elliott links; PHY-coupled variants are a smaller secondary study.
