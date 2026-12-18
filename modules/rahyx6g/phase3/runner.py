"""Phase 3 experiment driver. Mirrors uadco.runner.run_one (Phase 2 code untouched) with
  * Transfer3 event counters and corrected metrics with explicit denominators,
  * wall-clock decision time for EVERY policy (wrapper around policy.decide; simulated time is never mixed with it),
  * held-out scenarios and extra configurations (U-noUQ variants, nowcast oracles),
  * optional UQ/decision diagnostics (diag=True).
Same seeds give the same channel trajectories for all policies (common random numbers), as in Phase 2."""
import math
import random
import statistics as st
import time
from collections import Counter

from modules.rahyx6g import scenario as sc
from modules.rahyx6g.controller import Policy
from modules.rahyx6g.phase3.instrument import Transfer3, corrected_metrics
from modules.rahyx6g.trust import LinkEstimator, TrustModel
from modules.rahyx6g.uadco import runner as R
from modules.rahyx6g.uadco.orchestrator import UADCOPolicy

POOR = sc.POOR
HELD_OUT = {   # never run before Phase 3 validation (declared in docs/PHASE3_EXPERIMENT_METHODOLOGY.md)
    "poor_mid": {"link": dict(loss_good=0.02, loss_bad=0.25, ber_good=1e-6, ber_bad=5e-5, mean_good_s=6.0, mean_bad_s=1.2)},
    "grey_hole_poor": {"link": POOR, "malicious": {"count": 1, "drop_prob": 0.3, "start_s": 5.0}},
    "malicious_congested": {"link": sc.GOOD, "background": {"rate_pps": 200, "flows": 4},
                            "malicious": {"count": 1, "drop_prob": 0.9, "start_s": 5.0}},
}
EVAL8 = R.EVAL_SCENARIOS
DEV3 = R.DEV_SCENARIOS
EXTRA_CONFIGS = {
    "U-noUQ-meanTrust": {"kind": "uadco", "use_uq": False, "use_trust_lcb": False},   # joint K=3 routes, trust posterior mean
    "U-noUQ-K1": {"kind": "uadco", "use_uq": False, "k_routes": 1},                     # trust LCB, sequential route->option
    "U-noUQ-K2": {"kind": "uadco", "use_uq": False, "k_routes": 2},
    "U-noUQ-K5": {"kind": "uadco", "use_uq": False, "k_routes": 5},
    "U-noUQ-q05": {"kind": "uadco", "use_uq": False, "trust_q": 0.05},
    "U-noUQ-q25": {"kind": "uadco", "use_uq": False, "trust_q": 0.25},
    "D-oracle": {"kind": "oracle", "joint": False},     # policy D fed with the true current link state / true relay behaviour (NOT deployable)
    "J-oracle": {"kind": "oracle", "joint": True},      # K=3 joint selection fed with the same oracle
}


def register():
    R.register_scenarios()
    for k, v in HELD_OUT.items():
        sc.SCENARIOS.setdefault(k, v)
    for k, v in EXTRA_CONFIGS.items():
        R.CONFIGS.setdefault(k, v)


class OracleLinks:
    """Nowcast oracle: success = 1 - loss probability of the link's CURRENT state (no forecast, no congestion knowledge)."""

    def __init__(self, net):
        self.net = net

    def observe(self, link, success, t):
        pass

    def success(self, link, t):
        lk = self.net.links[link]
        lk._advance(t)
        return 1.0 - min(1.0, lk.loss[lk.state] * lk.factor(t))


class OracleTrust:
    def __init__(self, net):
        self.net, self.min_evidence, self.flag_time = net, 0.0, {}

    def _drop(self, node, t):
        n = self.net.nodes[node]
        return n.drop_prob if (n.role == "malicious" and t >= n.attack_start) else 0.0

    def trust(self, node, t):
        return 1.0 - self._drop(node, t)

    def evidence(self, node, t):
        return 1e9

    def flagged(self, node, t):
        return self._drop(node, t) > 0.5

    def observe(self, node, forwarded, t):
        pass


def make3(config, net, trust, est, log, uq, target, deadline, over):
    spec = R.CONFIGS[config]
    if spec["kind"] != "oracle":
        return R.make(config, None, trust, est, log, uq=uq, target=target, deadline=deadline, **over)
    links, otrust = OracleLinks(net), OracleTrust(net)
    if spec["joint"]:
        pol = UADCOPolicy(config, utwin=None, trust_model=otrust, links=links, log=log, target=target, deadline_s=deadline,
                          use_uq=False, use_trust_lcb=False, **R.BASE_KW, **over)
    else:
        pol = Policy(config, routing="trust", adaptive=True, links=links, trust=otrust, log=log, target=target,
                     deadline_s=deadline, **R.BASE_KW)
    return pol, links, otrust


class _Timer:
    def __init__(self, policy):
        self.first_s = self.retx_s = 0.0
        self.n_first = self.n_retx = 0
        orig = policy.decide

        def timed(transfer, t, retransmit=False, missing=None):
            t0 = time.perf_counter()
            d = orig(transfer, t, retransmit=retransmit, missing=missing)
            dt = time.perf_counter() - t0
            if retransmit:
                self.retx_s += dt; self.n_retx += 1
            else:
                self.first_s += dt; self.n_first += 1
            return d
        policy.decide = timed


def _wrap_utwin_probe(utwin, probe):
    orig = utwin.predict

    def predict(link, t):
        p = orig(link, t)
        probe["calls"] += 1
        if p is None:
            probe["none"] += 1
        elif p["n_cal"] < utwin.min_cal:
            probe["fallback"] += 1
        else:
            probe["calibrated"] += 1
        return p
    utwin.predict = predict


def run_one3(scenario, config, seed, n_messages=16, payload_bytes=9600, interval_s=2.5, start_s=1.0, target=0.99,
             deadline=6.0, uq=None, n_nodes=16, diag=False, **over):
    register()
    net, src, dst, truth = sc.setup(scenario, seed, n_nodes=n_nodes)
    trust, est, log = TrustModel(), LinkEstimator(), []
    policy, links, twin = make3(config, net, trust, est, log, uq, target, deadline, over)
    timer = _Timer(policy)
    probe = Counter()
    if diag and hasattr(twin, "min_cal"):
        _wrap_utwin_probe(twin, probe)
    rng = random.Random(seed)
    payloads = [rng.randbytes(payload_bytes) for _ in range(n_messages)]
    transfers = []

    def launch(i, t):
        tr = Transfer3(net, src, dst, payloads[i], policy, trust if not hasattr(twin, "net") else twin, links, log, t, i)
        transfers.append(tr)
        tr.start()

    for i in range(n_messages):
        net.events.schedule(start_s + i * interval_s, launch, i, start_s + i * interval_s)
    end = start_s + n_messages * interval_s + policy.deadline_s + 5
    for i in range(n_messages):
        net.events.schedule(start_s + i * interval_s + policy.deadline_s,
                            lambda i=i: i < len(transfers) and policy.update_ber(
                                transfers[i].stats, transfers[i].decision["packet_size"]))
    net.events.run(until=end)
    msgs = [tr.result() for tr in transfers]
    out = R.summarise(scenario, config, seed, msgs, truth, trust, net, end, 0.0, policy, log, target)
    out.pop("loss_rate", None)                 # invalid Phase-2 definition; replaced by corrected metrics below
    out.pop("decide_ms", None)                 # replaced by wrapper-based timing for all policies
    out.pop("sim_wall_s", None)
    cm = corrected_metrics(msgs)
    out.update(cm)
    n = len(msgs)
    dl = [m for m in msgs if m["delivered"]]
    out["energy_j_per_offered_msg"] = out["energy_j_total"] / n
    out["delivered_msgs"] = len(dl)
    out["decide_calls_first"], out["decide_calls_retx"] = timer.n_first, timer.n_retx
    out["decide_ms_first"] = timer.first_s / timer.n_first * 1000 if timer.n_first else None
    out["decide_ms_retx"] = timer.retx_s / timer.n_retx * 1000 if timer.n_retx else None
    out["decide_ms_all"] = (timer.first_s + timer.retx_s) / max(1, timer.n_first + timer.n_retx) * 1000
    # per-message decision summary (cheap, always on): how often each option class was chosen
    decs = [m["decision"] for m in msgs]
    out["dual_frac"] = sum(1 for d in decs if d.get("dual")) / n
    out["mean_fec_on"] = sum(1 for d in decs if d.get("fec_k")) / n
    out["mean_rounds"] = st.fmean(d.get("max_rounds", 0) for d in decs)
    out["mean_psize"] = st.fmean(d.get("packet_size", 0) for d in decs)
    out["mean_route_hops"] = st.fmean(len(d["route"]) - 1 for d in decs if d.get("route"))
    out["route_changes"] = sum(m["route_changes"] for m in msgs)
    if diag:
        out["_diag"] = {"probe": dict(probe), "decisions": [m["decision"] for m in msgs],
                        "msgs": [{k: m[k] for k in ("msg_id", "delivered", "latency_s", "n_data_packets", "ev_delivered_pkts",
                                                    "rounds", "retransmissions", "malicious_drop", "ev_copies_tx") } for m in msgs]}
        if hasattr(twin, "min_cal"):
            ut, per = twin, []
            for lk in list(ut.win):
                s = ut.st.get(lk)
                wins = ut.win[lk]
                per.append({"link": f"{lk[0]}->{lk[1]}", "tx": sum(v[0] for v in wins.values()),
                            "windows": len(wins), "windows_ge_min_obs": sum(1 for v in wins.values() if v[0] >= ut.min_obs),
                            "scored": s.n_scored if s else 0, "n_cal": len(s.res) if s else 0})
            out["_diag"]["links"] = per
            out["_diag"]["n_links_total"] = len(net.links)
    return out
