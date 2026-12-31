"""Generate editable weak labels on verified real sheets, never on reference graphs."""

import csv
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from screen515 import OUT, ROOT, fingerprint, pdf

WORK = Path("data/annotations516")
REPORT = Path("results/phase516")


def read(name):
    with (OUT / name).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def rid(row):
    return row["source"] + "-" + row["page"]


def digest(b):
    return hashlib.sha256(b).hexdigest()


def prepare(job):
    source, sha, rows = job
    path = ROOT / (source + ".pdf")
    if not path.exists():
        path = Path("data/industrial") / path.name
    if fingerprint(path) != sha:
        raise ValueError(source)
    with pdf.open(path) as doc:
        for r in rows:
            folder = WORK / rid(r)
            folder.mkdir(exist_ok=True, parents=True)
            p = doc[int(r["page"]) - 1]
            cache = folder / "image.png"
            meta = folder / "meta.json"
            if meta.exists() and cache.exists():
                m = json.loads(meta.read_text())
                if m["pdf"] == sha and fingerprint(cache) == m["raster"]:
                    continue
                raise ValueError("Existing annotation image changed")
            z = 4096 / max(p.rect.width, p.rect.height)
            pix = p.get_pixmap(
                matrix=pdf.Matrix(z, z), colorspace=pdf.csGRAY, alpha=False
            )
            pix.save(cache)
            meta.write_text(
                json.dumps(
                    {
                        "pdf": sha,
                        "raster": fingerprint(cache),
                        "width": pix.width,
                        "height": pix.height,
                    }
                )
            )
    return source, len(rows)


def strokes(ink):
    close = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((1, 10), np.uint8))
    return cv2.morphologyEx(close, cv2.MORPH_OPEN, np.ones((1, 52), np.uint8))


def isolated(arr, u, b, v):
    # Reject parallel rules around label boxes and crowded text.
    if b - u < 67:
        return False
    stripe = arr[max(0, v - 68) : v + 69, u + 8 : b - 7]
    dy = np.abs(np.arange(len(stripe)) + max(0, v - 68) - v)
    hits = stripe.sum(axis=1) / stripe.shape[1]
    if hits[(dy > 6) & (dy < 54)].max(initial=0) > 0.72:
        return False
    if (hits[dy > 6] > 0.60).sum() > 3:
        return False
    if hits[(dy > 6) & (dy < 18)].mean() > 0.095:
        return False
    for x in [u, b]:
        patch = arr[v - 22 : v + 23, x - 22 : x + 23]
        if (
            patch[
                np.ix_(np.abs(np.arange(-22, 23)) > 5, np.abs(np.arange(-22, 23)) > 5)
            ].mean()
            > 0.065
        ):
            return False
    return True


def proposals(im):
    ink = (im < 158).astype(np.uint8)
    h, w = ink.shape
    hor = strokes(ink)
    ver = strokes(ink.T).T
    _, _, stats, pts = cv2.connectedComponentsWithStats(
        cv2.dilate(hor, np.ones((1, 5), np.uint8))
        & cv2.dilate(ver, np.ones((5, 1), np.uint8))
    )
    nodes = []
    shifts = np.arange(5, 34)
    for (_, _, dx, dy, _), (x, y) in zip(stats[1:], pts[1:], strict=True):
        x, y = round(x), round(y)
        if not (
            0.035 * w < x < 0.805 * w and 0.055 * h < y < 0.85 * h and max(dx, dy) <= 17
        ):
            continue
        if min(x, y, w - x, h - y) < 36 or not ink[y - 3 : y + 4, x - 3 : x + 4].any():
            continue
        votes = [
            a[v - 3 : v + 4, u + sign * shifts].any(axis=0).mean()
            for a, u, v in [(hor, x, y), (ver.T, y, x)]
            for sign in (1, -1)
        ]
        rays = [v > 0.72 for v in votes]
        if not (any(rays[:2]) and any(rays[2:])):
            continue
        nodes.append((x, y, rays))
    out = []
    for axis in (0, 1):
        arr = ink.T if axis else ink
        order = sorted((p[axis], p[1 - axis], p[2]) for p in nodes)
        for i, (u, v, dirs) in enumerate(order):
            if not dirs[2 * axis]:
                continue
            for b, t, back in order[i + 1 :]:
                if b - u > max(h, w) * 0.48:
                    break
                if abs(t - v) > 5 or b - u < 9:
                    continue
                if sum(back) == 4:
                    continue
                if not back[2 * axis + 1] or sum(dirs) == 4 or b - u < 42:
                    break
                mid = (v + t) // 2
                line = arr[mid - 4 : mid + 5, u + 4 : b - 3].any(axis=0)
                cuts = np.flatnonzero(np.diff(np.r_[1, line, 1].astype(int))).reshape(
                    -1, 2
                )
                gaps = np.diff(cuts, axis=1).ravel()
                coverage = line.mean()
                if coverage >= 0.955 and gaps.max(initial=0) <= 9:
                    kind = "solid"
                elif (
                    0.40 <= coverage < 0.955
                    and len(gaps) >= 2
                    and gaps.max() <= 17
                    and np.median(gaps) >= 3
                ):
                    kind = "non-solid"
                else:
                    break
                if not isolated(arr, u, b, mid):
                    break
                # Long frame lines crossing most of the page.
                axis_mask = ver.T if axis else hor
                if axis_mask[mid - 4 : mid + 5].any(axis=0).mean() > 0.74:
                    break
                if kind == "non-solid" and (len(gaps) < 3 or gaps.std() > 4):
                    break
                a1, a2 = ([v, u], [t, b]) if axis else ([u, v], [b, t])
                if not any(
                    max(
                        abs(a - b)
                        for a, b in zip(
                            a1 + a2, e["points"][0] + e["points"][1], strict=True
                        )
                    )
                    < 9
                    for e in out
                ):
                    out.append(
                        {
                            "points": [a1, a2],
                            "kind": kind,
                            "coverage": round(float(coverage), 4),
                        }
                    )
                break
    return out


def infer(row):
    cv2.setNumThreads(1)
    key = rid(row)
    folder = WORK / key
    raw = (folder / "image.png").read_bytes()
    m = json.loads((folder / "meta.json").read_text())
    if digest(raw) != m["raster"]:
        raise ValueError(key)
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
    edges = proposals(im)
    for e in edges:
        e["id"] = digest((m["raster"] + json.dumps(e["points"])).encode())[:20]
    blob = json.dumps(edges, sort_keys=True).encode()
    p = folder / "proposals.json"
    if p.exists() and p.read_bytes() != blob and (WORK / "review.sqlite").exists():
        raise ValueError("Version the annotation database before changing proposals")
    p.write_bytes(blob)
    n = Counter(e["kind"] for e in edges)
    return {
        "sheet": key,
        "project": row["project"],
        "candidates": len(edges),
        "solid": n["solid"],
        "dashed": n["non-solid"],
        "raster": m["raster"],
        "batch": digest(blob),
    }


def main():
    rows = read("manifest.csv")
    assert all(r["kind"] == "PID" and r["status"] == "accepted" for r in rows)
    assert len(set(map(rid, rows))) == len(rows)
    hashes = {r["key"]: r["sha256"] for r in read("sources.csv")}
    jobs = [
        (k, hashes[k], [r for r in rows if r["source"] == k])
        for k in sorted({r["source"] for r in rows})
    ]
    reuse = {}
    if "--append" in sys.argv:
        with (REPORT / "queue.csv").open() as stream:
            for entry in csv.DictReader(stream):
                folder = WORK / entry["sheet"]
                if (
                    fingerprint(folder / "proposals.json") != entry["batch"]
                    or fingerprint(folder / "image.png") != entry["raster"]
                ):
                    raise ValueError("Invalid queue hashes")
                reuse[entry["sheet"]] = entry
        if not set(reuse).issubset(set(map(rid, rows))):
            raise ValueError("Roster changed, not append-only")
    with ProcessPoolExecutor(3) as pool:
        for result in pool.map(prepare, jobs):
            print(result, flush=True)
        reuse.update(
            {
                entry["sheet"]: entry
                for entry in pool.map(
                    infer, [row for row in rows if rid(row) not in reuse]
                )
            }
        )
        info = [reuse[rid(r)] | {"project": r["project"]} for r in rows]
    REPORT.mkdir(exist_ok=True, parents=True)
    with (REPORT / "queue.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(info[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(info)
    print(
        len(info),
        sum(int(r["candidates"]) for r in info),
        sum(int(r["candidates"]) == 0 for r in info),
    )


if __name__ == "__main__":
    main()
