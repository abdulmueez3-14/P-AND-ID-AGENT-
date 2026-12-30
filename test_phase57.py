import unittest

import networkx as nx
import numpy as np
from PIL import Image

from dev57 import assess
from repair57 import apply, propose, scan


class Session:
    def run(self, _, batch):
        return [np.zeros((len(batch["ink"]), 19, 128, 128))]


class JunctionTests(unittest.TestCase):
    def setUp(self):
        self.g = nx.MultiGraph()
        self.hit = [0.35, "crossing", 40, 40, 8, 8, [1, 0, 1, 0] * 2]
        self.box = {"label": "crossing", "xmin": 36, "xmax": 44, "ymin": 36, "ymax": 44}

    def test_scan(self):
        model = type("Detector", (), {"session": Session()})()
        im = Image.new("L", (128, 128))
        self.assertEqual(
            scan(model, im, [self.hit] * 33), dict.fromkeys(range(32), 0.5)
        )
        self.assertEqual(scan(model, im, []), {})

    def test_votes(self):
        def pending():
            return list(propose(self.g, [self.hit], {0: 0.65}))

        self.assertEqual(pending(), [(0, True)])
        self.hit[-1] = [1, 1, 0, 0] * 2
        self.assertFalse(pending())
        self.hit[-1] = [1, 1, 1, 0] + [0] * 4
        self.assertEqual(pending(), [(0, False)])
        self.g.add_node("near", **self.box)
        self.assertFalse(pending())

    def test_bundle(self):
        patch = {"node": "b", "box": self.box, "edges": [{"to": "a", "label": "solid"}]}
        with self.assertRaises(ValueError):
            apply(self.g, patch)
        self.g.add_node("a", **dict(self.box, xmin=8, xmax=16))
        after = apply(self.g, patch)
        self.assertEqual(assess(after, self.g, after)["restored"], 1)
        stats = assess(self.g, self.g, after)
        self.assertEqual((stats["harm"], stats["node_harm"]), (1, 1))
        with self.assertRaises(ValueError):
            apply(after, patch)
        self.assertEqual(len(self.g), 1)
