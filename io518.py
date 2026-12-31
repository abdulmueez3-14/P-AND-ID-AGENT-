"""File boundaries between the CUDA and PDF environments."""

import csv
import hashlib
from pathlib import Path

WORK = Path("data/annotations516")
BASE = Path("results/phase516")
PRIOR = Path("results/phase517")
OUT = Path("results/phase518")
CACHE = Path("data/annotations518")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def rows(path):
    with path.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def save(name, data):
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / name).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)
