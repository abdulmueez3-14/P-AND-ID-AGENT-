"""Extract aligned PDF strokes and closed curved symbols for local review."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from propose516 import ROOT, WORK, fingerprint, pdf, read, rid

CACHE = Path("data/annotations517")
REPORT = Path("results/phase517")


def geometry(page):
    z = 4096 / max(page.rect.width, page.rect.height)
    m = page.rotation_matrix * pdf.Matrix(z, z)
    lines = []
    symbols = []

    def add(a, b, width):
        x, y = pdf.Point(a) * m
        u, v = pdf.Point(b) * m
        if max(abs(x - u), abs(y - v)) >= 12 and min(abs(x - u), abs(y - v)) < 1.5:
            lines.append((x, y, u, v, width))

    for d in page.get_cdrawings():
        width = (d.get("width") or 0) * z
        curves = 0
        for op, *pts in d["items"]:
            if op == "l":
                add(*pts, width)
            elif op == "re":
                r = pdf.Rect(pts[0])
                for a, b in [(r.tl, r.tr), (r.tr, r.br), (r.br, r.bl), (r.bl, r.tl)]:
                    add(a, b, width)
            elif op == "c":
                curves += 1
        if curves >= 2:
            r = pdf.Rect(d["rect"]) * m
            if (
                16 <= min(r.width, r.height)
                and max(r.width, r.height) <= 450
                and max(r.width, r.height) < 3 * min(r.width, r.height)
            ):
                symbols.append(tuple(r))
    return np.array(lines, dtype="f").reshape(-1, 5), np.array(
        symbols, dtype="f"
    ).reshape(-1, 4)


def collect(job):
    source, sha, rows = job
    path = ROOT / (source + ".pdf")
    if not path.exists():
        path = Path("data/industrial") / path.name
    if fingerprint(path) != sha:
        raise ValueError(source)
    with pdf.open(path) as doc:
        for r in rows:
            key = rid(r)
            meta = json.loads((WORK / key / "meta.json").read_text())
            if meta["pdf"] != sha:
                raise ValueError(key)
            dest = CACHE / (key + ".npz")
            lines, symbols = geometry(doc[int(r["page"]) - 1])
            np.savez(
                dest, lines=lines, symbols=symbols, raster=meta["raster"], source=sha
            )
    return source, len(rows)


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    rows = read("manifest.csv")
    hashes = {r["key"]: r["sha256"] for r in read("sources.csv")}
    with ProcessPoolExecutor(4) as pool:
        for result in pool.map(
            collect,
            [
                (s, hashes[s], [r for r in rows if r["source"] == s])
                for s in sorted({r["source"] for r in rows})
            ],
        ):
            print(result, flush=True)
