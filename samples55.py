"""Build half-scale grayscale training rasters and center targets. No test data."""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from cohort import cohort
from experiment import load
from prepare import ROOT, split
from references import training
from repair import center

CLASSES = ("crossing", "valve", "general", "instrumentation", "arrow", "tank", "pump")
WORK = Path("data/detector55")


def raster(im):
    pixels = np.asarray(im)
    h, w = pixels.shape
    return 255 - cv2.resize(
        pixels[: h // 2 * 2, : w // 2 * 2],
        (w // 2, h // 2),
        interpolation=cv2.INTER_AREA,
    )


def development():
    return [
        p for i, p in enumerate(cohort(26)) if i % 26 in (0, 4, 8, 12, 16, 20, 24, 25)
    ]


def label_array(graph):
    rows = []
    for _, d in graph.nodes(data=True):
        if d["label"] not in CLASSES:
            continue
        x, y = center(d)
        rows.append(
            (
                CLASSES.index(d["label"]),
                x,
                y,
                d["xmax"] - d["xmin"],
                d["ymax"] - d["ymin"],
            )
        )
    return np.array(rows, dtype=np.float32)


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    for i, n in enumerate(training()):
        p = ROOT / n
        key = p.parent.name + "/" + p.stem
        assert split(key) == "train"
        im = Image.open(p).convert("L")
        g = load(p.with_suffix(".graphml"), im.size)
        np.savez(
            WORK / f"train{i:02}.npz", parent=key, ink=raster(im), labels=label_array(g)
        )
        print(key, flush=True)
