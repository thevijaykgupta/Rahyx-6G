"""Predictive digital twin: time-indexed link-state history plus a short-horizon loss predictor.

State: per directed link, per window (default 1 s) the number of observed transmissions
and failures (from link-layer ACK observations). Prediction target: the link's packet
loss probability `horizon_s` seconds ahead. Predictor: least-squares linear trend over
the last `history` windows (with enough samples), clipped to [0, 1]; the persistence
baseline is the decayed estimate from LinkEstimator. Evaluated against the simulator's
ground-truth expected loss (scripts/run_rahyx6g_experiments.py).
"""
import math
from collections import defaultdict


class DigitalTwin:
    def __init__(self, window_s=1.0, history=6, horizon_s=3.0, min_obs=3):
        self.window_s, self.history, self.horizon_s, self.min_obs = window_s, history, horizon_s, min_obs
        self.win = defaultdict(lambda: defaultdict(lambda: [0, 0]))  # link -> window -> [n, fails]

    def observe(self, link, success, t):
        w = self.win[link][int(t // self.window_s)]
        w[0] += 1
        w[1] += 0 if success else 1

    def series(self, link, t):
        cur = int(t // self.window_s)
        pts = [(k, f / n) for k, (n, f) in self.win[link].items()
               if cur - self.history < k <= cur and n >= self.min_obs]
        return sorted(pts)

    def predict_loss(self, link, t, horizon_s=None):
        """Predicted loss probability at t + horizon, or None if there is too little data."""
        pts = self.series(link, t)
        if len(pts) < 2:
            return pts[0][1] if pts else None
        h = (self.horizon_s if horizon_s is None else horizon_s) / self.window_s
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
        x_target = t / self.window_s - 0.5 + h  # window k is centred at k + 0.5
        return min(1.0, max(0.0, my + slope * (x_target - mx)))

    def snapshot(self, t):
        return {f"{u}->{v}": self.predict_loss((u, v), t) for (u, v) in self.win}


class TwinLinkView:
    """LinkEstimator-compatible view whose success() uses the twin's prediction when available."""

    def __init__(self, estimator, twin):
        self.est, self.twin = estimator, twin

    def observe(self, link, success, t):
        self.est.observe(link, success, t)
        self.twin.observe(link, success, t)

    def success(self, link, t):
        p = self.twin.predict_loss(link, t)
        base = self.est.success(link, t)
        return base if p is None else 1.0 - p  # act on the predicted (not the current) link state


def nll(p):
    return -math.log(max(1e-6, p))
