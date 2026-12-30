"""Select new test parents and screen against all prior local parents."""

import csv
import hashlib
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fresh55 import check_weights as check_previous
from protocol5 import ROOT, SOURCES, Sample, fetch, signature, split
from samples56 import WORK
from summary35 import read

OUT = Path("runs/phase56")
SHA = "26e86f56aa0a99c51c81396e576b7d0843e8394f0856b6f3ae40dccae8f16317"


def selected_rows():
    old = {
        r["parent"]
        for phase in ("phase5", "phase55")
        for r in read(Path("results") / phase / "screen.csv")
    }
    with (ROOT / "manifest.csv").open(encoding="utf8") as stream:
        pool = [
            r
            for r in csv.DictReader(stream)
            if r["kind"] == "Complete"
            and r["split"] == "test"
            and r["parent"] not in old
        ]
    for source in SOURCES:
        rows = [r for r in pool if r["parent"].startswith(source + "/")]
        yield from sorted(
            rows,
            key=lambda r: hashlib.sha256(("fresh56/" + r["parent"]).encode()).digest(),
        )[:8]


def check_weights():
    if hashlib.sha256((WORK / "detector.onnx").read_bytes()).hexdigest() != SHA:
        raise ValueError("Reproduce the archived weights for frozen evaluation")


def prepare():
    check_previous()
    check_weights()
    rows = list(selected_rows())
    keys = {r["parent"] for r in rows}
    assert len(keys) == 16 and all(split(k) == "test" for k in keys)
    OUT.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(Sample()) as z:
        pairs = [(z.getinfo(r["graph"]), z.getinfo(r["image"])) for r in rows]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(fetch, pairs))
    paths = [
        p
        for p in sorted((ROOT / "PID2Graph/Complete").glob("*/*"))
        if p.suffix in (".png", ".jpg") and p.parent.name + "/" + p.stem not in keys
    ]
    with ThreadPoolExecutor(4) as pool:
        seen = {
            p.parent.name + "/" + p.stem: s
            for p, s in zip(paths, pool.map(signature, paths), strict=True)
        }
    for r in rows:
        sig = signature(ROOT / r["image"])
        sim, nearest = max((float(sig @ v), k) for k, v in seen.items())
        seen[r["parent"]] = sig
        r.update(nearest=nearest, similarity=sim, eligible=int(sim < 0.98))
        for k in ("image", "graph"):
            r[k + "_sha"] = hashlib.sha256((ROOT / r[k]).read_bytes()).hexdigest()
    with (OUT / "screen.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    prepare()
