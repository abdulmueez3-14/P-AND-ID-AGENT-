"""Independent structural checks from PDF paths, never used in inference."""

from pathlib import Path

import cv2
import numpy as np
import pymupdf

from benchmark5 import record
from references513 import EXPANDED


def vectors(page):
    scale = 5100 / page.rect.width
    masks = np.zeros((4, round(page.rect.height * scale), 5100), np.uint8)
    for path in page.get_drawings():
        for op, *coords in path["items"]:
            if op != "l":
                continue
            a, b = [
                np.rint(np.array(tuple(t * page.rotation_matrix)) * scale).astype(int)
                for t in coords
            ]
            dx, dy = b - a
            if max(abs(dx), abs(dy)) < 5:
                continue
            k = 0 if abs(dy) <= 1 else 1 if abs(dx) <= 1 else 2 if dx * dy > 0 else 3
            cv2.line(masks[k], tuple(a), tuple(b), 1, 2)
    return masks


def check(parent, masks):
    for j, (x, y, _, points, links) in enumerate(EXPANDED[parent]):
        coords = [(x + 2 * u, y + 2 * v) for u, v in points]
        for i, (a, b) in enumerate(coords):
            patch = masks[:, b - 8 : b + 9, a - 8 : a + 9]
            count = int((patch.sum(axis=(1, 2)) >= 6).sum())
            yield {
                "parent": parent,
                "window": j,
                "kind": "point",
                "item": str(i),
                "evidence": count,
                "supported": int(count >= 2),
            }
        for i, k, t in links:
            a, b = coords[i]
            c, d = coords[k]
            if abs(a - c) > abs(b - d):
                track = masks[0, b - 5 : b + 6, min(a, c) : max(a, c)].any(axis=0)
            else:
                track = masks[1, min(b, d) : max(b, d), a - 5 : a + 6].any(axis=1)
            coverage = float(track.mean())
            yield {
                "parent": parent,
                "window": j,
                "kind": t,
                "item": f"{i}-{k}",
                "evidence": round(coverage, 4),
                "supported": int(
                    coverage >= 0.75 if t == "solid" else 0.35 <= coverage <= 0.95
                ),
            }


if __name__ == "__main__":
    path = Path("runs/phase513/check.csv")
    path.unlink(missing_ok=True)
    with pymupdf.open("data/industrial/RuttanVerified.pdf") as doc:
        for p in EXPANDED:
            for r in check(p, vectors(doc[int(p.split("/")[1]) - 1])):
                record(path, r)
                if not r["supported"]:
                    print(r["parent"], r["window"], r["kind"], r["item"], r["evidence"])
