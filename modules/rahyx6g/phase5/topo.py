"""Phase 5 topology cells. A cell fixes (topology kind, node count, radius, message interval); everything else (scenario definitions,
policies, metrics, Gilbert-Elliott link parameters) is the unchanged Phase 2/3 code. The topology builder is injected at run time by
replacing `modules.rahyx6g.scenario.build_topology` inside the worker process only; no source file is edited.
For kind 'rgg' the node/link construction equals `sim.build_topology('random_geometric', ...)` for radius 0.45 (checked in tests); only the source/destination rule differs."""
import math

import networkx as nx

from modules.rahyx6g import scenario as sc
from modules.rahyx6g import sim
from modules.rahyx6g.phase3 import runner as P

CELLS = {   # name -> topology spec and traffic interval (seconds between messages)
    "grid16":       dict(kind="grid", n=16, radius=None, interval_s=2.5),   # replication anchor (same topology as Phases 2-4)
    "grid36":       dict(kind="grid", n=36, radius=None, interval_s=2.5),
    "grid64":       dict(kind="grid", n=64, radius=None, interval_s=2.5),
    "rgg36_sparse": dict(kind="rgg", n=36, radius=0.30, interval_s=2.5),
    "rgg36_mid":    dict(kind="rgg", n=36, radius=0.45, interval_s=2.5),
    "rgg36_dense":  dict(kind="rgg", n=36, radius=0.70, interval_s=2.5),
    "rgg16_mid":    dict(kind="rgg", n=16, radius=0.45, interval_s=2.5),
    "grid36_heavy": dict(kind="grid", n=36, radius=None, interval_s=0.8),   # 3.1x offered load
    "grid36_light": dict(kind="grid", n=36, radius=None, interval_s=5.0),   # 0.5x offered load
}


def build_rgg(n, seed, link_kw, radius, energy_j=50.0):
    """Random geometric graph on the unit square (connected; the seed is advanced until it is, as in the original builder).
    Source = node nearest the (0,0) corner, destination = node nearest the (1,1) corner (the analogue of the grid's corner-to-corner pair);
    the Phase 2 builder used 'node 0 -> farthest in hops', which degenerates to a 1-hop pair in dense graphs (pilot1, see PHASE5_TOPOLOGY_GENERALISATION.md)."""
    net = sim.Network(seed)
    link_kw = link_kw or {}
    g = nx.random_geometric_graph(n, radius, seed=seed)
    while not nx.is_connected(g):
        seed += 1
        g = nx.random_geometric_graph(n, radius, seed=seed)
    for i in g.nodes:
        net.add_node(f"n{i}", energy_j=energy_j)
    for a, b in g.edges:
        net.add_link(f"n{a}", f"n{b}", **link_kw)
    pos = nx.get_node_attributes(g, "pos")
    src = min(g.nodes, key=lambda i: (pos[i][0] + pos[i][1], i))
    dst = max(g.nodes, key=lambda i: (pos[i][0] + pos[i][1], -i))
    return net, f"n{src}", f"n{dst}"


def make_builder(cell):
    spec = CELLS[cell]
    orig = sim.build_topology

    def builder(kind, n, seed=0, link_kw=None, energy_j=50.0):
        if spec["kind"] == "grid":
            return orig("grid", spec["n"], seed=seed, link_kw=link_kw, energy_j=energy_j)
        return build_rgg(spec["n"], seed, link_kw, spec["radius"], energy_j)
    return builder


def descriptors(cell, scenario, seed):
    """Topology facts for one (cell, scenario, seed): nodes, links, mean degree, src-dst hop distance, effective malicious relays."""
    P.register()
    old = sc.build_topology
    sc.build_topology = make_builder(cell)
    try:
        net, src, dst, truth = sc.setup(scenario, seed, n_nodes=CELLS[cell]["n"])
    finally:
        sc.build_topology = old
    n = len(net.nodes)
    return dict(n_nodes=n, n_links=len(net.links) // 2, mean_degree=len(net.links) / n,
                hops_srcdst=len(truth["baseline_route"]) - 1, n_malicious_eff=len(truth["malicious"]))


def run_cell(cell, scenario, config, seed, target=0.99, **kw):
    spec = CELLS[cell]
    P.register()
    old = sc.build_topology
    sc.build_topology = make_builder(cell)
    try:
        r = P.run_one3(scenario, config, seed, n_nodes=spec["n"], interval_s=spec["interval_s"], target=target, **kw)
    finally:
        sc.build_topology = old
    r.update(cell=cell, topo_kind=spec["kind"], radius=spec["radius"] if spec["radius"] else "", interval_s=spec["interval_s"])
    r.update(descriptors(cell, scenario, seed))
    return r
