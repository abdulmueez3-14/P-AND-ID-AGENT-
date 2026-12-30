import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx
from PIL import Image, ImageDraw

from fresh56 import selected_rows
from graph56 import directions, rays
from summary35 import read
from verify56 import DirectionTools, agree, blocked, grid_link, table


class Tests(unittest.TestCase):
    def setUp(self):
        self.g = nx.MultiGraph()
        for i, x in enumerate([800, 850, 900, 930]):
            self.g.add_node(
                i, label="crossing", xmin=x - 4, xmax=x + 4, ymin=296, ymax=304
            )
            if i:
                self.g.add_edge(i - 1, i, edge_label="solid")

    def test_frame(self):
        im = Image.new("L", (1000, 800), 255)
        pen = ImageDraw.Draw(im)
        pen.rectangle((50, 40, 950, 760), outline=0, width=4)
        pen.line((780, 40, 780, 760), fill=0, width=4)
        self.assertIsNone(table(im))
        for y in range(400, 710, 50):
            pen.line((780, y, 950, y), fill=0, width=4)
        self.assertTrue(grid_link(self.g, 1, 2, table(im)))
        self.assertFalse(grid_link(self.g, 0, 1, table(im)))
        self.g.add_edge(1, 2, edge_label="solid")
        self.assertFalse(grid_link(self.g, 1, 2, table(im)))

    def test_direction(self):
        hits = [
            [0.9, "crossing", 850, 300, 8, 8, [1, 0, 0, 0, 0, 0, 0, 0]],
            [0.8, "crossing", 900, 300, 8, 8, [0, 1, 0, 0, 0, 0, 0, 0]],
        ]
        g = directions(self.g, hits)
        self.assertTrue(agree(rays(g, 1, 2), "solid"))
        self.assertFalse(agree(rays(g, 1, 2), "non-solid"))
        self.assertFalse(agree(rays(g, 0, 1), "solid"))
        self.assertFalse(agree(rays(directions(self.g, hits + hits), 1, 2), "solid"))

    def test_blocker(self):
        self.g.graph["predictions"] = '[[0.96,"valve",875,300,20,20]]'
        self.assertTrue(blocked(self.g, 1, 2))
        self.assertFalse(blocked(self.g, 0, 1))

    def test_disjoint(self):
        if not Path("data/manifest.csv").exists():
            self.skipTest("missing manifest")
        old = {
            r["parent"]
            for name in ("phase5", "phase55")
            for r in read(Path("results") / name / "screen.csv")
        }
        keys = {r["parent"] for r in selected_rows()}
        self.assertEqual(len(keys), 16)
        self.assertFalse(old & keys)


class RepairTests(unittest.TestCase):
    def trace(self, score, blank=8):
        im = Image.new("L", (260, 90), 255)
        pen = ImageDraw.Draw(im)
        pen.line((20, 40, 230, 40), fill=0, width=3)
        pen.rectangle((90, 36, 90 + blank - 1, 44), fill=255)
        g = nx.MultiGraph()
        for n, x in (("a", 20), ("b", 230)):
            g.add_node(n, label="crossing", xmin=x - 4, xmax=x + 4, ymin=36, ymax=44)
        hits = [
            [score, "crossing", 20, 40, 8, 8, [1, 0, 0, 0, 0, 0, 0, 0]],
            [score, "crossing", 230, 40, 8, 8, [0, 1, 0, 0, 0, 0, 0, 0]],
        ]
        g = directions(g, hits)
        g.graph["predictions"] = "[]"
        with TemporaryDirectory() as tmp:
            tools = DirectionTools(im, g, tmp)
            tr = tools.call("trace_connection", u="a", v="b")
            decision = tools.call(
                "verify_patch",
                u="a",
                v="b",
                evidence_id=tr["evidence_id"],
                operation="add",
                base_version=0,
                edge_label="solid",
            )
            return tr["result"], decision["result"]["supported"]

    def test_bridge_retains_raw(self):
        trace, accepted = self.trace(0.92)
        self.assertEqual(trace["raw"]["pattern"], "uncertain")
        self.assertTrue(accepted)

    def test_insufficient_direction_confidence(self):
        self.assertFalse(self.trace(0.5)[1])

    def test_long_break(self):
        self.assertFalse(self.trace(0.95, 35)[1])
