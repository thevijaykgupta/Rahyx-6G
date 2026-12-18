"""Observation-based trust (relay behaviour) and link-quality estimation, kept separate.

Observation model (assumption, see docs/RAHYX6G.md): the upstream hop of a relay
learns via link-layer ACK whether the relay *received* a packet, and overhears
(watchdog, probability `p_overhear`) whether the relay *re-transmitted* it.
* received but not re-transmitted  -> misbehaviour evidence for the relay (trust)
* transmitted but not received     -> channel evidence for the link (link quality)
Observations are reported to the source (centralised view, idealised control plane).
Trust is a Beta reputation with exponential forgetting and an optimistic prior
Beta(9, 1) (unobserved relays are assumed to forward with p = 0.9); stale evidence
decays back to the prior, so silence neither builds nor destroys trust.
"""
import math


class TrustModel:
    def __init__(self, half_life_s=30.0, flag_threshold=0.5, min_evidence=5.0, prior_good=9.0, prior_bad=1.0):
        self.a0, self.b0 = prior_good, prior_bad
        self.lam = math.log(2) / half_life_s
        self.flag_threshold, self.min_evidence = flag_threshold, min_evidence
        self.ev = {}          # node -> [good, bad, last_t]
        self.flag_time = {}   # node -> first time flagged

    def _decay(self, node, t):
        g, b, last = self.ev.get(node, [0.0, 0.0, t])
        k = math.exp(-self.lam * max(0.0, t - last))
        return [g * k, b * k, t]

    def observe(self, node, forwarded, t):
        e = self._decay(node, t)
        e[0 if forwarded else 1] += 1.0
        self.ev[node] = e
        if self.flagged(node, t) and node not in self.flag_time:
            self.flag_time[node] = t

    def trust(self, node, t):
        g, b, _ = self._decay(node, t) if node in self.ev else (0.0, 0.0, t)
        return (g + self.a0) / (g + b + self.a0 + self.b0)

    def evidence(self, node, t):
        g, b, _ = self._decay(node, t) if node in self.ev else (0.0, 0.0, t)
        return g + b

    def flagged(self, node, t):
        return self.evidence(node, t) >= self.min_evidence and self.trust(node, t) < self.flag_threshold


class LinkEstimator:
    """Time-decayed per-link delivery estimate (prior `prior`), from link-layer ACKs."""

    def __init__(self, half_life_s=5.0, prior=0.9, prior_weight=2.0):
        self.lam, self.prior, self.w0 = math.log(2) / half_life_s, prior, prior_weight
        self.ev = {}

    def observe(self, link, success, t):
        s, n, last = self.ev.get(link, (0.0, 0.0, t))
        k = math.exp(-self.lam * max(0.0, t - last))
        self.ev[link] = (s * k + (1.0 if success else 0.0), n * k + 1.0, t)

    def success(self, link, t):
        s, n, last = self.ev.get(link, (0.0, 0.0, t))
        k = math.exp(-self.lam * max(0.0, t - last))
        return (s * k + self.prior * self.w0) / (n * k + self.w0)
