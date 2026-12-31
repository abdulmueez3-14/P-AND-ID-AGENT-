"""Defer likely enclosure edges while preserving original reviewer decisions."""

import csv
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

from cad517 import CACHE, REPORT
from propose516 import REPORT as BASE
from propose516 import WORK, digest


def extent(ray):
    # Permit dash gaps but stop at whitespace.
    hits = np.flatnonzero(ray)
    if not len(hits) or hits[0] > 7:
        return 0
    jumps = np.flatnonzero(np.diff(hits) > 17)
    return int(hits[jumps[0] if jumps.size else -1]) + 1


def conservative(reason, port, heavy):
    # Repeated or crossing lines alone also occur in pipe manifolds.
    if reason == "closed_outline" and not (port or heavy):
        return reason
    if reason == "long_enclosure":
        return reason
    return "retain"


def context(ink, lines, symbols, e):
    (x, y), (a, b) = e["points"]
    vertical = abs(y - b) > abs(x - a)
    if vertical:
        ink = ink.T
        x, y, a, b = y, x, b, a
        lines = lines[:, [1, 0, 3, 2, 4]]
        symbols = symbols[:, [1, 0, 3, 2]]
    m = (y + b) // 2
    length = a - x
    # Continuous native stroke through the segment, including rotated PDFs.
    aligned = lines[(abs(lines[:, 1] - m) <= 4) & (abs(lines[:, 3] - m) <= 4)]
    lo = np.minimum(aligned[:, 0], aligned[:, 2])
    hi = np.maximum(aligned[:, 0], aligned[:, 2])
    support = (lo <= x + 6) & (hi >= a - 6)
    native = bool(support.any())
    through = bool(((lo < x - 18) & (hi > a + 18) & support).any())
    heavy = bool((aligned[support, 4] >= 2.2).any())
    # Nearby curved equipment and instrument outlines. Require alignment with a port.
    port = False
    for u in (x, a):
        distance = np.minimum(abs(symbols[:, 0] - u), abs(symbols[:, 2] - u))
        center = abs((symbols[:, 1] + symbols[:, 3]) / 2 - m)
        port |= bool(((distance < 13) & (center < 10)).any())
    # Opposite side of a tank, label box or table with two connecting sides.
    box = False
    parallel = 0
    grid = 0
    for sign in (-1, 1):
        region = ink[m + sign :: sign][:1600]
        l, r = [extent(region[:, u - 4 : u + 5].any(axis=1)) for u in (x, a)]
        side = min(l, r)
        if side >= 32:
            opposite = region[24 : side + 6, x + 5 : a - 4].mean(axis=1)
            if opposite.max(initial=0) > 0.80:
                box = True
            if side > max(55, length * 0.27):
                parallel += 1
        # Multiple matching rules beyond these corners suggest a repeated grid.
        near = region[35:320, x + 6 : a - 5].mean(axis=1) > 0.79
        grid += int(np.sum(np.diff(np.r_[0, near.astype(int)]) == 1))
    # A line continuing through both corners often belongs to a cabinet boundary.
    ends = [
        extent(ray.any(axis=0))
        for ray in (ink[m - 4 : m + 5, :x][:, ::-1], ink[m - 4 : m + 5, a + 1 :])
    ]
    reason = "retain"
    if box:
        reason = "closed_outline"
    elif grid >= 3 and not port:
        reason = "repeated_rules"
    elif not port and (through or min(ends) > 45) and parallel:
        reason = "crossing_rule"
    elif (
        parallel
        and length > 480
        and not (port or heavy)
        and (native or e["kind"] == "non-solid")
    ):
        reason = "long_enclosure"
    return {
        "strict": reason,
        "reason": conservative(reason, port, heavy),
        "native": int(native),
        "heavy": int(heavy),
        "port": int(port),
        "parallel": parallel,
        "grid": grid,
    }


def process(row):
    cv2.setNumThreads(1)
    key = row["sheet"]
    folder = WORK / key
    raw = (folder / "proposals.json").read_bytes()
    image = (folder / "image.png").read_bytes()
    meta = json.loads((folder / "meta.json").read_text())
    if digest(raw) != row["batch"] or digest(image) != row["raster"]:
        raise ValueError(key)
    ink = cv2.imdecode(np.frombuffer(image, np.uint8), 0) < 185
    with np.load(CACHE / (key + ".npz")) as f:
        if str(f["raster"]) != row["raster"] or str(f["source"]) != meta["pdf"]:
            raise ValueError(key)
        lines, symbols = f["lines"], f["symbols"]
    edges = json.loads(raw)
    audit = [
        dict(sheet=key, edge=e["id"], kind=e["kind"], **context(ink, lines, symbols, e))
        for e in edges
    ]
    kept = [e for e, t in zip(edges, audit, strict=True) if t["reason"] == "retain"]
    n = Counter(e["kind"] for e in kept)
    batch = digest(json.dumps(kept, sort_keys=True).encode())
    return row | {
        "batch": batch,
        "baseline": len(edges),
        "candidates": len(kept),
        "solid": n["solid"],
        "dashed": n["non-solid"],
        "strokes": len(lines),
        "symbols": len(symbols),
    }, audit


def save(name, rows):
    with (REPORT / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    REPORT.mkdir(parents=True, exist_ok=True)
    with (BASE / "queue.csv").open() as f:
        rows = list(csv.DictReader(f))
    with ProcessPoolExecutor(4) as pool:
        queue, logs = zip(*pool.map(process, rows), strict=True)
    logs = [e for log in logs for e in log]
    save("decisions.csv", logs)
    save("queue.csv", queue)
    print(Counter(e["reason"] for e in logs), sum(bool(r["candidates"]) for r in queue))


if __name__ == "__main__":
    main()
