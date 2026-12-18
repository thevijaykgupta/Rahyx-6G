"""Physical-layer models (THz, antennas, channel, RIS, RS-FEC, mobility, edge) and their integration."""
import math
import random

import numpy as np
import pytest

from modules.rahyx6g import edge
from modules.rahyx6g.phy import antenna, channel as ch, fec, ris, thz
from modules.rahyx6g.phy.mobility import BeamTracker, HandoverManager, RandomWaypoint, angle_to


# ---------------- THz / link budget ----------------
def test_fspl_matches_friis():
    assert thz.fspl_db(28e9, 100) == pytest.approx(20 * math.log10(4 * math.pi * 100 * 28e9 / thz.C))
    assert thz.fspl_db(28e9, 200) - thz.fspl_db(28e9, 100) == pytest.approx(6.0206, abs=1e-3)   # +6 dB per doubling


def test_noise_floor_is_minus_174_dbm_per_hz():
    assert thz.noise_dbm(1.0, 0.0) == pytest.approx(-174.0, abs=0.1)


def test_absorption_water_lines_and_windows():
    win, line325, line380 = (thz.absorption_db(f, 1000) for f in (300e9, 325e9, 380e9))
    assert 0 < win < line325 < line380
    assert thz.absorption_db(300e9, 1000, rel_humidity_pct=90) > thz.absorption_db(300e9, 1000, rel_humidity_pct=10)
    with pytest.raises(ValueError):
        thz.absorption_coeff(500e9, 0.01)


def test_link_budget_capacity_and_range():
    lb = thz.LinkBudget(140e9, 2e9, 20, snr_min_db=10)
    near, far = lb.evaluate(10, 24, 24), lb.evaluate(100, 24, 24)
    assert near["snr_db"] > far["snr_db"] and near["capacity_bps"] > far["capacity_bps"]
    assert near["capacity_bps"] == pytest.approx(2e9 * math.log2(1 + 10 ** (near["snr_db"] / 10)))
    r = lb.max_range_m(24, 24)
    assert lb.evaluate(r * 0.99, 24, 24)["feasible"] and not lb.evaluate(r * 1.01, 24, 24)["feasible"]


# ---------------- antennas / beamforming ----------------
def test_ula_array_gain_and_beamwidth():
    u = antenna.ULA(16)
    assert u.gain_db(u.weights(0.4), 0.4) == pytest.approx(10 * math.log10(16), abs=1e-9)
    assert u.hpbw_deg(0.0) == pytest.approx(math.degrees(0.886 * 2 / 16), rel=0.02)
    assert u.hpbw_deg(0.0) > antenna.ULA(64).hpbw_deg(0.0)


def test_beam_misalignment_loses_gain_and_codebook_selects_best():
    u = antenna.ULA(16)
    w = u.weights(0.0)
    assert u.gain_db(w, math.radians(10)) < u.gain_db(w, 0.0) - 3
    cb = u.dft_codebook()
    i, g = u.select_beam(cb, 0.3)
    assert all(u.gain(wk, 0.3) <= g + 1e-12 for _, wk in cb)


def test_upa_gain():
    a = antenna.UPA(8, 8)
    assert a.gain(a.steering(0.3, 1.0), 0.3, 1.0) == pytest.approx(64.0)


# ---------------- channel ----------------
def test_rayleigh_outage_matches_closed_form():
    assert ch.rician_outage_mc(None, 10, 5, n=40000) == pytest.approx(ch.rayleigh_outage_exact(10, 5), abs=0.01)


def test_ber_values_and_modulation_selection():
    assert ch.ber_mqam(10 ** (9.59 / 10), 1) == pytest.approx(1e-5, rel=0.1)          # BPSK Eb/N0 = 9.6 dB
    assert ch.select_modulation(-5) is None                                          # outage
    assert ch.select_modulation(30)[1] > ch.select_modulation(15)[1]


def test_fading_doppler_correlation():
    slow = ch.FadingProcess(None, 28e9, 0.5, random.Random(0))
    fast = ch.FadingProcess(None, 28e9, 30.0, random.Random(0))
    def lag1(fp):
        xs = [fp.sample(k * 1e-3) for k in range(4000)]
        return abs(np.corrcoef(np.real(xs[:-1]), np.real(xs[1:]))[0, 1])
    assert lag1(slow) > lag1(fast)


def test_rician_beats_rayleigh_capacity():
    assert ch.ergodic_capacity_mc(10, 10) > ch.ergodic_capacity_mc(10, None)


# ---------------- RIS ----------------
def test_ris_n_squared_scaling_and_optimality():
    a = ris.compare((0, 0), (20, 0), ris.RIS((10, 5), 64, 28e9), 28e9, blockage_db=80)
    b = ris.compare((0, 0), (20, 0), ris.RIS((10, 5), 256, 28e9), 28e9, blockage_db=80)
    assert b["ris_only_optimised_db"] - a["ris_only_optimised_db"] == pytest.approx(20 * math.log10(4), abs=0.3)
    assert a["optimised_db"] >= a["random_phase_db"] and a["optimised_db"] >= a["no_ris_db"]


def test_ris_quantisation_loss_small():
    r = ris.RIS((10, 5), 256, 28e9)
    full = ris.compare((0, 0), (20, 0), r, 28e9, blockage_db=30)["optimised_db"]
    q2 = ris.compare((0, 0), (20, 0), r, 28e9, blockage_db=30, bits=2)["optimised_db"]
    assert 0 <= full - q2 < 1.5            # theory for uniform 2-bit: ~0.91 dB


def test_planar_ris_footprint():
    r = ris.RIS((0, 0), 1024, 28e9, planar=True)
    span = np.ptp(r.elements, axis=0)
    assert r.n == 1024 and np.all(span < 32 * (thz.C / 28e9) / 2 * 1.5)


# ---------------- Reed-Solomon ----------------
@pytest.mark.parametrize("nerr,ok", [(0, True), (1, True), (8, True), (9, False), (20, False)])
def test_reed_solomon_corrects_up_to_t(nerr, ok):
    rng = random.Random(nerr)
    data = rng.randbytes(300)
    cw = bytearray(fec.encode(data, 16))
    for p in rng.sample(range(239), nerr):
        cw[p] ^= rng.randrange(1, 256)
    if ok:
        assert fec.decode(bytes(cw), 16) == (data, nerr)
    else:
        with pytest.raises(ValueError):
            fec.decode(bytes(cw), 16)


def test_rs_overhead():
    assert fec.coded_len(500, 16) == 500 + 16 * 3


# ---------------- mobility / beams / handover ----------------
def test_random_waypoint_stays_in_area_and_is_continuous():
    m = RandomWaypoint((0, 0, 100, 50), (2, 4), (0, 1), 60, seed=3)
    ps = [m.position(t / 10) for t in range(600)]
    assert all(0 <= p[0] <= 100 and 0 <= p[1] <= 50 for p in ps)
    assert max(np.linalg.norm(a - b) for a, b in zip(ps, ps[1:])) <= 4 * 0.1 + 1e-9


def test_beam_tracking_beats_fixed_beam():
    traj = [(t / 10, (50 + 20 * math.cos(t / 30), 20 * math.sin(t / 30))) for t in range(300)]
    def mean_gain(mode):
        tr = BeamTracker(16, mode, period_s=0.1)
        return np.mean([max(tr.gain_db(t, angle_to((0, 0), p)), -30) for t, p in traj])
    assert mean_gain("ideal") >= mean_gain("tracking") > mean_gain("fixed")


def test_handover_hysteresis_and_ping_pong():
    snr = {"A": lambda t: 20 - t, "B": lambda t: t}          # B overtakes A at t = 10
    hm = HandoverManager(["A", "B"], lambda ap, t: snr[ap](t), hysteresis_db=3, ttt_s=0.2, interruption_s=0.03, q_out_db=-50)
    serving = [hm.update(k / 100) for k in range(2000)]
    assert hm.stats["handovers"] == 1 and hm.events[0]["t"] >= 11.5 + 0.2 - 1e-9
    assert "B" in serving and hm.stats["ping_pong"] == 0


# ---------------- integration ----------------
def test_wireless_variants_build_and_ris_restores_blocked_cut():
    from modules.rahyx6g import wireless as w
    pay = [random.Random(i).randbytes(4000) for i in range(6)]
    blocked = sum(m["delivered"] for m in w.run("phy_mimo_blocked", "D", 0, pay)["messages"])
    with_ris = sum(m["delivered"] for m in w.run("phy_mimo_ris", "D", 0, pay)["messages"])
    assert with_ris > blocked


def test_access_link_only_usable_via_serving_ap():
    from modules.rahyx6g import wireless as w
    net, src, dst, world, info = w.build("mobility_tracking", 0)
    s = world.serving(5.0)
    usable = [ap for ap in world.aps if net.available((ap, "ue"), 5.0)]
    assert usable == [s]


def test_edge_offloading_choice():
    edges = [edge.EdgeNode("e1", 1e10, 0.005, 0.2), edge.EdgeNode("busy", 1e10, 0.005, 0.99)]
    opts = edge.options(1e8, 8e4, 1e8, 1e8, edges)
    best = edge.select(opts)
    assert best["where"] == "e1" and best["latency_s"] < [o for o in opts if o["where"] == "local"][0]["latency_s"]
