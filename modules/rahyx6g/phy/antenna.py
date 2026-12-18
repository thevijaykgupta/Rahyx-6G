"""Antenna arrays and beamforming (narrowband, far-field, isotropic elements, no mutual coupling).

ULA along x, element n at n*d:  a(theta) = exp(j 2 pi (d/lambda) n sin(theta)) / sqrt(N)
UPA in the x-y plane (Nx x Ny):  a(theta, phi) = a_x(u) kron a_y(v),
    u = sin(theta) cos(phi), v = sin(theta) sin(phi)  (theta from broadside z, phi azimuth)
Array factor / beam gain for weights w:  G(theta) = N |w^H a(theta)|^2   (unit-norm w)
=> matched beam (w = a(theta0)) gives array gain N (10 log10 N dB) toward theta0.
"""
import math

import numpy as np


class ULA:
    def __init__(self, n=16, spacing_wl=0.5):
        self.n, self.d = n, spacing_wl

    def steering(self, theta_rad):
        k = np.arange(self.n)
        return np.exp(1j * 2 * np.pi * self.d * k * np.sin(theta_rad)) / math.sqrt(self.n)

    def weights(self, theta0_rad):
        """Matched-filter (MRT/conjugate) beamformer toward theta0."""
        return self.steering(theta0_rad)

    def gain(self, w, theta_rad):
        """Power gain (linear) of unit-norm weights w toward theta (N for perfect alignment)."""
        return self.n * float(np.abs(np.vdot(w, self.steering(theta_rad))) ** 2)

    def gain_db(self, w, theta_rad):
        return 10 * math.log10(max(self.gain(w, theta_rad), 1e-12))

    def pattern(self, w, thetas=None):
        thetas = np.linspace(-np.pi / 2, np.pi / 2, 721) if thetas is None else thetas
        a = np.exp(1j * 2 * np.pi * self.d * np.outer(np.sin(thetas), np.arange(self.n))) / math.sqrt(self.n)
        g = self.n * np.abs(a @ np.conj(w)) ** 2
        return thetas, 10 * np.log10(np.maximum(g, 1e-12))

    def hpbw_deg(self, theta0_rad=0.0):
        """Numerical half-power beamwidth of the matched beam (about 0.886*2/(N d cos(theta0)) rad)."""
        w = self.weights(theta0_rad)
        th = np.linspace(theta0_rad - np.pi / 2, theta0_rad + np.pi / 2, 20001)
        th = th[(th > -np.pi / 2) & (th < np.pi / 2)]
        _, g = self.pattern(w, th)
        peak = 10 * math.log10(self.n)
        above = th[g >= peak - 3.0]
        i0 = np.argmin(np.abs(th - theta0_rad))
        # contiguous main lobe around theta0
        lo = hi = i0
        while lo > 0 and g[lo - 1] >= peak - 3.0:
            lo -= 1
        while hi < len(th) - 1 and g[hi + 1] >= peak - 3.0:
            hi += 1
        return math.degrees(th[hi] - th[lo]) if len(above) else 0.0

    def dft_codebook(self, n_beams=None):
        """Beams uniformly spaced in sin(theta): returns list of (theta, w)."""
        m = n_beams or self.n
        sins = -1 + (2 * np.arange(m) + 1) / m
        return [(float(np.arcsin(s)), self.steering(float(np.arcsin(s)))) for s in sins]

    def select_beam(self, codebook, theta_true_rad):
        """Exhaustive beam sweep: index and gain of the best codebook beam."""
        gains = [self.gain(w, theta_true_rad) for _, w in codebook]
        i = int(np.argmax(gains))
        return i, gains[i]


class UPA:
    def __init__(self, nx=8, ny=8, spacing_wl=0.5):
        self.x, self.y = ULA(nx, spacing_wl), ULA(ny, spacing_wl)
        self.n = nx * ny

    def steering(self, theta_rad, phi_rad):
        u, v = math.sin(theta_rad) * math.cos(phi_rad), math.sin(theta_rad) * math.sin(phi_rad)
        ax = np.exp(1j * 2 * np.pi * self.x.d * np.arange(self.x.n) * u) / math.sqrt(self.x.n)
        ay = np.exp(1j * 2 * np.pi * self.y.d * np.arange(self.y.n) * v) / math.sqrt(self.y.n)
        return np.kron(ax, ay)

    def gain(self, w, theta_rad, phi_rad):
        return self.n * float(np.abs(np.vdot(w, self.steering(theta_rad, phi_rad))) ** 2)


def link_beam_gains_db(tx_array, rx_array, aod_rad, aoa_rad, tx_beam_rad, rx_beam_rad):
    """Tx and Rx beamforming gains (dB) for a LoS ray, given the beams actually pointed."""
    gt = tx_array.gain_db(tx_array.weights(tx_beam_rad), aod_rad)
    gr = rx_array.gain_db(rx_array.weights(rx_beam_rad), aoa_rad)
    return gt, gr
