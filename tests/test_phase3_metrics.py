"""Phase 3: the corrected measurement definitions agree with the actual simulation events."""
import pytest

from modules.rahyx6g.phase3.runner import run_one3
from modules.rahyx6g.phase3 import runner as P3

CASES = [("grey_hole", "D"), ("congested", "U-full"), ("good_low", "U-noUQ"), ("black_hole", "D+")]


@pytest.mark.parametrize("scenario,config", CASES)
def test_event_counts_match_counters(scenario, config):
    r = run_one3(scenario, config, 7)
    # copies leaving the source = logical packets + dual-path duplicates, never fewer than logical packets
    assert r["tx_copies"] >= r["tx_pkts"]
    # accepted copies cannot exceed transmitted copies (the Phase-2 loss_rate used logical packets and could go negative)
    assert 0 <= r["copies_ok"] <= r["tx_copies"]
    assert 0.0 <= r["copy_loss_rate"] <= 1.0
    assert 0.0 <= r["residual_loss"] <= 1.0
    assert r["copies_dropped"] == r["tx_copies"] - r["copies_ok"]
    assert r["delivered_pkts"] <= r["offered_pkts"]
    # a fully delivered run has no residual loss
    if r["delivery"] == 1.0:
        assert r["residual_loss"] == 0.0
    assert r["mal_exposure_copy"] is None or 0.0 <= r["mal_exposure_copy"] <= 1.0


def test_transfer3_equals_transport_counters():
    """Event-based copies_ok must equal the counter packets_received_ok kept by transport.Transfer (same RNG stream)."""
    from modules.rahyx6g import scenario as sc
    from modules.rahyx6g.phase3.instrument import Transfer3
    P3.register()
    import random
    from modules.rahyx6g.trust import LinkEstimator, TrustModel
    net, src, dst, _ = sc.setup("grey_hole", 3)
    trust, est, log = TrustModel(), LinkEstimator(), []
    from modules.rahyx6g.controller import make_policy
    pol = make_policy("D", est, trust, log, dual_options=(False, True))
    tr = Transfer3(net, src, dst, random.Random(1).randbytes(9600), pol, trust, est, log, 1.0, 0)
    net.events.schedule(1.0, tr.start)
    net.events.run(until=30)
    res = tr.result()
    assert res["ev_copies_ok"] == res["packets_received_ok"]
    dual = 1 if res["decision"].get("dual") else 0
    assert res["ev_copies_tx"] >= res["packets_sent"]
    if not dual:
        assert res["ev_copies_tx"] == res["packets_sent"]


def test_decision_time_is_wall_clock_for_every_policy():
    for cfg in ("D", "D+", "U-noUQ"):
        r = run_one3("good_low", cfg, 3)
        assert r["decide_ms_all"] > 0 and r["decide_calls_first"] == 16
