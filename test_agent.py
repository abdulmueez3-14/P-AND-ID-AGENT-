import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import networkx as nx
from PIL import Image, ImageDraw

from agent import Run
from compare import audit
from planner import LocalPlanner


class Script:
    def __init__(self, *indices):
        self.indices = iter(indices)

    def choose(self, summary, options):
        return next(self.indices, 0), {}


class PhaseThree(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.image = Image.new("L", (160, 80), 255)
        ImageDraw.Draw(self.image).line((5, 30, 150, 30), fill=0, width=3)
        self.g = nx.MultiGraph()
        for n, x in zip("abcd", [5, 30, 110, 150], strict=True):
            self.g.add_node(
                n, label="crossing", xmin=x - 2, xmax=x + 2, ymin=28, ymax=32
            )
        self.g.add_edge("a", "b", edge_label="solid")
        self.g.add_edge("c", "d", edge_label="solid")

    def test_query_trace_commit(self):
        final, r = Run(self.image, self.g, self.out, Script(1), 4).execute()
        self.assertEqual(
            [ev["tool"] for ev in r["events"] if "tool" in ev],
            ["validate_graph", "query_graph", "trace_connection", "verify_patch"],
        )
        self.assertTrue(final.has_edge("b", "c"))
        self.assertFalse(self.g.has_edge("b", "c"))
        audit(self.g, final, r)
        self.assertTrue((self.out / "overlay.png").exists())
        self.assertTrue(nx.read_graphml(self.out / "final.graphml").has_edge("b", "c"))
        self.assertEqual(
            json.loads((self.out / "report.json").read_text())["version"], 1
        )

    def test_fixed_direct(self):
        f, r = Run(self.image, self.g, self.out, budget=3).execute(False)
        self.assertEqual(r["calls"], 3)
        self.assertTrue(f.has_edge("b", "c"))

    def test_insufficient_budget(self):
        for budget in range(3):
            f, r = Run(self.image, self.g, self.out, Script(), budget).execute(False)
            self.assertLessEqual(r["calls"], budget)
            self.assertFalse(f.has_edge("b", "c"))
            self.assertTrue(r["review"])

    def test_invalid_graph(self):
        self.g.add_edge("a", "a", edge_label="bad")
        _, r = Run(self.image, self.g, self.out, Script(), 6).execute(False)
        self.assertEqual(r["stop"], "invalid graph")
        self.assertFalse(r["patches"])

    def test_decline(self):
        f, r = Run(self.image, self.g, self.out, Script(2), 4).execute(False)
        self.assertEqual(r["stop"], "planner abstained")
        self.assertFalse(f.has_edge("b", "c"))

    def test_invalid_action(self):
        for value in (99, -1, True, "commit"):
            _, r = Run(self.image, self.g, self.out, Script(value), 5).execute(False)
            self.assertEqual(r["stop"], "planner failure")
            self.assertEqual(r["version"], 0)

    def test_ollama_unavailable(self):
        planner = LocalPlanner()
        with patch.object(planner.http, "post", side_effect=TimeoutError("offline")):
            _, r = Run(self.image, self.g, self.out, planner, 5).execute(False)
        self.assertEqual(r["stop"], "planner failure")
        self.assertFalse(r["patches"])

    def test_verifier_veto(self):
        with patch("verification.Verifier._verify_patch") as verify:
            from observations import Verdict

            verify.return_value = Verdict(supported=False, reason="veto")
            _, r = Run(self.image, self.g, self.out, Script(), 4).execute(False)
        self.assertFalse(r["patches"])
        self.assertEqual(r["review"][0]["reason"], "veto")

    def test_blank_image(self):
        _, r = Run(
            Image.new("L", self.image.size, 255), self.g, self.out, Script(), 4
        ).execute(False)
        self.assertFalse(r["patches"])
        self.assertTrue(r["review"])

    def test_remove_and_revalidate(self):
        self.g.add_edge("b", "c", edge_label="solid")
        self.g.add_edge("a", "c", edge_label="solid")
        f, r = Run(self.image, self.g, self.out, Script(), 5).execute(False)
        self.assertFalse(f.has_edge("a", "c"))
        self.assertTrue(f.has_edge("b", "c"))
        audit(self.g, f, r)

    def test_stale_version(self):
        run = Run(self.image, self.g, self.out, Script(), 6)
        run.patch = {"base_version": -1}
        self.assertEqual(run.commit(run.state("commit"))["route"], "end")
        self.assertEqual(run.version, 0)
