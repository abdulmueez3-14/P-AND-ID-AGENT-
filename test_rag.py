import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx
from PIL import Image, ImageDraw

from journal import restore
from rag import RetrievalRun, SearchTools
from references import SHA
from retrieval import Library, check_metadata, compatibility
from test_agent import Script
from visual_index import context, direction, image_hash


class FixtureLibrary:
    def check_target(self, *args):
        pass

    def prepare(self, pics):
        self.count = len(pics)

    def search(self, pic, arms, ray, rerank):
        return [{"parent": "example", "score": 1.0, "context": {ray: ["solid"]}}]


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.g = nx.MultiGraph()
        self.im = Image.new("L", (150, 80), 255)
        for u, x in zip("abcd", (10, 40, 100, 140), strict=True):
            self.g.add_node(
                u, label="crossing", xmin=x - 2, xmax=x + 2, ymin=38, ymax=42
            )
        for u, v in ("ab", "cd"):
            self.g.add_edge(u, v, edge_label="solid")
        ImageDraw.Draw(self.im).line((10, 40, 140, 40), fill=0, width=3)

    def session(self):
        s = SearchTools(self.im, self.g, self.out)
        s.library = FixtureLibrary()
        s.rerank = True
        return s

    def test_reference_evidence_cannot_authorize_patch(self):
        s = self.session()
        event = s.call("visual_search", pairs=[{"u": "b", "v": "c"}])
        self.assertEqual(event["result"]["pairs"][0]["priority"], 1)
        decision = s.call(
            "verify_patch",
            u="b",
            v="c",
            operation="add",
            edge_label="solid",
            base_version=0,
            evidence_id=event["evidence_id"],
        )
        self.assertEqual(decision["status"], "error")

    def test_context_masks_direction_and_type(self):
        self.g.add_edge("b", "c", edge_label="solid")
        arms = context(self.g, "b", "c")
        self.assertEqual(arms, {"W": ["solid"]})
        self.assertEqual(compatibility(arms, dict(arms, E=["non-solid"]), "E"), 1)
        self.assertLess(compatibility(arms, {"W": ["non-solid"]}, "E"), 1)

    def test_batch_limit(self):
        s = self.session()
        self.assertEqual(
            s.call("visual_search", pairs=[{"u": "b", "v": "c"}] * 9)["status"], "error"
        )
        self.assertEqual(s.call("visual_search", pairs=[])["status"], "error")

    def test_reference_parent(self):
        for parent in ("Dataset PID/109", "Dataset PID/100"):
            with self.assertRaises(ValueError):
                check_metadata({"encoder": SHA, "parents": {parent: "x"}, "items": []})
        with self.assertRaises(ValueError):
            check_metadata(
                {
                    "encoder": SHA,
                    "parents": {"Dataset PID/0": "x"},
                    "items": [{"source": "PID2Graph/Patched/Dataset PID/0/1.png"}],
                }
            )

    def test_target_copy_fails(self):
        lib = Library.__new__(Library)
        lib.meta = {"parents": {"Dataset PID/0": image_hash(self.im)}}
        with self.assertRaises(ValueError):
            lib.check_target("renamed", self.im.copy())
        with self.assertRaises(ValueError):
            lib.check_target("Dataset PID/0", Image.new("L", (32, 32)))

    def test_direction(self):
        self.assertEqual(direction((2, 3), (2, 1)), "N")
        self.assertEqual(direction((1, 1), (2, 2)), "?")

    def test_no_shortcut_when_blank(self):
        self.g.add_edge("b", "d", edge_label="solid")
        s = SearchTools(Image.new("L", self.im.size, 255), self.g, self.out)
        e = s.call("trace_connection", u="b", v="d")
        v = s.call(
            "verify_patch",
            u="b",
            v="d",
            operation="remove",
            base_version=0,
            edge_label="solid",
            evidence_id=e["evidence_id"],
        )
        self.assertFalse(v["result"]["supported"])

    def test_replay_and_tamper(self):
        s = RetrievalRun(
            self.im,
            self.g,
            self.out,
            Script(),
            3,
            library=FixtureLibrary(),
            parent="sample",
        )
        final, r = s.execute(False)
        self.assertTrue(final.has_edge("b", "c"))
        self.assertTrue(restore(self.g, r, 1).has_edge("b", "c"))
        self.assertFalse(restore(self.g, r, 0).has_edge("b", "c"))
        r["patches"][0]["v"] = "a"
        with self.assertRaises(ValueError):
            restore(self.g, r, 1)
        with self.assertRaises(ValueError):
            restore(self.g, r, 2)

    def test_budget_reserved(self):
        self.g.add_edge("a", "b", edge_label="solid")
        self.g.add_edge("c", "d", edge_label="solid")
        for cap in (3, 4):
            run = RetrievalRun(
                self.im,
                self.g,
                self.out,
                Script(),
                cap,
                library=FixtureLibrary(),
                parent="sample",
            )
            _, r = run.execute(False)
            self.assertLessEqual(r["calls"], cap)
            self.assertEqual(
                sum(e.get("tool") == "visual_search" for e in r["events"]),
                int(cap == 4),
            )
