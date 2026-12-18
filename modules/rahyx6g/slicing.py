"""Network slicing on the wireless RAHYX-6G network: eMBB, URLLC and mMTC flows share one network.

Slice-aware mode: each slice has its own controller instance (target, deadline, RS / dual-path
options from configs/rahyx6g_wireless.json "slices"), plus admission control. Slice-agnostic
mode: every flow uses the variant's default controller. Trust and link estimates are shared.

Admission control (URLLC/mMTC, slice-aware only): a message is admitted only if the predicted
first-hop queueing delay plus the controller's expected latency fits the slice deadline;
rejected messages are counted (not silently dropped).

QoS success = delivered (SHA-256 verified) AND latency <= slice deadline.
"""
import random

from modules.rahyx6g import wireless as w
from modules.rahyx6g.controller import make_policy
from modules.rahyx6g.transport import Transfer
from modules.rahyx6g.trust import LinkEstimator, TrustModel

SLICE_INTERVAL = {"eMBB": 2.5, "URLLC": 0.5, "mMTC": 1.0}


def run(variant, seed, slice_aware=True, duration_s=30.0, cfg=None):
    cfg = cfg or w.load_config()
    v = {**cfg["defaults"], **cfg["variants"][variant]}
    net, src, dst, world, info = w.build(variant, seed, cfg)
    trust, est, log = TrustModel(), LinkEstimator(), []
    rng = random.Random(seed + 77)
    policies, results, rejected = {}, {s: [] for s in cfg["slices"]}, {s: 0 for s in cfg["slices"]}
    for s, sc in cfg["slices"].items():
        kw = dict(v.get("policy_kw", {}))
        if slice_aware:
            kw.update(sc["policy_kw"])
        policies[s] = make_policy("D", est, trust, log, **kw)

    def launch(s, i, t):
        pol = policies[s]
        data = rng.randbytes(cfg["slices"][s]["payload_bytes"])
        tr = Transfer(net, src, dst, data, pol, trust, est, log, t, f"{s}-{i}")
        if slice_aware and s != "eMBB":
            route, _ = pol.route(net, src, dst, t)
            first = net.links[(route[0], route[1])] if route and len(route) > 1 else None
            backlog = max(0.0, first.busy_until - t) if first else 0.0
            if route is None or backlog + 2 * pol.route_latency(route, len(data), net) > pol.deadline_s:
                rejected[s] += 1
                return
        results[s].append(tr)
        tr.start()

    for s, iv in SLICE_INTERVAL.items():
        i, t = 0, 1.0 + rng.random() * iv
        while t < duration_s:
            net.events.schedule(t, launch, s, i, t)
            i, t = i + 1, t + iv
    net.events.run(until=duration_s + 15)
    out = {}
    for s, trs in results.items():
        dl = cfg["slices"][s]["policy_kw"]["deadline_s"]
        res = [tr.result() for tr in trs]
        offered = len(res) + rejected[s]
        ok = [r for r in res if r["delivered"] and r["latency_s"] <= dl]
        out[s] = {"offered": offered, "admitted": len(res), "rejected": rejected[s],
                  "qos_success_rate": len(ok) / offered if offered else None,
                  "delivered_rate": sum(r["delivered"] for r in res) / offered if offered else None,
                  "mean_latency_s": (sum(r["latency_s"] for r in res if r["delivered"]) /
                                     max(1, sum(r["delivered"] for r in res))),
                  "energy_j": sum(r["energy_j"] for r in res),
                  "dual_used": sum(bool(r["decision"].get("dual")) for r in res),
                  "rs_used": sum(bool(r["decision"].get("rs_nsym")) for r in res)}
    return out
