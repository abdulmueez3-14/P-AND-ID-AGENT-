"""Fuse learned foreground probabilities with the geometry graph."""

import itertools

import cv2
import numpy as np

from geometry512 import arc_trace, direct
from graph56 import projections
from lines55 import mask_symbols
from repair import center


def strength(mask, x, y):
    if min(x, y, mask.shape[1] - x, mask.shape[0] - y) < 44:
        return 0.0
    arms = []
    for m, u, v in ((mask, x, y), (mask.T, y, x)):
        arms.append(
            max(
                float(m[v - 3 : v + 4, u + s * np.arange(4, 43)].max(axis=0).mean())
                for s in (1, -1)
            )
        )
    return min(arms) / 255


def fuse(base, im, mask, hits, cut):
    if mask.shape != im.size[::-1]:
        raise ValueError("Misaligned probability mask")
    g = base.copy()
    g.remove_nodes_from(
        [n for n, d in g.nodes(data=True) if strength(mask, *center(d)) < cut]
    )
    ink = np.asarray(im) < 160
    for axis in (0, 1):
        lines = {}
        for n, d in g.nodes(data=True):
            x, y = center(d)[:: 1 if axis == 0 else -1]
            lines.setdefault(y, []).append((x, n))
        m = mask.T if axis else mask
        a = ink.T if axis else ink
        for y, row in lines.items():
            for (l, u), (r, v) in itertools.pairwise(sorted(row)):
                if r - l < 12 or g.number_of_edges(u, v) > 1:
                    continue
                conf = m[y - 3 : y + 4, l + 3 : r - 2].max(axis=0).mean() / 255
                if g.has_edge(u, v):
                    if conf < cut:
                        g.remove_edge(u, v)
                    continue
                if conf < max(0.65, cut):
                    continue
                raw = arc_trace(a, y, l + 4, r - 3)
                kind = direct(raw)
                if kind:
                    g.add_edge(u, v, edge_label=kind)
    return mask_symbols(g, projections(hits, 0.5, 0.25))


def probabilities(folder):
    return cv2.imread(str(folder / "mask.png"), cv2.IMREAD_GRAYSCALE)
