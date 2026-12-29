"""Select new test parents and screen against all prior local parents."""

import csv
import hashlib
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from protocol5 import ROOT, SOURCES, Sample, fetch, signature, split
from samples55 import WORK
from summary35 import read

OUT = Path("runs/phase55")
SHA = "7026cc915f5a62e5b036047d34b8e0504f989cb97a287871075d662ff2fbf8b7"


def selected_rows():
    old = {r["parent"] for r in read(Path("results/phase5/screen.csv"))}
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
            key=lambda r: hashlib.sha256(("fresh55/" + r["parent"]).encode()).digest(),
        )[:8]


def check_weights():
    if hashlib.sha256((WORK / "detector.onnx").read_bytes()).hexdigest() != SHA:
        raise ValueError("Reproduce the archived weights for frozen evaluation")


def prepare():
    check_weights()
    rows = list(selected_rows())
    keys = {r["parent"] for r in rows}
    assert len(keys) == 16 and all(split(k) == "test" for k in keys)
    OUT.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(Sample()) as z:
        pairs = [(z.getinfo(r["graph"]), z.getinfo(r["image"])) for r in rows]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(fetch, pairs))
    seen = {
        p.parent.name + "/" + p.stem: signature(p)
        for p in sorted((ROOT / "PID2Graph/Complete").glob("*/*"))
        if p.suffix in (".jpg", ".png") and p.parent.name + "/" + p.stem not in keys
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
