"""Phase-2 experiment driver: runs baselines and UADCO variants on the existing simulator.

Mirrors scenario.run (which is left untouched) so policies can be swapped; same seeds give the same channel
trajectories for every policy (common random numbers, see sim.Link). Extra stress scenarios are registered
here, in the experiment process only (scenario.SCENARIOS is extended via setdefault, never altered).
"""
import random
import statistics as st
import time

from modules.rahyx6g import scenario as sc
from modules.rahyx6g.controller import make_policy
from modules.rahyx6g.trust import LinkEstimator, TrustModel
from modules.rahyx6g.transport import Transfer
from modules.rahyx6g.twin import DigitalTwin, TwinLinkView
from modules.rahyx6g.uadco.orchestrator import UADCOPolicy
from modules.rahyx6g.uadco.uq import UncertainTwin, UQLinkView

GOOD = sc.GOOD
EXTRA_SCENARIOS = {
    "sudden_degradation": {"link": GOOD, "ramp": {"t0": 14.0, "t1": 15.0, "factor": 60.0}},
    "grey_hole": {"link": GOOD, "malicious": {"count": 1, "drop_prob": 0.3, "start_s": 5.0}},
    "black_hole": {"link": GOOD, "malicious": {"count": 1, "drop_prob": 1.0, "start_s": 5.0}},
}
DEV_SCENARIOS = ["poor_low", "changing_quality", "node_failure"]
EVAL_SCENARIOS = ["good_low", "congested", "poor_congested", "malicious_relay", "competing_flows",
                  "sudden_degradation", "grey_hole", "black_hole"]
DEV_SEEDS = list(range(100, 110))
EVAL_SEEDS = list(range(0, 30))
BASE_KW = {"dual_options": (False, True)}
UQ_DEFAULT = {"alpha": 0.1, "gamma": 0.01, "q": 0.01, "cal_window": 30, "min_cal": 8, "fallback_width": 0.05, "window_s": 2.0, "min_obs": 3}

CONFIGS = {   # name -> dict(kind, kwargs)
    "A": {"kind": "base"}, "B": {"kind": "base"}, "C": {"kind": "base"},
    "D": {"kind": "base"}, "D+": {"kind": "base"},
    "U-full": {"kind": "uadco"},
    "U-noUQ": {"kind": "uadco", "use_uq": False},                  # no twin: ACK estimate, trust-LCB, joint routes
    "U-noConformal": {"kind": "uadco", "conformal": False},         # Kalman point forecast, no calibrated margin
    "U-stud": {"kind": "uadco", "score": "stud"},                  # exploratory: studentised margin (bounds loss probability)
    "U-drift": {"kind": "uadco", "ub_mode": "drift"},               # margin only under drift warning
    "U-noTrustLCB": {"kind": "uadco", "use_trust_lcb": False},
    "U-K1": {"kind": "uadco", "k_routes": 1},                       # sequential route -> reliability
}


def register_scenarios():
    for k, v in EXTRA_SCENARIOS.items():
        sc.SCENARIOS.setdefault(k, v)


def make(config, net_seed_unused, trust, est, log, uq=None, target=0.99, deadline=6.0, **over):
    spec = dict(CONFIGS[config])
    kind = spec.pop("kind")
    if kind == "base":
        twin = DigitalTwin() if config == "D+" else None
        links = TwinLinkView(est, twin) if twin else est
        pol = make_policy(config, links, trust, log, target=target, deadline_s=deadline, **BASE_KW)
        return pol, links, twin
    uqp = {**UQ_DEFAULT, **(uq or {})}
    conformal = spec.pop("conformal", True)
    utwin = UncertainTwin(conformal=conformal, score=spec.pop("score", "abs"), **uqp)
    links = UQLinkView(est, utwin)
    spec = {**spec, **over}
    pol = UADCOPolicy(config, utwin=utwin, trust_model=trust, links=links, log=log, target=target,
                      deadline_s=deadline, **BASE_KW, **spec)
    return pol, links, utwin


def run_one(scenario, config, seed, n_messages=16, payload_bytes=9600, interval_s=2.5, start_s=1.0,
            target=0.99, deadline=6.0, uq=None, n_nodes=16, detail=False, **over):
    register_scenarios()
    net, src, dst, truth = sc.setup(scenario, seed, n_nodes=n_nodes)
    trust, est, log = TrustModel(), LinkEstimator(), []
    over.setdefault("err_seed", seed) if CONFIGS[config]["kind"] == "uadco" and (over.get("err_sigma") or over.get("err_bias")) else None
    policy, links, twin = make(config, None, trust, est, log, uq=uq, target=target, deadline=deadline, **over)
    rng = random.Random(seed)
    payloads = [rng.randbytes(payload_bytes) for _ in range(n_messages)]
    transfers = []

    def launch(i, t):
        tr = Transfer(net, src, dst, payloads[i], policy, trust, links, log, t, i)
        transfers.append(tr)
        tr.start()

    for i in range(n_messages):
        net.events.schedule(start_s + i * interval_s, launch, i, start_s + i * interval_s)
    end = start_s + n_messages * interval_s + policy.deadline_s + 5
    for i in range(n_messages):
        net.events.schedule(start_s + i * interval_s + policy.deadline_s,
                            lambda i=i: i < len(transfers) and policy.update_ber(
                                transfers[i].stats, transfers[i].decision["packet_size"]))
    t0 = time.perf_counter()
    net.events.run(until=end)
    wall = time.perf_counter() - t0
    msgs = [tr.result() for tr in transfers]
    out = summarise(scenario, config, seed, msgs, truth, trust, net, end, wall, policy, log, target)
    if detail:
        ut = getattr(policy, "utwin", None)
        out["_detail"] = {"decisions": log[:80], "t_end": end,
                          "twin": ut.snapshot(end) if ut is not None else None,
                          "true_expected_loss": {f"{u}->{v}": l.expected_loss(end) for (u, v), l in net.links.items() if u < v},
                          "trust": {n: round(trust.trust(n, end), 4) for n in net.nodes}}
    return out


def summarise(scenario, config, seed, msgs, truth, trust, net, end, wall, policy, log, target):
    n = len(msgs)
    dl = [m for m in msgs if m["delivered"]]
    energy = sum(m["energy_j"] for m in msgs)
    bits = sum(len(m["data"]) * 8 for m in dl)
    sent = sum(m["packets_sent"] for m in msgs)
    det = sc.detection_metrics(trust, net, truth, end)
    return {
        "scenario": scenario, "config": config, "seed": seed, "target": target, "n_msgs": n,
        "delivery": len(dl) / n,
        "pdr": sum(m["pdr"] for m in msgs) / n,
        "latency_s": st.fmean([m["latency_s"] for m in dl]) if dl else None,
        "throughput_bps": sum(m["goodput_bps"] for m in dl) / n,
        "energy_j_total": energy,
        "energy_j_per_delivered_msg": energy / len(dl) if dl else None,
        "energy_j_per_delivered_bit": energy / bits if bits else None,
        "retx": sum(m["retransmissions"] for m in msgs),
        "overhead_ratio": sum(m["overhead_ratio"] for m in msgs) / n,
        "feedback_bytes": sum(m["feedback_bytes"] for m in msgs),
        "malicious_exposure": sum(m["malicious_drop"] for m in msgs) / max(1, sent),
        "loss_rate": 1 - sum(m["packets_received_ok"] for m in msgs) / max(1, sent),
        "mal_flagged_f1": det["f1"], "false_flags": det["fp"],
        "route_changes": sum(m["route_changes"] for m in msgs),
        "n_decisions": len(log), "decide_ms": (policy.decide_time_s / policy.n_decides * 1000) if getattr(policy, "n_decides", 0) else None,
        "sim_wall_s": wall,
        "infeasible_decisions": sum(1 for d in log if d.get("flag") == "delivery_unlikely"),
    }


def run_phy(variant, config, seed, n_messages=16, payload_bytes=9600, target=0.99, uq=None, **over):
    """PHY-coupled run (configs/rahyx6g_wireless.json variant; PhyLink SNR/blockage/RIS/mobility/interference).
    Policy kwargs come from the variant's policy_kw (e.g. phy_aware), as in wireless.run."""
    from modules.rahyx6g import wireless as W
    cfg = W.load_config()
    v = {**cfg["defaults"], **cfg["variants"][variant]}
    net, src, dst, world, info = W.build(variant, seed, cfg)
    trust, est, log = TrustModel(), LinkEstimator(), []
    pkw = {**v.get("policy_kw", {}), "target": target}
    deadline = pkw.pop("deadline_s", 6.0)
    spec = dict(CONFIGS[config]); kind = spec.pop("kind")
    if kind == "base":
        twin = DigitalTwin() if config == "D+" else None
        links = TwinLinkView(est, twin) if twin else est
        policy = make_policy(config, links, trust, log, deadline_s=deadline, **{**pkw, **BASE_KW})
    else:
        utwin = UncertainTwin(conformal=spec.pop("conformal", True), score=spec.pop("score", "abs"), **{**UQ_DEFAULT, **(uq or {})})
        links = UQLinkView(est, utwin)
        policy = UADCOPolicy(config, utwin=utwin, trust_model=trust, links=links, log=log, deadline_s=deadline,
                             **{**pkw, **BASE_KW}, **{**spec, **over})
    rng = random.Random(seed)
    payloads = [rng.randbytes(payload_bytes) for _ in range(n_messages)]
    interval, transfers = v.get("interval_s", 2.5), []

    def launch(i, t):
        tr = Transfer(net, src, dst, payloads[i], policy, trust, links, log, t, i)
        transfers.append(tr); tr.start()

    for i in range(n_messages):
        net.events.schedule(1.0 + i * interval, launch, i, 1.0 + i * interval)
    end = 1.0 + n_messages * interval + policy.deadline_s + 5
    t0 = time.perf_counter()
    net.events.run(until=end)
    wall = time.perf_counter() - t0
    msgs = [tr.result() for tr in transfers]
    truth = {"malicious": [v["malicious"]] if v.get("malicious") else [], "unreliable": [], "attack_start": 5.0,
             "failure_at": None}
    r = summarise(variant, config, seed, msgs, truth, trust, net, end, wall, policy, log, target)
    r["kind"] = "phy"
    return r
