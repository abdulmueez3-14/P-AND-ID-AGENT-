"""Find weak orthogonal junctions supported by local ink and existing endpoints."""

import numpy as np

from repair import center
from repair57 import apply, verify


def snap(g, h):
    h = list(h)
    for axis in (0, 1):
        x = h[axis + 2]
        near = {
            center(d)[axis] for d in g.nodes.values() if abs(center(d)[axis] - x) <= 4
        }
        if len(near) == 1:
            h[axis + 2] = near.pop()
    return h


def ink_votes(pix, x, y):
    if min(x, y, pix.shape[1] - x, pix.shape[0] - y) < 17:
        return [0.0] * 4
    return [
        float((a[b - 2 : b + 3, c + step * np.arange(3, 16)] < 128).any(axis=0).mean())
        for a, b, c in ((pix, y, x), (pix.T, x, y))
        for step in (1, -1)
    ]


def options(g, im, hits, scores):
    pix = np.asarray(im)
    for i, p in scores.items():
        s, label, x, y, _, _, arms = hits[i]
        if label != "crossing" or not 0.2 <= s < 0.5 or max(p, s) < 0.27:
            continue
        if any(
            (x - a) ** 2 + (y - b) ** 2 <= 144 for a, b in map(center, g.nodes.values())
        ):
            continue
        active = [k for k in range(4) if arms[k] > 0.9]
        if len({k // 2 for k in active}) < 2:
            continue
        h = snap(g, hits[i])
        votes = ink_votes(pix, *h[2:4])
        yield i, h, votes, active


def inspect(g, im, hits, i, h):
    moved = list(hits)
    moved[i] = h
    return verify(im, g, moved, i, False, minimum=1)


def supported(h, p, v, active):
    s, _, _, _, _, _, arms = h
    dashed = {k for k in active if arms[k + 4] > 0.8}
    if any(v[k] > 0.2 or arms[k] > 0.2 for k in range(4) if k not in active):
        return False
    if any(v[k] < (0.23 if k in dashed else 0.92) for k in active):
        return False
    if any(0.2 < arms[k + 4] < 0.8 for k in active):
        return False
    if len(active) == 2:
        return p >= 0.42 and s >= 0.30 and len(dashed) in (0, 2)
    if len(active) == 3:
        return s >= 0.4 and p >= 0.45 and len(dashed) == 2
    return len(active) == 4 and not dashed and min(p, s) >= 0.35


def reachable(g, h, active):
    x, y = h[2:4]
    available = set()
    for d in g.nodes.values():
        a, b = center(d)
        if x != a and y != b:
            continue
        k = (0 if a > x else 1) if y == b else (2 if b > y else 3)
        if k in active and d.get("score56", 0) >= 0.62 and d[f"ray{k ^ 1}"] >= 0.94:
            available.add(k)
    return len(available)


def lift(g, im, hits, scores):
    proposals = []
    for i, h, v, active in options(g, im, hits, scores):
        if not supported(h, scores[i], v, active):
            continue
        count = reachable(g, h, active)
        if count:
            proposals.append((count, scores[i], i, h, v, active))
    events = []
    for _, p, i, h, v, active in sorted(proposals, reverse=True)[:4]:
        if any(
            (h[2] - a) ** 2 + (h[3] - b) ** 2 <= 144
            for a, b in map(center, g.nodes.values())
        ):
            continue
        patch = inspect(g, im, hits, i, h)
        if patch and len(active) == 4 and len(patch["edges"]) < 2:
            patch = None
        events.append(
            {"i": i, "confidence": p, "ink": v, "center": h[2:4], "patch": patch}
        )
        if patch:
            g = apply(g, patch)
    return g, events
