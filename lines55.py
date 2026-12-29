"""Image-only junction graph and conditional wire extraction with short dashes."""

from itertools import combinations

import networkx as nx
import numpy as np

from enhanced import WIRE, boundary
from repair import center


def selected(hits):
    return [h for h in hits if h[0] >= (0.45 if h[1] == "crossing" else 0.20)]


def junctions(hits):
    kept = [h for h in selected(hits) if h[1] == "crossing"]
    axes = []
    for axis in (2, 3):
        groups = []
        for value in sorted(h[axis] for h in kept):
            if not groups or value - groups[-1][0] > 4:
                groups.append([])
            groups[-1].append(value)
        axes.append({x: int(np.median(group)) for group in groups for x in group})
    nodes = {}
    for i, (score, _, a, b, _, _) in enumerate(kept):
        x, y = axes[0][a], axes[1][b]
        nodes[f"j{i}"] = {
            "label": "crossing",
            "xmin": x - 4,
            "xmax": x + 4,
            "ymin": y - 4,
            "ymax": y + 4,
            "confidence": score,
        }
    return nodes


def pattern(track):
    if not len(track):
        return None
    change = np.diff(np.r_[True, track, True].astype(int))
    starts = np.flatnonzero(change == -1)
    ends = np.flatnonzero(change == 1)
    lengths = ends - starts
    longest = lengths.max(initial=0)
    cover = track.mean()
    if cover >= 0.96 and longest <= 4:
        return "solid"
    gaps = lengths[(starts > 0) & (ends < len(track)) & (lengths >= 3)]
    if 0.28 <= cover <= 0.9 and longest <= 35:
        if (
            len(track) <= 102
            and len(gaps) >= 1
            and 5 <= longest <= 13
            and 0.45 <= cover <= 0.84
            and max(gaps) - min(gaps) <= 4
        ):
            return "non-solid"
        if len(gaps) >= 2 and np.count_nonzero(change) >= 6:
            return "non-solid"
    return None


def facing(p, other, box):
    x, y = p
    a, b = other
    if abs(a - x) > abs(b - y):
        return (x == box["xmin"] and a < x) or (x == box["xmax"] and a > x)
    return (y == box["ymin"] and b < y) or (y == box["ymax"] and b > y)


def infer(image, nodes):
    g = nx.MultiGraph()
    g.add_nodes_from(nodes.items())
    points = {n: center(d) for n, d in nodes.items() if d["label"] in WIRE}
    owners = {}
    for n, pt in points.items():
        if nodes[n]["label"] == "connector":
            hits = [
                s
                for s, d in nodes.items()
                if d["label"] not in WIRE | {"background", "border_node"}
                and boundary(pt, d)
            ]
            if len(hits) == 1:
                owners[n] = nodes[hits[0]]
                g.add_edge(n, hits[0], edge_label="solid")
    pixels = np.asarray(image)
    occupied = set()
    pairs = []
    for u, v in combinations(points, 2):
        (x, y), (a, b) = points[u], points[v]
        dx, dy = abs(x - a), abs(y - b)
        if min(dx, dy) > 2 or max(dx, dy) < 10:
            continue
        axis = int(dy > dx)
        if points[u][axis] > points[v][axis]:
            u, v = v, u
        pairs.append((max(dx, dy), axis, u, v))
    for _, axis, u, v in sorted(pairs):
        directions = ((u, axis, 1), (v, axis, -1))
        if any(d in occupied for d in directions):
            continue
        occupied.update(directions)
        if any(
            n in owners and not facing(points[n], points[m], owners[n])
            for n, m in ((u, v), (v, u))
        ):
            continue
        if any(nodes[n]["label"] == "connector" and g.degree(n) >= 2 for n in (u, v)):
            continue
        l, r = points[u][axis], points[v][axis]
        c = round((points[u][1 - axis] + points[v][1 - axis]) / 2)
        a = pixels.T if axis else pixels
        strip = a[max(0, c - 2) : c + 3, l + 3 : r - 2]
        label = pattern((strip < 128).any(axis=0))
        if label:
            g.add_edge(u, v, edge_label=label)
    return g


def mask_symbols(g, hits):
    """Do not draw a direct wire through the interior of a detected symbol."""
    filtered = g.copy()
    boxes = [
        (x, y, w * 0.36, h * 0.36)
        for _, label, x, y, w, h in selected(hits)
        if label != "crossing"
    ]
    for u, v in g.edges():
        a, b = center(g.nodes[u])
        c, d = center(g.nodes[v])
        if any(
            min(a, c) < x + w
            and max(a, c) > x - w
            and min(b, d) < y + h
            and max(b, d) > y - h
            for x, y, w, h in boxes
        ):
            filtered.remove_edge(u, v)
    return filtered
