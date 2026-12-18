"""Mobility, beam tracking and handover.

RandomWaypoint: piecewise-linear trajectory; at each waypoint the node pauses, then moves to a
uniformly drawn point at a uniformly drawn speed. Positions are precomputed, so position(t)
is deterministic for a seed.

BeamTracker (AP side, DFT codebook of an N-element ULA):
  mode "ideal"    best codebook beam at every query (genie, upper bound)
  mode "tracking" every `period_s`: local sweep of the current beam and its 2 neighbours;
                  if the best of these is more than `loss_db` below peak array gain, a full
                  sweep (cost `full_sweep_s`, link unusable meanwhile) re-acquires the beam
  mode "fixed"    beam chosen once at t=0 (no tracking: shows misalignment loss)
Beam alignment = selected beam equals the genie beam.

HandoverManager: A3-style rule. Target RSRP > serving RSRP + hysteresis for time-to-trigger,
then the UE is detached for `interruption_s`; the handover FAILS if the target's SNR at
execution is below `q_out_db` (radio-link failure; the UE then re-attaches to the best AP
after `rlf_recovery_s`). Ping-pong = return to the previous AP within `ping_pong_s`.
"""
import math
import random

import numpy as np

from modules.rahyx6g.phy.antenna import ULA


class RandomWaypoint:
    def __init__(self, area=(0, 0, 100, 100), speed=(1.0, 3.0), pause_s=(0.0, 2.0), duration_s=120.0, seed=0, start=None):
        rng = random.Random(seed)
        x0, y0, x1, y1 = area
        pos = np.array(start if start is not None else (rng.uniform(x0, x1), rng.uniform(y0, y1)), float)
        t, self.segs = 0.0, []
        while t < duration_s:
            p = rng.uniform(*pause_s)
            self.segs.append((t, t + p, pos.copy(), pos.copy()))
            t += p
            dst = np.array((rng.uniform(x0, x1), rng.uniform(y0, y1)))
            v = rng.uniform(*speed)
            dur = float(np.linalg.norm(dst - pos)) / v
            self.segs.append((t, t + dur, pos.copy(), dst))
            t, pos = t + dur, dst

    def position(self, t):
        for a, b, p0, p1 in self.segs:
            if a <= t <= b:
                return p0 + (p1 - p0) * ((t - a) / (b - a) if b > a else 0.0)
        return self.segs[-1][3]

    def speed(self, t):
        for a, b, p0, p1 in self.segs:
            if a <= t <= b:
                return float(np.linalg.norm(p1 - p0) / (b - a)) if b > a else 0.0
        return 0.0


def angle_to(src_xy, dst_xy, boresight_rad=0.0):
    """Angle from the array broadside (array axis perpendicular to `boresight`), wrapped to (-pi/2, pi/2)."""
    d = np.asarray(dst_xy, float) - np.asarray(src_xy, float)
    a = math.atan2(d[1], d[0]) - boresight_rad
    a = (a + math.pi) % (2 * math.pi) - math.pi
    if a > math.pi / 2:
        a = math.pi - a
    elif a < -math.pi / 2:
        a = -math.pi - a
    return a


class BeamTracker:
    def __init__(self, n_elements=16, mode="tracking", period_s=0.1, loss_db=3.0, full_sweep_s=0.02):
        self.array = ULA(n_elements)
        self.codebook = self.array.dft_codebook()
        self.mode, self.period, self.loss_db, self.full_sweep_s = mode, period_s, loss_db, full_sweep_s
        self.idx, self.last_update, self.blind_until = None, -1e9, -1.0
        self.stats = {"queries": 0, "aligned": 0, "full_sweeps": 0, "local_sweeps": 0}

    def _gain(self, i, theta):
        return self.array.gain(self.codebook[i][1], theta)

    def gain_db(self, t, theta):
        """Beamforming gain (dB) toward the true angle at time t; -inf while re-acquiring."""
        self.stats["queries"] += 1
        best, _ = self.array.select_beam(self.codebook, theta)
        if self.idx is None or self.mode == "ideal":
            self.idx = best
        elif self.mode == "tracking" and t - self.last_update >= self.period:
            self.last_update = t
            self.stats["local_sweeps"] += 1
            cand = [j for j in (self.idx - 1, self.idx, self.idx + 1) if 0 <= j < len(self.codebook)]
            j = max(cand, key=lambda c: self._gain(c, theta))
            if 10 * math.log10(max(self._gain(j, theta), 1e-12)) < 10 * math.log10(self.array.n) - self.loss_db:
                self.idx, self.blind_until = best, t + self.full_sweep_s
                self.stats["full_sweeps"] += 1
            else:
                self.idx = j
        self.stats["aligned"] += int(self.idx == best)
        if t < self.blind_until:
            return -math.inf
        return 10 * math.log10(max(self._gain(self.idx, theta), 1e-12))


class HandoverManager:
    def __init__(self, aps, rsrp_fn, hysteresis_db=3.0, ttt_s=0.16, interruption_s=0.03, q_out_db=-5.0,
                 rlf_recovery_s=0.5, ping_pong_s=2.0):
        self.aps, self.rsrp = aps, rsrp_fn          # rsrp_fn(ap, t) -> SNR dB at the UE
        self.hys, self.ttt, self.intr, self.q_out = hysteresis_db, ttt_s, interruption_s, q_out_db
        self.rlf_recovery, self.pp = rlf_recovery_s, ping_pong_s
        self.serving, self.prev, self.cand, self.cand_since = None, None, None, None
        self.detached_until, self.last_ho_t = -1.0, -1e9
        self.events = []
        self.stats = {"handovers": 0, "failures": 0, "ping_pong": 0, "interruption_s": 0.0}

    def update(self, t):
        """Advance the state machine; returns the serving AP (None while detached)."""
        if t < self.detached_until:
            return None
        meas = {ap: self.rsrp(ap, t) for ap in self.aps}
        best = max(meas, key=meas.get)
        if self.serving is None:
            self.serving = best
            return self.serving
        if best != self.serving and meas[best] > meas[self.serving] + self.hys:
            if self.cand != best:
                self.cand, self.cand_since = best, t
            elif t - self.cand_since >= self.ttt:
                self._execute(best, t, meas[best])
        else:
            self.cand = None
        if self.serving is not None and meas[self.serving] < self.q_out and t >= self.detached_until:
            self._rlf(t, best)
        return None if t < self.detached_until else self.serving

    def _execute(self, target, t, snr):
        self.stats["handovers"] += 1
        if target == self.prev and t - self.last_ho_t < self.pp:
            self.stats["ping_pong"] += 1
        ok = snr >= self.q_out
        self.events.append({"t": t, "from": self.serving, "to": target, "ok": ok})
        if ok:
            self.prev, self.serving = self.serving, target
            self.detached_until = t + self.intr
            self.stats["interruption_s"] += self.intr
        else:
            self.stats["failures"] += 1
            self._rlf(t, target)
        self.last_ho_t, self.cand = t, None

    def _rlf(self, t, best):
        self.events.append({"t": t, "from": self.serving, "to": best, "ok": False, "rlf": True})
        self.prev, self.serving = self.serving, best
        self.detached_until = t + self.rlf_recovery
        self.stats["interruption_s"] += self.rlf_recovery
