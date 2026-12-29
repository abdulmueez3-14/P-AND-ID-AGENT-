"""Frozen selection using manifest metadata only. No replacement after scoring."""

import csv
import hashlib
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from cohort import SOURCES, fetch
from prepare import ROOT, Sample, split

ARMS = ("E0", "E1", "E2", "E3", "E4", "E5", "M45")
MODES = ("intact", "mixed4", "lines", "junctions")
BUDGET = 12
DIGEST = "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41"
OUT = Path("runs/phase5")


def selection():
    with (ROOT / "manifest.csv").open(encoding="utf8") as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if r["kind"] == "Complete" and r["split"] == "test"
        ]
    for s in SOURCES:
        subset = [r for r in rows if r["parent"].startswith(s + "/")]
        yield from sorted(
            subset,
            key=lambda r: hashlib.sha256(("phase5/" + r["parent"]).encode()).digest(),
        )[:8]


def signature(p):
    with Image.open(p) as pic:
        a = (
            255
            - np.asarray(
                pic.convert("L").resize((128, 128), Image.Resampling.BOX),
                dtype=np.float32,
            ).flatten()
        )
    return a / max(np.linalg.norm(a), 1e-6)


def screen():
    seen = {}
    for p in sorted((ROOT / "PID2Graph/Complete").glob("*/*")):
        key = p.parent.name + "/" + p.stem
        if p.suffix in (".png", ".jpg") and split(key) != "test":
            seen[key] = signature(p)
    for r in selection():
        key = r["parent"]
        assert split(key) == "test" and key not in seen
        p = ROOT / r["image"]
        sig = signature(p)
        sim, nearest = max((float(sig @ old), k) for k, old in seen.items())
        seen[key] = sig
        yield {
            "parent": key,
            "nearest": nearest,
            "cosine": sim,
            "eligible": int(sim < 0.98),
            "image_sha": hashlib.sha256(p.read_bytes()).hexdigest(),
            "graph_sha": hashlib.sha256((ROOT / r["graph"]).read_bytes()).hexdigest(),
        }


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(Sample()) as z:
        pairs = [(z.getinfo(r["graph"]), z.getinfo(r["image"])) for r in selection()]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(fetch, pairs))
    rows = list(screen())
    with (OUT / "screen.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
