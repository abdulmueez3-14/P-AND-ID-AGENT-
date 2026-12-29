"""Phase 1.5 rules for orthogonal PID2Graph drawings. No gold or mode inputs."""

from collections import defaultdict
from itertools import pairwise

import numpy as np

from repair import center

WIRE = {"connector", "crossing"}


def boundary(point, box):
    x, y = point
    l, r = sorted((box["xmin"], box["xmax"]))
    t, b = sorted((box["ymin"], box["ymax"]))
    return (l <= x <= r and y in (t, b)) or (t <= y <= b and x in (l, r))


def proposals(g):
    labels = {n: d["label"] for n, d in g.nodes(data=True)}
    xy = {n: center(g.nodes[n]) for n in g}
    ports = {n for n in g if labels[n] == "connector"}
    symbols = {n for n in g if labels[n] not in WIRE | {"background", "border_node"}}
    excess = {
        n
        for n in ports
        if g.degree(n) == 3 and len(g[n]) == 3 and len(set(g[n]) & symbols) == 1
    }
    for u in sorted(excess):
        for v in sorted(excess.intersection(g[u])):
            if (
                u < v
                and len(excess.intersection(g[u]))
                == len(excess.intersection(g[v]))
                == 1
            ):
                yield "remove", u, v
    available = set()
    for u in sorted(ports):
        if g.degree(u) != 1:
            continue
        if set(g[u]) & symbols:
            available.add(u)
        else:
            matches = [v for v in symbols if boundary(xy[u], g.nodes[v])]
            if len(matches) == 1:
                yield "attach", u, matches[0]
    # A bend can have only one remaining edge. Check unused rays at junctions too.
    available.update(n for n in g if labels[n] == "crossing" and 1 <= g.degree(n) < 4)
    rays = defaultdict(list)
    for n in g:
        if labels[n] in WIRE:
            for axis in (0, 1):
                rays[axis, xy[n][1 - axis]].append((xy[n][axis], n))
    options = []
    for (axis, _), line in rays.items():
        for (a, u), (b, v) in pairwise(sorted(line)):
            if (
                u not in available
                or v not in available
                or g.has_edge(u, v)
                or b - a < 10
            ):
                continue
            if any(
                xy[w][1 - axis] == xy[n][1 - axis]
                and side * (xy[w][axis] - xy[n][axis]) > 0
                for n, side in ((u, 1), (v, -1))
                for w in g[n]
            ):
                continue
            if any(
                min(xy[u][0], xy[v][0]) < g.nodes[w]["xmax"]
                and max(xy[u][0], xy[v][0]) > g.nodes[w]["xmin"]
                and min(xy[u][1], xy[v][1]) < g.nodes[w]["ymax"]
                and max(xy[u][1], xy[v][1]) > g.nodes[w]["ymin"]
                for w in symbols
            ):
                continue
            priority = min(g.degree(u), g.degree(v))
            options.append((priority, b - a, u, v))
    for _, _, u, v in sorted(options):
        yield "trace", u, v


def observe(image, g, action, u, v):
    x, y = center(g.nodes[u])
    X, Y = center(g.nodes[v])
    margin = 8
    region = (
        max(0, min(x, X) - margin),
        max(0, min(y, Y) - margin),
        min(image.width, max(x, X) + margin + 1),
        min(image.height, max(y, Y) + margin + 1),
    )

    def ink(i, j):
        return int(
            (
                np.asarray(
                    image.crop(
                        (
                            max(0, i - 6),
                            max(0, j - 6),
                            min(image.width, i + 7),
                            min(image.height, j + 7),
                        )
                    )
                )
                < 128
            ).sum()
        )

    event = {
        "action": action,
        "pair": [u, v],
        "region": region,
        "accepted": False,
        "degrees": [g.degree(u), g.degree(v)],
        "ink": ink(x, y),
    }
    if action == "attach":
        event["accepted"] = event["ink"] >= 5 and boundary((x, y), g.nodes[v])
        event["edge_label"] = "solid"
        return event
    length = max(abs(x - X), abs(y - Y))
    if length < 10 or min(event["ink"], ink(X, Y)) < 3:
        return event
    # Sample a narrow band along the segment. Skip endpoint glyphs.
    i = np.arange(4, length - 3)
    px = np.rint(x + (X - x) * i / length).astype(int)
    py = np.rint(y + (Y - y) * i / length).astype(int)
    offsets = np.arange(-3, 4)[:, None]
    horizontal = abs(x - X) >= abs(y - Y)
    rows = (py + offsets * horizontal).clip(0, image.height - 1)
    cols = (px + offsets * (not horizontal)).clip(0, image.width - 1)
    # PIL access avoids copying an entire 32 MP image per candidate.
    pixels = image.load()
    track = np.array(
        [
            [pixels[int(a), int(b)] < 128 for a, b in zip(xs, ys, strict=True)]
            for xs, ys in zip(cols, rows, strict=True)
        ]
    ).any(axis=0)
    cover = float(track.mean())
    gaps = np.diff(np.flatnonzero(np.r_[True, track, True])) - 1
    event.update(coverage=cover, max_gap=int(max(gaps)))
    if action == "remove":
        key = next(iter(g[u][v]))
        event.update(edge_label=g[u][v][key]["edge_label"], key=key)
        # A direct port-to-port shortcut duplicates the path through a symbol.
        # Verify both boundary contacts and off-axis symbol ink before removal.
        shared = [
            w
            for w in set(g[u]) & set(g[v])
            if g.nodes[w]["label"] not in WIRE | {"background", "border_node"}
            and boundary((x, y), g.nodes[w])
            and boundary((X, Y), g.nodes[w])
        ]
        bypass = False
        if len(shared) == 1:
            box = g.nodes[shared[0]]
            l, t, r, b = (round(box[k]) for k in ("xmin", "ymin", "xmax", "ymax"))
            if r > l and b > t:
                mask = np.asarray(image.crop((l, t, r, b))) < 128
                yy, xx = np.nonzero(mask)
                off_axis = (
                    np.abs((xx + l - x) * (Y - y) - (yy + t - y) * (X - x)) > 5 * length
                )
                event.update(
                    symbol=shared[0],
                    symbol_region=[l, t, r, b],
                    off_axis_ink=int(off_axis.sum()),
                )
                bypass = event["off_axis_ink"] >= 20
        unsupported = cover < 0.45 and max(gaps) >= 10 and x != X and y != Y
        event["accepted"] = bool(
            event["edge_label"] == "solid" and (unsupported or bypass)
        )
        return event
    dashed = 0.28 <= cover <= 0.90 and sum(gaps >= 3) >= 2 and max(gaps) <= 35
    solid = cover >= 0.97 and max(gaps) <= 4
    event["edge_label"] = "non-solid" if dashed else "solid"
    event["accepted"] = bool(solid or dashed)
    return event


def improve(image, candidate, budget=8):
    if budget < 0:
        raise ValueError("Negative budget")
    trace = []
    exhausted = False
    anomalies = {
        n
        for n, d in candidate.nodes(data=True)
        if (d["label"] == "connector" and candidate.degree(n) != 2)
        or (d["label"] == "crossing" and candidate.degree(n) < 2)
    }
    for action, u, v in proposals(candidate):
        if anomalies and not anomalies.issubset({u, v}):
            continue
        if len(trace) >= budget:
            exhausted = True
            break
        trace.append(observe(image, candidate, action, u, v))
    result = candidate.copy()
    accepted = [ev for ev in trace if ev["accepted"]]
    # Single-error benchmark. Never guess between competing supported edits.
    if exhausted or len(accepted) != 1:
        for ev in accepted:
            ev.update(accepted=False, reason="budget" if exhausted else "ambiguous")
    else:
        ev = accepted[0]
        u, v = ev["pair"]
        if ev["action"] == "remove":
            result.remove_edge(u, v, ev["key"])
        else:
            result.add_edge(u, v, edge_label=ev["edge_label"])
        ev.update(base_version=0, version=1)
    return result, trace, exhausted
