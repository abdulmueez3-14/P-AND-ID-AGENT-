import json
import unittest
from tempfile import TemporaryDirectory

import networkx as nx
from PIL import Image, ImageDraw

from pid_tools import Tools


class ToolTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.g = nx.MultiGraph()
        for n, x, y in (("a", 10, 10), ("b", 110, 10), ("c", 110, 70), ("d", 10, 70)):
            self.g.add_node(
                n, label="crossing", xmin=x - 2, xmax=x + 2, ymin=y - 2, ymax=y + 2
            )
        self.image = Image.new("L", (120, 80), 255)
        self.draw = ImageDraw.Draw(self.image)
        self.draw.line([(10, 10), (110, 10), (110, 70)], fill=0, width=2)

    def session(self, **kw):
        return Tools(self.image, self.g, self.root, **kw)

    def verify(self, s, e, **kw):
        params = {
            "u": "a",
            "v": "b",
            "operation": "add",
            "edge_label": "solid",
            "base_version": 0,
            "evidence_id": e["evidence_id"],
        }
        return s.call("verify_patch", **(params | kw))

    def test_region(self):
        s = self.session()
        e = s.call("crop_image", region=[0, 0, 20, 20], padding=6)
        self.assertEqual(e["result"]["region"], [0, 0, 26, 26])
        obs = s.call("inspect_region", evidence_id=e["evidence_id"])["result"]
        self.assertEqual(obs["components"], 1)
        self.assertEqual(obs["quality"], "usable")

    def test_blank_and_low_contrast(self):
        self.draw.line((0, 50, 30, 50), fill=230)
        s = self.session()
        for y, expected in ((30, "blank"), (50, "low-contrast")):
            crop = s.call("crop_image", region=[1, y - 2, 20, y + 2])
            obs = s.call("inspect_region", evidence_id=crop["evidence_id"])
            self.assertEqual(obs["result"]["quality"], expected)

    def test_bad_requests(self):
        s = self.session()
        for tool, kw in [
            ("crop_image", {"region": [0, 0, 10, 81]}),
            ("crop_image", {"region": [1, 2, 1, 4]}),
            ("crop_image", {"region": [0, 0, 1, 2], "padding": "1"}),
            ("query_graph", {"node": "x"}),
            ("query_graph", {"node": "a", "depth": 5}),
            ("trace_connection", {"u": "a", "v": "c"}),
            ("validate_graph", {"approve": True}),
            ("mutate", {}),
        ]:
            with self.subTest(tool=tool, kw=kw):
                self.assertEqual(s.call(tool, **kw)["status"], "error")

    def test_budget_and_log(self):
        s = self.session(budget=1)
        s.call("invalid")
        self.assertEqual(s.call("validate_graph")["error"], "Budget exhausted")
        rows = [
            json.loads(line)
            for line in (s.directory / "events.jsonl").read_text().splitlines()
        ]
        self.assertEqual(len(rows), 2)
        self.assertTrue(
            all(r["status"] == "error" and r["remaining"] == 0 for r in rows)
        )

    def test_parallel_and_path(self):
        for label in ("solid", "non-solid"):
            self.g.add_edge("a", "b", edge_label=label)
        self.g.add_edge("b", "c", edge_label="solid")
        s = self.session()
        small = s.call("query_graph", node="a", target="c")["result"]
        self.assertIsNone(small["path"])
        self.assertEqual(len(small["edges"]), 2)
        self.assertEqual(
            s.call("query_graph", node="a", target="c", depth=2)["result"]["path"],
            ["a", "b", "c"],
        )
        e = s.call("trace_connection", u="a", v="b")
        self.assertFalse(self.verify(s, e, operation="remove")["result"]["supported"])

    def test_invalid_graph(self):
        self.g.nodes["d"]["xmin"] = -2
        self.g.add_edge("a", "a", edge_label="mystery")
        s = self.session()
        issues = s.call("validate_graph")["result"]
        self.assertEqual({i["code"] for i in issues["errors"]}, {"bad_box", "bad_edge"})
        self.assertTrue(issues["warnings"])
        self.assertEqual(s.call("trace_connection", u="a", v="b")["status"], "error")

    def test_bend_review(self):
        s = self.session()
        e = s.call("trace_connection", u="a", v="c", bend=[110, 10])
        self.assertEqual(
            [t["pattern"] for t in e["result"]["segments"]], ["solid", "solid"]
        )
        self.assertFalse(self.verify(s, e, v="c")["result"]["supported"])

    def test_dashes_reverse(self):
        for x in (30, 50, 70, 90):
            self.draw.rectangle((x, 8, x + 5, 12), fill=255)
        s = self.session()
        e = s.call("trace_connection", u="b", v="a")
        seg = e["result"]["segments"][0]
        self.assertEqual(seg["gaps"][0], [[95, 10], [90, 10]])
        self.assertEqual(seg["pattern"], "non-solid")
        self.assertTrue(
            self.verify(s, e, edge_label="non-solid")["result"]["supported"]
        )

    def test_occlusion(self):
        self.draw.rectangle((38, 7, 74, 14), fill=255)
        s = self.session()
        e = s.call("trace_connection", u="a", v="b")
        self.assertEqual(e["result"]["segments"][0]["max_gap"], 37)
        self.assertFalse(self.verify(s, e)["result"]["supported"])

    def test_independent_snapshot(self):
        s = self.session()
        self.g.add_edge("a", "b", edge_label="solid")
        self.draw.rectangle((0, 0, 119, 79), fill=255)
        e = s.call("trace_connection", u="a", v="b")
        e["result"]["segments"][0]["pattern"] = "non-solid"
        self.assertTrue(self.verify(s, e)["result"]["supported"])
        self.assertFalse(
            self.verify(s, e, edge_label="non-solid")["result"]["supported"]
        )
        self.assertFalse(s.call("query_graph", node="a")["result"]["edges"])

    def test_wrong_source(self):
        s = self.session()
        e = s.call("trace_connection", u="a", v="b")
        self.assertFalse(self.verify(s, e, base_version=1)["result"]["supported"])
        self.assertFalse(self.verify(s, e, v="d")["result"]["supported"])
        self.assertEqual(self.verify(self.session(), e)["status"], "error")
        (s.directory / e["result"]["artifact"]).write_bytes(b"changed")
        self.assertEqual(self.verify(s, e)["status"], "error")

    def test_blocker_and_removal(self):
        self.g.add_node("middle", label="crossing", xmin=58, xmax=62, ymin=8, ymax=12)
        for n in ("a", "b"):
            self.g.add_edge(n, "middle", edge_label="solid")
        s = self.session()
        e = s.call("trace_connection", u="a", v="b")
        self.assertEqual(e["result"]["blockers"], ["middle"])
        self.assertFalse(self.verify(s, e)["result"]["supported"])
        self.g.add_edge("a", "b", edge_label="solid")
        s = self.session()
        e = s.call("trace_connection", u="a", v="b")
        self.assertTrue(self.verify(s, e, operation="remove")["result"]["supported"])
        self.assertTrue(self.g.has_edge("a", "b"))
        self.assertFalse(self.verify(s, e)["result"]["supported"])

    def test_scan_damage_cannot_delete_edge(self):
        for a, b in [("a", "b"), ("a", "d"), ("b", "c")]:
            self.g.add_edge(a, b, edge_label="solid")
        self.draw.rectangle((16, 5, 104, 14), fill=255)
        s = self.session()
        e = s.call("trace_connection", u="a", v="b")
        self.assertLess(e["result"]["segments"][0]["coverage"], 0.35)
        self.assertFalse(self.verify(s, e, operation="remove")["result"]["supported"])

    def test_wrong_evidence_type(self):
        s = self.session()
        e = s.call("crop_image", region=[0, 0, 114, 20])
        self.assertFalse(self.verify(s, e)["result"]["supported"])
        self.assertEqual(self.verify(s, e, operation="replace")["status"], "error")

    def test_border_does_not_wrap(self):
        for n in ("a", "b"):
            self.g.nodes[n].update(ymin=0, ymax=0)
        self.draw.line((0, 79, 119, 79), fill=0)
        e = self.session().call("trace_connection", u="a", v="b")
        self.assertEqual(e["result"]["segments"][0]["coverage"], 0)

    def test_outside_and_short(self):
        self.g.nodes["b"].update(xmin=12, xmax=15)
        s = self.session()
        self.assertEqual(s.call("trace_connection", u="a", v="b")["status"], "error")
        self.assertEqual(
            s.call("trace_connection", u="a", v="c", bend=[130, 10])["status"], "error"
        )

    def test_unknown_artifact(self):
        s = self.session()
        self.assertEqual(
            s.call("inspect_region", evidence_id="../foreign")["status"], "error"
        )
        e = s.call("crop_image", region=[10, 10, 20, 20])
        (s.directory / e["result"]["artifact"]).unlink()
        self.assertEqual(
            s.call("inspect_region", evidence_id=e["evidence_id"])["status"], "error"
        )
