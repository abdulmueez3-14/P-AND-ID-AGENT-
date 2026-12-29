import unittest
from tempfile import TemporaryDirectory

import networkx as nx
import numpy as np
from PIL import Image, ImageDraw

from compare45 import damage
from focus import ContextLibrary, FocusRun, FocusTools, RobustTools, contrast
from observations import Pair
from test_agent import Script
from test_rag import FixtureLibrary


class FocusTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = folder.name
        self.g = nx.MultiGraph()
        for n, x in zip("abcd", (10, 40, 100, 140), strict=True):
            self.g.add_node(
                n, label="crossing", xmin=x - 2, xmax=x + 2, ymin=38, ymax=42
            )
        for u, v in ("ab", "cd"):
            self.g.add_edge(u, v, edge_label="solid")
        self.im = Image.new("L", (150, 80), 255)
        ImageDraw.Draw(self.im).line((10, 40, 140, 40), fill=0, width=3)

    def search(self, pairs):
        tools = FocusTools(self.im, self.g, self.out)
        tools.library = FixtureLibrary()
        tools.rerank = True
        return tools.call("visual_search", pairs=pairs)

    def test_pair_screen_and_limit(self):
        bad = {"u": "a", "v": "b"}
        good = {"u": "b", "v": "c"}
        data = self.search([bad] * 127 + [good])["result"]
        self.assertEqual(len(data["screen"]), 128)
        self.assertEqual(len(data["pairs"]), 8)
        self.assertEqual(data["pairs"][0]["u"], "b")
        self.assertEqual(self.search([bad] * 129)["status"], "error")

    def test_missing_needs_both_ends(self):
        ImageDraw.Draw(self.im).rectangle((78, 35, 99, 45), fill=255)
        self.assertEqual(contrast(np.asarray(self.im), self.g, Pair(u="b", v="c")), 0)

    def test_full_dropout_does_not_justify_delete(self):
        self.g.add_edge("b", "c", edge_label="solid")
        ImageDraw.Draw(self.im).rectangle((44, 34, 96, 46), fill=255)
        self.assertEqual(contrast(np.asarray(self.im), self.g, Pair(u="b", v="c")), 1)
        s = FocusTools(self.im, self.g, self.out)
        trace = s.call("trace_connection", u="b", v="c")
        verdict = s.call(
            "verify_patch",
            operation="remove",
            u="b",
            v="c",
            base_version=0,
            edge_label="solid",
            evidence_id=trace["evidence_id"],
        )
        self.assertFalse(verdict["result"]["supported"])

    def test_graph_is_tie_breaker(self):
        lib = ContextLibrary.__new__(ContextLibrary)
        self.assertGreater(lib.combine(0.9, 0, 0), lib.combine(0.85, 1, 1))
        self.assertGreater(lib.combine(0.9, 0, 1), lib.combine(0.9, 1, 0))

    def test_noise_repeatable(self):
        a = damage(self.im, "a")
        self.assertEqual(a.tobytes(), damage(self.im, "a").tobytes())
        self.assertNotEqual(a.tobytes(), damage(self.im, "b").tobytes())
        self.assertEqual(a.size, self.im.size)

    def test_veto_despite_positive_votes(self):
        for u, v in ("ab", "cd"):
            self.g.add_edge(u, v, edge_label="solid")
        ImageDraw.Draw(self.im).rectangle((64, 34, 78, 46), fill=255)
        run = FocusRun(
            self.im,
            self.g,
            self.out,
            Script(),
            4,
            library=FixtureLibrary(),
            parent="fixture",
            rerank=True,
        )
        final, r = run.execute(False)
        self.assertIn("visual_search", [e.get("tool") for e in r["events"]])
        self.assertFalse(final.has_edge("b", "c"))
        self.assertLessEqual(r["calls"], 4)


class MedianTests(unittest.TestCase):
    def setUp(self):
        self.pixels = np.full((64, 260), 255, dtype=np.uint8)
        for i in range(30, 231, 20):
            self.pixels[30:35, i : i + 11] = 0
            self.pixels[32, i + 13 : i + 19 : 2] = 0
        self.g = nx.MultiGraph()
        for n, x in (("left", 30), ("right", 240)):
            self.g.add_node(
                n, label="crossing", xmin=x - 2, xmax=x + 2, ymin=30, ymax=34
            )
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = folder.name

    def trace(self):
        session = RobustTools(Image.fromarray(self.pixels), self.g, self.out)
        return session, session.call("trace_connection", u="left", v="right")

    def test_noisy_dashes_and_coordinates(self):
        session, e = self.trace()
        t = e["result"]
        self.assertEqual(t["raw"]["pattern"], "uncertain")
        self.assertEqual(t["segments"][0]["pattern"], "non-solid")
        self.assertEqual(t["segments"][0]["gaps"][0], [[41, 32], [49, 32]])
        for label in ("solid", "non-solid"):
            result = session.call(
                "verify_patch",
                operation="add",
                edge_label=label,
                u="left",
                v="right",
                base_version=0,
                evidence_id=e["evidence_id"],
            )
            self.assertEqual(result["result"]["supported"], label == "non-solid")

    def test_blocker_prevents_retry(self):
        self.g.add_node("valve", label="valve", xmin=90, xmax=100, ymin=20, ymax=40)
        _, e = self.trace()
        self.assertNotIn("method", e["result"])
        self.assertIn("valve", e["result"]["blockers"])

    def test_existing_edge_never_filtered(self):
        self.g.add_edge("left", "right", edge_label="solid")
        _, e = self.trace()
        self.assertNotIn("method", e["result"])

    def test_sparse_noise_does_not_create_a_line(self):
        self.pixels[30:35] = 255
        self.pixels[32, 30:241:2] = 0
        _, e = self.trace()
        self.assertNotIn("method", e["result"])
        self.assertEqual(e["result"]["segments"][0]["pattern"], "uncertain")
