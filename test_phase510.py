import unittest

import networkx as nx

from audit510 import score


class SampleTests(unittest.TestCase):
    def setUp(self):
        self.g = nx.MultiGraph()
        for n, x in (("a", 100), ("b", 200)):
            self.g.add_node(n, xmin=x - 4, xmax=x + 4, ymin=36, ymax=44)
        self.g.add_edge("a", "b", edge_label="solid")

    def test_matching(self):
        sample = (80, 20, 2, [(10, 10), (60, 10)], [(0, 1, "solid")])
        self.assertEqual(
            score(self.g, sample), {"points": 2, "found": 2, "links": 1, "linked": 1}
        )
        self.assertEqual(
            score(self.g, (*sample[:-1], [(0, 1, "non-solid")]))["linked"], 0
        )

    def test_radius_and_uniqueness(self):
        for coords, count in [
            ([(92, 40)], 1),
            ([(91, 40)], 0),
            ([(99, 40), (101, 40)], 1),
        ]:
            self.assertEqual(score(self.g, (0, 0, 1, coords, []))["found"], count)
