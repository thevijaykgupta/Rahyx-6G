"""Scenario definitions and the per-run driver (one policy, one seed, a series of messages)."""
import copy
import math

import networkx as nx

from modules.rahyx6g.controller import make_policy
from modules.rahyx6g.sim import build_topology
from modules.rahyx6g.transport import Transfer
from modules.rahyx6g.trust import LinkEstimator, TrustModel
from modules.rahyx6g.twin import DigitalTwin, TwinLinkView

GOOD = dict(loss_good=0.005, loss_bad=0.05, ber_good=1e-7, ber_bad=1e-5)
POOR = dict(loss_good=0.04, loss_bad=0.45, ber_good=2e-6, ber_bad=1e-4, mean_good_s=4.0, mean_bad_s=1.5)

SCENARIOS = {
    "good_low":        {"link": GOOD},
    "poor_low":        {"link": POOR},
    "congested":       {"link": GOOD, "background": {"rate_pps": 200, "flows": 4}},
    "poor_congested":  {"link": POOR, "background": {"rate_pps": 200, "flows": 4}},
    "malicious_relay": {"link": GOOD, "malicious": {"count": 2, "drop_prob": 0.9, "start_s": 5.0},
                        "unreliable": {"count": 1}},
    "node_failure":    {"link": GOOD, "failure": {"at_s": 20.0}},
    "changing_quality": {"link": GOOD, "ramp": {"t0": 12.0, "t1": 30.0, "factor": 40.0}},
    "competing_flows": {"link": GOOD, "background": {"rate_pps": 120, "flows": 8}},
}


def _baseline_route(net, src, dst):
    return nx.shortest_path(net.g, src, dst)


def setup(name, seed, topology="grid", n_nodes=16):
    cfg = SCENARIOS[name]
    net, src, dst = build_topology(topology, n_nodes, seed=seed, link_kw=dict(cfg["link"]))
    base = _baseline_route(net, src, dst)
    relays = base[1:-1]
    truth = {"malicious": [], "unreliable": [], "failed": [], "attack_start": None, "failure_at": None,
             "ramped_links": [], "baseline_route": base}
    if "malicious" in cfg:
        m = cfg["malicious"]
        for node in relays[1:1 + m["count"]]:
            n = net.nodes[node]
            n.role, n.drop_prob, n.attack_start = "malicious", m["drop_prob"], m["start_s"]
            truth["malicious"].append(node)
        truth["attack_start"] = m["start_s"]
    if "unreliable" in cfg:
        cands = [x for x in net.nodes if x not in base and x not in (src, dst)]
        for node in cands[:cfg["unreliable"]["count"]]:
            net.nodes[node].role = "unreliable"
            for v in net.neighbours(node):
                net.links[(node, v)].loss = {"good": 0.15, "bad": 0.6}
            net.nodes[node].down = [(15.0, 18.0), (30.0, 32.0)]
            truth["unreliable"].append(node)
    if "failure" in cfg:
        node = relays[len(relays) // 2]
        net.nodes[node].down = [(cfg["failure"]["at_s"], math.inf)]
        truth["failed"].append(node)
        truth["failure_at"] = cfg["failure"]["at_s"]
    if "ramp" in cfg:
        r = cfg["ramp"]
        for u, v in zip(base[1:-2], base[2:-1]):
            for link in ((u, v), (v, u)):
                net.links[link].ramps.append((r["t0"], r["t1"], r["factor"]))
                truth["ramped_links"].append(link)
    if "background" in cfg:
        b = cfg["background"]
        nodes = sorted(net.nodes)
        import random
        rng = random.Random(seed + 7)
        for _ in range(b["flows"]):
            a, z = rng.sample(nodes, 2)
            net.add_background_flow(nx.shortest_path(net.g, a, z), b["rate_pps"])
    return net, src, dst, truth


def run(name, policy_name, seed, payloads, interval_s=2.5, start_s=1.0, policy_kw=None):
    """payloads: list of bytes (one per message). Returns dict with per-message results and logs."""
    net, src, dst, truth = setup(name, seed)
    trust, est = TrustModel(), LinkEstimator()
    # D+: twin with 3 s trend prediction; Dtw: same twin estimator with horizon 0 (state-aware,
    # no forecasting) -- the control that isolates prediction from the windowed estimator
    twin = DigitalTwin() if policy_name == "D+" else DigitalTwin(horizon_s=0.0) if policy_name == "Dtw" else None
    links = TwinLinkView(est, twin) if twin else est
    log, transfers = [], []
    policy = make_policy(policy_name, links, trust, log, **(policy_kw or {}))

    def launch(i, t):
        tr = Transfer(net, src, dst, payloads[i], policy, trust, links, log, t, i)
        transfers.append(tr)
        tr.start()

    for i in range(len(payloads)):
        t = start_s + i * interval_s
        net.events.schedule(t, launch, i, t)
    end = start_s + len(payloads) * interval_s + policy.deadline_s + 5
    # update BER estimate as messages complete (end of their deadline)
    for i in range(len(payloads)):
        t = start_s + i * interval_s + policy.deadline_s
        net.events.schedule(t, lambda i=i: i < len(transfers) and policy.update_ber(
            transfers[i].stats, transfers[i].decision["packet_size"]))
    net.events.run(until=end)

    msgs = [tr.result() for tr in transfers]
    return {"scenario": name, "policy": policy_name, "seed": seed, "messages": msgs, "log": log,
            "truth": truth, "detection": detection_metrics(trust, net, truth, end),
            "recovery_time_s": recovery_time(msgs, truth, start_s, interval_s),
            "twin": twin, "net": net, "trust": trust, "links_est": est}


def detection_metrics(trust, net, truth, t_end):
    mal = set(truth["malicious"])
    flagged = {n for n in net.nodes if trust.flagged(n, t_end)} | set(trust.flag_time)
    observed = {n for n in net.nodes if trust.evidence(n, t_end) > 0 or n in trust.flag_time}
    tp, fp = len(flagged & mal), len(flagged - mal)
    fn = len(mal - flagged)
    benign_obs = len(observed - mal)
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if mal else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else (0.0 if mal else None)
    delays = [trust.flag_time[n] - truth["attack_start"] for n in mal if n in trust.flag_time]
    return {"tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec, "f1": f1,
            "fpr": fp / benign_obs if benign_obs else 0.0,
            "unreliable_flagged": len(flagged & set(truth["unreliable"])),
            "detection_delay_s": sum(delays) / len(delays) if delays else None}


def recovery_time(msgs, truth, start_s, interval_s):
    t_fail = truth["failure_at"]
    if t_fail is None:
        return None
    for m in msgs:
        t_start = start_s + m["msg_id"] * interval_s
        if t_start + (m["latency_s"] or 0) > t_fail and m["delivered"] and t_start >= t_fail - interval_s:
            return t_start + m["latency_s"] - t_fail
    return None


def scenario_copy():
    return copy.deepcopy(SCENARIOS)
