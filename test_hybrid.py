import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx
from PIL import Image, ImageDraw

from attachment import AttachmentVerifier
from compare import audit
from hybrid import Hybrid
from test_agent import Script


class HybridTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.g = nx.MultiGraph()
        self.g.add_node("p", label="connector", xmin=49, ymin=39, xmax=51, ymax=41)
        self.g.add_node("j", label="crossing", xmin=9, ymin=39, xmax=11, ymax=41)
        self.g.add_node("s", label="pump", xmin=50, ymin=20, xmax=90, ymax=60)
        self.g.add_edge("p", "j", edge_label="solid")
        self.image = Image.new("L", (120, 90), 255)
        self.pen = ImageDraw.Draw(self.image)
        self.pen.line((10, 40, 50, 40), fill=0, width=3)
        self.pen.ellipse((50, 20, 90, 60), outline=0, width=3)

    def verify(self, **props):
        v = AttachmentVerifier(self.image, self.g, self.folder)
        event = v.call("inspect_attachment", u="p", v="s")
        self.assertEqual(event["status"], "ok")
        patch = {
            "u": "p",
            "v": "s",
            "operation": "add",
            "base_version": 0,
            "edge_label": "solid",
            "evidence_id": event["evidence_id"],
        }
        result = v.call("verify_patch", **(patch | props))
        self.assertEqual(result["status"], "ok")
        return result["result"]["supported"]

    def test_verified_contact(self):
        self.assertTrue(self.verify())
        self.assertFalse(self.verify(base_version=1))
        self.assertFalse(self.verify(v="j"))
        self.assertFalse(self.verify(operation="remove"))
        self.assertFalse(self.verify(edge_label="non-solid"))

    def test_ambiguous(self):
        self.g.add_node("alternative", **self.g.nodes["s"])
        self.assertFalse(self.verify())

    def test_existing(self):
        self.g.add_edge("p", "s", edge_label="solid")
        self.assertFalse(self.verify())

    def test_erased_contact(self):
        self.pen.rectangle((42, 32, 58, 48), fill=255)
        self.assertFalse(self.verify())

    def test_no_symbol(self):
        self.pen.rectangle((51, 15, 95, 65), fill=255)
        self.assertFalse(self.verify())

    def test_no_incoming_line(self):
        self.pen.rectangle((8, 34, 44, 46), fill=255)
        self.assertFalse(self.verify())

    def test_wrong_facing(self):
        self.g.nodes["j"].update(xmin=95, xmax=97)
        self.assertFalse(self.verify())

    def test_all_policies_gate(self):
        for planner, ranked in [(Script(2), True), (None, False), (None, True)]:
            f, r = Hybrid(
                self.image, self.g, self.folder, planner, 3, ranked=ranked
            ).execute(False)
            self.assertEqual(r["calls"], 3)
            self.assertTrue(f.has_edge("p", "s"))
            self.assertFalse(self.g.has_edge("p", "s"))
            audit(self.g, f, r)
            self.assertEqual(
                [e["tool"] for e in r["events"] if "tool" in e],
                ["validate_graph", "inspect_attachment", "verify_patch"],
            )

    def test_budget_reservation(self):
        for cap in (0, 1, 2):
            f, r = Hybrid(self.image, self.g, self.folder, Script(), cap).execute(False)
            self.assertFalse(f.has_edge("p", "s"))
            self.assertLessEqual(r["calls"], 1)

    def test_model_failure(self):
        _, r = Hybrid(self.image, self.g, self.folder, Script(4), 8).execute(False)
        self.assertEqual(r["stop"], "planner failure")
        self.assertEqual(r["version"], 0)

    def test_tampered_contact(self):
        session = AttachmentVerifier(self.image, self.g, self.folder)
        e = session.call("inspect_attachment", u="p", v="s")
        (session.directory / e["result"]["artifact"]).write_bytes(b"invalid")
        decision = session.call(
            "verify_patch",
            u="p",
            v="s",
            operation="add",
            edge_label="solid",
            base_version=0,
            evidence_id=e["evidence_id"],
        )
        self.assertEqual(decision["status"], "error")

    def test_unclear_does_not_commit(self):
        self.pen.rectangle((0, 0, 119, 89), fill=255)
        f, r = Hybrid(self.image, self.g, self.folder, Script(), 8).execute(False)
        self.assertFalse(f.has_edge("p", "s"))
        self.assertTrue(r["review"])
        self.assertEqual(r["version"], 0)

    def test_strategy_cannot_bypass_version(self):
        run = Hybrid(self.image, self.g, self.folder, Script(), 8)
        run.patch = {"base_version": 1}
        self.assertEqual(run.commit(run.state("commit"))["route"], "end")
        self.assertEqual(run.reason, "stale patch")
