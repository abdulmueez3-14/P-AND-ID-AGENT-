"""E1. Conservative screen for a single gap between two component ports."""

from time import perf_counter

import numpy as np


def center(d):
    return tuple(round((d[a + "min"] + d[a + "max"]) / 2) for a in "xy")


def ports(g):
    return [n for n in g if g.nodes[n]["label"] == "connector" and g.degree(n) != 2]


def eligible(g, u, v):
    if u == v or g.has_edge(u, v):
        return False
    for node in (u, v):
        if g.nodes[node]["label"] != "connector" or g.degree(node) != 1:
            return False
        neighbour = next(iter(g[node]))
        if g.nodes[neighbour]["label"] in {"crossing", "connector", "background"}:
            return False
    return set(g[u]).isdisjoint(g[v])


def inspect(image, graph, u, v, padding):
    (x, y), (X, Y) = (center(graph.nodes[n]) for n in (u, v))
    left, right = sorted((x, X))
    top, bottom = sorted((y, Y))
    region = (
        max(0, left - padding),
        max(0, top - padding),
        min(image.width, right + padding + 1),
        min(image.height, bottom + padding + 1),
    )
    crop = image.crop(region)
    horizontal = right - left >= bottom - top
    pixels = np.asarray(crop)
    if not horizontal:
        pixels = pixels.T
    offset = top - region[1] if horizontal else left - region[0]
    start = left - region[0] if horizontal else top - region[1]
    length = max(right - left, bottom - top)
    # Ignore endpoint glyphs and require one continuous dark track.
    strip = pixels[max(0, offset - 3) : offset + 5, start + 4 : start + length - 3]
    coverage = float((strip < 128).mean(axis=1).max()) if strip.size else 0.0
    blocked = False
    for n, d in graph.nodes(data=True):
        if n in (u, v) or d["label"] == "background":
            continue
        a, b = sorted((d["xmin"], d["xmax"]))
        c, e = sorted((d["ymin"], d["ymax"]))
        dx, dy = (4, -2) if horizontal else (-2, 4)
        if a <= right - dx and b >= left + dx and c <= bottom - dy and e >= top + dy:
            blocked = True
            break
    return crop, {
        "region": region,
        "coverage": coverage,
        "blocked": blocked,
        "aligned": min(right - left, bottom - top) <= 1 and length >= 16,
    }


def approve(g, pair, version, event):
    return (
        event["base_version"] == version
        and event["pair"] == pair
        and eligible(g, *pair)
        and event["aligned"]
        and not event["blocked"]
        and event["coverage"] == 1.0
        and bool(event.get("artifact"))
    )


def repair(image, candidate, budget, out):
    if budget < 0:
        raise ValueError("Negative investigation budget")
    g = candidate.copy()
    events = []
    issues = sorted(ports(g))
    # Multiple possible pairings are ambiguous. Escalate rather than guess.
    if len(issues) == 2 and budget:
        pair = tuple(issues)
        if eligible(g, *pair):
            start = perf_counter()
            crop, observation = inspect(image, g, *pair, padding=16)
            crop.save(out / "source.png")
            event = dict(
                pair=pair,
                base_version=0,
                artifact="source.png",
                tool="straight_line",
                **observation,
            )
            event["accepted"] = approve(g, pair, 0, event)
            if event["accepted"]:
                g.add_edge(*pair, edge_label="solid")
                event.update(version=1, operation="add_edge", edge_label="solid")
            event["seconds"] = perf_counter() - start
            events.append(event)
    reason = (
        "budget exhausted"
        if not budget
        else "ambiguous endpoints or insufficient source support"
    )
    return (
        g,
        events,
        [{"node": n, "degree": g.degree(n), "reason": reason} for n in ports(g)],
    )
