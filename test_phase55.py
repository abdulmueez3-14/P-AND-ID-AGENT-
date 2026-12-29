import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw

from fresh55 import selected_rows
from lines55 import infer, junctions, mask_symbols, pattern
from score55 import matches
from summary35 import read
from verify55 import EndpointTools, localize, trusted


class Phase55Tests(unittest.TestCase):
    def setUp(self):
        self.hits = [[0.96, "crossing", 30, 60, 8, 8], [0.92, "crossing", 90, 60, 8, 8]]
        self.nodes = junctions(self.hits)
        self.image = Image.new("L", (120, 120), 255)
        ImageDraw.Draw(self.image).line((30, 60, 90, 60), fill=0, width=3)
        self.g = infer(self.image, self.nodes)
        self.assertTrue(self.g.has_edge("j0", "j1"))

    def test_fresh(self):
        if not Path("data/manifest.csv").exists():
            self.skipTest("manifest unavailable")
        old = {r["parent"] for r in read(Path("results/phase5/screen.csv"))}
        keys = {r["parent"] for r in selected_rows()}
        self.assertEqual(len(keys), 16)
        self.assertFalse(keys & old)

    def test_two_gaps(self):
        t = np.ones(56, bool)
        t[15:23] = False
        t[35:43] = False
        self.assertEqual(pattern(t), "non-solid")
        self.assertEqual(pattern(t[::-1]), "non-solid")

    def test_long_dropout(self):
        t = np.ones(160, bool)
        t[40:80] = False
        self.assertIsNone(pattern(t))
        self.assertIsNone(pattern(np.zeros(50, bool)))

    def test_facing(self):
        nodes = {
            **self.nodes,
            "owner": {"label": "valve", "xmin": 30, "xmax": 40, "ymin": 40, "ymax": 80},
        }
        nodes["j0"]["label"] = "connector"
        g = infer(self.image, nodes)
        self.assertTrue(g.has_edge("j0", "owner"))
        self.assertFalse(g.has_edge("j0", "j1"))

    def test_movement(self):
        node = self.nodes["j1"]
        node["ymin"] += 2
        node["ymax"] += 2
        self.assertTrue(infer(self.image, self.nodes).has_edge("j0", "j1"))
        node["ymin"] += 1
        node["ymax"] += 1
        self.assertFalse(infer(self.image, self.nodes).has_edge("j0", "j1"))

    def test_one_to_one(self):
        self.assertEqual(
            [tp for _, _, tp in matches([self.hits[0]] * 2, [(0, 30, 60, 8, 8)])],
            [1, 0],
        )
        hits = [[0.8, "valve", 100, 100, 10, 10], [0.7, "general", 10, 10, 10, 10]]
        self.assertEqual(
            [tp for _, _, tp in matches(hits, [(1, 10, 10, 10, 10)])], [0, 0]
        )

    def check_gate(self, hits):
        g = localize(self.g, hits)
        g.remove_edge("j0", "j1")
        with TemporaryDirectory() as tmp:
            t = EndpointTools(self.image, g, tmp)
            ev = t.call("trace_connection", u="j0", v="j1")
            gate = t.call(
                "verify_patch",
                u="j0",
                v="j1",
                operation="add",
                edge_label="solid",
                base_version=0,
                evidence_id=ev["evidence_id"],
            )
            return gate["result"]["supported"]

    def test_approved(self):
        self.assertTrue(self.check_gate(self.hits))

    def test_no_or_ambiguous(self):
        self.assertFalse(self.check_gate([]))
        self.assertFalse(self.check_gate(self.hits + [self.hits[0]]))
        self.assertFalse(trusted(self.g, "j0", "j1"))

    def test_low_score(self):
        self.hits[1][0] = 0.89
        self.assertFalse(self.check_gate(self.hits))

    def test_mask_and_gate(self):
        hits = self.hits + [[0.9, "pump", 60, 60, 30, 30]]
        self.assertFalse(mask_symbols(self.g, hits).has_edge("j0", "j1"))
        self.assertFalse(self.check_gate(hits))
        self.assertTrue(self.g.has_edge("j0", "j1"))
