"""Native PDF line geometry, image evidence and optional foreground support."""

import itertools
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from filter513 import strength
from geometry512 import arc_trace, basins, refine, trace
from graph56 import directions
from industrial510 import DOCS, ROOT, digest
from repair import center

OUT = Path("runs/phase514")


def extract(parent, shape):
    site, p = parent.split("/")
    path = ROOT / (site + ".pdf")
    if digest(path) != DOCS[site][0]:
        raise ValueError("Source mismatch")
    with pymupdf.open(path) as doc:
        page = doc[int(p) - 1]
        matrix = page.rotation_matrix * pymupdf.Matrix(
            shape[1] / page.rect.width, shape[0] / page.rect.height
        )
        rows = []
        for d in page.get_drawings():
            for op, *pts in d["items"]:
                if op != "l":
                    continue
                a, b = [tuple(round(v) for v in pt * matrix) for pt in pts]
                dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
                if max(dx, dy) < 5:
                    continue
                rows.append((*a, *b, 0 if dy <= 1 else 1 if dx <= 1 else 2))
    lines = np.array(rows, dtype=np.int32).reshape(-1, 5)
    folder = OUT / parent
    folder.mkdir(parents=True, exist_ok=True)
    np.save(folder / "segments.npy", lines)
    return lines


def masks(lines, shape):
    result = np.zeros((3, *shape), np.uint8)
    for x, y, u, v, k in lines:
        cv2.line(result[k], (x, y), (u, v), 1, 1)
    return result


def rays_at(paths, x, y):
    votes = []
    for data, u, v in [(paths[0], x, y), (paths[1].T, y, x)]:
        for sign in (1, -1):
            stripe = data[v - 2 : v + 3, u + sign * np.arange(2, 35)].any(axis=0)
            votes.append(float(stripe.mean()) if stripe[:8].any() else 0.0)
    return votes


def candidates(image, original, paths, prob):
    ink = (np.asarray(image) < 160).astype(np.uint8)
    walls = basins(ink)
    h, w = ink.shape
    prior = refine(image, original)
    nonnodes = [r for r in prior if r[1] != "crossing" or r[0] < 0.5]
    nodes = []
    for s, k, x, y, _, _, _ in prior:
        if k == "crossing" and s >= 0.5:
            nodes.append((x, y, s))
    # Derive line meetings directly from the PDF, without reference coordinates.
    hm = cv2.dilate(paths[0], np.ones((1, 7), np.uint8))
    vm = cv2.dilate(paths[1], np.ones((7, 1), np.uint8))
    _, _, _, pts = cv2.connectedComponentsWithStats(hm & vm)
    nodes.extend((round(x), round(y), 0.0) for x, y in pts[1:])
    weak = [(a, b) for sc, k, a, b, *_ in original if k == "crossing" and sc >= 0.16]
    accepted = []
    for x, y, s in nodes:
        if min(x, y, w - x, h - y) < 48 or walls[y, x]:
            continue
        if any((x - a) ** 2 + (y - b) ** 2 < 144 for _, _, a, b, *_ in accepted):
            continue
        votes = rays_at(paths, x, y)
        conf = strength(prob, x, y) if prob is not None else 0.0
        support = min(max(votes[:2]), max(votes[2:]))
        # A low segmentation value cannot veto clear native line evidence.
        if support < 0.38 or support + 0.12 * conf + 0.1 * s < 0.65:
            continue
        if min(votes) > 0.5 and s < 0.72:
            continue
        if not ink[y - 3 : y + 4, x - 3 : x + 4].any():
            continue
        if not s and any(
            label != "crossing"
            and sc >= 0.3
            and abs(x - u) < bw * 0.4
            and abs(y - v) < bh * 0.4
            for sc, label, u, v, bw, bh, _ in nonnodes
        ):
            continue
        if not s:
            # An uncorroborated CAD meeting needs a clean terminating elbow.
            active = sum(v > 0.35 for v in votes)
            nearby = any((x - u) ** 2 + (y - v) ** 2 <= 64 for u, v in weak)
            if not nearby and (active != 2 or sum(v < 0.12 for v in votes) != 2):
                continue
        if not s and support < 0.89 and support + 0.2 * conf < 0.8:
            continue
        # Geometry proposals are distinct from neural votes. Keep them below
        # the 0.94 learned-direction approval gate for downstream edits.
        accepted.append(
            [
                max(0.51, s),
                "crossing",
                x,
                y,
                8,
                8,
                [0.85 if v >= 0.36 else 0.05 for v in votes] + [0.5] * 4,
            ]
        )
    return sorted(nonnodes + accepted, reverse=True)


def build(image, raw, lines, prob):
    if len(lines) == 0:
        hits = refine(image, raw)
        return hits, trace(image, hits)
    paths = masks(lines, (image.height, image.width))
    hits = candidates(image, raw, paths, prob)
    g = trace(image, hits)
    # Retain measured detector attributes where the same endpoint was detected.
    g = directions(g, raw)
    ink = np.asarray(image) < 160
    for axis in (0, 1):
        by_line = {}
        for n, d in g.nodes(data=True):
            x, y = center(d)[:: 1 if axis == 0 else -1]
            by_line.setdefault(y, []).append((x, n))
        a = paths[axis] if not axis else paths[axis].T
        pix = ink if not axis else ink.T
        m = None if prob is None else (prob if not axis else prob.T)
        for y, points in by_line.items():
            for (l, u), (r, v) in itertools.pairwise(sorted(points)):
                if r - l < 18 or g.number_of_edges(u, v) > 1:
                    continue
                track = a[y - 3 : y + 4, l + 2 : r - 1].any(axis=0)
                visible = arc_trace(pix, y, l + 2, r - 1)
                gap = np.flatnonzero(np.diff(np.r_[1, track, 1].astype(int))).reshape(
                    -1, 2
                )
                widths = np.diff(gap, axis=1).ravel()
                conf = (
                    0
                    if m is None
                    else m[y - 3 : y + 4, l + 2 : r - 1].max(axis=0).mean() / 255
                )
                kind = None
                if visible.mean() >= 0.97 and track.mean() + 0.08 * conf >= 0.82:
                    kind = "solid"
                elif (
                    len(widths) >= 2
                    and 0.42 < track.mean() < 0.91
                    and widths.max() <= 20
                    and np.median(widths) >= 4
                ):
                    kind = "non-solid"
                if g.has_edge(u, v):
                    if track.mean() < 0.3 or (
                        visible.mean() < 0.8 and widths.max(initial=0) > 36
                    ):
                        g.remove_edge(u, v)
                    elif kind:
                        g[u][v][next(iter(g[u][v]))]["edge_label"] = kind
                elif kind:
                    g.add_edge(u, v, edge_label=kind)
    return hits, g
