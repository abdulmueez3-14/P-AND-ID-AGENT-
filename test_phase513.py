import unittest
from unittest.mock import patch

import numpy as np

import test_phase512
from bench513 import pixels
from filter513 import strength
from pipes513 import LABELS
from references513 import EXPANDED


class SegmentationTests(unittest.TestCase):
    def test_provenance(self):
        self.assertEqual({k[0] for k in LABELS}, {6, 7, 8, 12, 13})
        self.assertEqual(len(LABELS), 6)

    def test_disjoint(self):
        with patch("test_phase512.ALL", EXPANDED):
            test_phase512.Test512("test_distinct_windows").test_distinct_windows()

    def test_support(self):
        a = np.zeros((200, 200), dtype=np.uint8)
        a[100, :] = 255
        self.assertEqual(strength(a, 100, 100), 0)
        a[:, 100] = 255
        self.assertEqual(strength(a, 100, 100), 1)

    def test_negative_control(self):
        out = pixels(np.ones((40, 40), np.uint8) * 255, (0, 0, (0, 0, 20, 20), []))
        self.assertEqual((out["matched"], out["predicted"]), (0, 400))
