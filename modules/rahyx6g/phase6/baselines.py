"""Phase 6 external-metric baselines (new file; no existing module is edited).

These are RE-IMPLEMENTATIONS of two classic, published *path metrics* on top of the unchanged RAHYX-6G transport, not ports of
complete protocols:

* ``ETX-ARQ``      route = minimum path ETX; ETX of a link = 1 / delivery probability (De Couto et al., MobiCom 2003 [ETX metric];
                   the reverse-direction term is taken as 1 because ACK loss is not modelled separately in this simulator);
                   fixed transport: 512 B packets, no FEC, 3 ARQ rounds, one path.  No relay trust is used.
* ``ETX-2P-FEC``   same ETX route plus a node-disjoint second ETX route, every packet sent on both, fixed XOR group k = 4,
                   3 ARQ rounds (a static "multipath + fixed FEC" configuration; not an adaptive scheme).

Information given to the baselines equals that given to D (ACK-based decayed link estimate; the same dead-link threshold); they
simply do not use relay trust or adapt redundancy.  Hop-count routing with fixed ARQ is the pre-existing in-house policy ``A``.
"""
import networkx as nx

from modules.rahyx6g import controller as C
from modules.rahyx6g.uadco import runner as R

ETX_FIXED = {"packet_size": 512, "fec_k": 0, "max_rounds": 3, "rs_nsym": 0, "dual": False}
ETX2_FIXED = {"packet_size": 512, "fec_k": 4, "max_rounds": 3, "rs_nsym": 0, "dual": True}


class ETXPolicy(C.Policy):
    def __init__(self, name, fixed, **kw):
        super().__init__(name, routing="shortest", adaptive=False, **kw)
        self.fixed = fixed

    def _graph(self, net, t):
        g = nx.DiGraph()
        for (u, v) in net.links:
            if not net.available((u, v), t):
                continue
            ps = self.link_success(net, (u, v), t)
            if ps < self.dead_link:
                continue
            g.add_edge(u, v, weight=1.0 / max(ps, 1e-3))      # link ETX
        return g

    def route(self, net, src, dst, t):
        path, why = super().route(net, src, dst, t)
        return path, ("min path ETX" if path else why)

    def decide(self, transfer, t, retransmit=False, missing=None):
        net = transfer.net
        route, why = self.route(net, transfer.src, transfer.dst, t)
        d = {"t": round(t, 4), "msg": transfer.msg_id, "policy": self.name, "route": route, "route_reason": why,
             "pace_s": self.pace_s, "deadline_s": self.deadline_s, "retransmit": retransmit, "missing": missing}
        if route is None:
            d.update(transfer.decision or self.fixed); d.update(route=None, flag="no_route")
        else:
            d.update(self.fixed)
            if self.fixed["dual"]:
                r2 = self.second_route(net, route, transfer.src, transfer.dst, t)
                d["route2"] = r2
                if r2 is None:
                    d["dual"] = False
            d["p_route_est"] = round(self.route_success(route, t, net), 4)
        if route != self.last_route:
            d["route_changed"] = self.last_route is not None
            self.last_route = route
        self.log.append(d)
        return d


BASELINES = {"ETX-ARQ": ETX_FIXED, "ETX-2P-FEC": ETX2_FIXED}


def register():
    orig = getattr(R, "_orig_make_policy", None) or R.make_policy
    R._orig_make_policy = orig

    def make_policy(name, links, trust, log, **kw):
        if name in BASELINES:
            kw = {k: v for k, v in kw.items() if k in ("target", "deadline_s")}
            return ETXPolicy(name, BASELINES[name], links=links, trust=trust, log=log, dual_options=(False, True), **kw)
        return orig(name, links, trust, log, **kw)
    R.make_policy = make_policy
    for k in BASELINES:
        R.CONFIGS.setdefault(k, {"kind": "base"})
