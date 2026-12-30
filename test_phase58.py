import unittest

import networkx as nx
import numpy as np

from repair58 import ink_votes, reachable, snap, supported


class EndpointTests(unittest.TestCase):
    def setUp(self):
        self.h = [0.46, "crossing", 30, 30, 8, 8, [1, 0, 1, 0, 0, 0, 0, 0]]
        self.v = [1, 0, 1, 0]

    def test_solid(self):
        self.assertTrue(supported(self.h, 0.55, self.v, [0, 2]))
        self.assertFalse(supported(self.h, 0.3, self.v, [0, 2]))
        self.assertFalse(supported(self.h, 0.55, [1, 1, 1, 0], [0, 2]))
        self.assertFalse(supported(self.h, 0.55, [1, 0, 0.5, 0], [0, 2]))

    def test_dashed(self):
        self.h[-1][4:] = [1, 0, 1, 0]
        self.assertTrue(supported(self.h, 0.5, [0.5, 0, 0.5, 0], [0, 2]))
        self.assertFalse(supported(self.h, 0.5, [0, 0, 0.5, 0], [0, 2]))

    def test_orientation(self):
        pix = np.full((80, 80), 255)
        pix[30, 30:] = pix[30:, 30] = 0
        self.assertEqual(ink_votes(pix, 30, 30), self.v)
        self.assertEqual(ink_votes(pix, 2, 2), [0] * 4)

    def test_ambiguous(self):
        g = nx.Graph()
        for n, y in enumerate([31, 29]):
            g.add_node(
                n, xmin=46, xmax=54, ymin=y - 4, ymax=y + 4, score56=0.9, ray1=0.96
            )
        self.assertEqual(snap(g, self.h)[3], 30)
        g.remove_node(1)
        h = snap(g, self.h)
        self.assertEqual(h[3], 31)
        self.assertEqual(reachable(g, h, [0, 2]), 1)
        g.nodes[0]["ray1"] = 0.21
        self.assertEqual(reachable(g, h, [0, 2]), 0)
