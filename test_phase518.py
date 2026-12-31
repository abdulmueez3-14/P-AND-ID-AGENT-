import unittest

import numpy as np

from features518 import evidence, ray
from filter518 import cutoff
from io518 import OUT, digest, rows
from sample518 import eligible


class LearnedTests(unittest.TestCase):
    def test_project_exclusion(self):
        queue = [{"sheet": str(i), "project": str(i // 2)} for i in range(4)]
        self.assertEqual(eligible(queue, [{"sheet": "0"}]), {"2", "3"})

    def test_cutoff(self):
        for n in [1, 20, 21, 124]:
            scores = np.arange(n + 1)
            t = cutoff(scores, np.r_[np.ones(n), 0])
            self.assertGreater((scores[:n] >= t).mean(), 0.95)
            self.assertLessEqual((scores[:n] > t).mean(), 0.95)

    def test_equipment(self):
        boxes = np.zeros((2, 2, 7, 5))
        boxes[1, 0, 6, 0] = 0.8
        self.assertAlmostEqual(evidence(boxes)["equipment"], 0.8)
        boxes[1, 0, 6, 1] = 110
        self.assertLess(evidence(boxes)["equipment"], 0.12)
        self.assertEqual(evidence(boxes)["valve"], 0)

    def test_edge_of_sheet(self):
        ink = np.ones((150, 150), bool)
        self.assertEqual(ray(ink, 3, 75, -1, 0), 0)
        self.assertEqual(ray(ink, 3, 75, 1, 0), 1)

    def test_frozen(self):
        self.assertEqual(
            digest((OUT / "decisions.csv").read_bytes().replace(b"\r\n", b"\n")),
            rows(OUT / "fit.csv")[0]["decisions_sha256"],
        )
        labels = rows(OUT / "triage.csv")
        self.assertEqual(len(labels), len({(r["sheet"], r["edge"]) for r in labels}))
        self.assertEqual(len(labels), 120)
