import unittest

import networkx as nx

from phase511 import evaluate_windows
from prepare511 import TEST, TRAIN, VAL
from references511 import WINDOWS


class Holdout(unittest.TestCase):
    def test_sites(self):
        self.assertEqual(set(WINDOWS), TEST)
        self.assertEqual(len({p.split("/")[0] for p in TRAIN | VAL | TEST}), 3)
        for group in (TRAIN, VAL, TEST):
            self.assertEqual(len({p.split("/")[0] for p in group}), 1)

    def test_boundaries(self):
        g = nx.MultiGraph()
        for x in (20, 50, 100):
            g.add_node(x, xmin=x - 4, xmax=x + 4, ymin=16, ymax=24)
        g.add_edge(20, 50, edge_label="non-solid")
        g.add_edge(50, 100, edge_label="solid")
        w = [(0, 0, (0, 0, 50, 50), [(10, 10), (25, 10)], [(0, 1, "solid")])]
        r = evaluate_windows(g, w)
        self.assertEqual(
            [r[k] for k in ("found", "proposed", "wires", "linked")], [2, 2, 1, 0]
        )
