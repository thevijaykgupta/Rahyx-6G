"""Routing policies and the cross-layer adaptive reliability controller.

Policies (all share the same failure knowledge; links whose estimated delivery falls
below `dead_link` are excluded by every policy):
  A  shortest-path (hop count) + fixed reliability
  B  trust-aware routing      + fixed reliability
  C  shortest-path            + adaptive reliability
  D  trust-aware routing      + adaptive reliability           (proposed)
  D+ D with predictive digital-twin link estimates               (proposed + prediction)

Adaptive reliability = constrained optimisation over options
  packet size s in {256, 512, 1024} B, XOR-FEC group k in {0, 8, 4, 2}, ARQ rounds R in {1..4}:
      minimise   E[bytes on air]                     (proxy for energy and overhead)
      subject to P(message delivered) >= target      (default 0.99)
                 E[latency] <= deadline            (target 0.99: a whole image must arrive)
  using the per-packet route success p = prod(link estimates) * prod(relay trust)
  * (1 - ber_est)^(8 * (s + 20)). If no option meets the target, the most reliable
  option is used and the decision is flagged `delivery_unlikely`.
P(message delivered) uses an independence approximation (documented limitation).
"""
import math

import networkx as nx

from modules.rahyx6g.transport import HEADER_BYTES
from modules.rahyx6g.twin import nll

FIXED = {"packet_size": 512, "fec_k": 0, "max_rounds": 3, "rs_nsym": 0, "dual": False}
RS_K = 223
SIZES, FECS, ROUNDS = (256, 512, 1024), (0, 8, 4, 2), (1, 2, 3, 4)


class Policy:
    def __init__(self, name, routing="trust", adaptive=True, links=None, trust=None, target=0.99,
                 deadline_s=6.0, pace_s=0.004, p_overhear=0.95, dead_link=0.15, log=None,
                 phy_aware=False, rs_options=(0,), dual_options=(False,), latency_weight=0.0, ber_target=1e-6,
                 retry_no_route_s=None):
        # wireless extensions (defaults reproduce the original controller exactly)
        self.phy_aware, self.rs_options, self.dual_options = phy_aware, rs_options, dual_options
        self.latency_weight, self.ber_target = latency_weight, ber_target
        self.retry_no_route_s = retry_no_route_s   # None = original behaviour (give up on no route)
        self.name, self.routing, self.adaptive = name, routing, adaptive
        self.links, self.trust, self.target, self.deadline_s = links, trust, target, deadline_s
        self.pace_s, self.p_overhear, self.dead_link = pace_s, p_overhear, dead_link
        self.log = log if log is not None else []
        self.ber_est = 1e-6           # per-bit corruption estimate, updated from delivered stats
        self.last_route = None

    # ---------------- routing ----------------
    def _graph(self, net, t):
        g = nx.DiGraph()
        for (u, v) in net.links:
            if not net.available((u, v), t):
                continue
            ps = self.link_success(net, (u, v), t)
            if ps < self.dead_link:
                continue
            if self.routing == "trust" and self.trust.flagged(v, t):
                continue
            w = 1.0 if self.routing == "shortest" else nll(ps) + nll(self.trust.trust(v, t))
            g.add_edge(u, v, weight=w + self.latency_weight * net.links[(u, v)].prop_s)
        return g

    def link_success(self, net, link, t):
        """Observed (ACK-based) delivery estimate; if phy_aware, capped by the SNR-predicted
        success exp(-gamma_th / mean_SNR) (Rayleigh no-outage probability, conservative for
        Rician links), gamma_th = SNR needed by BPSK at ber_target."""
        est = self.links.success(link, t)
        lk = net.links[link]
        if self.phy_aware and hasattr(lk, "mean_snr_db"):
            snr = lk.mean_snr_db(t, for_control=True)
            if snr == -math.inf:
                return 0.0
            th_db = 10.5 if self.ber_target <= 1e-6 else 9.6
            est = min(est, math.exp(-10 ** ((th_db - snr) / 10)))
        return est

    def second_route(self, net, route, src, dst, t):
        """Node-disjoint alternative for multi-connectivity (None if none exists)."""
        g = self._graph(net, t)
        g.remove_nodes_from([n for n in route[1:-1] if n in g])
        try:
            return nx.shortest_path(g, src, dst, weight="weight")
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None

    def route(self, net, src, dst, t):
        g = self._graph(net, t)
        if src not in g or dst not in g:
            return None, "no_route"
        try:
            path = nx.shortest_path(g, src, dst, weight="weight")
        except nx.NetworkXNoPath:
            return None, "no_route"
        reason = "hop_count" if self.routing == "shortest" else "max prod(link_success*relay_trust)"
        return path, reason

    def route_success(self, route, t, net=None):
        p = 1.0
        for u, v in zip(route, route[1:]):
            p *= self.link_success(net, (u, v), t) if net is not None else self.links.success((u, v), t)
        for relay in route[1:-1]:
            # forwarding probability: trust estimate once there is evidence; an unobserved
            # relay is not assumed to misbehave (the 0.9 prior only shapes routing/detection)
            if self.trust.evidence(relay, t) >= self.trust.min_evidence:
                p *= self.trust.trust(relay, t)
        return p

    @staticmethod
    def route_latency(route, size, net):
        return sum(net.links[(u, v)].prop_s + (size + HEADER_BYTES) * 8 / net.links[(u, v)].bandwidth_bps
                   for u, v in zip(route, route[1:])) if route else 0.0

    # ---------------- reliability ----------------
    @staticmethod
    def p_message(p, n, k, rounds):
        """P(all n data packets recovered within `rounds`), independence approximation."""
        p_eff = p if not k else p + (1 - p) * p ** k        # lost but rebuilt from the group's parity
        return (1 - (1 - p_eff) ** rounds) ** n

    def _p_corrupt_ok(self, s, nsym):
        """P(packet survives bit errors): no RS -> (1-ber)^bits; RS -> every block has <= t byte errors."""
        if not nsym:
            return (1 - self.ber_est) ** (8 * (s + HEADER_BYTES))
        q = 1 - (1 - self.ber_est) ** 8
        t, p = nsym // 2, 1.0
        for blk in range(math.ceil(s / RS_K)):
            nb = min(RS_K, s - blk * RS_K) + nsym
            p *= sum(math.comb(nb, j) * q ** j * (1 - q) ** (nb - j) for j in range(t + 1))
        return p * (1 - self.ber_est) ** (8 * HEADER_BYTES)

    def _options(self, route, payload_len, p_route_nocorrupt, net, route2=None, p2_nocorrupt=0.0):
        hops = len(route) - 1
        for s in SIZES:
            n = math.ceil(payload_len / s)
            for nsym in self.rs_options:
                pc = self._p_corrupt_ok(s, nsym)
                size_tx = s + nsym * math.ceil(s / RS_K) + HEADER_BYTES
                for dual in self.dual_options:
                    if dual and not route2:
                        continue
                    p1 = p_route_nocorrupt * pc
                    p = 1 - (1 - p1) * (1 - p2_nocorrupt * pc) if dual else p1
                    path_hops = hops + (len(route2) - 1 if dual else 0)
                    for k in FECS:
                        per_round = n + (math.ceil(n / k) if k else 0)
                        for r in ROUNDS:
                            succ = self.p_message(p, n, k, r)
                            exp_rounds = 1 + sum((1 - self.p_message(p, n, k, i)) for i in range(1, r))
                            exp_bytes = per_round * size_tx * path_hops * (1 + (exp_rounds - 1) * (1 - p))
                            lat = exp_rounds * (per_round * self.pace_s + 2 * self.route_latency(route, s, net) + 0.05)
                            yield {"packet_size": s, "fec_k": k, "max_rounds": r, "rs_nsym": nsym, "dual": dual,
                                   "p_success": succ, "exp_bytes": exp_bytes, "exp_latency_s": lat}

    def decide(self, transfer, t, retransmit=False, missing=None):
        net = transfer.net
        route, why = self.route(net, transfer.src, transfer.dst, t)
        prev = transfer.decision
        d = {"t": round(t, 4), "msg": transfer.msg_id, "policy": self.name, "route": route,
             "route_reason": why, "pace_s": self.pace_s, "deadline_s": self.deadline_s,
             "retransmit": retransmit, "missing": missing}
        if route is None:
            d.update(prev or FIXED)
            d.update(route=None, flag="no_route")
        elif retransmit and prev:
            d.update({k: prev.get(k, FIXED[k]) for k in FIXED})
            if d.get("dual"):
                d["route2"] = self.second_route(net, route, transfer.src, transfer.dst, t)
        elif not self.adaptive:
            d.update(FIXED)
            d["p_route_est"] = round(self.route_success(route, t, net), 4)
        else:
            p0 = self.route_success(route, t, net)
            route2 = self.second_route(net, route, transfer.src, transfer.dst, t) if True in self.dual_options else None
            p2 = self.route_success(route2, t, net) if route2 else 0.0
            opts = list(self._options(route, len(transfer.data), p0, net, route2, p2))
            ok = [o for o in opts if o["p_success"] >= self.target and o["exp_latency_s"] <= self.deadline_s]
            best = min(ok, key=lambda o: (o["exp_bytes"], o["exp_latency_s"])) if ok else max(opts, key=lambda o: o["p_success"])
            d.update({k: best[k] for k in FIXED})
            d["route2"] = route2 if best["dual"] else None
            d.update({"p_route_est": round(p0, 4), "p_success_est": round(best["p_success"], 4),
                      "exp_bytes": round(best["exp_bytes"]), "flag": None if ok else "delivery_unlikely",
                      "reason": "cheapest option meeting target" if ok else "no option meets target; max reliability"})
        if route != self.last_route:
            d["route_changed"] = self.last_route is not None
            self.last_route = route
        self.log.append(d)
        return d

    def update_ber(self, stats, packet_size):
        arrived = stats["packets_received_ok"] + stats["corrupt_discarded"]
        if arrived:
            frac = stats["corrupt_discarded"] / arrived
            ber = 1 - (1 - min(frac, 0.999)) ** (1 / (8 * (packet_size + HEADER_BYTES)))
            self.ber_est = 0.7 * self.ber_est + 0.3 * max(ber, 1e-7)


def make_policy(name, links, trust, log, **kw):
    spec = {"A": ("shortest", False), "B": ("trust", False), "C": ("shortest", True),
            "D": ("trust", True), "D+": ("trust", True), "Dtw": ("trust", True)}[name]
    return Policy(name, routing=spec[0], adaptive=spec[1], links=links, trust=trust, log=log, **kw)
