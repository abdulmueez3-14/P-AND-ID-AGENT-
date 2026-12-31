"""Partial supervision from visually reviewed Virden points. No test inputs."""

import hashlib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from landmarks510 import POINTS
from samples55 import raster
from summary35 import read

WORK = Path("data/detector511")
TRAIN = {"Virden/6", "Virden/7", "Virden/8", "Virden/12", "Virden/13"}
VAL = {"Pahala/9", "Pahala/22", "Pahala/24"}
TEST = {"RuttanVerified/50", "RuttanVerified/51"}


def sheet(parent):
    row = next(
        r for r in read(Path("results/phase510/screen.csv")) if r["parent"] == parent
    )
    p = Path("runs/phase510") / parent / "sheet.png"
    assert (
        row["eligible"] == "1"
        and hashlib.sha256(p.read_bytes()).hexdigest() == row["image_sha"]
    )
    return Image.open(p).convert("L")


def enhance(im):
    a = np.asarray(im)
    ink = 255 - a
    # Restore thin pale lines before the detector halves the raster.
    boosted = cv2.LUT(ink, np.minimum(255, np.arange(256) * 5).astype(np.uint8))
    return Image.fromarray(255 - cv2.dilate(boosted, np.ones((2, 2), np.uint8)))


def prepare():
    WORK.mkdir(exist_ok=True, parents=True)
    patches = []
    offsets = []
    for parent in sorted(TRAIN):
        assert parent.startswith("Virden/")
        im = sheet(parent)
        x, y, z, points, _ = POINTS[parent]
        for pic in [im, enhance(im)]:
            arr = np.pad(raster(pic), 80)
            for a, b in points:
                u, v = x + a * z, y + b * z
                patches.append(arr[v // 2 : v // 2 + 160, u // 2 : u // 2 + 160])
                offsets.append([80 + u % 2 / 2, 80 + v % 2 / 2])
    np.savez(
        WORK / "virden.npz", patches=patches, offsets=offsets, parents=sorted(TRAIN)
    )


if __name__ == "__main__":
    prepare()
