"""Two deterministic image-based graph extractors. No reference edges are accepted."""

from collections import defaultdict
from itertools import pairwise

import cv2
import networkx as nx
import numpy as np

from enhanced import WIRE, boundary
from repair import center


def detect(image):
    """Long horizontal/vertical ink intersections, snapped to shared axis medians."""
    mask = cv2.threshold(np.asarray(image), 155, 255, cv2.THRESH_BINARY_INV)[1]
    lines = []
    for shape in ((40, 1), (1, 40)):
        line = cv2.morphologyEx(
            mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, shape)
        )
        lines.append(cv2.dilate(line, np.ones((5, 5), np.uint8)))
    _, _, stats, points = cv2.connectedComponentsWithStats(cv2.bitwise_and(*lines))
    hits = [
        (round(x), round(y))
        for (x, y), (_, _, w, h, _) in zip(points[1:], stats[1:], strict=True)
        if max(w, h) <= 18 and 5 <= x < image.width - 5 and 5 <= y < image.height - 5
    ]
    axes = []
    for axis in (0, 1):
        groups = []
        for value in sorted(p[axis] for p in hits):
            if not groups or value - groups[-1][0] > 4:
                groups.append([])
            groups[-1].append(value)
        axes.append({x: int(np.median(group)) for group in groups for x in group})
    return {
        f"j{i}": {
            "label": "crossing",
            "xmin": x - 4,
            "xmax": x + 4,
            "ymin": y - 4,
            "ymax": y + 4,
        }
        for i, (x, y) in enumerate(sorted({(axes[0][a], axes[1][b]) for a, b in hits}))
    }


def extract(image, nodes):
    g = nx.MultiGraph()
    g.add_nodes_from(nodes.items())
    lines = defaultdict(list)
    boxes = [
        n
        for n, d in nodes.items()
        if d["label"] not in WIRE | {"background", "border_node"}
    ]
    for n, d in nodes.items():
        if d["label"] not in WIRE:
            continue
        x, y = center(d)
        lines[0, y].append((x, n))
        lines[1, x].append((y, n))
        if d["label"] == "connector":
            hits = [s for s in boxes if boundary((x, y), nodes[s])]
            if len(hits) == 1:
                g.add_edge(n, hits[0], edge_label="solid")
    pixels = np.asarray(image)
    for (axis, c), points in lines.items():
        a = pixels.T if axis else pixels
        for (l, u), (r, v) in pairwise(sorted(points)):
            if r - l < 10 or any(
                nodes[n]["label"] == "connector" and g.degree(n) >= 2 for n in (u, v)
            ):
                continue
            strip = a[max(0, c - 1) : c + 2, l + 3 : r - 2]
            if not strip.size:
                continue
            ink = (strip < 128).any(axis=0)
            if ink.mean() >= 0.95:
                label = "solid"
            elif (
                0.32 <= ink.mean() <= 0.85
                and np.count_nonzero(ink[1:] != ink[:-1]) >= 6
            ):
                label = "non-solid"
            else:
                continue
            g.add_edge(u, v, edge_label=label)
    return g


def aligned_edges(gold, raw):
    """Evaluation only. Greedy one-to-one matching within eight pixels."""
    ref = gold.subgraph(
        [n for n, d in gold.nodes(data=True) if d["label"] == "crossing"]
    ).copy()
    pairs = []
    for n, d in raw.nodes(data=True):
        x, y = center(d)
        for m, t in ref.nodes(data=True):
            a, b = center(t)
            dist = (x - a) ** 2 + (y - b) ** 2
            if dist <= 64:
                pairs.append((dist, n, m))
    mapping = {}
    used = set()
    for _, n, m in sorted(pairs):
        if n not in mapping and m not in used:
            mapping[n] = m
            used.add(m)
    return ref, nx.relabel_nodes(
        raw, {n: mapping.get(n, "unmatched:" + n) for n in raw}
    )
