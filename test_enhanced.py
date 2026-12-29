import unittest

import networkx as nx
from PIL import Image, ImageDraw

from enhanced import improve


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("L", (120, 80), 255)
        self.draw = ImageDraw.Draw(self.image)
        self.draw.line((5, 40, 115, 40), fill=0, width=3)
        self.draw.rectangle((40, 20, 80, 60), outline=0, width=2)
        self.g = nx.MultiGraph()
        for n, x in (("l", 5), ("p", 40), ("q", 80), ("r", 115)):
            self.g.add_node(
                n, label="connector", xmin=x - 1, xmax=x + 1, ymin=39, ymax=41
            )
        for n, a, b in (("v", 40, 80), ("a", 0, 5), ("b", 115, 119)):
            self.g.add_node(n, label="valve", xmin=a, xmax=b, ymin=20, ymax=60)
        for u, v in (
            ("a", "l"),
            ("l", "p"),
            ("p", "v"),
            ("v", "q"),
            ("q", "r"),
            ("r", "b"),
        ):
            self.g.add_edge(u, v, edge_label="solid")

    def test_attachment(self):
        self.g.remove_edge("p", "v")
        out, trace, _ = improve(self.image, self.g)
        self.assertTrue(out.has_edge("p", "v"))
        self.assertFalse(self.g.has_edge("p", "v"))
        self.assertEqual(trace[0]["action"], "attach")

    def test_no_image_support(self):
        self.g.remove_edge("p", "v")
        out, _, _ = improve(Image.new("L", self.image.size, 255), self.g)
        self.assertFalse(out.has_edge("p", "v"))

    def test_shortcut(self):
        self.g.add_edge("p", "q", edge_label="solid")
        out, trace, _ = improve(self.image, self.g)
        self.assertFalse(out.has_edge("p", "q"))
        self.assertEqual(trace[0]["symbol"], "v")
        self.assertTrue(self.g.has_edge("p", "q"))
        self.assertTrue(out.has_edge("p", "v"))
        self.assertTrue(out.has_edge("v", "q"))

    def test_keep_supported_and_parallel(self):
        self.g.add_edge("l", "r", edge_label="solid")
        out, _, _ = improve(self.image, self.g)
        self.assertTrue(out.has_edge("l", "r"))
        self.g.add_edge("l", "r", edge_label="solid")
        out, _, _ = improve(self.image, self.g)
        self.assertEqual(out.number_of_edges("l", "r"), 2)

    def test_budget(self):
        self.g.remove_edge("l", "p")
        out, events, exhausted = improve(self.image, self.g, 0)
        self.assertTrue(exhausted)
        self.assertFalse(events)
        self.assertFalse(out.has_edge("l", "p"))
        with self.assertRaises(ValueError):
            improve(self.image, self.g, -1)

    def test_dashed(self):
        self.g.remove_edge("l", "p")
        for x in (14, 24):
            self.draw.rectangle((x, 34, x + 3, 46), fill=255)
        out, _, _ = improve(self.image, self.g)
        self.assertEqual(out["l"]["p"][0]["edge_label"], "non-solid")

    def test_ambiguous(self):
        self.g.remove_edge("p", "v")
        self.g.add_node("duplicate", **self.g.nodes["v"])
        out, _, _ = improve(self.image, self.g)
        self.assertFalse(out.has_edge("p", "v"))
        self.assertFalse(out.has_edge("p", "duplicate"))
