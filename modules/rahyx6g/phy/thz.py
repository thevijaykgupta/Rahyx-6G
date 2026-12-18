"""THz / mmWave link budget.

Path loss = free-space (Friis) + molecular absorption.
* FSPL(f, d) = 20 log10(4 pi d f / c)                                    [dB]
* Molecular absorption (100-450 GHz): six-line water-vapour model of Kokkoniemi, Lehtomaki &
  Juntti, EURASIP JWCN 2021, doi:10.1186/s13638-021-01974-8 (see absorption_coeff).
      kappa(f, mu) = sum_i y_i(f, mu) + g(f, mu)            [1/m]
      y_i = A_i(mu) / (B_i(mu) + (f/(100c) - p_i)^2),  g = mu/0.0157 (2e-4 + a f^b)
      mu = (phi/100) p_w(T, p) / p, p_w from the Buck equation [hPa]
  (Before 2026-11-11 an unverified two-line 325/380 GHz form was used; at 300 GHz/15 m it
  differs by < 0.005 dB, so the recorded experiments are unaffected. See docs/RESEARCH_AUDIT.md.)
  Absorption loss = 10 log10(e) * kappa * d  [dB]. Outside 100-450 GHz the model is not
  valid; below 100 GHz absorption is set to a configurable constant (default 0 dB/km),
  i.e. oxygen/rain attenuation are NOT modelled.
* Noise power N = k T B, plus receiver noise figure.
* SNR = Pt + Gt + Gr - PL - N;  capacity C = B log2(1 + SNR)  (Shannon bound).
"""
import math

C = 299_792_458.0
K_B = 1.380649e-23


def fspl_db(f_hz, d_m):
    return 20 * math.log10(4 * math.pi * max(d_m, 1e-3) * f_hz / C)


def water_vapour_mixing_ratio(rel_humidity_pct=50.0, temp_c=25.0, pressure_hpa=1013.25):
    p_w = 6.1121 * (1.0007 + 3.46e-6 * pressure_hpa) * math.exp(17.502 * temp_c / (240.97 + temp_c))
    return (rel_humidity_pct / 100.0) * p_w / pressure_hpa


def absorption_coeff(f_hz, mu):
    """Molecular absorption coefficient kappa [1/m], 100-450 GHz.

    Six-line model of Kokkoniemi, Lehtomaki & Juntti, "A line-of-sight channel model for the
    100-450 gigahertz frequency band", EURASIP J. Wireless Commun. Netw. 2021:88,
    doi:10.1186/s13638-021-01974-8, eqs. (5)-(11): lines at 119, 183, 325, 380, 439, 448 GHz.
    """
    if not 100e9 <= f_hz <= 450e9:
        raise ValueError("absorption model valid for 100-450 GHz")
    x = f_hz / (100 * C)                                  # wavenumber in cm^-1
    lines = [
        (5.159e-5 * (1 - mu) * (-6.65e-5 * (1 - mu) + 0.0159), (-2.09e-4 * (1 - mu) + 0.05) ** 2, 3.96),
        (0.1925 * mu * (0.1350 * mu + 0.0318), (0.4241 * mu + 0.0998) ** 2, 6.11),
        (0.2251 * mu * (0.1314 * mu + 0.0297), (0.4127 * mu + 0.0932) ** 2, 10.84),
        (2.053 * mu * (0.1717 * mu + 0.0306), (0.5394 * mu + 0.0961) ** 2, 12.68),
        (0.177 * mu * (0.0832 * mu + 0.0213), (0.2615 * mu + 0.0668) ** 2, 14.65),
        (2.146 * mu * (0.1206 * mu + 0.0277), (0.3789 * mu + 0.0871) ** 2, 14.94),
    ]
    y = sum(num / (den + (x - p) ** 2) for num, den, p in lines)
    g = mu / 0.0157 * (2e-4 + 0.915e-112 * f_hz ** 9.42)
    return y + g


def absorption_db(f_hz, d_m, rel_humidity_pct=50.0, temp_c=25.0, pressure_hpa=1013.25, below_100ghz_db_per_km=0.0):
    if f_hz < 100e9:
        return below_100ghz_db_per_km * d_m / 1000.0
    mu = water_vapour_mixing_ratio(rel_humidity_pct, temp_c, pressure_hpa)
    return 10 * math.log10(math.e) * absorption_coeff(f_hz, mu) * d_m


def path_loss_db(f_hz, d_m, **atm):
    return fspl_db(f_hz, d_m) + absorption_db(f_hz, d_m, **atm)


def noise_dbm(bandwidth_hz, noise_figure_db=10.0, temp_k=290.0):
    return 10 * math.log10(K_B * temp_k * bandwidth_hz * 1000) + noise_figure_db


class LinkBudget:
    """Point-to-point link budget; gains in dBi, powers in dBm."""

    def __init__(self, f_hz=140e9, bandwidth_hz=2e9, tx_power_dbm=20.0, noise_figure_db=10.0,
                 rel_humidity_pct=50.0, temp_c=25.0, snr_min_db=0.0):
        self.f_hz, self.bandwidth_hz, self.tx_power_dbm = f_hz, bandwidth_hz, tx_power_dbm
        self.noise_figure_db, self.snr_min_db = noise_figure_db, snr_min_db
        self.atm = {"rel_humidity_pct": rel_humidity_pct, "temp_c": temp_c}

    @property
    def wavelength(self):
        return C / self.f_hz

    def evaluate(self, d_m, gt_dbi=0.0, gr_dbi=0.0, extra_loss_db=0.0):
        pl = fspl_db(self.f_hz, d_m)
        ab = absorption_db(self.f_hz, d_m, **self.atm)
        prx = self.tx_power_dbm + gt_dbi + gr_dbi - pl - ab - extra_loss_db
        n = noise_dbm(self.bandwidth_hz, self.noise_figure_db)
        snr = prx - n
        cap = self.bandwidth_hz * math.log2(1 + 10 ** (snr / 10))
        return {"d_m": float(d_m), "fspl_db": float(pl), "absorption_db": float(ab), "prx_dbm": float(prx),
                "noise_dbm": float(n), "snr_db": float(snr), "capacity_bps": float(cap),
                "spectral_eff_bps_hz": float(cap / self.bandwidth_hz), "feasible": bool(snr >= self.snr_min_db)}

    def max_range_m(self, gt_dbi=0.0, gr_dbi=0.0, extra_loss_db=0.0, d_max=10_000.0):
        """Largest distance with SNR >= snr_min (bisection; path loss is monotone in d)."""
        if not self.evaluate(1.0, gt_dbi, gr_dbi, extra_loss_db)["feasible"]:
            return 0.0
        lo, hi = 1.0, d_max
        if self.evaluate(hi, gt_dbi, gr_dbi, extra_loss_db)["feasible"]:
            return hi
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if self.evaluate(mid, gt_dbi, gr_dbi, extra_loss_db)["feasible"] else (lo, mid)
        return lo
