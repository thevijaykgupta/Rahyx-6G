"""Phase 6 tests: classic-metric baselines and analytic cross-checks."""
import math, random
import pytest
from modules.rahyx6g import sim, controller as C
from modules.rahyx6g.phase6 import baselines as B
from modules.rahyx6g.phase5 import topo as T


def test_baselines_register_and_run_deterministically():
    B.register()
    r1 = T.run_cell("grid16", "poor_low", "ETX-ARQ", 7001)
    r2 = T.run_cell("grid16", "poor_low", "ETX-ARQ", 7001)
    assert r1["delivery"] == r2["delivery"] and 0.0 <= r1["delivery"] <= 1.0
    r3 = T.run_cell("grid16", "good_low", "ETX-2P-FEC", 7001)
    assert r3["dual_frac"] > 0.5            # static dual-path baseline actually uses the second route


def test_etx_weight_is_inverse_delivery_and_prefers_reliable_path():
    class Est:
        def success(self, link, t): return 0.5 if set(link) in ({"a", "b"}, {"b", "d"}) else 0.9
    net = sim.Network(0)
    for n in "abcd": net.add_node(n)
    for u, v in (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d")): net.add_link(u, v)
    pol = B.ETXPolicy("ETX-ARQ", B.ETX_FIXED, links=Est(), trust=None)
    path, why = pol.route(net, "a", "d", 0.0)
    assert path == ["a", "c", "d"] and why == "min path ETX"
    assert math.isclose(pol._graph(net, 0.0)["a"]["b"]["weight"], 2.0)


def test_gilbert_elliott_stationary_loss_matches_closed_form():
    kw = dict(loss_good=0.04, loss_bad=0.45, mean_good_s=4.0, mean_bad_s=1.5)
    lost = n = 0; lk = sim.Link("a", "b", random.Random(3), **kw); t = 0.0
    while t < 20000:
        lk.busy_until = 0.0
        lost += lk.transmit(t, 100)[1] == "lost"; n += 1; t += 0.5
    pg = 4.0 / 5.5
    assert abs(lost / n - (pg * 0.04 + (1 - pg) * 0.45)) < 0.01


def test_pmsg_no_fec_matches_closed_form():
    assert math.isclose(C.Policy.p_message(0.8, 10, 0, 2), (1 - 0.2 ** 2) ** 10)
