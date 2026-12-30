"""Expand training using complete parents only. Preserve split and verify ZIP CRC."""

import hashlib
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from cohort import SOURCES, fetch
from experiment import load
from prepare import ROOT, Sample, split
from references import training
from samples55 import label_array, raster

WORK = ROOT / "detector56"


def names():
    prior = set(training())
    with zipfile.ZipFile(ROOT / "tail") as z:
        for source in SOURCES:
            pool = [
                p
                for p in z.namelist()
                if p.startswith("PID2Graph/Complete/" + source + "/")
                and p.endswith((".png", ".jpg"))
                and split(source + "/" + Path(p).stem) == "train"
            ]
            yield from sorted(
                pool,
                key=lambda p: (
                    p not in prior,
                    hashlib.sha256(("expand56" + p).encode()).digest(),
                ),
            )[:56]


def build(item):
    i, pair = item
    p = ROOT / pair[1].filename
    key = p.parent.name + "/" + p.stem
    assert split(key) == "train"
    target = WORK / f"train{i:03}.npz"
    if target.exists():
        with np.load(target) as d:
            assert str(d["parent"]) == key
        return
    fetch(pair)
    im = Image.open(p).convert("L")
    g = load(p.with_suffix(".graphml"), im.size)
    np.savez(target, parent=key, ink=raster(im), labels=label_array(g))


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    with zipfile.ZipFile(Sample()) as z:
        pairs = [
            (z.getinfo(Path(n).with_suffix(".graphml").as_posix()), z.getinfo(n))
            for n in names()
        ]
        assert len(pairs) == 112
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(build, enumerate(pairs)))
