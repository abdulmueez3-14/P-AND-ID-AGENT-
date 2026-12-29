import unittest

import networkx as nx
from PIL import Image, ImageDraw

from experiment import elements
from robust import repair_many, verify_dashes
from stress import measure


class StressTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("L", (140, 100), 255)
        self.g = nx.MultiGraph()
        for y in (20, 80):
            ImageDraw.Draw(self.image).line((10, y, 130, y), fill=0, width=3)
            for x in (10, 40, 100, 130):
                self.g.add_node(
                    f"{x}-{y}",
                    label="crossing",
                    xmin=x - 2,
                    xmax=x + 2,
                    ymin=y - 2,
                    ymax=y + 2,
                )
            for x, X in ((10, 40), (100, 130)):
                self.g.add_edge(f"{x}-{y}", f"{X}-{y}", edge_label="solid")

    def test_multiple(self):
        out, events = repair_many(self.image, self.g)
        self.assertEqual(len(out.edges), 6)
        self.assertEqual(len(self.g.edges), 4)
        self.assertEqual([ev["version"] for ev in events if ev["accepted"]], [1, 2])

    def test_rewire(self):
        self.g.add_edge("40-20", "100-80", edge_label="solid")
        self.g.add_edge("40-80", "100-20", edge_label="solid")
        out, events = repair_many(self.image, self.g, 8)
        self.assertEqual(dict(out.degree()), dict(self.g.degree()))
        self.assertTrue(out.has_edge("40-20", "100-20"))
        self.assertTrue(out.has_edge("40-80", "100-80"))
        self.assertLessEqual(len(events), 8)
        self.assertEqual(sum(ev["accepted"] for ev in events), 4)

    def test_budget(self):
        for limit in (0, 1):
            out, events = repair_many(self.image, self.g, limit)
            self.assertEqual(len(events), limit)
            self.assertEqual(len(out.edges), 4 + sum(ev["accepted"] for ev in events))
        with self.assertRaises(ValueError):
            repair_many(self.image, self.g, -1)

    def test_no_ink(self):
        self.g.add_edge("10-20", "100-20", edge_label="solid")
        out, _ = repair_many(Image.new("L", self.image.size, 255), self.g)
        self.assertEqual(elements(out), elements(self.g))

    def test_parallel_preserved(self):
        for label in ("solid", "non-solid"):
            self.g.add_edge("10-20", "100-20", edge_label=label)
        out, _ = repair_many(self.image, self.g)
        self.assertEqual(out.number_of_edges("10-20", "100-20"), 2)

    def test_irregular_gaps(self):
        for x in (55, 80):
            ImageDraw.Draw(self.image).rectangle((x, 17, x + 3, 23), fill=255)
        event = {"pair": ["40-20", "100-20"], "accepted": True}
        verify_dashes(self.image, self.g, event)
        self.assertFalse(event["accepted"])

    def test_wrong_type_counts_as_harm(self):
        initial = elements(self.g)[1]
        ref = initial.copy()
        ref["a", "b", "solid"] += 1
        out = initial.copy()
        out["a", "b", "non-solid"] += 1
        self.assertEqual(
            measure(ref, initial, out),
            {"restored": 0, "removed": 0, "harm": 1, "exact": 0},
        )
