import csv
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from annotate516 import Store
from propose516 import digest, proposals


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        folder = root / "sheet"
        folder.mkdir()
        blob = json.dumps(
            [{"id": "a", "points": [[12, 12], [32, 12]], "kind": "solid"}]
        ).encode()
        (folder / "proposals.json").write_bytes(blob)
        (folder / "meta.json").write_text(
            json.dumps({"width": 200, "height": 150, "raster": "123"})
        )
        with (root / "queue.csv").open("w", newline="") as f:
            csv.writer(f).writerows(
                [
                    ["sheet", "project", "batch", "raster"],
                    ["sheet", "proj", digest(blob), "123"],
                ]
            )
        self.store = Store(root, root / "queue.csv")
        self.d = {
            "sheet": "sheet",
            "reviewer": "R1",
            "rev": 0,
            "edge": {
                "id": "a",
                "state": "accepted",
                "points": [[12, 12], [30, 12]],
                "kind": "solid",
            },
        }

    def test_isolation_and_reopen(self):
        self.assertFalse(self.store.export("R1")["sheets"])
        s = self.store.save(self.d)
        self.assertEqual(self.store.progress("R1")["accepted"], 1)
        self.assertEqual(
            self.store.export("R1")["sheets"][0]["edges"][0]["points"],
            self.d["edge"]["points"],
        )
        self.assertFalse(self.store.export("R2")["sheets"])
        with self.assertRaises(ValueError):
            self.store.save(self.d)
        self.d["rev"] = s["rev"]
        self.d["edge"]["state"] = "pending"
        self.store.save(self.d)
        self.assertFalse(self.store.export("R1")["sheets"])

    def test_blind(self):
        self.assertFalse(self.store.view("sheet", "blind-reader")["edges"])
        self.d["reviewer"] = "blind-reader"
        with self.assertRaises(ValueError):
            self.store.save(self.d)
        self.d["edge"].pop("id")
        self.d["edge"]["points"].append([30, 100])
        self.store.save(self.d)
        self.assertEqual(
            self.store.export("blind-reader")["sheets"][0]["edges"][0]["origin"],
            "manual",
        )

    def test_invalid(self):
        for bad in (
            {"points": [[2, 5], [200, 0]]},
            {"points": [[2, 5], [2, 5]]},
            {"kind": "wrong"},
            {"state": "gold"},
        ):
            with self.assertRaises(ValueError):
                self.store.save(dict(self.d, edge=self.d["edge"] | bad))

    def test_reverse_duplicate(self):
        self.d["rev"] = self.store.save(self.d)["rev"]
        self.d["edge"].pop("id")
        self.d["edge"]["points"].reverse()
        with self.assertRaises(ValueError):
            self.store.save(self.d)

    def test_evidence_changed(self):
        (self.store.root / "sheet" / "proposals.json").write_text("[]")
        with self.assertRaises(ValueError):
            self.store.save(self.d)

    def test_nonconnections(self):
        im = np.full((400, 700), 255, np.uint8)
        self.assertFalse(proposals(im))
        im[100:102, 110:401] = 0
        im[100:250, 110:112] = 0
        im[100:250, 399:401] = 0
        self.assertEqual(len(proposals(im)), 1)
        im[142:144, 110:401] = 0
        self.assertFalse(proposals(im))
