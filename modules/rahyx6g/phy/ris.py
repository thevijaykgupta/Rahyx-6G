"""Reconfigurable Intelligent Surface (RIS), single-antenna Tx/Rx narrowband model.

Received baseband channel with N passive elements:
    h_eff = h_d + sum_n r_n e^{j theta_n} g_n
h_d: direct Tx->Rx channel, g_n: Tx->element n, r_n: element n->Rx.
Far-field element amplitudes use a simplified two-hop free-space model with a
(lambda/2)^2 element aperture (element gain G_e = 4 pi A / lambda^2 = pi):
    |g_n| = sqrt(G_t G_e) lambda / (4 pi d1),  |r_n| = sqrt(G_e G_r) lambda / (4 pi d2)
Phases come from exact element-to-Tx/Rx distances (element spacing lambda/2 along a line),
so the model captures constructive/destructive combining. The received power scales as N^2
when phases are optimised (coherent gain), consistent with the far-field RIS literature;
near-field, angle-dependent element patterns and mutual coupling are NOT modelled.

Optimal continuous phases (maximise |h_eff|, closed form, single-user SISO):
    theta_n* = arg(h_d) - arg(r_n g_n)    (all reflected terms co-phased with the direct path)
Quantised b-bit phases: theta_n* rounded to the nearest of 2^b levels.
"""
import math

import numpy as np

C = 299_792_458.0


class RIS:
    def __init__(self, center_xy, n_elements=64, f_hz=28e9, orientation_rad=0.0, planar=False):
        """Linear surface (n elements along `orientation`) or, with planar=True, a square
        sqrt(n) x sqrt(n) surface. The simulator is 2-D, so a planar surface is laid out in
        the x-y plane (its footprint, not its tilt, determines the element distances)."""
        self.center = np.asarray(center_xy, float)
        self.n, self.f = n_elements, f_hz
        lam = C / f_hz
        d = np.array([math.cos(orientation_rad), math.sin(orientation_rad)])
        if planar:
            side = int(round(math.sqrt(n_elements)))
            self.n = side * side
            o = (np.arange(side) - (side - 1) / 2) * lam / 2
            perp = np.array([-d[1], d[0]])
            self.elements = self.center + (o[:, None, None] * d + o[None, :, None] * perp).reshape(-1, 2)
        else:
            offs = (np.arange(n_elements) - (n_elements - 1) / 2) * lam / 2
            self.elements = self.center + np.outer(offs, d)
        self.lam = lam

    def cascade(self, tx_xy, rx_xy, gt_lin=1.0, gr_lin=1.0):
        """Per-element cascaded coefficients r_n * g_n (complex, before phase shift)."""
        ge = math.pi
        tx, rx = np.asarray(tx_xy, float), np.asarray(rx_xy, float)
        d1 = np.linalg.norm(self.elements - tx, axis=1)
        d2 = np.linalg.norm(self.elements - rx, axis=1)
        k = 2 * math.pi / self.lam
        g = math.sqrt(gt_lin * ge) * self.lam / (4 * math.pi * d1) * np.exp(-1j * k * d1)
        r = math.sqrt(ge * gr_lin) * self.lam / (4 * math.pi * d2) * np.exp(-1j * k * d2)
        return r * g


def direct_channel(tx_xy, rx_xy, f_hz, gt_lin=1.0, gr_lin=1.0, blockage_db=0.0):
    lam = C / f_hz
    d = max(1.0, float(np.linalg.norm(np.asarray(rx_xy, float) - np.asarray(tx_xy, float))))  # far-field floor
    amp = math.sqrt(gt_lin * gr_lin) * lam / (4 * math.pi * d) * 10 ** (-blockage_db / 20)
    return amp * np.exp(-1j * 2 * math.pi / lam * d)


def optimal_phases(h_d, cascade, bits=None):
    theta = np.angle(h_d) - np.angle(cascade) if abs(h_d) > 0 else -np.angle(cascade)
    if bits:
        step = 2 * math.pi / 2 ** bits
        theta = np.round(theta / step) * step
    return np.mod(theta, 2 * math.pi)


def effective_channel(h_d, cascade, theta):
    return h_d + np.sum(cascade * np.exp(1j * theta))


def power_gain_db(h):
    return 20 * math.log10(max(abs(h), 1e-30))


def compare(tx_xy, rx_xy, ris, f_hz, gt_lin=1.0, gr_lin=1.0, blockage_db=0.0, bits=None, seed=0):
    """Channel gain (dB) without RIS, with random phases and with optimised phases."""
    hd = direct_channel(tx_xy, rx_xy, f_hz, gt_lin, gr_lin, blockage_db)
    cas = ris.cascade(tx_xy, rx_xy, gt_lin, gr_lin)
    rng = np.random.default_rng(seed)
    rand = effective_channel(hd, cas, rng.uniform(0, 2 * math.pi, ris.n))
    th = optimal_phases(hd, cas, bits)
    opt = effective_channel(hd, cas, th)
    return {"no_ris_db": power_gain_db(hd), "random_phase_db": power_gain_db(rand), "optimised_db": power_gain_db(opt),
            "ris_only_optimised_db": power_gain_db(np.sum(np.abs(cas))), "phases": th}
