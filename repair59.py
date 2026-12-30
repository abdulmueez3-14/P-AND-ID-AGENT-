"""Atomic replacement of bypass edges when a missing center is verified."""

from functools import partial

from repair import center
from repair57 import apply as add
from repair58 import inspect, options, reachable, supported
from repair58 import lift as previous


def bridges(g, box):
    x, y = center(box)
    for u, v, d in g.edges(data=True):
        a, b = center(g.nodes[u])
        c, f = center(g.nodes[v])
        if (a == x == c and min(b, f) < y < max(b, f)) or (
            b == y == f and min(a, c) < x < max(a, c)
        ):
            yield u, v, d["edge_label"]


def replacements(g, patch):
    labels = {e["to"]: e["label"] for e in patch["edges"]}
    result = []
    for u, v, label in bridges(g, patch["box"]):
        if (
            g.number_of_edges(u, v) != 1
            or labels.get(u) != label
            or labels.get(v) != label
        ):
            return None
        result.append([u, v, label])
    return result


def apply(g, patch):
    if "remove" not in patch:
        return add(g, patch)
    expected = replacements(g, patch)
    if expected is None or expected != patch["remove"]:
        raise ValueError("Inconsistent bypass evidence")
    out = add(g, patch)
    for u, v, _ in expected:
        out.remove_edge(u, v)
    return out


def inventory(g, im, hits, scores):
    for i, h, v, active in options(g, im, hits, scores):
        p = scores[i]
        original = supported(h, p, v, active)
        extra = (
            len(active) == 2
            and p >= 0.20
            and h[0] >= 0.32
            and supported(h, 0.5, v, active)
        )
        if not original and not extra:
            continue
        count = reachable(g, h, active)
        if count:
            yield count, p, i, h, v, active, original


def lift(g, im, hits, scores, adaptive=False, limit=4):
    remaining = sorted(inventory(g, im, hits, scores), reverse=True)
    events = []
    while remaining and len(events) < limit:

        def rank(row, g=g):
            _count, p, _, h, _, active, _ = row
            x, y = h[2:4]
            box = {"xmin": x - 4, "xmax": x + 4, "ymin": y - 4, "ymax": y + 4}
            return (
                bool(next(bridges(g, box), None)),
                reachable(g, h, active),
                row[-1],
                p,
            )

        row = max(remaining, key=rank) if adaptive else remaining[0]
        remaining.remove(row)
        _, p, i, h, v, active, original = row
        if any(
            (h[2] - a) ** 2 + (h[3] - b) ** 2 <= 144
            for a, b in map(center, g.nodes.values())
        ):
            continue
        patch = inspect(g, im, hits, i, h)
        if patch:
            drops = replacements(g, patch)
            if (
                drops is None
                or (len(active) == 4 and len(patch["edges"]) < 2)
                or (
                    not original
                    and len(patch["edges"]) < 2
                    and (p < 0.35 or h[0] < 0.42)
                )
            ):
                patch = None
            else:
                patch["remove"] = drops
                g = apply(g, patch)
        events.append(
            {"i": i, "confidence": p, "ink": v, "center": h[2:4], "patch": patch}
        )
    return g, events


policies = {"previous": previous, "fixed": lift, "agent": partial(lift, adaptive=True)}
