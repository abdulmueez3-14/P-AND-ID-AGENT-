import unittest
from tempfile import TemporaryDirectory

import networkx as nx
import numpy as np
from PIL import Image, ImageDraw

from verification import Verifier
from verify_bench import check, degrade


class VerificationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        self.image = Image.new("L", (200, 160), 255)
        self.draw = ImageDraw.Draw(self.image)
        self.g = nx.MultiGraph()
        coords = {
            "a": (45, 35),
            "b": (155, 35),
            "c": (45, 130),
            "d": (155, 130),
            "e": (10, 35),
            "f": (190, 35),
        }
        for n, (x, y) in coords.items():
            self.g.add_node(
                n, label="crossing", xmin=x - 2, xmax=x + 2, ymin=y - 2, ymax=y + 2
            )
        for u, v in ("ea", "ac", "cd", "db", "bf"):
            self.g.add_edge(u, v, edge_label="solid")
            self.draw.line([coords[u], coords[v]], fill=0, width=3)
        self.g.add_edge("a", "b", edge_label="solid")

    def remove(self):
        s = Verifier(self.image, self.g, self.folder)
        return check(s, "a", "b", "solid", "remove")["supported"]

    def test_two_corners(self):
        self.assertEqual(self.remove(), 1)
        self.assertTrue(self.g.has_edge("a", "b"))

    def test_no_alternate_path(self):
        self.g.remove_edge("c", "d")
        self.assertEqual(self.remove(), 0)

    def test_forward_stub_protects_link(self):
        self.draw.line((45, 35, 60, 35), fill=0, width=3)
        self.assertEqual(self.remove(), 0)

    def test_missing_arm(self):
        self.draw.rectangle((40, 40, 50, 70), fill=255)
        self.assertEqual(self.remove(), 0)

    def test_real_line_preserved(self):
        self.draw.line((45, 35, 155, 35), fill=0, width=3)
        self.assertEqual(self.remove(), 0)

    def test_bends_and_gap(self):
        s = Verifier(self.image, self.g, self.folder)
        event = s.call("inspect_route", nodes=list("eacdbf"))
        self.assertEqual(event["result"]["bends"], 4)
        self.assertTrue(event["result"]["supported"])
        self.draw.rectangle((70, 120, 110, 140), fill=255)
        t = Verifier(self.image, self.g, self.folder)
        self.assertFalse(
            t.call("inspect_route", nodes=list("eacdbf"))["result"]["supported"]
        )

    def test_repeat_or_diagonal(self):
        s = Verifier(self.image, self.g, self.folder)
        for route in ("acda", "eadb", "ac"):
            self.assertEqual(
                s.call("inspect_route", nodes=list(route))["status"], "error"
            )

    def test_route_not_direct_evidence(self):
        s = Verifier(self.image, self.g, self.folder)
        route = s.call("inspect_route", nodes=list("acdb"))
        v = s.call(
            "verify_patch",
            u="a",
            v="b",
            operation="remove",
            edge_label="solid",
            base_version=0,
            evidence_id=route["evidence_id"],
        )
        self.assertFalse(v["result"]["supported"])

    def test_ambiguous_leg(self):
        self.g.add_edge("c", "d", edge_label="solid")
        s = Verifier(self.image, self.g, self.folder)
        self.assertFalse(
            s.call("inspect_route", nodes=list("acdb"))["result"]["supported"]
        )

    def test_noise_reproducible(self):
        for kind in ("gaussian", "speckle"):
            pic = degrade(self.image, "fixture", kind)
            self.assertFalse(np.array_equal(self.image, pic))
            self.assertTrue(np.array_equal(pic, degrade(self.image, "fixture", kind)))
