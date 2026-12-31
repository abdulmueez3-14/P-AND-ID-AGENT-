"""Orthogonal pipe hypotheses supported by directional ink and line continuity."""

import itertools

import cv2
import numpy as np

from graph56 import graph, projections
from lines55 import mask_symbols
from repair import center


def strokes(ink):
    # Fill short dash gaps, retain only long runs.
    filled = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((1, 12), np.uint8))
    return cv2.morphologyEx(filled, cv2.MORPH_OPEN, np.ones((1, 49), np.uint8))


def support(ink, x, y):
    out = []
    for a, u, v in ((ink, x, y), (ink.T, y, x)):
        for sign in (1, -1):
            track = a[v - 2 : v + 3, u + sign * np.arange(4, 44)].any(axis=0)
            out.append(float(track.mean()))
    return out


def refine(image, hits):
    ink = (np.asarray(image) < 160).astype(np.uint8)
    h, w = ink.shape
    horiz = strokes(ink)
    vert = strokes(ink.T).T
    cross = horiz & vert
    _, _, stats, centers = cv2.connectedComponentsWithStats(cross)
    candidates = []
    strong = [r for r in hits if r[1] == "crossing" and r[0] >= 0.5]
    for (_, _, dx, dy, _), (a, b) in zip(stats[1:], centers[1:], strict=True):
        x, y = round(a), round(b)
        if min(x, y, w - x, h - y) < 46 or max(dx, dy) > 18:
            continue
        votes = support(ink, x, y)
        active = [v >= 0.56 for v in votes]
        if not (any(active[:2]) and any(active[2:])):
            continue
        if not ink[y - 2 : y + 3, x - 2 : x + 3].any():
            continue
        if any(0.22 < v < 0.56 for v in votes):
            continue
        # For inferred junctions, require a terminating ray to disambiguate overpasses.
        if sum(active) == 4:
            continue
        if any((x - u) ** 2 + (y - v) ** 2 < 144 for _, _, u, v, *_ in strong):
            continue
        if any((x - u) ** 2 + (y - v) ** 2 < 144 for _, _, u, v, *_ in candidates):
            continue
        if any(
            k != "crossing"
            and s >= 0.30
            and abs(x - u) < bw * 0.47
            and abs(y - v) < bh * 0.47
            for s, k, u, v, bw, bh, _ in hits
        ):
            continue
        # Reject text, double walls and other non-pipe clutter.
        patch = ink[y - 24 : y + 25, x - 24 : x + 25].copy()
        patch[20:29, :] = 0
        patch[:, 20:29] = 0
        if patch.sum() > 130:
            continue
        candidates.append(
            [
                0.55,
                "crossing",
                x,
                y,
                8,
                8,
                [0.85 if t else 0.05 for t in active] + [0.5] * 4,
            ]
        )
    kept = []
    for hit in hits:
        s, k, x, y, *_ = hit
        if k == "crossing" and s >= 0.5:
            if min(x, y, w - x, h - y) < 46:
                continue
            v = support(ink, x, y)
            if min(max(v[:2]), max(v[2:])) < 0.45:
                continue
        kept.append(hit)
    walls = basins(ink)
    return sorted(
        [
            r
            for r in kept + candidates
            if r[1] != "crossing" or r[0] < 0.5 or not walls[r[3], r[2]]
        ],
        reverse=True,
    )


def basins(ink):
    # Water levels spanning double vertical tank walls are not pipes.
    vertical = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((115, 1), np.uint8))
    doubled = np.zeros_like(ink)
    for delta in range(7, 17):
        overlap = vertical[:, delta:] & vertical[:, :-delta]
        doubled[:, delta:] |= overlap
        doubled[:, :-delta] |= overlap
    walls = cv2.dilate(doubled, np.ones((19, 17), np.uint8))
    rows = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, 600), np.uint8))
    for y in np.where(rows.any(axis=1))[0]:
        for l, r in np.flatnonzero(np.diff(np.r_[0, rows[y], 0])).reshape(-1, 2):
            if walls[y, l] and walls[y, r - 1]:
                walls[max(0, y - 5) : y + 6, l:r] = 1
    return walls


def direct(track):
    # Return a type only for continuous lines or regular repeated gaps.
    if len(track) < 26:
        return None
    cover = track.mean()
    gaps = np.flatnonzero(np.diff(np.r_[1, track, 1].astype(int))).reshape(-1, 2)
    lengths = np.diff(gaps, axis=1).ravel()
    if cover > 0.97 and lengths.max(initial=0) <= 4:
        return "solid"
    significant = lengths[lengths >= 4]
    if (
        len(significant) >= 3
        and 0.42 < cover < 0.87
        and significant.max() <= 18
        and np.ptp(significant) <= 4
    ):
        return "non-solid"
    return None


def arc_trace(pix, y, start, end):
    track = pix[y - 2 : y + 3, start:end].any(axis=0)
    if len(track) < 45 or y < 22 or y + 22 >= len(pix):
        return track
    # A drawn line jump is an arc, with a perpendicular line through the gap.
    gaps = np.flatnonzero(np.diff(np.r_[1, track, 1].astype(int))).reshape(-1, 2)
    for (l, b), (c, r) in itertools.pairwise(gaps):
        if not (
            4 <= b - l <= 21
            and 4 <= r - c <= 21
            and c - b <= 6
            and abs((b - l) - (r - c)) <= 5
        ):
            continue
        mid = start + (b + c) // 2
        if pix[y - 21 : y + 22, mid - 2 : mid + 3].any(axis=1).mean() < 0.94:
            continue
        radius = (r - l) / 2 + 1
        for direction in (-1, 1):
            offsets = np.arange(l, r)
            heights = np.rint(
                np.sqrt(np.maximum(0, radius**2 - (offsets - (r + l) / 2) ** 2))
            ).astype(int)
            if heights.max() > 19:
                continue
            yy = y + direction * heights
            sample = pix[yy[None, :] + np.arange(-3, 4)[:, None], start + offsets]
            if sample.any(axis=0).mean() > 0.91:
                track[l:r] = True
    return track


def trace(image, hits):
    g = graph(image, hits, 0.5, 0.25, 0.1)
    ink = np.asarray(image) < 160
    for axis in (0, 1):
        lines = {}
        for n, d in g.nodes(data=True):
            x, y = center(d)[:: 1 if axis == 0 else -1]
            lines.setdefault(y, []).append((x, n))
        pix = ink.T if axis else ink
        for y, row in lines.items():
            row.sort()
            for (a, u), (b, v) in itertools.pairwise(row):
                if g.has_edge(u, v):
                    continue
                kind = direct(arc_trace(pix, y, a + 4, b - 3))
                if kind:
                    g.add_edge(u, v, edge_label=kind)
    return mask_symbols(g, projections(hits, 0.5, 0.25))
