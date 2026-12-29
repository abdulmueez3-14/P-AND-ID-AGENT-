"""Local, independently verified edits for orthogonal PID2Graph graphs."""

from collections import defaultdict

import numpy as np

from enhanced import WIRE, observe, proposals
from repair import center


def suspect_segments(g):
    """Screen crossing links for skipped points, conflicting rays and long gaps."""
    points = {n: center(g.nodes[n]) for n in g if g.nodes[n]["label"] in WIRE}
    axes = defaultdict(list)
    for n, pt in points.items():
        for axis in (0, 1):
            axes[axis, pt[1 - axis]].append((pt[axis], n))
    for u, v in g.edges():
        if (
            any(g.nodes[n]["label"] != "crossing" for n in (u, v))
            or g.number_of_edges(u, v) != 1
        ):
            continue
        x, y = points[u]
        X, Y = points[v]
        if x != X and y != Y:
            yield 0, u, v, None
            continue
        axis = int(x == X)
        lo, hi = sorted((points[u][axis], points[v][axis]))
        skipped = [
            n
            for a, n in axes[axis, points[u][1 - axis]]
            if lo < a < hi and (n in g[u] or n in g[v])
        ]
        # Inspect adjacent segments too, after stronger structural inconsistencies.
        if skipped:
            yield 0, u, v, min(skipped)
        elif g.degree(u) > 4 or g.degree(v) > 4:
            yield 1, u, v, None
        elif min(g.degree(u), g.degree(v)) >= 3:
            yield 5, u, v, None


def audit_segment(image, g, u, v, skipped):
    ev = observe(image, g, "remove", u, v)
    ev["accepted"] = False
    if "coverage" not in ev or ev["edge_label"] != "solid":
        return ev
    if skipped is not None:
        x, y = center(g.nodes[skipped])
        box = (
            max(0, x - 4),
            max(0, y - 4),
            min(image.width, x + 5),
            min(image.height, y + 5),
        )
        ink = sum(image.crop(box).histogram()[:128])
        ev.update(skipped=skipped, interior_ink=ink)
        ev["accepted"] = ink >= 4
    elif ev["coverage"] < 0.35 and ev["max_gap"] >= 25:
        ev["accepted"] = True
    return ev


def priority(g, option):
    action, u, v = option
    if action != "trace":
        return 0
    if min(g.degree(u), g.degree(v)) < 2:
        return 1
    # A straight degree-two junction may have lost a branch.
    for n in (u, v):
        if g.degree(n) == 2 and len(g[n]) == 2:
            a, b = (center(g.nodes[t]) for t in g[n])
            if a[0] == b[0] or a[1] == b[1]:
                return 2
    return 3 if g.degree(u) == g.degree(v) == 3 else 4


def verify_dashes(image, g, event):
    """Require regularly spaced gaps in the inspected strip before assigning non-solid."""
    u, v = event["pair"]
    x, y = center(g.nodes[u])
    X, Y = center(g.nodes[v])
    if y == Y:
        band = image.crop(
            (min(x, X) + 4, max(0, y - 3), max(x, X) - 3, min(image.height, y + 4))
        )
        track = (np.asarray(band) < 128).any(axis=0)
    else:
        band = image.crop(
            (max(0, x - 3), min(y, Y) + 4, min(image.width, x + 4), max(y, Y) - 3)
        )
        track = (np.asarray(band) < 128).any(axis=1)
    indices = np.flatnonzero(track)
    starts = indices[:-1][np.diff(indices) >= 4]
    periods = np.diff(starts)
    event["gap_count"] = len(starts)
    if len(periods) < 2 or np.median(
        abs(periods - np.median(periods))
    ) > 0.35 * np.median(periods):
        event.update(accepted=False, reason="insufficient repeating gaps")


def repair_many(image, candidate, budget=8):
    if budget < 0:
        raise ValueError("Negative budget")
    g = candidate.copy()
    trace = []
    version = 0

    def record(ev):
        nonlocal version
        trace.append(ev)
        ev["base_version"] = version
        if not ev["accepted"]:
            return
        u, v = ev["pair"]
        if ev["action"] == "remove":
            g.remove_edge(u, v, ev["key"])
        else:
            g.add_edge(u, v, edge_label=ev["edge_label"])
        version += 1
        ev["version"] = version

    suspects = sorted(suspect_segments(g))
    for rank, u, v, skipped in suspects:
        if rank > 1 or len(trace) >= budget:
            break
        if rank == 1 and max(g.degree(u), g.degree(v)) <= 4:
            continue
        if skipped is not None and skipped not in g[u] and skipped not in g[v]:
            continue
        record(audit_segment(image, g, u, v, skipped))
    options = sorted(proposals(g), key=lambda op: priority(g, op))
    for action, u, v in options:
        if len(trace) >= budget:
            return g, trace
        if action == "trace" and (
            g.has_edge(u, v)
            or any(
                g.degree(n) >= (2 if g.nodes[n]["label"] == "connector" else 4)
                for n in (u, v)
            )
        ):
            continue
        if action == "remove" and min(g.degree(u), g.degree(v)) < 3:
            continue
        event = observe(image, g, action, u, v)
        if (
            action == "trace"
            and event["accepted"]
            and event["edge_label"] == "non-solid"
        ):
            verify_dashes(image, g, event)
        record(event)
    for level, u, v, _ in suspects:
        if len(trace) >= budget:
            break
        if level == 5:
            record(audit_segment(image, g, u, v, None))
    return g, trace
