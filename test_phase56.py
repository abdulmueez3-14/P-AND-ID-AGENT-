import unittest
from pathlib import Path

import networkx as nx
from PIL import Image, ImageDraw

from fresh56 import selected_rows
from graph56 import directions, rays
from summary35 import read
from verify56 import agree, blocked, grid_link, table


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
