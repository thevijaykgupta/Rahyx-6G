"""Packet transport over the simulated network.

Packet = header (20 B: msg id, seq, n_data, group, CRC32) + payload chunk.
* Bit errors from the channel are applied to the actual bytes; the receiver checks the
  per-packet CRC32 and discards corrupted packets (counted separately from losses).
* Optional XOR-parity FEC: one parity packet per group of k data packets; the receiver
  rebuilds one missing data packet per group.
* Selective-repeat ARQ in rounds: after each round the source learns (after one route
  latency, feedback assumed delivered) which data packets are still missing.
* Reassembly checks the SHA-256 of the whole message, so a failed or corrupted
  transfer can never be reported as successful.
"""
import hashlib
import random
import zlib

from modules.rahyx6g.phy import fec

HEADER_BYTES = 20
PA_EFFICIENCY = 0.3     # power-amplifier efficiency (airtime energy model)
CIRCUIT_W = 0.2         # transceiver circuit power while transmitting/receiving (airtime energy model)


def packetize(data: bytes, size: int):
    return [data[i:i + size] for i in range(0, len(data), size)] or [b""]


def xor_parity(chunks, size):
    acc = bytearray(size)
    for c in chunks:
        for i, b in enumerate(c):
            acc[i] ^= b
    return bytes(acc)


def flip_bits(payload: bytes, n_err: int, rng: random.Random) -> bytes:
    if not n_err or not payload:
        return payload
    b = bytearray(payload)
    for _ in range(n_err):
        pos = rng.randrange(len(b) * 8)
        b[pos // 8] ^= 1 << (pos % 8)
    return bytes(b)


class Transfer:
    """Transfers one message from src to dst; the policy chooses route and reliability per round."""

    def __init__(self, net, src, dst, data: bytes, policy, trust, links, log, t0, msg_id, flow_tag="rahyx"):
        self.net, self.src, self.dst, self.data = net, src, dst, data
        self.policy, self.trust, self.links, self.log = policy, trust, links, log
        self.t0, self.msg_id, self.rng = t0, msg_id, random.Random(net.rng.random())
        self.digest = hashlib.sha256(data).hexdigest()
        self.received, self.done_time, self.round = {}, None, 0
        self.stats = {"packets_sent": 0, "packets_received_ok": 0, "lost": 0, "congestion": 0, "node_down": 0,
                      "link_down": 0, "malicious_drop": 0, "corrupt_discarded": 0, "corrupted_bits": 0,
                      "retransmissions": 0, "parity_sent": 0, "fec_recovered": 0, "bytes_on_air": 0,
                      "outage": 0, "rs_corrected_bytes": 0, "rs_failed": 0, "airtime_s": 0.0,
                      "energy_j": 0.0, "routes": [], "rounds": 0, "feedback_bytes": 0}
        self.decision = None

    # ---------------- rounds ----------------
    def start(self):
        self.decision = self.policy.decide(self, self.t0)
        self.chunks = packetize(self.data, self.decision["packet_size"])
        self.n = len(self.chunks)
        self._send_round(list(range(self.n)), self.t0)

    def _send_round(self, missing, t):
        d = self.decision
        self.round += 1
        self.stats["rounds"] = self.round
        route = d["route"]
        self.stats["routes"].append(route)
        routes = [route] + ([d["route2"]] if d.get("dual") and d.get("route2") else [])
        if route is None:
            self.log.append({"t": t, "msg": self.msg_id, "event": "no_route"})
            retry = getattr(self.policy, "retry_no_route_s", None)
            if retry and t + retry - self.t0 <= d["deadline_s"]:
                self.round -= 1          # a round without a route does not count
                self.net.events.schedule(t + retry, self._retry_route, missing, t + retry)
            return
        if self.round > 1:
            self.stats["retransmissions"] += len(missing)
        k = d["fec_k"]
        sends = [("d", i, None) for i in missing]
        if k:
            groups = sorted({i // k for i in missing})
            for gidx in groups:
                members = list(range(gidx * k, min(self.n, (gidx + 1) * k)))
                sends.append(("p", gidx, members))
        pace = d["pace_s"]
        for j, (kind, idx, members) in enumerate(sends):
            if kind == "d":
                body = self.chunks[idx]
            else:
                body = xor_parity([self.chunks[m] for m in members], d["packet_size"])
                self.stats["parity_sent"] += 1
            crc = zlib.crc32(body)
            nsym = d.get("rs_nsym", 0)
            if nsym:  # per-packet Reed-Solomon (corrects byte errors instead of discarding the packet)
                body = fec.encode(body, nsym)
            pkt = {"kind": kind, "idx": idx, "members": members, "body": body, "crc": crc, "rs": nsym,
                   "size": len(body) + HEADER_BYTES, "bits": 0}
            self.stats["packets_sent"] += 1
            ts = t + j * pace
            for rt in routes:  # multi-connectivity: duplicate on a node-disjoint second route
                self.net.events.schedule(ts, self._hop, pkt, rt, 0, ts)
        rtt = self.policy.route_latency(route, d["packet_size"], self.net) * 2
        end = t + len(sends) * pace + rtt + 0.05
        self.net.events.schedule(end, self._end_round, end)

    def _retry_route(self, missing, t):
        if self.done_time is None:
            self.decision = self.policy.decide(self, t, retransmit=self.round > 0, missing=len(missing))
            self._send_round(missing, t)

    def _end_round(self, t):
        if self.done_time is not None:
            return
        missing = [i for i in range(self.n) if i not in self.received]
        self.stats["feedback_bytes"] += HEADER_BYTES + 2 * len(missing)
        if not missing:
            return
        if self.round >= self.decision["max_rounds"] or t - self.t0 > self.decision["deadline_s"]:
            self.log.append({"t": t, "msg": self.msg_id, "event": "give_up", "missing": len(missing)})
            return
        self.decision = self.policy.decide(self, t, retransmit=True, missing=len(missing))
        self._send_round(missing, t)

    # ---------------- hop-by-hop forwarding ----------------
    def _hop(self, pkt, route, i, t):
        u, v = route[i], route[i + 1]
        nu, nv = self.net.nodes[u], self.net.nodes[v]
        if not nu.alive(t):
            self.stats["node_down"] += 1
            return
        if i > 0:  # u is a relay: forward or (malicious) drop, observed by route[i-1]'s watchdog
            dropped = pkt["kind"] in ("d", "p") and nu.drops_data(self.rng, t)
            if self.rng.random() < self.policy.p_overhear:
                self.trust.observe(u, not dropped, t)
            if dropped:
                self.stats["malicious_drop"] += 1
                return
        bits = pkt["size"] * 8
        link = self.net.links[(u, v)]
        # one energy methodology per network: "airtime" (all links: (P_tx/eta + P_circ) * airtime at
        # the sender, P_circ * airtime at the receiver) for wireless scenarios; legacy per-bit model otherwise
        airtime_model = hasattr(link, "cfg") or getattr(self.net, "energy_model", "bit") == "airtime"
        if not airtime_model:
            self.stats["energy_j"] += nu.spend(bits, tx=True)
        self.stats["bytes_on_air"] += pkt["size"]
        arr, outcome, n_err = link.transmit(t, pkt["size"])
        if airtime_model:
            if outcome == "congestion":          # dropped at the queue: never transmitted, no energy
                airtime = 0.0
            elif hasattr(link, "cfg"):
                airtime = link.last_airtime
            else:
                airtime = bits / link.bandwidth_bps
            p_tx_dbm = link.cfg.tx_power_dbm if hasattr(link, "cfg") else getattr(link, "tx_power_dbm", 20.0)
            e = (10 ** (p_tx_dbm / 10) / 1000 / PA_EFFICIENCY + CIRCUIT_W) * airtime
            nu.spent_j += e
            self.stats["energy_j"] += e
            self.stats["airtime_s"] += airtime
        if arr is not None and not nv.alive(arr):
            arr, outcome = None, "node_down"
        if outcome != "congestion":
            self.links.observe((u, v), arr is not None, t)
        if arr is None:
            self.stats["lost" if outcome == "lost" else outcome] += 1
            return
        if airtime_model:
            e = CIRCUIT_W * airtime
            nv.spent_j += e
            self.stats["energy_j"] += e
        else:
            self.stats["energy_j"] += nv.spend(bits, tx=False)
        if n_err:
            pkt = dict(pkt, body=flip_bits(pkt["body"], n_err, self.rng), bits=pkt["bits"] + n_err)
        if v == route[-1]:
            self._deliver(pkt, arr)
        else:
            self.net.events.schedule(arr, self._hop, pkt, route, i + 1, arr)

    def _deliver(self, pkt, t):
        if pkt.get("rs"):
            try:
                body, fixed = fec.decode(pkt["body"], pkt["rs"])
                self.stats["rs_corrected_bytes"] += fixed
                pkt = dict(pkt, body=body)
            except ValueError:
                self.stats["rs_failed"] += 1
        if zlib.crc32(pkt["body"]) != pkt["crc"]:
            self.stats["corrupt_discarded"] += 1
            self.stats["corrupted_bits"] += pkt["bits"]
            return
        self.stats["packets_received_ok"] += 1
        if pkt["kind"] == "d":
            self.received.setdefault(pkt["idx"], pkt["body"])
        else:
            self.parity = getattr(self, "parity", {})
            self.parity[pkt["idx"]] = (pkt["members"], pkt["body"])
        self._try_fec()
        if len(self.received) == self.n and self.done_time is None:
            self.done_time = t

    def _try_fec(self):
        for gidx, (members, body) in list(getattr(self, "parity", {}).items()):
            miss = [m for m in members if m not in self.received]
            if len(miss) == 1:
                rec = xor_parity([body] + [self.received[m] for m in members if m != miss[0]],
                                 self.decision["packet_size"])
                self.received[miss[0]] = rec[:len(self.chunks[miss[0]])]
                self.stats["fec_recovered"] += 1

    # ---------------- outcome ----------------
    def result(self):
        data = b"".join(self.received[i] for i in range(self.n)) if len(self.received) == self.n else None
        ok = data is not None and hashlib.sha256(data).hexdigest() == self.digest
        latency = (self.done_time - self.t0) if ok else None
        s = dict(self.stats)
        s.update({
            "msg_id": self.msg_id, "n_data_packets": self.n, "delivered": ok, "data": data if ok else None,
            "latency_s": latency,
            "pdr": s["packets_received_ok"] / s["packets_sent"] if s["packets_sent"] else 0.0,
            "goodput_bps": len(self.data) * 8 / latency if ok and latency else 0.0,
            "overhead_ratio": (s["bytes_on_air"] + s["feedback_bytes"]) / max(1, len(self.data)),
            "route_changes": sum(1 for a, b in zip(s["routes"], s["routes"][1:]) if a != b),
            "decision": {k: v for k, v in self.decision.items() if k != "reason_inputs"},
        })
        return s
