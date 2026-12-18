"""WirelessWorld: node geometry, mobility, beam trackers, handover and interference for PhyLinks.

The world is the shared physical state behind a Network built by
modules/rahyx6g/wireless.py. It also answers the routing control plane's question
"is this access link currently usable?" (only the serving AP's access link is).
"""
import math

import numpy as np

from modules.rahyx6g.phy import thz
from modules.rahyx6g.phy.mobility import BeamTracker, HandoverManager


class WirelessWorld:
    def __init__(self, positions, mobility=None, interferers_xy=(), aps=(), ue=None, beam_mode="tracking",
                 n_ap_elements=16, ho_kwargs=None, ap_cfg=None):
        self.static = {k: np.asarray(v, float) for k, v in positions.items()}
        self.mobility = mobility or {}          # node -> RandomWaypoint
        self.interferers = [np.asarray(p, float) for p in interferers_xy]
        self.aps, self.ue = list(aps), ue
        self.trackers = {ap: BeamTracker(n_ap_elements, beam_mode) for ap in self.aps}
        self.ap_cfg = ap_cfg
        self.handover = None
        if ue is not None and self.aps:
            self.handover = HandoverManager(self.aps, self._rsrp, **(ho_kwargs or {}))
        self._serving_cache = (-1.0, None)
        self.timeline = []                      # (t, serving, rsrp_serving) samples

    def pos(self, node, t):
        return self.mobility[node].position(t) if node in self.mobility else self.static[node]

    def speed(self, node, t):
        return self.mobility[node].speed(t) if node in self.mobility else 0.0

    def relative_speed(self, a, b, t):
        return self.speed(a, t) + self.speed(b, t)

    def _rsrp(self, ap, t):
        """Measured SNR (dB) of AP's best SSB beam at the UE (no fast fading: L3-filtered)."""
        c = self.ap_cfg
        d = float(np.linalg.norm(self.pos(ap, t) - self.pos(self.ue, t)))
        lb = thz.LinkBudget(c.f_hz, c.bandwidth_hz, c.tx_power_dbm, c.noise_figure_db)
        return lb.evaluate(d, 10 * math.log10(c.n_tx), 10 * math.log10(c.n_rx))["snr_db"]

    def serving(self, t):
        if self.handover is None:
            return None
        last_t, s = self._serving_cache
        if t < last_t:
            return s
        s = self.handover.update(t)
        self._serving_cache = (t, s)
        return s

    def link_usable(self, link, t):
        if link.access_ap is None:
            return True
        return self.serving(t) == link.access_ap

    def interference_dbm(self, rx_node, t, cfg):
        """Received power of each co-channel interferer at rx (sidelobe-attenuated Tx beam)."""
        out = []
        prx = self.pos(rx_node, t)
        for p in self.interferers:
            d = float(np.linalg.norm(p - prx))
            pl = thz.path_loss_db(cfg.f_hz, max(d, 1.0)) if cfg.f_hz >= 100e9 else thz.fspl_db(cfg.f_hz, max(d, 1.0))
            out.append(cfg.tx_power_dbm + 10 * math.log10(cfg.n_tx) + cfg.interferer_sidelobe_db + 10 * math.log10(cfg.n_rx)
                       + cfg.interferer_sidelobe_db - pl)
        return out
