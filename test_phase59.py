import unittest

import networkx as nx

from repair59 import apply, bridges, replacements


def box(x, y):
    return {
        "label": "crossing",
        "xmin": x - 4,
        "xmax": x + 4,
        "ymin": y - 4,
        "ymax": y + 4,
    }


class BypassTests(unittest.TestCase):
    def setUp(self):
        self.g = nx.MultiGraph()
        for n, x in [("a", 10), ("b", 110)]:
            self.g.add_node(n, **box(x, 40))
        self.g.add_edge("a", "b", edge_label="solid")
        self.patch = {
            "node": "middle",
            "box": box(50, 40),
            "edges": [{"to": n, "label": "solid"} for n in ("a", "b")],
            "remove": [["a", "b", "solid"]],
        }

    def test_atomic(self):
        out = apply(self.g, self.patch)
        self.assertEqual(set(out["middle"]), {"a", "b"})
        self.assertFalse(out.has_edge("a", "b"))
        self.assertTrue(self.g.has_edge("a", "b"))

    def test_partial(self):
        self.patch["edges"].pop()
        self.assertIsNone(replacements(self.g, self.patch))
        with self.assertRaises(ValueError):
            apply(self.g, self.patch)

    def test_wrong_type(self):
        self.patch["edges"][0]["label"] = "non-solid"
        with self.assertRaises(ValueError):
            apply(self.g, self.patch)

    def test_parallel(self):
        self.g.add_edge("a", "b", edge_label="solid")
        with self.assertRaises(ValueError):
            apply(self.g, self.patch)

    def test_off_axis(self):
        for x, y in [(50, 41), (110, 40), (0, 40)]:
            self.assertFalse(list(bridges(self.g, box(x, y))))
        self.patch["remove"] = []
        with self.assertRaises(ValueError):
            apply(self.g, self.patch)

    def test_budgeted_priority(self):
        from unittest.mock import patch

        from repair59 import lift

        candidates = [
            (2, 0.8, 0, [0.45, "crossing", 70, 80], [], [0, 2], True),
            (2, 0.6, 1, [0.45, "crossing", 50, 40], [], [0, 1, 2], True),
        ]
        with (
            patch("repair59.inventory", return_value=candidates),
            patch("repair59.inspect", return_value=None),
        ):
            for adaptive in (False, True):
                state, events = lift(self.g, None, [], {}, adaptive=adaptive, limit=1)
                self.assertIs(state, self.g)
                self.assertEqual(len(events), 1)
                self.assertEqual(events[0]["i"], int(adaptive))
