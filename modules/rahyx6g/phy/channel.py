"""Physical wireless channel: large-scale loss, shadowing, small-scale fading with Doppler,
SINR, and SNR-dependent bit/packet errors.

* Shadowing: log-normal, sigma_dB, spatially/temporally constant per link realisation
  (redrawn every `shadow_coherence_s`).
* Small-scale fading: complex Gaussian process h(t) with Rician K-factor
  (K = 0 -> Rayleigh). Diffuse part follows a first-order Gauss-Markov (AR(1)) process
  with correlation rho = J0(2 pi f_D dt) (Clarke/Jakes autocorrelation, Baddour & Beaulieu),
  f_D = v f_c / c. LoS part has unit power: h = sqrt(K/(K+1)) e^{j phi} + sqrt(1/(K+1)) g.
* SINR = S |h|^2 / (N + sum I_k) (interferers given in dBm, assumed non-faded averages).
* BER: Gray-coded M-QAM in AWGN per symbol SNR gamma (standard approximation):
    BPSK/QPSK: Q(sqrt(2 gamma_b));  M-QAM: (4/log2 M)(1 - 1/sqrt M) Q(sqrt(3 gamma/(M-1)))
  evaluated at the instantaneous SINR (block fading within one packet).
* Adaptive modulation: highest M whose BER at the current SINR is below `ber_target`.
"""
import math
import random

import numpy as np
from scipy.special import erfc, j0

C = 299_792_458.0
MODS = [("BPSK", 1), ("QPSK", 2), ("16QAM", 4), ("64QAM", 6), ("256QAM", 8)]


def qfunc(x):
    return 0.5 * erfc(x / math.sqrt(2))


def ber_mqam(snr_symbol_lin, bits_per_symbol):
    if snr_symbol_lin <= 0:
        return 0.5
    if bits_per_symbol <= 2:
        # BPSK at gamma_s, QPSK = two BPSK at gamma_s/2 per bit -> same Eb/N0 expression
        gamma_b = snr_symbol_lin / bits_per_symbol
        return float(qfunc(math.sqrt(2 * gamma_b)))
    m = 2 ** bits_per_symbol
    return float(min(0.5, 4 / bits_per_symbol * (1 - 1 / math.sqrt(m)) * qfunc(math.sqrt(3 * snr_symbol_lin / (m - 1)))))


def select_modulation(sinr_db, ber_target=1e-5):
    """Highest-order modulation meeting ber_target; returns (name, bits/symbol, ber) or None (outage)."""
    g = 10 ** (sinr_db / 10)
    best = None
    for name, b in MODS:
        ber = ber_mqam(g, b)
        if ber <= ber_target:
            best = (name, b, ber)
    return best


def doppler_hz(speed_mps, f_hz):
    return speed_mps * f_hz / C


class FadingProcess:
    """Rician/Rayleigh fading with Jakes-correlated diffuse component (Gauss-Markov approximation)."""

    def __init__(self, k_factor_db=None, f_hz=28e9, speed_mps=0.0, rng=None):
        self.rng = rng or random.Random(0)
        self.k = 0.0 if k_factor_db is None else 10 ** (k_factor_db / 10)
        self.f_hz, self.speed = f_hz, speed_mps
        self.t = 0.0
        self.g = self._cn()
        self.phi = self.rng.uniform(0, 2 * math.pi)

    def _cn(self):
        return complex(self.rng.gauss(0, math.sqrt(0.5)), self.rng.gauss(0, math.sqrt(0.5)))

    def set_speed(self, speed_mps):
        self.speed = speed_mps

    def sample(self, t):
        dt = max(0.0, t - self.t)
        if dt > 0:
            fd = doppler_hz(self.speed, self.f_hz)
            rho = float(j0(2 * math.pi * fd * dt)) if fd > 0 else 1.0
            rho = max(-1.0, min(1.0, rho))
            self.g = rho * self.g + math.sqrt(max(0.0, 1 - rho * rho)) * self._cn()
            self.t = t  # LoS phase kept constant (its drift does not change |h| for a single ray)
        los = math.sqrt(self.k / (self.k + 1)) * complex(math.cos(self.phi), math.sin(self.phi))
        return los + math.sqrt(1 / (self.k + 1)) * self.g

    def power_gain(self, t):
        return abs(self.sample(t)) ** 2


class Shadowing:
    def __init__(self, sigma_db=4.0, coherence_s=5.0, rng=None):
        self.rng, self.sigma, self.coh = rng or random.Random(0), sigma_db, coherence_s
        self.block, self.value = None, 0.0

    def db(self, t):
        b = int(t // self.coh)
        if b != self.block:
            self.block, self.value = b, self.rng.gauss(0, self.sigma)
        return self.value


def sinr_db(signal_dbm, noise_dbm, interferers_dbm=()):
    n_lin = 10 ** (noise_dbm / 10) + sum(10 ** (i / 10) for i in interferers_dbm)
    return signal_dbm - 10 * math.log10(n_lin)


def packet_error_prob(ber, bits):
    return 1 - (1 - ber) ** bits


def rician_outage_mc(k_factor_db, snr_mean_db, threshold_db, n=20000, seed=0):
    """Monte-Carlo outage probability P(SNR < threshold) (used in tests/validation)."""
    fp = FadingProcess(k_factor_db, rng=random.Random(seed))
    out = 0
    for _ in range(n):
        fp.g = fp._cn()
        out += 10 * math.log10(max(abs(fp.sample(fp.t)) ** 2, 1e-12)) + snr_mean_db < threshold_db
    return out / n


def rayleigh_outage_exact(snr_mean_db, threshold_db):
    return 1 - math.exp(-10 ** ((threshold_db - snr_mean_db) / 10))


def ergodic_capacity_mc(snr_mean_db, k_factor_db=None, n=20000, seed=0):
    rng = np.random.default_rng(seed)
    k = 0.0 if k_factor_db is None else 10 ** (k_factor_db / 10)
    g = (rng.normal(size=n) + 1j * rng.normal(size=n)) / math.sqrt(2)
    h = math.sqrt(k / (k + 1)) + math.sqrt(1 / (k + 1)) * g
    return float(np.mean(np.log2(1 + 10 ** (snr_mean_db / 10) * np.abs(h) ** 2)))
