"""Validate proposal lineage and produce blinded-to-score sample crops for triage."""

import csv
import json
import random
from collections import Counter

from PIL import Image, ImageDraw

from annotate516 import validate
from propose516 import REPORT, WORK, digest, fingerprint, read, rid


def audit():
    roster = {rid(r): r for r in read("manifest.csv")}
    hashes = {r["key"]: r["sha256"] for r in read("sources.csv")}
    with (REPORT / "queue.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert list(roster) == [r["sheet"] for r in rows]
    seen = set()
    pool = []
    counts = Counter()
    for r in rows:
        k = r["sheet"]
        f = WORK / k
        meta = json.loads((f / "meta.json").read_text())
        assert meta["pdf"] == hashes[roster[k]["source"]]
        assert meta["raster"] == r["raster"] == fingerprint(f / "image.png")
        assert r["raster"] not in seen
        seen.add(r["raster"])
        with Image.open(f / "image.png") as im:
            assert im.size == (meta["width"], meta["height"])
            im.verify()
        blob = (f / "proposals.json").read_bytes()
        assert digest(blob) == r["batch"]
        edges = json.loads(blob)
        assert len(edges) == int(r["candidates"])
        geom = set()
        for e in edges:
            validate(dict(e, state="pending"), meta["width"], meta["height"])
            assert (
                e["id"]
                == digest((meta["raster"] + json.dumps(e["points"])).encode())[:20]
            )
            assert 0 <= e["coverage"] <= 1
            pts = tuple(sorted(map(tuple, e["points"])))
            assert pts not in geom
            geom.add(pts)
            counts[e["kind"]] += 1
            pool.append((k, e))
        assert sum(e["kind"] == "solid" for e in edges) == int(r["solid"])
        assert sum(e["kind"] == "non-solid" for e in edges) == int(r["dashed"])
    print(
        len(rows),
        "sheets",
        len({r["project"] for r in rows}),
        "projects",
        counts,
        len(pool),
        "proposals",
        sum(int(r["candidates"]) == 0 for r in rows),
        "empty",
    )
    return pool


def panel(pool, seed=51601, size=48, report=REPORT, output=WORK):
    samples = random.Random(seed).sample(sorted(pool, key=lambda t: t[1]["id"]), size)
    with (report / "sample.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["number", "sheet", "edge", "kind"])
        for j, (k, e) in enumerate(samples):
            w.writerow([j, k, e["id"], e["kind"]])
    for start in range(0, size, 24):
        img = Image.new("RGB", (4 * 244, 6 * 156), "white")
        draw = ImageDraw.Draw(img)
        for j, (k, e) in enumerate(samples[start : start + 24]):
            (x, y), (a, b) = e["points"]
            scale = max(1, (abs(x - a) + 130) / 242, (abs(y - b) + 110) / 136)
            left, top = (
                round((x + a) / 2 - 121 * scale),
                round((y + b) / 2 - 68 * scale),
            )
            with Image.open(WORK / k / "image.png") as im:
                patch = im.crop(
                    (left, top, left + round(242 * scale), top + round(136 * scale))
                ).resize((242, 136))
            u, v = j % 4 * 244, j // 4 * 156
            img.paste(patch, (u, v + 18))
            draw.text((u, v), str(j + start) + " " + k + " " + e["kind"], fill="black")
            for px, py in e["points"]:
                ix, iy = u + (px - left) / scale, v + 18 + (py - top) / scale
                draw.ellipse((ix - 5, iy - 5, ix + 5, iy + 5), outline="red", width=2)
        img.save(output / f"sample{start}.png")


if __name__ == "__main__":
    panel(audit())
