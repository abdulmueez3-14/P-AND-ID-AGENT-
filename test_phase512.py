import unittest

import cv2
import numpy as np

from geometry512 import arc_trace, basins, direct
from prepare511 import TEST
from references512 import ALL


class Test512(unittest.TestCase):
    def test_distinct_windows(self):
        self.assertEqual(set(ALL), TEST)
        for windows in ALL.values():
            boxes = []
            for x, y, (a, b, c, d), points, links in windows:
                self.assertTrue(all(a <= u < c and b <= v < d for u, v in points))
                for i, j, _ in links:
                    self.assertLess(max(i, j), len(points))
                    self.assertNotEqual(i, j)
                box = (x + 2 * a, y + 2 * b, x + 2 * c, y + 2 * d)
                for l, t, r, f in boxes:
                    self.assertFalse(
                        max(box[0], l) < min(box[2], r)
                        and max(box[1], t) < min(box[3], f)
                    )
                boxes.append(box)

    def test_gap(self):
        a = np.zeros((90, 180), np.uint8)
        a[45, :] = 1
        a[45, 76:105] = 0
        a[:, 90] = 1
        self.assertIsNone(direct(arc_trace(a, 45, 0, 180)))
        cv2.ellipse(a, (90, 45), (15, 15), 0, 180, 360, 1, 2)
        self.assertEqual(direct(arc_trace(a, 45, 0, 180)), "solid")

    def test_tank(self):
        a = np.zeros((250, 1100), np.uint8)
        a[:, [70, 80, 940, 950]] = 1
        a[80, 80:941] = 1
        self.assertTrue(basins(a)[80, 400])
        a[:, [70, 950]] = 0
        self.assertFalse(basins(a)[80, 400])

    def test_types(self):
        self.assertEqual(direct(np.ones(80)), "solid")
        self.assertEqual(direct(np.tile([1] * 14 + [0] * 7, 6)), "non-solid")
        self.assertIsNone(direct(np.zeros(90)))
