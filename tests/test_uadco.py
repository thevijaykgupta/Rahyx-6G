"""Phase-2 UADCO-6G modules: uncertainty twin, trust bound, orchestrator. Baseline policies are tested elsewhere."""
import random

from modules.rahyx6g.trust import TrustModel
from modules.rahyx6g.uadco import UADCOPolicy, UncertainTwin, TrustLCB
from modules.rahyx6g.uadco import runner as R

L = ("a", "b")


def _feed(u, loss, t0, t1, n=20, seed=0):
    r = random.Random(seed)
    for t in range(t0, t1):
        for _ in range(n):
            u.observe(L, r.random() >= loss, t + 0.01)


def test_unobserved_link_has_no_prediction():
    assert UncertainTwin().predict(L, 10.0) is None


def test_forecast_tracks_stationary_loss_and_bound_dominates_point():
    u = UncertainTwin(window_s=1.0, horizon_s=3.0)
    _feed(u, 0.2, 0, 120)
    p = u.predict(L, 120.5)
    assert abs(p["point"] - 0.2) < 0.06
    assert p["ub"] >= p["point"] and 0 <= p["ub"] <= 1


def test_conformal_coverage_stationary_near_target():
    u = UncertainTwin(window_s=1.0, horizon_s=3.0, alpha=0.1)
    _feed(u, 0.1, 0, 400, n=10, seed=3)
    p = u.predict(L, 400.5)
    assert p["coverage"] is not None and p["coverage"] >= 0.8   # ACI long-run coverage, finite sample


def test_drift_warning_after_step_change():
    u = UncertainTwin(window_s=1.0, horizon_s=3.0)
    _feed(u, 0.02, 0, 80, seed=1)
    assert not u.predict(L, 80.5)["drift"]
    _feed(u, 0.6, 80, 87, seed=2)
    assert u.predict(L, 87.5)["drift"]                         # warning is a *recent-burst* signal
    _feed(u, 0.6, 87, 140, seed=3)
    assert not u.predict(L, 140.5)["drift"]                   # clears once the forecaster has adapted


def test_no_conformal_margin_when_disabled():
    u = UncertainTwin(conformal=False)
    _feed(u, 0.2, 0, 40)
    p = u.predict(L, 40.5)
    assert p["ub"] == p["point"]


def test_trust_lower_bound_is_below_mean_and_tightens_with_evidence():
    tm = TrustModel()
    v = TrustLCB(tm, 0.1)
    prior = v.trust("x", 0.0)
    assert prior < tm.trust("x", 0.0)
    for _ in range(200):
        tm.observe("x", True, 0.0)
    assert v.trust("x", 0.0) > prior                          # evidence shrinks the credible interval
    for _ in range(40):
        tm.observe("bad", False, 0.0)
    assert v.trust("bad", 0.0) < 0.2


def test_orchestrator_delivers_in_benign_scenario_and_logs_joint_decision():
    r = R.run_one("good_low", "U-full", 0, n_messages=6)
    assert r["delivery"] >= 0.8
    assert r["decide_ms"] is not None and r["n_decisions"] >= 6


def test_runs_are_reproducible_for_a_seed():
    a = R.run_one("grey_hole", "U-full", 3, n_messages=6)
    b = R.run_one("grey_hole", "U-full", 3, n_messages=6)
    drop = {"sim_wall_s", "decide_ms"}
    assert {k: v for k, v in a.items() if k not in drop} == {k: v for k, v in b.items() if k not in drop}


def test_k1_is_sequential_and_alive_links_are_never_excluded_by_the_bound():
    r = R.run_one("good_low", "U-K1", 0, n_messages=4)
    assert r["delivery"] >= 0.75
    # a link the ACK evidence says is alive keeps success >= dead_link + 0.01 even with a pessimistic bound
    from modules.rahyx6g.sim import build_topology
    from modules.rahyx6g.trust import LinkEstimator
    from modules.rahyx6g.uadco import UQLinkView
    net, *_ = build_topology("grid", 16, seed=0)
    est, tm = LinkEstimator(), TrustModel()
    ut = UncertainTwin()
    pol = UADCOPolicy("U", utwin=ut, trust_model=tm, links=UQLinkView(est, ut), log=[])
    link = next(iter(net.links))
    for t in range(30):
        for _ in range(10):
            ut.observe(link, random.Random(t).random() > 0.5, t + 0.1)
            est.observe(link, True, t + 0.1)
    assert pol.link_success(net, link, 30.5) >= pol.dead_link
