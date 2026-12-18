"""Discrete-event network model: event queue, links, nodes, failures, background traffic.

Model summary (all assumptions are listed in docs/RAHYX6G.md):
* Link = directed edge with a two-state Gilbert-Elliott channel (GOOD/BAD, exponential
  holding times). Each state has a packet-loss probability and a bit-error rate.
  Loss/BER can be scaled over time (`degrade`) to model changing route quality.
* Transmission delay = propagation + size / bandwidth + FIFO queueing (busy-until).
  A packet whose queueing delay would exceed `max_queue_s` is dropped (congestion).
* Background flows inject Poisson packet arrivals along fixed paths and occupy links.
* Node: energy budget (J), radio energy per bit for tx/rx, role:
  benign | unreliable (outgoing links degraded + random short outages) |
  malicious (silently drops a fraction of RAHYX data packets it should forward).
* Failures: scheduled node/link down intervals.
"""
import heapq
import itertools
import math
import random

import networkx as nx


class EventQueue:
    def __init__(self):
        self._q, self._ids, self.now = [], itertools.count(), 0.0

    def schedule(self, t, fn, *args):
        heapq.heappush(self._q, (t, next(self._ids), fn, args))

    def run(self, until=math.inf):
        while self._q and self._q[0][0] <= until:
            t, _, fn, args = heapq.heappop(self._q)
            self.now = t
            fn(*args)
        self.now = max(self.now, min(until, self._q[0][0] if self._q else until))


class Link:
    def __init__(self, u, v, rng, bandwidth_bps=2e6, prop_s=0.002, loss_good=0.01, loss_bad=0.3,
                 ber_good=1e-6, ber_bad=1e-4, mean_good_s=8.0, mean_bad_s=1.0, max_queue_s=0.25):
        self.u, self.v, self.rng = u, v, rng
        self.bandwidth_bps, self.prop_s, self.max_queue_s = bandwidth_bps, prop_s, max_queue_s
        self.loss = {"good": loss_good, "bad": loss_bad}
        self.ber = {"good": ber_good, "bad": ber_bad}
        self.mean = {"good": mean_good_s, "bad": mean_bad_s}
        # separate stream for the channel-state process: identical state trajectories for all
        # policies under the same seed (common random numbers), independent of traffic
        self.state_rng = random.Random(rng.random())
        self.state, self.next_switch = "good", self.state_rng.expovariate(1 / mean_good_s)
        self.busy_until = 0.0
        self.down = []          # (start, end) intervals
        self.ramps = []         # (t0, t1, factor) loss/BER multiplier ramps
        self.stats = {"tx": 0, "lost": 0, "corrupt": 0, "congestion_drop": 0}

    def _advance(self, t):
        while self.next_switch <= t:
            self.state = "bad" if self.state == "good" else "good"
            self.next_switch += self.state_rng.expovariate(1 / self.mean[self.state])

    def factor(self, t):
        f = 1.0
        for t0, t1, k in self.ramps:
            if t >= t1:
                f *= k
            elif t > t0:
                f *= 1 + (k - 1) * (t - t0) / (t1 - t0)
        return f

    def is_down(self, t):
        return any(a <= t < b for a, b in self.down)

    def expected_loss(self, t):
        """Ground-truth stationary loss at time t (used only for evaluation, never by policies)."""
        pg = self.mean["good"] / (self.mean["good"] + self.mean["bad"])
        return min(1.0, (pg * self.loss["good"] + (1 - pg) * self.loss["bad"]) * self.factor(t))

    def transmit(self, t, size_bytes):
        """Returns (arrival_time or None, outcome, n_bit_errors)."""
        self._advance(t)
        start = max(t, self.busy_until)
        if start - t > self.max_queue_s:
            self.stats["congestion_drop"] += 1
            return None, "congestion", 0
        ser = size_bytes * 8 / self.bandwidth_bps
        self.busy_until = start + ser
        self.stats["tx"] += 1
        arrival = start + ser + self.prop_s
        if self.is_down(start):
            self.stats["lost"] += 1
            return None, "link_down", 0
        f = self.factor(start)
        if self.rng.random() < min(1.0, self.loss[self.state] * f):
            self.stats["lost"] += 1
            return None, "lost", 0
        p_bit = min(0.5, self.ber[self.state] * f)
        n_err = _binomial(self.rng, size_bytes * 8, p_bit)
        if n_err:
            self.stats["corrupt"] += 1
        return arrival, "ok", n_err


def _binomial(rng, n, p):
    if p <= 0:
        return 0
    if n * p < 30:  # Poisson approximation, exact enough for small n*p
        k, l, prod = 0, math.exp(-n * p), rng.random()
        while prod > l:
            k += 1
            prod *= rng.random()
        return k
    return max(0, int(round(rng.gauss(n * p, math.sqrt(n * p * (1 - p))))))


class Node:
    def __init__(self, name, role="benign", energy_j=50.0, e_tx_bit=1e-6, e_rx_bit=5e-7,
                 drop_prob=0.0, attack_start=0.0):
        self.name, self.role, self.energy_j = name, role, energy_j
        self.e_tx_bit, self.e_rx_bit = e_tx_bit, e_rx_bit
        self.drop_prob, self.attack_start = drop_prob, attack_start
        self.down = []
        self.spent_j = 0.0

    def alive(self, t):
        return self.energy_j - self.spent_j > 0 and not any(a <= t < b for a, b in self.down)

    def spend(self, bits, tx):
        self.spent_j += bits * (self.e_tx_bit if tx else self.e_rx_bit)
        return bits * (self.e_tx_bit if tx else self.e_rx_bit)

    def drops_data(self, rng, t):
        return self.role == "malicious" and t >= self.attack_start and rng.random() < self.drop_prob


class Network:
    """Directed graph of Nodes and Links plus background traffic."""

    def __init__(self, seed=0):
        self.rng = random.Random(seed)
        self.g = nx.DiGraph()
        self.nodes, self.links = {}, {}
        self.events = EventQueue()

    def add_node(self, name, **kw):
        self.nodes[name] = Node(name, **kw)
        self.g.add_node(name)

    def add_link(self, u, v, bidirectional=True, **kw):
        for a, b in ((u, v), (v, u)) if bidirectional else ((u, v),):
            self.links[(a, b)] = Link(a, b, random.Random(self.rng.random()), **kw)
            self.g.add_edge(a, b)

    def available(self, link, t):
        """Control-plane availability (wireless access links: only the serving AP's link)."""
        lk = self.links[link]
        world = getattr(lk, "world", None)
        return world is None or world.link_usable(lk, t)

    def neighbours(self, u):
        return list(self.g.successors(u))

    def add_background_flow(self, path, rate_pps, size_bytes=1000, start=0.0, end=math.inf):
        rng = random.Random(self.rng.random())

        def arrive(t):
            if t >= end:
                return
            self._bg_hop(path, 0, t, size_bytes)
            nxt = t + rng.expovariate(rate_pps)
            self.events.schedule(nxt, arrive, nxt)
        self.events.schedule(start, arrive, start)

    def _bg_hop(self, path, i, t, size):
        if i >= len(path) - 1:
            return
        u, v = path[i], path[i + 1]
        if not (self.nodes[u].alive(t) and self.nodes[v].alive(t)):
            return
        arr, outcome, _ = self.links[(u, v)].transmit(t, size)
        if arr is not None:
            self.events.schedule(arr, self._bg_hop, path, i + 1, arr, size)


def build_topology(kind="grid", n=16, seed=0, link_kw=None, energy_j=50.0):
    """Reproducible topologies: 'grid' (sqrt(n) x sqrt(n)) or 'random_geometric'."""
    net = Network(seed)
    link_kw = link_kw or {}
    if kind == "grid":
        side = int(round(math.sqrt(n)))
        names = [f"n{r}_{c}" for r in range(side) for c in range(side)]
        for nm in names:
            net.add_node(nm, energy_j=energy_j)
        for r in range(side):
            for c in range(side):
                if c + 1 < side:
                    net.add_link(f"n{r}_{c}", f"n{r}_{c + 1}", **link_kw)
                if r + 1 < side:
                    net.add_link(f"n{r}_{c}", f"n{r + 1}_{c}", **link_kw)
        return net, names[0], names[-1]
    g = nx.random_geometric_graph(n, 0.45, seed=seed)
    while not nx.is_connected(g):
        seed += 1
        g = nx.random_geometric_graph(n, 0.45, seed=seed)
    for i in g.nodes:
        net.add_node(f"n{i}", energy_j=energy_j)
    for a, b in g.edges:
        net.add_link(f"n{a}", f"n{b}", **link_kw)
    far = max(nx.single_source_shortest_path_length(g, 0).items(), key=lambda kv: kv[1])[0]
    return net, "n0", f"n{far}"
