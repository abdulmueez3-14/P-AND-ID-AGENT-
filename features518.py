"""Measure endpoint context without loading assessment labels."""

import json

import cv2
import numpy as np

from io518 import BASE, CACHE, PRIOR, WORK, digest, rows, save


def evidence(boxes):
    conf = boxes[..., 0]
    distance = np.linalg.norm(boxes[..., 1:3], axis=-1)
    local = conf * np.exp(-distance / 55)
    return {
        "junction": float(local[:, :, 0].max()),
        "junction_pair": float(local[:, :, 0].max(1).min()),
        "valve": float(local[:, :, 1].max()),
        "instrument": float(local[:, :, 3].max()),
        "arrow": float(local[:, :, 4].max()),
        "equipment": float(local[:, :, 5:].max()),
        "symbol": float(local[:, :, 1:].max()),
        "support": float(local[:, :, 1:].max((1, 2)).min()),
        "vicinity": float(conf[:, :, 1:].max()),
    }


def ray(a, x, y, dx, dy):
    i = np.arange(7, 70)
    u = x + dx * i
    v = y + dy * i
    inside = (u >= 3) & (u < a.shape[1] - 3) & (v >= 3) & (v < a.shape[0] - 3)
    off = np.arange(-3, 4)[:, None]
    return a[v[inside] + off * dx, u[inside] + off * dy].any(0).sum() / len(i)


def features(a, e, r, b):
    (x, y), (u, v) = e["points"]
    if abs(v - y) > abs(u - x):
        x, y, u, v = y, x, v, u
        a = a.T
    sides = np.array(
        [[ray(a, i, j, 0, sign) for sign in (-1, 1)] for i, j in [(x, y), (u, v)]]
    )
    ends = [ray(a, x, y, -1, 0), ray(a, u, v, 1, 0)]
    mid = (y + v) // 2
    stripe = a[mid - 4 : mid + 5, x + 6 : u - 5]
    band = a[max(0, mid - 36) : mid + 37, x + 6 : u - 5]
    return {
        **{k: int(r[k]) for k in ["parallel", "grid", "native", "port", "heavy"]},
        "closed": int(r["strict"] == "closed_outline"),
        "prior": int(r["reason"] != "retain"),
        "length": u - x,
        "broken": int(e["kind"] == "non-solid"),
        "coverage": e["coverage"],
        "width": np.median(stripe.sum(0)),
        "clutter": band.mean(),
        "same": sides.min(0).max(),
        "opposite": max(min(sides[0, 0], sides[1, 1]), min(sides[0, 1], sides[1, 0])),
        "tee": sides.min(1).max(),
        "extension": max(ends),
        "both": min(ends),
        **evidence(b),
    }


def main():
    prior = {(r["sheet"], r["edge"]): r for r in rows(PRIOR / "decisions.csv")}
    samples = []
    for row in rows(BASE / "queue.csv"):
        k = row["sheet"]
        folder = WORK / k
        raw = (folder / "image.png").read_bytes()
        blob = (folder / "proposals.json").read_bytes()
        with np.load(CACHE / (k + ".npz")) as f:
            if not (
                digest(raw) == row["raster"] == str(f["raster"])
                and digest(blob) == row["batch"] == str(f["batch"])
            ):
                raise ValueError(k)
            ink = cv2.imdecode(np.frombuffer(raw, np.uint8), 0) < 185
            for e, boxes in zip(json.loads(blob), f["boxes"], strict=True):
                r = prior[k, e["id"]]
                samples.append(
                    {"sheet": k, "edge": e["id"], **features(ink, e, r, boxes)}
                )
    save("features.csv", samples)
    print(len(samples))


if __name__ == "__main__":
    main()
