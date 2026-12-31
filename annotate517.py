"""Review the conservative subset using a separate local event history."""

import csv
import json
from collections import defaultdict

from annotate516 import Store, serve
from cad517 import CACHE, REPORT
from propose516 import REPORT as BASE
from propose516 import WORK, digest


class FilteredStore(Store):
    def __init__(self, root=WORK, base=BASE, report=REPORT, cache=CACHE):
        cache.mkdir(exist_ok=True, parents=True)
        super().__init__(root, report / "queue.csv", cache / "review.sqlite")
        with (base / "queue.csv").open() as f:
            self.original = {r["sheet"]: r["batch"] for r in csv.DictReader(f)}
        self.keep = defaultdict(set)
        with (report / "decisions.csv").open() as f:
            for r in csv.DictReader(f):
                if r["reason"] == "retain":
                    self.keep[r["sheet"]].add(r["edge"])

    def read(self, sheet):
        folder = self.root / sheet
        meta = json.loads((folder / "meta.json").read_text())
        raw = (folder / "proposals.json").read_bytes()
        row = self.queue[sheet]
        if digest(raw) != self.original[sheet] or row["raster"] != meta["raster"]:
            raise ValueError("Original inputs changed")
        kept = [e for e in json.loads(raw) if e["id"] in self.keep[sheet]]
        if digest(json.dumps(kept, sort_keys=True).encode()) != row["batch"] or len(
            kept
        ) != int(row["candidates"]):
            raise ValueError("Filtered batch changed")
        return meta, kept


if __name__ == "__main__":
    serve(FilteredStore(), 8517)
