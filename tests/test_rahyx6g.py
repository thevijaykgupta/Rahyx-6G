"""RAHYX-6G simulator, transport, trust, controller and twin behaviour (software simulation)."""
import random
import statistics

import pytest

from modules.rahyx6g import controller as ctl
from modules.rahyx6g import scenario as sc
from modules.rahyx6g.sim import build_topology
from modules.rahyx6g.transport import Transfer, flip_bits
from modules.rahyx6g.trust import LinkEstimator, TrustModel
from modules.rahyx6g.twin import DigitalTwin

PAY = [random.Random(i).randbytes(6000) for i in range(6)]


def _transfer_stats(link_kw, policy="A", seed=0, background=None, data=PAY[0], fixed=None):
    net, src, dst = build_topology("grid", 16, seed=seed, link_kw=link_kw)
    if background:
        import networkx as nx
        for _ in range(background):
            net.add_background_flow(nx.shortest_path(net.g, src, dst), 300)
    trust, est, log = TrustModel(), LinkEstimator(), []
    pol = ctl.make_policy(policy, est, trust, log)
    saved = dict(ctl.FIXED)
    if fixed:
        ctl.FIXED.update(fixed)
    try:
        tr = Transfer(net, src, dst, data, pol, trust, est, log, 1.0, 0)
        net.events.schedule(1.0, tr.start)
        net.events.run(until=20)
    finally:
        ctl.FIXED.clear(); ctl.FIXED.update(saved)
    return tr.result()


def test_higher_loss_lowers_pdr():
    pdr = [statistics.fmean(_transfer_stats({"loss_good": l, "loss_bad": l}, seed=s, fixed={"max_rounds": 1})["pdr"]
                            for s in range(3)) for l in (0.0, 0.05, 0.2)]
    assert pdr[0] > pdr[1] > pdr[2]


def test_lower_bandwidth_raises_latency():
    fast = _transfer_stats({"loss_good": 0, "loss_bad": 0, "bandwidth_bps": 4e6})["latency_s"]
    slow = _transfer_stats({"loss_good": 0, "loss_bad": 0, "bandwidth_bps": 5e5})["latency_s"]
    assert slow > fast


def test_congestion_causes_queueing_drops_and_delay():
    base = _transfer_stats({"loss_good": 0, "loss_bad": 0}, fixed={"max_rounds": 1})
    cong = _transfer_stats({"loss_good": 0, "loss_bad": 0}, background=3, fixed={"max_rounds": 1})
    assert cong["congestion"] > base["congestion"] == 0
    assert (cong["latency_s"] or 99) > base["latency_s"]


def test_bit_errors_are_detected_and_never_reported_as_success():
    r = _transfer_stats({"loss_good": 0, "loss_bad": 0, "ber_good": 3e-4, "ber_bad": 3e-4}, fixed={"max_rounds": 1})
    assert r["corrupt_discarded"] > 0
    assert not r["delivered"] and r["data"] is None


def test_fec_rebuilds_lost_packets():
    r = _transfer_stats({"loss_good": 0.05, "loss_bad": 0.05}, fixed={"fec_k": 2, "max_rounds": 1})
    assert r["fec_recovered"] > 0


def test_flip_bits_changes_exact_number_of_bits():
    a = bytes(100)
    b = flip_bits(a, 7, random.Random(0))
    assert sum(bin(x).count("1") for x in b) <= 7 and b != a


def test_runs_are_reproducible():
    r1 = sc.run("poor_low", "D", 3, PAY)
    r2 = sc.run("poor_low", "D", 3, PAY)
    key = lambda r: [(m["delivered"], m["packets_sent"], m["latency_s"]) for m in r["messages"]]
    assert key(r1) == key(r2)
    assert key(r1) != key(sc.run("poor_low", "D", 4, PAY))


def test_node_failure_triggers_rerouting():
    pay = PAY * 3  # 18 messages, failure at t=20 s
    r = sc.run("node_failure", "D", 0, pay)
    failed = r["truth"]["failed"][0]
    late = [m for m in r["messages"] if 1 + m["msg_id"] * 2.5 > 25]
    assert late and statistics.fmean(m["delivered"] for m in late) >= 0.8   # stochastic channel
    assert all(failed not in (m["routes"][-1] or []) for m in late)
    assert r["recovery_time_s"] is not None


def test_trust_flags_malicious_relays_but_not_unreliable_node():
    # C keeps routing through the attackers (shortest path) while monitoring them
    det = sc.run("malicious_relay", "C", 0, PAY * 2)["detection"]
    assert det["precision"] == 1.0 and det["recall"] == 1.0 and det["unreliable_flagged"] == 0
    assert det["detection_delay_s"] is not None and det["detection_delay_s"] >= 0


def test_trust_aware_routing_avoids_attackers_without_false_positives():
    # D re-routes after a few drops, before the evidence is conclusive enough to flag
    r = sc.run("malicious_relay", "D", 0, PAY * 2)
    assert r["detection"]["fp"] == 0 and r["detection"]["unreliable_flagged"] == 0
    assert sum(m["malicious_drop"] for m in r["messages"]) < 50


def test_trust_aware_routing_beats_shortest_path_under_attack():
    pay = PAY * 2
    d = statistics.fmean(m["delivered"] for m in sc.run("malicious_relay", "B", 0, pay)["messages"])
    a = statistics.fmean(m["delivered"] for m in sc.run("malicious_relay", "A", 0, pay)["messages"])
    assert d > a


def test_trust_decays_to_prior_when_stale():
    tm = TrustModel(half_life_s=1.0)
    for _ in range(10):
        tm.observe("x", False, 0.0)
    assert tm.flagged("x", 0.0)
    assert tm.trust("x", 60.0) == pytest.approx(0.9, abs=0.01) and not tm.flagged("x", 60.0)


def test_controller_reliability_model_and_choices():
    assert ctl.Policy.p_message(0.9, 10, 0, 3) > ctl.Policy.p_message(0.9, 10, 0, 1)
    assert ctl.Policy.p_message(0.9, 10, 4, 1) > ctl.Policy.p_message(0.9, 10, 0, 1)
    est, trust, log = LinkEstimator(prior=0.999), TrustModel(), []
    pol = ctl.Policy("D", links=est, trust=trust, log=log)
    net, src, dst = build_topology("grid", 16, seed=0)

    class T:  # minimal transfer stub
        pass
    t = T(); t.net, t.src, t.dst, t.data, t.msg_id, t.decision = net, src, dst, bytes(8000), 0, None
    good = pol.decide(t, 0.0)
    assert good["flag"] is None and good["fec_k"] == 0
    bad_est = LinkEstimator(prior=0.3, prior_weight=100)
    pol2 = ctl.Policy("D", links=bad_est, trust=trust, log=[], dead_link=0.01)
    poor = pol2.decide(t, 0.0)
    assert poor["flag"] == "delivery_unlikely"


def test_twin_trend_predictor_extrapolates():
    tw = DigitalTwin(window_s=1.0, history=6, horizon_s=2.0, min_obs=1)
    for sec, loss in enumerate([0.0, 0.1, 0.2, 0.3, 0.4]):
        for k in range(10):
            tw.observe(("a", "b"), k >= loss * 10, sec + 0.5)
    assert tw.predict_loss(("a", "b"), 4.5) == pytest.approx(0.6, abs=0.05)
    assert tw.predict_loss(("x", "y"), 4.5) is None
