"""Uncertainty-aware link-loss twin: local-level Kalman filter + online conformal (ACI) upper bounds.

Target per link: the packet-loss rate observed in a 1 s window (windows with < min_obs transmissions are
skipped, as in twin.DigitalTwin). The twin forecasts the window `horizon_windows` ahead.

* Point predictor: scalar local-level Kalman filter on the windowed loss rate (process variance q per window,
  measurement variance from the binomial sampling noise). Chosen as the conventional baseline predictor.
* Uncertainty: one-sided split-conformal upper bound  ub = x_hat + Q_{1-alpha_t}(recent signed residuals),
  with alpha_t adapted online by Adaptive Conformal Inference (Gibbs & Candes, NeurIPS 2021):
  alpha_{t+1} = alpha_t + gamma * (alpha - err_t),  err_t = 1[y_t > ub_t].
  Guarantee (ACI): long-run miscoverage of the *observed window loss* -> alpha, without exchangeability.
  It is a guarantee on observed windows, not on the simulator's true expected loss.
* Drift warning: >= 3 of the last 10 scored windows exceeded the upper bound (about 7% false-alarm rate if calibrated
  at alpha = 0.1: P(Binomial(10, 0.1) >= 3)).
"""
import math
from collections import defaultdict, deque


class KalmanLoss:
    """Scalar local-level filter. x: loss estimate, P: its variance, q: process variance per window."""

    def __init__(self, x0=0.1, p0=0.05, q=0.002):
        self.x, self.P, self.q = x0, p0, q

    def predict(self, gap=1):
        self.P += self.q * gap

    def update(self, y, n):
        r = (max(y * (1 - y), 0.0) + 0.02) / max(n, 1)
        k = self.P / (self.P + r)
        self.x += k * (y - self.x)
        self.P *= (1 - k)


def _upper_quantile(vals, level):
    """Finite-sample conformal quantile: ceil((n+1)*level)-th smallest, clipped."""
    s = sorted(vals)
    i = min(len(s) - 1, max(0, math.ceil((len(s) + 1) * level) - 1))
    return s[i]


class _LinkState:
    def __init__(self, q, cal_window):
        self.kf = KalmanLoss(q=q)
        self.last_k = None            # last window index folded into the filter
        self.processed = None         # last closed window scored
        self.snaps = deque(maxlen=64)  # (k, x, P) after folding window k
        self.res = deque(maxlen=cal_window)   # signed residuals y - x_hat
        self.errs = deque(maxlen=30)
        self.alpha_t = None
        self.n_scored = 0


class UncertainTwin:
    def __init__(self, window_s=1.0, horizon_s=3.0, min_obs=3, alpha=0.1, gamma=0.02, q=0.002,
                 cal_window=60, min_cal=8, fallback_width=0.10, conformal=True, score="abs"):
        self.window_s, self.min_obs, self.alpha, self.gamma, self.q = window_s, min_obs, alpha, gamma, q
        self.H = max(0, int(round(horizon_s / window_s)))
        self.cal_window, self.min_cal, self.w0, self.conformal = cal_window, min_cal, fallback_width, conformal
        self.score = score   # "abs": residual y - x_hat (bounds the observed window loss); "stud": studentised, bounds the loss *probability*
        self.win = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        self.st = {}

    # ---------------- observation ----------------
    def observe(self, link, success, t):
        w = self.win[link][int(t // self.window_s)]
        w[0] += 1
        w[1] += 0 if success else 1

    def _state(self, link):
        s = self.st.get(link)
        if s is None:
            s = self.st[link] = _LinkState(self.q, self.cal_window)
            s.alpha_t = self.alpha
        return s

    def _snap_before(self, s, k):
        best = None
        for sk, x, P in s.snaps:
            if sk <= k:
                best = (sk, x, P)
        return best

    def _roll(self, link, t):
        """Fold all windows that closed before t into the filter and score the forecasts made for them."""
        cur = int(t // self.window_s)
        s = self._state(link)
        ks = sorted(k for k in self.win[link] if k < cur and (s.processed is None or k > s.processed))
        for k in ks:
            n, f = self.win[link][k]
            s.processed = k
            if n < self.min_obs:
                continue
            y = f / n
            snap = self._snap_before(s, k - self.H)
            if snap is not None:                       # forecast for window k issued from data <= k-H
                sk, x, P = snap
                xhat = x
                Ppred = P + self.q * (k - sk)
                sd = math.sqrt(max(Ppred, 1e-12))
                noise = math.sqrt((max(y * (1 - y), 0.0) + 0.02) / n)
                ub = xhat + (self._margin(s) * sd if self.score == "stud" else self._margin(s))
                s.errs.append(1.0 if y > ub else 0.0)
                if self.conformal:
                    s.alpha_t = min(0.5, max(0.005, s.alpha_t + self.gamma * (self.alpha - s.errs[-1])))
                s.res.append((y - xhat) / math.sqrt(Ppred + noise ** 2) if self.score == "stud" else y - xhat)
                s.n_scored += 1
            if s.last_k is not None:
                s.kf.predict(k - s.last_k)
            s.kf.update(y, n)
            s.last_k = k
            s.snaps.append((k, s.kf.x, s.kf.P))

    def _margin(self, s):
        if not self.conformal:
            return 0.0
        if len(s.res) < self.min_cal:
            return self.w0 / 0.1 if self.score == "stud" else self.w0   # stud: fallback z=w0/0.1 (0.5 sd for w0=0.05)
        return max(0.0, _upper_quantile(s.res, 1.0 - s.alpha_t))

    # ---------------- query ----------------
    def predict(self, link, t):
        """dict(point, ub, sigma, alpha_t, n_cal, drift, coverage) or None if the link was never observed."""
        if link not in self.win:
            return None
        self._roll(link, t)
        s = self._state(link)
        if s.last_k is None and not self._has_current(link, t):
            return None
        x, P = s.kf.x, s.kf.P
        cur = int(t // self.window_s)
        if s.last_k is not None:
            P += self.q * max(0, cur - s.last_k)
        n, f = self.win[link].get(cur, (0, 0))
        if n >= 2:                                      # fold the partial current window (reactivity)
            y = f / n
            r = (max(y * (1 - y), 0.0) + 0.02) / n
            kgain = P / (P + r)
            x, P = x + kgain * (y - x), P * (1 - kgain)
        P += self.q * self.H
        point = min(1.0, max(0.0, x))
        mg = self._margin(s)
        ub = min(1.0, max(point, point + (mg * math.sqrt(max(P, 0.0)) if self.score == "stud" else mg)))
        cov = 1.0 - (sum(s.errs) / len(s.errs)) if s.errs else None
        recent = list(s.errs)[-10:]       # burst test: >=3 of the last 10 windows above the bound (P~7% if calibrated)
        drift = bool(len(recent) >= 10 and sum(recent) >= 3)
        return {"point": point, "ub": ub, "sigma": math.sqrt(max(P, 0.0)), "alpha_t": s.alpha_t,
                "n_cal": len(s.res), "drift": drift, "coverage": cov}

    def _has_current(self, link, t):
        n, _ = self.win[link].get(int(t // self.window_s), (0, 0))
        return n >= 2

    def snapshot(self, t):
        return {f"{u}->{v}": self.predict((u, v), t) for (u, v) in list(self.win)}


class UQLinkView:
    """LinkEstimator-compatible: observations feed the ACK estimator and the uncertainty twin;
    success() stays the reactive ACK estimate (the orchestrator reads the twin explicitly)."""

    def __init__(self, estimator, utwin):
        self.est, self.utwin = estimator, utwin

    def observe(self, link, success, t):
        self.est.observe(link, success, t)
        self.utwin.observe(link, success, t)

    def success(self, link, t):
        return self.est.success(link, t)
