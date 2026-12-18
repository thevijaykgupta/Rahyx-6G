"""UADCO policy: chance-constrained, joint (route x reliability) orchestration from calibrated bounds.

Subclasses controller.Policy (baseline untouched). Differences from policy D:
 0. ub_mode="drift": the calibrated margin is applied only while the twin raises its drift warning.
 1. Link success used for routing *and* feasibility is robust: min(ACK estimate, 1 - ub_loss) where ub_loss is the
    conformal upper bound of the uncertainty twin (use_uq=False -> reactive ACK estimate only).
 2. Relay trust enters as a Beta credible *lower* bound (use_trust_lcb) instead of the posterior mean.
 3. Joint decision: for each of the K cheapest simple paths (weights from 1-2) all reliability options
    (packet size, XOR-FEC group, ARQ rounds, dual path) are evaluated and the feasible minimum-energy
    (route, option) pair is chosen (epsilon-constraint: P(delivery) >= target, E[latency] <= deadline;
    objective: expected bytes on air, ties by latency). K=1 reproduces sequential route-then-reliability.
Retransmission rounds keep the original (sticky) behaviour.
"""
import itertools
import math
import time

import networkx as nx
from scipy.stats import beta as _beta

from modules.rahyx6g.controller import FIXED, Policy


class TrustLCB:
    """Read-only trust view returning the q-quantile of the Beta posterior (lower credible bound)."""

    def __init__(self, tm, q=0.1):
        self.tm, self.q, self._cache = tm, q, {}
        self.min_evidence = tm.min_evidence

    def trust(self, node, t):
        g, b, _ = self.tm._decay(node, t) if node in self.tm.ev else (0.0, 0.0, t)
        key = (round(g, 3), round(b, 3))
        v = self._cache.get(key)
        if v is None:
            v = float(_beta.ppf(self.q, g + self.tm.a0, b + self.tm.b0))
            if len(self._cache) > 4096:
                self._cache.clear()
            self._cache[key] = v
        return v

    def evidence(self, node, t):
        return self.tm.evidence(node, t)

    def flagged(self, node, t):
        return self.tm.flagged(node, t)

    @property
    def flag_time(self):
        return self.tm.flag_time


class UADCOPolicy(Policy):
    def __init__(self, name, utwin=None, trust_model=None, use_uq=True, use_trust_lcb=True, k_routes=3,
                 trust_q=0.1, ub_mode="always", err_bias=0.0, err_sigma=0.0, err_seed=0, **kw):
        view = TrustLCB(trust_model, trust_q) if (use_trust_lcb and trust_model is not None) else kw.get("trust", trust_model)
        kw["trust"] = view
        super().__init__(name, routing="trust", adaptive=True, **kw)
        self.utwin, self.use_uq, self.k_routes, self.ub_mode = utwin, use_uq, k_routes, ub_mode
        self.decide_time_s, self.n_decides = 0.0, 0
        self.err_bias, self.err_sigma = err_bias, err_sigma        # sensitivity experiment: corrupt the twin output
        self._err_rng = __import__("random").Random(err_seed)

    # robust link success
    def link_success(self, net, link, t):
        """Robust success. The pessimistic bound may lower a link's weight/feasibility but must not by itself push
        a link the evidence says is alive below the dead-link exclusion threshold (found in a PHY pilot: otherwise
        thz_ris collapsed to 25% delivery because every route looked 'dead')."""
        base = super().link_success(net, link, t)
        floor = min(base, self.dead_link + 0.01)
        return max(floor, self._robust(base, link, t))

    def _robust(self, base, link, t):
        if self.use_uq and self.utwin is not None:
            p = self.utwin.predict(link, t)
            if p is not None:
                if self.ub_mode == "drift" and not p["drift"]:
                    return min(base, 1.0 - p["point"]) if p["point"] > 1.0 - base else base   # point forecast only
                ub = p["ub"]
                if self.err_bias or self.err_sigma:
                    ub = min(1.0, max(0.0, ub + self.err_bias + self._err_rng.gauss(0.0, self.err_sigma)))
                return min(base, 1.0 - ub)
        return base

    def _candidate_routes(self, net, src, dst, t):
        g = self._graph(net, t)
        if src not in g or dst not in g:
            return []
        try:
            return list(itertools.islice(nx.shortest_simple_paths(g, src, dst, weight="weight"), self.k_routes))
        except nx.NetworkXNoPath:
            return []

    def decide(self, transfer, t, retransmit=False, missing=None):
        if retransmit:
            return super().decide(transfer, t, retransmit, missing)
        t0 = time.perf_counter()
        net = transfer.net
        cands = self._candidate_routes(net, transfer.src, transfer.dst, t)
        if not cands:
            return super().decide(transfer, t, retransmit, missing)
        best = None
        for route in cands:
            p0 = self.route_success(route, t, net)
            route2 = self.second_route(net, route, transfer.src, transfer.dst, t) if True in self.dual_options else None
            p2 = self.route_success(route2, t, net) if route2 else 0.0
            opts = list(self._options(route, len(transfer.data), p0, net, route2, p2))
            ok = [o for o in opts if o["p_success"] >= self.target and o["exp_latency_s"] <= self.deadline_s]
            if ok:
                o = min(ok, key=lambda x: (x["exp_bytes"], x["exp_latency_s"]))
                key = (0, o["exp_bytes"], o["exp_latency_s"])
            else:
                o = max(opts, key=lambda x: x["p_success"])
                key = (1, -o["p_success"], o["exp_bytes"])
            if best is None or key < best[0]:
                best = (key, route, route2, o, p0, bool(ok))
        _, route, route2, o, p0, feasible = best
        prev = self.last_route
        d = {"t": round(t, 4), "msg": transfer.msg_id, "policy": self.name, "route": route,
             "route_reason": f"joint argmin over {len(cands)} routes x options (eps-constraint)",
             "pace_s": self.pace_s, "deadline_s": self.deadline_s, "retransmit": False, "missing": None}
        d.update({k: o[k] for k in FIXED})
        d["route2"] = route2 if o["dual"] else None
        d.update({"p_route_est": round(p0, 4), "p_success_est": round(o["p_success"], 4),
                  "exp_bytes": round(o["exp_bytes"]), "flag": None if feasible else "delivery_unlikely",
                  "n_candidate_routes": len(cands)})
        if route != prev:
            d["route_changed"] = prev is not None
            self.last_route = route
        self.log.append(d)
        self.decide_time_s += time.perf_counter() - t0
        self.n_decides += 1
        return d
