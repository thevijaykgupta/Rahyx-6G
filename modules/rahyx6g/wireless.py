"""Wireless RAHYX-6G scenarios: the existing simulator with PhyLinks (configs/rahyx6g_wireless.json).

Topology: 4x4 AP mesh (n{r}_{c}) on a square grid with `spacing_m`; source n0_0. Destination is
either AP n3_3 (static) or a mobile UE "ue" (random waypoint over the grid area) that attaches
to its serving AP through access links (only the serving AP's access link is usable).
A seeded fraction of mesh links is blocked (extra `blockage_db`, Rayleigh fading); with RIS
enabled, a RIS is placed next to every blocked link (offset perpendicular to the link midpoint).
Optional co-channel interferers, a malicious relay and a satellite (NTN) backup path.
Everything is seeded; the same seed yields the same geometry, blockage, mobility and fading.
"""
import json
import math
import os
import random

import numpy as np

from modules.rahyx6g.controller import make_policy
from modules.rahyx6g.phy.link import PhyConfig, PhyLink
from modules.rahyx6g.phy.mobility import RandomWaypoint
from modules.rahyx6g.phy.ris import RIS
from modules.rahyx6g.phy.world import WirelessWorld
from modules.rahyx6g.scenario import detection_metrics
from modules.rahyx6g.sim import Link, Network, build_topology
from modules.rahyx6g.transport import Transfer
from modules.rahyx6g.trust import LinkEstimator, TrustModel

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONFIG_PATH = os.path.join(ROOT, "configs", "rahyx6g_wireless.json")


def load_config(path=CONFIG_PATH):
    with open(path) as f:
        return json.load(f)


def build(variant, seed, cfg=None):
    """Returns (net, src, dst, world, info) for a named variant of the wireless config."""
    cfg = cfg or load_config()
    v = {**cfg["defaults"], **cfg["variants"][variant]}
    if v.get("channel") == "gilbert_elliott":
        net, src, dst = build_topology("grid", 16, seed=seed, link_kw=v.get("ge_link", {}))
        return net, src, dst, None, {"variant": variant, "channel": "gilbert_elliott"}
    rng = random.Random(seed)
    net = Network(seed)
    net.energy_model = "airtime"   # every link (PhyLink and satellite) uses the same airtime energy model
    side, sp = 4, v["spacing_m"]
    names = [f"n{r}_{c}" for r in range(side) for c in range(side)]
    pos = {f"n{r}_{c}": (c * sp, r * sp) for r in range(side) for c in range(side)}
    mobility, ue = {}, None
    if v.get("mobile_ue"):
        ue = "ue"
        mobility[ue] = RandomWaypoint((0, 0, (side - 1) * sp, (side - 1) * sp), tuple(v["ue_speed_mps"]), (0.0, 1.0),
                                      v["duration_s"] + 20, seed=seed + 1000)
    pc = PhyConfig(f_hz=v["f_hz"], bandwidth_hz=v["bandwidth_hz"], tx_power_dbm=v["tx_power_dbm"],
                   noise_figure_db=v["noise_figure_db"], n_tx=v["n_elements"], n_rx=v["n_elements"],
                   k_factor_db=v["k_factor_db"], shadow_sigma_db=v["shadow_sigma_db"], ber_target=v["ber_target"],
                   interferers=v["interferers"], interferer_activity=v["interferer_activity"], ris_bits=v.get("ris_bits"),
                   rate_cap_bps=v.get("rate_cap_bps"))
    acc = PhyConfig(**{**pc.__dict__, "n_rx": v.get("ue_elements", 1)})
    irng = random.Random(seed + 2000)
    interferers = [(irng.uniform(0, (side - 1) * sp), irng.uniform(0, (side - 1) * sp)) for _ in range(v["interferers"])]
    world = WirelessWorld(pos | ({} if ue is None else {}), mobility, interferers, aps=names if ue else (), ue=ue,
                          beam_mode=v.get("beam_mode", "tracking"), n_ap_elements=v["n_elements"],
                          ho_kwargs=v.get("handover", {}), ap_cfg=acc)
    for nm in names + ([ue] if ue else []):
        net.add_node(nm, energy_j=v["energy_j"])
    blocked = []
    for r in range(side):
        for c in range(side):
            for (r2, c2) in ((r, c + 1), (r + 1, c)):
                if r2 >= side or c2 >= side:
                    continue
                a, b = f"n{r}_{c}", f"n{r2}_{c2}"
                if v.get("blockage_mode") == "cut":   # every vertical link between rows 1 and 2: unavoidable
                    blk = v["blockage_db"] if (r, r2) == (1, 2) else 0.0
                else:
                    blk = v["blockage_db"] if rng.random() < v["blockage_fraction"] else 0.0
                ris = None
                if blk and v.get("ris_elements"):
                    pa, pb = np.array(pos[a]), np.array(pos[b])
                    mid, d = (pa + pb) / 2, (pb - pa) / np.linalg.norm(pb - pa)
                    ris = RIS(mid + np.array([-d[1], d[0]]) * v["ris_offset_m"], v["ris_elements"], v["f_hz"],
                              orientation_rad=math.atan2(d[1], d[0]), planar=True)
                if blk:
                    blocked.append((a, b))
                for x, y in ((a, b), (b, a)):
                    net.links[(x, y)] = PhyLink(x, y, random.Random(net.rng.random()), world, pc, blk, ris)
                    net.g.add_edge(x, y)
    if ue:
        for ap in names:
            for x, y in ((ap, ue), (ue, ap)):
                net.links[(x, y)] = PhyLink(x, y, random.Random(net.rng.random()), world, acc, 0.0, None, access_ap=ap)
                net.g.add_edge(x, y)
        t = 0.0
        while t < v["duration_s"] + 15:  # handover state machine runs on its own 10 ms measurement clock
            net.events.schedule(t, world.serving, t)
            t += 0.01
    if v.get("malicious"):
        node = v["malicious"]
        net.nodes[node].role, net.nodes[node].drop_prob, net.nodes[node].attack_start = "malicious", 0.9, 5.0
    if v.get("ntn"):
        s = v["ntn"]
        net.add_node("sat", energy_j=1e9)
        down = [(t0, t0 + s["outage_s"]) for t0 in np.arange(s["period_s"] - s["outage_s"], v["duration_s"] + 20, s["period_s"])]
        for gw in s["gateways"] + ([] if not ue else []):
            net.add_link(gw, "sat", prop_s=s["prop_s"], bandwidth_bps=s["bandwidth_bps"], loss_good=s["loss"], loss_bad=s["loss"],
                         ber_good=1e-8, ber_bad=1e-8)
            for k in ((gw, "sat"), ("sat", gw)):
                net.links[k].down = list(down)
                net.links[k].tx_power_dbm = s["tx_power_dbm"]
    if v.get("fail_node"):
        node, t0 = v["fail_node"]
        net.nodes[node].down = [(t0, math.inf)]
    dst = ue if ue else "n3_3"
    return net, "n0_0", dst, world, {"variant": variant, "blocked_links": blocked, "cfg": v}


def run(variant, policy_name, seed, payloads, cfg=None, interval_s=None, slice_name=None):
    """Run one message series; returns per-message results, link/PHY stats and handover/beam stats."""
    cfg = cfg or load_config()
    v = {**cfg["defaults"], **cfg["variants"][variant]}
    net, src, dst, world, info = build(variant, seed, cfg)
    trust, est, log = TrustModel(), LinkEstimator(), []
    pkw = dict(v.get("policy_kw", {}))
    if slice_name:
        pkw.update(cfg["slices"][slice_name]["policy_kw"])
    policy = make_policy(policy_name, est, trust, log, **pkw)
    transfers = []
    interval = interval_s or v.get("interval_s", 2.5)

    def launch(i, t):
        tr = Transfer(net, src, dst, payloads[i], policy, trust, est, log, t, i)
        transfers.append(tr)
        tr.start()

    for i in range(len(payloads)):
        net.events.schedule(1.0 + i * interval, launch, i, 1.0 + i * interval)
    end = 1.0 + len(payloads) * interval + policy.deadline_s + 5
    net.events.run(until=end)
    msgs = [tr.result() for tr in transfers]
    phy = [lk for lk in net.links.values() if hasattr(lk, "cfg")]
    snr_n = sum(lk.stats["snr_n"] for lk in phy)
    out = {"variant": variant, "policy": policy_name, "seed": seed, "messages": msgs, "log": log, "info": info,
           "detection": detection_metrics(trust, net, {"malicious": [v["malicious"]] if v.get("malicious") else [],
                                                       "unreliable": [], "attack_start": 5.0}, end),
           "phy": {"mean_sinr_db": sum(lk.stats["snr_sum"] for lk in phy) / snr_n if snr_n else None,
                   "mean_bits_per_symbol": sum(lk.stats["mod_bits"] for lk in phy) / snr_n if snr_n else None,
                   "raw_ber": (sum(lk.stats["bits_err"] for lk in phy) /
                               max(1, sum(lk.stats["bits_err"] + lk.stats["bits_ok"] for lk in phy))) if phy else None,
                   "outage_tx": sum(lk.stats["outage"] for lk in phy), "tx": sum(lk.stats["tx"] for lk in phy)},
           "net": net, "world": world}
    if world is not None and world.handover is not None:
        ho = world.handover
        tr_stats = [tr.stats for tr in world.trackers.values()]
        q = sum(s["queries"] for s in tr_stats)
        out["mobility"] = {**ho.stats, "events": ho.events,
                           "handover_success_rate": 1 - ho.stats["failures"] / ho.stats["handovers"] if ho.stats["handovers"] else None,
                           "beam_alignment_rate": sum(s["aligned"] for s in tr_stats) / q if q else None,
                           "full_sweeps": sum(s["full_sweeps"] for s in tr_stats),
                           "availability": 1 - ho.stats["interruption_s"] / end}
    return out


def ue_link_timeline(variant, seed, cfg=None, dt=0.1):
    """UE position, serving AP and serving-link SINR over time (for the dashboard)."""
    cfg = cfg or load_config()
    net, src, dst, world, info = build(variant, seed, cfg)
    if world is None or world.ue is None:
        return []
    v = info["cfg"]
    out, t = [], 0.0
    while t < v["duration_s"]:
        s = world.serving(t)
        p = world.pos("ue", t)
        sinr = net.links[(s, "ue")].sinr_db(t) if s else None
        out.append({"t": round(t, 2), "x": float(p[0]), "y": float(p[1]), "serving": s,
                    "sinr_db": None if sinr is None or sinr == -math.inf else round(sinr, 2)})
        t += dt
    return out, world.handover.events, world.handover.stats
