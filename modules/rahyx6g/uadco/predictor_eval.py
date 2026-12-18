"""Experiment 2: predictors of link loss, 3 s ahead, evaluated on the traffic-carrying links of a policy-D run.

Predictors: persistence (ACK-decayed loss, LinkEstimator), trend (existing twin.DigitalTwin, horizon 3 s),
Kalman (point), Kalman + ACI conformal upper bound (UADCO), Kalman + Gaussian upper bound (mean + z*sigma).
Targets: (a) observed 1 s window loss at t+3 (the quantity the conformal guarantee refers to),
(b) the simulator's expected loss at t+3 (ground truth, evaluation only).
"""
import random
import statistics as st

from modules.rahyx6g import scenario as sc
from modules.rahyx6g.controller import make_policy
from modules.rahyx6g.trust import LinkEstimator, TrustModel
from modules.rahyx6g.transport import Transfer
from modules.rahyx6g.twin import DigitalTwin
from modules.rahyx6g.uadco.runner import BASE_KW, UQ_DEFAULT, register_scenarios
from modules.rahyx6g.uadco.uq import UncertainTwin

Z90 = 1.2816  # one-sided 90% Gaussian quantile


class _Multi:
    def __init__(self, est, trend, uq, kal):
        self.est, self.trend, self.uq, self.kal = est, trend, uq, kal

    def observe(self, link, ok, t):
        self.est.observe(link, ok, t); self.trend.observe(link, ok, t); self.uq.observe(link, ok, t); self.kal.observe(link, ok, t)

    def success(self, link, t):
        return self.est.success(link, t)


def collect(scenario, seed, uq_params=None, horizon_s=3.0, n_messages=16, payload_bytes=9600):
    register_scenarios()
    net, src, dst, truth = sc.setup(scenario, seed)
    trust, est, log = TrustModel(), LinkEstimator(), []
    p = {**UQ_DEFAULT, **(uq_params or {})}
    trend = DigitalTwin(horizon_s=horizon_s)
    uq = UncertainTwin(horizon_s=horizon_s, conformal=True, **p)
    kal = UncertainTwin(horizon_s=horizon_s, conformal=False, **p)
    view = _Multi(est, trend, uq, kal)
    pol = make_policy("D", view, trust, log, **BASE_KW)
    rng = random.Random(seed)
    payloads = [rng.randbytes(payload_bytes) for _ in range(n_messages)]
    transfers, rec = [], []

    def launch(i, t):
        tr = Transfer(net, src, dst, payloads[i], pol, trust, view, log, t, i)
        transfers.append(tr); tr.start()

    def probe(t):
        for link in list(uq.win):
            a = uq.predict(link, t); b = kal.predict(link, t)
            if a is None or b is None:
                continue
            fresh = any(uq.win[link].get(int(t // uq.window_s) - j, (0, 0))[0] >= uq.min_obs for j in range(3))
            tp = trend.predict_loss(link, t)
            rec.append({"t": t, "link": link, "persist": 1.0 - est.success(link, t), "trend": tp,
                        "kalman": b["point"], "kalman_gauss_ub": min(1.0, b["point"] + Z90 * b["sigma"]),
                        "aci_ub": a["ub"], "drift": a["drift"], "fresh": fresh,
                        "true_mean": net.links[link].expected_loss(t + horizon_s)})

    for i in range(n_messages):
        net.events.schedule(1.0 + i * 2.5, launch, i, 1.0 + i * 2.5)
    end = 1.0 + n_messages * 2.5 + 11
    for k in range(6, int(end)):
        net.events.schedule(float(k), probe, float(k))
    net.events.run(until=end)
    for r in rec:  # observed window loss at t+horizon
        k = int((r["t"] + horizon_s) // uq.window_s)
        n, f = uq.win[r["link"]].get(k, (0, 0))
        r["y_obs"] = f / n if n >= uq.min_obs else None
    return rec


def score(rec, alpha=0.1):
    """Only forecasts for links with traffic in the last 3 windows are scored (stale links have no evidence)."""
    rec = [r for r in rec if r["fresh"]]
    out = {}
    pts = {"persist": "persist", "trend": "trend", "kalman": "kalman", "kalman+ACI(point)": "kalman"}
    obs = [r for r in rec if r["y_obs"] is not None]
    for name, key in (("persistence", "persist"), ("trend (existing twin)", "trend"), ("kalman", "kalman")):
        rs = [r for r in rec if r[key] is not None]
        ro = [r for r in obs if r[key] is not None]
        out[name] = {"n": len(rs), "mae_true": st.fmean(abs(r[key] - r["true_mean"]) for r in rs) if rs else None,
                     "mae_obs": st.fmean(abs(r[key] - r["y_obs"]) for r in ro) if ro else None}
    for name, key in (("kalman+ACI upper bound", "aci_ub"), ("kalman+Gaussian upper bound", "kalman_gauss_ub")):
        cov_o = [r["y_obs"] <= r[key] for r in obs]
        cov_t = [r["true_mean"] <= r[key] for r in rec]
        wid = [r[key] - r["kalman"] for r in rec]
        out[name] = {"n": len(rec), "coverage_obs": st.fmean(cov_o) if cov_o else None,
                     "coverage_true_mean": st.fmean(cov_t), "mean_width": st.fmean(wid),
                     "calibration_error": abs(st.fmean(cov_o) - (1 - alpha)) if cov_o else None,
                     "drift_flag_rate": st.fmean(1.0 if r["drift"] else 0.0 for r in rec) if key == "aci_ub" else None}
    return out
