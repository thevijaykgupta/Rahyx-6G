"""Event-level instrumentation for Phase 3 (does not modify transport.py).

Transfer3 subclasses transport.Transfer and counts, from the actual simulation events, every packet copy that leaves the
source, every copy that reaches the destination, every CRC-accepted copy and every first-time data packet. These counts
are used to (a) define corrected loss metrics with explicit denominators and (b) cross-check the counters that Transfer
itself keeps (tests/test_phase3_metrics.py).

Definitions (per message; run-level values are sums over the messages of a run):
  offered_pkts      n_data_packets: distinct data packets the message consists of (denominator of residual loss)
  tx_pkts           stats['packets_sent']: logical packets handed to the network by the source (data + parity,
                    original + retransmitted rounds; a dual-path duplicate is NOT counted again)
  tx_copies         copies leaving the source = tx_pkts + dual-path duplicates (counted at the first hop of every route)
  copies_arrived    copies that reached the destination node (before RS/CRC)
  copies_ok         copies accepted by the destination (RS/CRC passed)  == stats['packets_received_ok']
  copies_dropped    tx_copies - copies_ok   (lost, congested, node/link down, malicious drop, discarded corrupt)
  retx_pkts         stats['retransmissions']: data packets re-sent in rounds > 1 (parity excluded)
  delivered_pkts    distinct data packets present at the destination when the transfer ended (direct + FEC-recovered)
  delivered_bytes   payload bytes of those packets; payload_bytes = offered payload (identical for every policy)
NOTE: offered_pkts depends on the packet size the policy chooses (256/512/1024 B), so per-packet ratios are NOT comparable
across policies. The method-independent denominator for end-to-end loss is the offered payload in bytes.
"""
from collections import Counter

from modules.rahyx6g.transport import Transfer


class Transfer3(Transfer):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.ev = Counter()

    def _hop(self, pkt, route, i, t):
        if i == 0:
            self.ev["copies_tx"] += 1
            self.ev["copies_tx_data" if pkt["kind"] == "d" else "copies_tx_parity"] += 1
        super()._hop(pkt, route, i, t)

    def _deliver(self, pkt, t):
        self.ev["copies_arrived"] += 1
        before_ok = self.stats["packets_received_ok"]
        before_new = len(self.received)
        super()._deliver(pkt, t)
        if self.stats["packets_received_ok"] > before_ok:
            self.ev["copies_ok"] += 1
        if pkt["kind"] == "d" and len(self.received) > before_new:
            self.ev["first_data_ok"] += 1

    def result(self):
        r = super().result()
        e = self.ev
        r.update({"ev_copies_tx": e["copies_tx"], "ev_copies_arrived": e["copies_arrived"], "ev_copies_ok": e["copies_ok"],
                  "ev_first_data_ok": e["first_data_ok"], "ev_delivered_pkts": len(self.received),
                  "ev_copies_tx_data": e["copies_tx_data"], "ev_copies_tx_parity": e["copies_tx_parity"],
                  "ev_delivered_bytes": sum(len(v) for v in self.received.values()), "ev_payload_bytes": len(self.data)})
        return r


def corrected_metrics(msgs):
    """Run-level corrected metrics from Transfer3 results. All ratios have explicit denominators (see module doc)."""
    offered = sum(m["n_data_packets"] for m in msgs)
    tx_pkts = sum(m["packets_sent"] for m in msgs)
    tx_copies = sum(m["ev_copies_tx"] for m in msgs)
    copies_ok = sum(m["ev_copies_ok"] for m in msgs)
    delivered = sum(m["ev_delivered_pkts"] for m in msgs)
    retx = sum(m["retransmissions"] for m in msgs)
    mal = sum(m["malicious_drop"] for m in msgs)
    return {
        "offered_pkts": offered, "tx_pkts": tx_pkts, "tx_copies": tx_copies, "copies_ok": copies_ok,
        "copies_dropped": tx_copies - copies_ok, "retx_pkts": retx, "delivered_pkts": delivered,
        "residual_loss": 1 - sum(m["ev_delivered_bytes"] for m in msgs) / max(1, sum(m["ev_payload_bytes"] for m in msgs)),
        # ^ end-to-end, after ARQ/FEC, per OFFERED PAYLOAD BYTE (method-independent denominator)
        "copy_loss_rate": 1 - copies_ok / tx_copies if tx_copies else None,         # per transmitted copy, in [0, 1]
        "tx_copies_per_msg": tx_copies / len(msgs) if msgs else None,               # per offered message (method-independent)
        "mal_drops": mal, "mal_exposure_copy": mal / tx_copies if tx_copies else None,   # fraction of transmitted copies dropped by malicious relays
        "mal_drops_per_msg": mal / len(msgs) if msgs else None,
    }
