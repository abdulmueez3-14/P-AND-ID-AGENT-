import csv
import unittest

import numpy as np

from screen515 import HOLD, OUT, ROSTER, features, pages, similarity


def records(name):
    with (OUT / name).open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


class Inventory(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(list(pages("2,7-9")), [2, 7, 8, 9])
        for key, (_, _, spec) in ROSTER.items():
            nums = list(pages(spec))
            self.assertEqual(nums, sorted(set(nums)))
            self.assertTrue(HOLD.get(key, set()) <= set(nums))

    def test_rotations(self):
        rng = np.random.default_rng(515)
        a = rng.standard_normal((48, 48)).astype(np.float32)
        a /= np.linalg.norm(a)
        sim = similarity([a, np.rot90(a), np.flip(a, 0)])
        self.assertAlmostEqual(float(sim[0, 1]), 1, places=5)
        self.assertLess(sim[0, 2], 0.86)
        self.assertTrue(np.isfinite(features(np.zeros((700, 550), np.uint8))).all())

    def test_ledger(self):
        sources = {r["key"]: r for r in records("sources.csv")}
        screen = records("screen.csv")
        self.assertEqual(
            [(k, str(i)) for k, (_, _, spec) in ROSTER.items() for i in pages(spec)],
            [(r["source"], r["page"]) for r in screen],
        )
        for r in screen:
            s = sources[r["source"]]
            self.assertEqual(s["decision"], "reviewed_subset")
            self.assertEqual(len(s["sha256"]), 64)
            self.assertTrue(1 <= int(r["page"]) <= int(s["pages"]))

    def test_strict_manifest(self):
        good = records("manifest.csv")
        self.assertEqual(
            good, [r for r in records("screen.csv") if r["status"] == "accepted"]
        )
        self.assertEqual(len(good), len({r["image_sha256"] for r in good}))
        self.assertEqual(
            len(good), sum(int(r["drawings"]) for r in records("projects.csv"))
        )
        for r in good:
            self.assertEqual(r["kind"], "PID")
            self.assertNotIn(int(r["page"]), HOLD.get(r["source"], set()))
            self.assertTrue(0.002 <= float(r["ink"]) <= 0.48)

    def test_duplicate_control(self):
        rows = {int(r["page"]): r for r in records("screen.csv") if r["source"] == "a5"}
        self.assertEqual(rows[37]["image_sha256"], rows[38]["image_sha256"])
        self.assertEqual(rows[38]["status"], "identical")
