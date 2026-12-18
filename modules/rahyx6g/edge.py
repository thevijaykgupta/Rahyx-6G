"""Edge computing: offloading the RAHYX receiver task (stego extraction + PBKDF2/Fernet decryption).

Latency of executing a task of C cycles with input of B bits:
  local   : C / f_local
  edge e  : B / R_up + RTT_e + W_e + C / f_e      (W_e = M/M/1 queueing delay rho/(mu - lambda)
                                                   with the edge's background utilisation rho)
Device energy:
  local   : kappa * C * f_local^2                 (dynamic CMOS energy, kappa = 1e-27)
  edge e  : (P_tx / eta + P_circ) * B / R_up       (radio only; the device idles while waiting)
Selection: minimum latency subject to an energy budget, else minimum energy. The cycle count is
derived from MEASURED task time on this machine (cpu_s x measured clock), not assumed.
"""
from dataclasses import dataclass

KAPPA = 1e-27


@dataclass
class EdgeNode:
    name: str
    cpu_hz: float
    rtt_s: float
    utilisation: float = 0.0     # background load rho in [0, 1)

    def wait_s(self, task_cycles):
        mu = self.cpu_hz / task_cycles               # tasks/s the node can serve
        lam = self.utilisation * mu
        return 0.0 if self.utilisation <= 0 else (1 / (mu - lam) - 1 / mu) if lam < mu else float("inf")


def options(task_cycles, input_bits, uplink_bps, local_hz, edges, tx_power_w=0.2, pa_eff=0.3, circuit_w=0.2):
    out = [{"where": "local", "latency_s": task_cycles / local_hz,
            "energy_j": KAPPA * task_cycles * local_hz ** 2}]
    up = input_bits / uplink_bps if uplink_bps > 0 else float("inf")
    for e in edges:
        out.append({"where": e.name, "latency_s": up + e.rtt_s + e.wait_s(task_cycles) + task_cycles / e.cpu_hz,
                    "energy_j": (tx_power_w / pa_eff + circuit_w) * up})
    return out


def select(opts, energy_budget_j=None):
    ok = [o for o in opts if energy_budget_j is None or o["energy_j"] <= energy_budget_j]
    return min(ok, key=lambda o: o["latency_s"]) if ok else min(opts, key=lambda o: o["energy_j"])
