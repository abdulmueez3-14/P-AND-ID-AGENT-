import unittest

import numpy as np

from cad517 import geometry, pdf
from filter517 import conservative, context, extent


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.ink = np.zeros((400, 400), bool)
        self.ink[100, 100:251] = True
        self.lines = np.empty((0, 5))
        self.symbols = np.empty((0, 4))
        self.edge = {"points": [[100, 100], [250, 100]], "kind": "solid"}

    def score(self):
        return context(self.ink, self.lines, self.symbols, self.edge)

    def test_box(self):
        self.ink[100:201, [100, 250]] = True
        self.ink[200, 100:251] = True
        self.assertEqual(self.score()["reason"], "closed_outline")
        self.ink = self.ink.T
        self.edge["points"] = [[100, 100], [100, 250]]
        self.assertEqual(self.score()["reason"], "closed_outline")

    def test_open_pipe(self):
        self.ink[100:201, [100, 250]] = True
        self.assertEqual(self.score()["reason"], "retain")

    def test_native_symbol(self):
        self.lines = np.array([[250, 100, 100, 100, 3]])
        self.symbols = np.array([[62, 80, 100, 120]])
        s = self.score()
        self.assertEqual((s["port"], s["heavy"], s["native"]), (1, 1, 1))

    def test_conservative(self):
        for reason in ("crossing_rule", "repeated_rules"):
            self.assertEqual(conservative(reason, False, False), "retain")
        self.assertEqual(conservative("closed_outline", True, False), "retain")
        self.assertEqual(conservative("closed_outline", False, True), "retain")

    def test_extent(self):
        self.assertEqual(extent(np.r_[np.ones(7), np.zeros(22), np.ones(3)]), 7)
        self.assertEqual(extent(np.zeros(60)), 0)

    def test_rotated_pdf(self):
        with pdf.open() as doc:
            p = doc.new_page(width=512, height=256)
            p.draw_line((10, 20), (40, 20))
            p.draw_circle((60, 60), 10)
            p.set_rotation(90)
            lines, symbols = geometry(p)
            np.testing.assert_allclose(lines[0, :4], [1888, 80, 1888, 320])
            np.testing.assert_allclose(symbols[0], [1488, 400, 1648, 560], atol=1)
