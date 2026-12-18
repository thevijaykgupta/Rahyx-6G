"""Phase 5 topology builder checks: identical to the original builders where the specs coincide; connected; deterministic."""
import networkx as nx
from modules.rahyx6g import sim
from modules.rahyx6g.phase5 import topo as T


def _sig(net):
    return sorted(net.links), sorted(net.nodes)


def test_rgg_radius045_equals_original():
    for seed in (0, 3, 11):
        a = sim.build_topology("random_geometric", 16, seed=seed, link_kw={})
        b = T.build_rgg(16, seed, {}, 0.45)
        assert _sig(a[0]) == _sig(b[0])   # same nodes and links; src/dst rule differs by design


def test_grid_cell_equals_original():
    b = T.make_builder("grid36")("grid", 16, seed=1, link_kw={})
    a = sim.build_topology("grid", 36, seed=1, link_kw={})
    assert _sig(a[0]) == _sig(b[0]) and a[1:] == b[1:]


def test_cells_connected_and_deterministic():
    for cell in T.CELLS:
        for seed in (5000, 5001):
            d1 = T.descriptors(cell, "poor_low", seed); d2 = T.descriptors(cell, "poor_low", seed)
            assert d1 == d2 and d1["n_nodes"] == T.CELLS[cell]["n"] and d1["hops_srcdst"] >= 1


def test_rgg_src_dst_are_not_adjacent_in_dense_cell():
    import networkx as nx
    for seed in range(5003, 5012):
        net, s, d = T.build_rgg(36, seed, {}, 0.70)
        g = nx.Graph(); g.add_edges_from(net.links)
        assert nx.shortest_path_length(g, s, d) >= 2
