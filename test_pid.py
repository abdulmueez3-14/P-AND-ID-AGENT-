import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx
from PIL import Image, ImageDraw

from experiment import corrupt, scores
from prepare import inventory
from repair import approve, repair


def fixture():
    g = nx.MultiGraph()
    for n, x, label in [
        ("a", 5, "valve"),
        ("p", 10, "connector"),
        ("q", 60, "connector"),
        ("b", 65, "valve"),
    ]:
        g.add_node(n, label=label, xmin=x - 1, xmax=x + 1, ymin=9, ymax=11)
    for u, v in [("a", "p"), ("p", "q"), ("q", "b")]:
        g.add_edge(u, v, edge_label="solid")
    return g


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.image = Image.new("L", (70, 20), 255)
        ImageDraw.Draw(self.image).line((10, 10, 60, 10), fill=0)
        self.gold = fixture()
        self.g = corrupt(self.gold, "missing", 42)

    def test_group(self):
        names = [
            f"PID2Graph/{p}.{s}"
            for p in ["Complete/A/1", "Patched/A/1/0"]
            for s in ["png", "graphml"]
        ]
        a, b = inventory(names)
        self.assertEqual(a[:2], b[:2])
        with self.assertRaises(ValueError):
            inventory(names[:-1])

    def test_commit(self):
        final, events, review = repair(self.image, self.g, 1, self.out)
        self.assertFalse(review)
        self.assertTrue((self.out / "source.png").exists())
        self.assertFalse(self.g.has_edge("p", "q"))
        self.assertEqual(scores(self.gold, self.g, final)["edge"]["recovery"], 1)
        self.assertFalse(approve(self.g, ("p", "q"), 1, events[0]))
        self.assertFalse(approve(final, ("p", "q"), 0, events[0]))

    def test_obstacle(self):
        self.g.add_node("x", label="crossing", xmin=30, xmax=31, ymin=9, ymax=11)
        _, events, review = repair(self.image, self.g, 1, self.out)
        self.assertFalse(events[0]["accepted"])
        self.assertTrue(review)

    def test_gap_and_budget(self):
        for budget in (0, 1):
            if budget:
                self.image.putpixel((30, 10), 255)
            final, events, review = repair(self.image, self.g, budget, self.out)
            self.assertEqual(len(events), budget)
            self.assertEqual(len(review), 2)
            self.assertFalse(final.has_edge("p", "q"))

    def test_typed_parallel_edges(self):
        other = self.gold.copy()
        other.add_edge("q", "p", edge_label="non-solid")
        result = scores(self.gold, self.gold, other)["edge"]
        self.assertEqual(result["new_extras"], 1)
        self.assertAlmostEqual(result["f1"], 6 / 7)

    def test_clean(self):
        final, events, review = repair(self.image, self.gold, 1, self.out)
        self.assertEqual((events, review), ([], []))
        self.assertIsNone(scores(self.gold, self.gold, final)["edge"]["recovery"])
