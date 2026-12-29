import unittest

import networkx as nx
from PIL import Image, ImageDraw

from benchmark5 import assess
from experiment import elements
from extract5 import aligned_edges, detect, extract


def node(x, y, label="crossing"):
    return {"label": label, "xmin": x - 4, "xmax": x + 4, "ymin": y - 4, "ymax": y + 4}


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("L", (240, 180), 255)
        pen = ImageDraw.Draw(self.image)
        pen.line((10, 90, 230, 90), fill=0, width=3)
        for x in (60, 180):
            pen.line((x, 10, x, 170), fill=0, width=3)
        self.nodes = {"a": node(60, 90), "b": node(180, 90)}
        self.gold = extract(self.image, self.nodes)

    def test_pixels_only(self):
        raw = extract(self.image, detect(self.image))
        self.assertEqual(len(raw), 2)
        self.assertEqual(assess(self.gold, raw, raw, "junctions")["exact_graph"], 1)

    def test_blank(self):
        blank = Image.new("L", self.image.size, 255)
        self.assertEqual(detect(blank), {})
        self.assertEqual(extract(blank, self.nodes).number_of_edges(), 0)

    def test_nearest_only(self):
        g = extract(self.image, {**self.nodes, "other": node(120, 90)})
        self.assertEqual(g.number_of_edges(), 2)
        self.assertFalse(g.has_edge("a", "b"))

    def test_repeated_dashes(self):
        pic = Image.new("L", self.image.size, 255)
        for x in range(60, 180, 20):
            ImageDraw.Draw(pic).line((x, 90, x + 10, 90), fill=0, width=3)
        self.assertEqual(
            extract(pic, self.nodes)["a"]["b"][0]["edge_label"], "non-solid"
        )

    def test_matching_is_one_to_one_and_distance_limited(self):
        g = nx.MultiGraph()
        g.add_nodes_from(
            [("left", node(60, 90)), ("near", node(61, 90)), ("far", node(189, 90))]
        )
        ref, out = aligned_edges(self.gold, g)
        self.assertEqual(set(out), {"a", "unmatched:near", "unmatched:far"})
        self.assertEqual(set(ref), {"a", "b"})
        self.assertEqual(assess(self.gold, g, g, "junctions")["node_f1"], 0.4)

    def test_excess_node_fails_exact_graph(self):
        g = self.gold.copy()
        g.add_node("extra", **node(90, 120))
        score = assess(self.gold, g, g, "junctions")
        self.assertEqual(score["exact"], 1)
        self.assertEqual(score["exact_graph"], 0)

    def test_wrong_type_and_parallel_edges(self):
        g = self.gold.copy()
        g.add_edge("a", "b", edge_label="non-solid")
        after = g.copy()
        after.remove_edge("a", "b", 0)
        row = assess(self.gold, g, after, "lines")
        self.assertEqual((row["lost"], row["extra"], row["removed"]), (1, 1, 0))
        self.assertEqual(elements(g)[1].total(), 2)

    def test_false_addition(self):
        g = self.gold.copy()
        g.add_node("c", **node(100, 100))
        after = g.copy()
        after.add_edge("a", "c", edge_label="solid")
        self.assertEqual(assess(g, g, after, "lines")["added_wrong"], 1)
