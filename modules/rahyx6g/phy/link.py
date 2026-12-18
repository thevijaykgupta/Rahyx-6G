"""PhyLink: a simulator Link whose per-packet behaviour comes from the physical layer.

Per packet at time t (receiver v, transmitter u):
  geometry      d = |p_u(t) - p_v(t)| (mobile nodes from WirelessWorld)
  channel gain  20 log10 |h_d (+ RIS cascade with optimised phases)|  (free space + blockage)
                - molecular absorption (THz) - log-normal shadowing
  beams         Tx/Rx array gains: static links use the aligned matched beam (10 log10 N);
                access links use the AP's BeamTracker (misalignment / re-acquisition)
  fading        |h_f(t)|^2, Rician (LoS) or Rayleigh (blocked), Doppler from node speed
  SINR          vs thermal noise + co-channel interferers (Bernoulli activity per packet)
  link adapt.   highest modulation with BER <= ber_target (or fixed modulation), rate =
                B * bits/symbol * (1 - overhead); no modulation -> outage (packet lost)
  bit errors    Binomial(bits, BER(SINR, modulation)), applied to the bytes by transport
Queueing, congestion drops and scheduled down-time are inherited from sim.Link.
"""
import math
import random

import numpy as np

from modules.rahyx6g.sim import Link, _binomial
from modules.rahyx6g.phy import thz, ris as ris_mod
from modules.rahyx6g.phy.channel import FadingProcess, Shadowing, ber_mqam, select_modulation, MODS
from modules.rahyx6g.phy.mobility import angle_to


class PhyConfig:
    def __init__(self, f_hz=28e9, bandwidth_hz=400e6, tx_power_dbm=23.0, noise_figure_db=9.0, n_tx=1, n_rx=1,
                 k_factor_db=10.0, shadow_sigma_db=4.0, ber_target=1e-6, fixed_mod=None, phy_overhead=0.25,
                 interferers=0, interferer_activity=0.3, interferer_sidelobe_db=-13.0, ris_bits=None,
                 rate_cap_bps=None):
        self.__dict__.update(locals())
        del self.__dict__["self"]


class PhyLink(Link):
    def __init__(self, u, v, rng, world, cfg, blockage_db=0.0, ris=None, access_ap=None, max_queue_s=0.25):
        super().__init__(u, v, rng, bandwidth_bps=1e9, prop_s=0.0, loss_good=0.0, loss_bad=0.0,
                         ber_good=0.0, ber_bad=0.0, max_queue_s=max_queue_s)
        self.world, self.cfg, self.blockage_db, self.ris, self.access_ap = world, cfg, blockage_db, ris, access_ap
        rr = random.Random(rng.random())
        k = None if blockage_db > 0 else cfg.k_factor_db
        self.fading = FadingProcess(k, cfg.f_hz, 0.0, random.Random(rr.random()))
        self.shadow = Shadowing(cfg.shadow_sigma_db, 5.0, random.Random(rr.random()))
        self.int_rng = random.Random(rr.random())
        self.budget = thz.LinkBudget(cfg.f_hz, cfg.bandwidth_hz, cfg.tx_power_dbm, cfg.noise_figure_db)
        self.stats.update({"outage": 0, "snr_sum": 0.0, "snr_n": 0, "bits_ok": 0, "bits_err": 0, "mod_bits": 0})
        self.log = []
        self.last_airtime = 0.0

    # ---------- physical quantities ----------
    def _beam_gains_db(self, t, for_control=False):
        c = self.cfg
        if self.access_ap is not None:
            ap = self.access_ap
            ue = self.v if self.u == ap else self.u
            tr = self.world.trackers[ap]
            theta = angle_to(self.world.pos(ap, t), self.world.pos(ue, t))
            if for_control:  # control plane: best-beam measurement report, no tracker side effects
                g_ap = 10 * math.log10(tr.array.n)
            else:
                g_ap = tr.gain_db(t, theta) if tr.array.n > 1 else 0.0
            return g_ap, 10 * math.log10(c.n_rx)          # UE: n_rx elements, assumed aligned
        return 10 * math.log10(c.n_tx), 10 * math.log10(c.n_rx)

    def mean_snr_db(self, t, include_shadow=True, for_control=False):
        """Large-scale SNR (no fast fading, no interference)."""
        gt, gr = self._beam_gains_db(t, for_control)
        if gt == -math.inf:
            return -math.inf
        pu, pv = self.world.pos(self.u, t), self.world.pos(self.v, t)
        d = float(np.linalg.norm(pu - pv))
        lin_t, lin_r = 10 ** (gt / 10), 10 ** (gr / 10)
        h = ris_mod.direct_channel(pu, pv, self.cfg.f_hz, lin_t, lin_r, self.blockage_db)
        if self.ris is not None:
            cas = self.ris.cascade(pu, pv, lin_t, lin_r)
            h = ris_mod.effective_channel(h, cas, ris_mod.optimal_phases(h, cas, self.cfg.ris_bits))
        pg = ris_mod.power_gain_db(h)
        ab = thz.absorption_db(self.cfg.f_hz, d)
        sh = self.shadow.db(t) if include_shadow else 0.0
        prx = self.cfg.tx_power_dbm + pg - ab - sh
        return prx - thz.noise_dbm(self.cfg.bandwidth_hz, self.cfg.noise_figure_db)

    def sinr_db(self, t):
        snr = self.mean_snr_db(t)
        if snr == -math.inf:
            return -math.inf
        self.fading.set_speed(self.world.relative_speed(self.u, self.v, t))
        s = snr + 10 * math.log10(max(self.fading.power_gain(t), 1e-12))
        n_lin = 1.0
        noise = thz.noise_dbm(self.cfg.bandwidth_hz, self.cfg.noise_figure_db)
        for p_i in self.world.interference_dbm(self.v, t, self.cfg):
            if self.int_rng.random() < self.cfg.interferer_activity:
                n_lin += 10 ** ((p_i - noise) / 10)
        return s - 10 * math.log10(n_lin)

    # ---------- packet transmission ----------
    def transmit(self, t, size_bytes):
        self._advance(t)
        start = max(t, self.busy_until)
        if start - t > self.max_queue_s:
            self.stats["congestion_drop"] += 1
            return None, "congestion", 0
        if self.is_down(start) or not self.world.link_usable(self, start):
            self.busy_until = start + 1e-4
            self.last_airtime = 0.0
            self.stats["lost"] += 1
            return None, "link_down", 0
        sinr = self.sinr_db(start)
        if self.cfg.fixed_mod:
            name, bps = next(m for m in MODS if m[0] == self.cfg.fixed_mod)
            choice = (name, bps, ber_mqam(10 ** (sinr / 10), bps) if sinr > -math.inf else 0.5)
        else:
            choice = select_modulation(sinr, self.cfg.ber_target) if sinr > -math.inf else None
        bits = size_bytes * 8
        if choice is None:  # no modulation closes the link -> outage
            self.last_airtime = bits / (self.cfg.bandwidth_hz * (1 - self.cfg.phy_overhead))
            self.busy_until = start + self.last_airtime
            self.stats["tx"] += 1
            self.stats["outage"] += 1
            return None, "outage", 0
        _, bps, _ = choice
        ber = ber_mqam(10 ** (sinr / 10), bps)
        rate = self.cfg.bandwidth_hz * bps * (1 - self.cfg.phy_overhead)
        if self.cfg.rate_cap_bps:
            rate = min(rate, self.cfg.rate_cap_bps)
        ser = bits / rate
        self.last_airtime = ser
        self.busy_until = start + ser
        self.stats["tx"] += 1
        self.stats["snr_sum"] += sinr
        self.stats["snr_n"] += 1
        self.stats["mod_bits"] += bps
        n_err = _binomial(self.rng, bits, min(0.5, ber))
        self.stats["bits_err"] += n_err
        self.stats["bits_ok"] += bits - n_err
        if n_err:
            self.stats["corrupt"] += 1
        d = float(np.linalg.norm(self.world.pos(self.u, start) - self.world.pos(self.v, start)))
        return start + ser + d / 299_792_458.0, "ok", n_err

    def expected_loss(self, t):
        """Ground-truth outage probability proxy (evaluation only): P(SINR below BPSK threshold) via mean SNR."""
        snr = self.mean_snr_db(t, include_shadow=False)
        return 1.0 if snr == -math.inf else (1.0 if snr < 0 else min(1.0, 10 ** (-snr / 10)))
