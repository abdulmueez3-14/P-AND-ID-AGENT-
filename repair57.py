"""Revisit uncertain crossing centers and verify new incident wires before committing."""

import numpy as np

from graph56 import directions, projections, rays
from inspect57 import rescore
from lines55 import infer, mask_symbols
from observations import measure_segment
from repair import center
from verify56 import DirectionRun, blocked


def scan(model, im, hits):
    # Bound the rescan to the top 32 uncertain centers.
    choices = [
        i for i, h in enumerate(hits) if h[1] == "crossing" and 0.20 <= h[0] < 0.50
    ][:32]
    scores = rescore(model, im, [hits[i] for i in choices])
    return {choices[i]: s for i, s in scores.items()}


def propose(g, hits, scores):
    for i, p in sorted(scores.items(), key=lambda k: -k[1]):
        s, label, x, y, _, _, arms = hits[i]
        if label != "crossing" or not 0.20 <= s < 0.5 or p < 0.44:
            continue
        active = {k for k in range(4) if arms[k] > 0.9}
        dashed = {k for k in range(4) if arms[k + 4] > 0.8}
        elbow = (
            len(active) == 2 and active == dashed and len({k // 2 for k in active}) == 2
        )
        if not elbow and (p < 0.60 or len(active) < 3):
            continue
        if any(
            (x - a) ** 2 + (y - b) ** 2 <= 144 for a, b in map(center, g.nodes.values())
        ):
            continue
        yield i, elbow


def verify(im, g, hits, i, elbow, *, minimum=None):
    _, _, x, y, _, _, _ = hits[i]
    key = f"rescanned{i}"
    if key in g:
        return None
    nodes = dict(g.nodes(data=True))
    nodes[key] = {
        "label": "crossing",
        "xmin": x - 4,
        "xmax": x + 4,
        "ymin": y - 4,
        "ymax": y + 4,
    }
    trial = directions(
        mask_symbols(infer(im, nodes), projections(hits, 0.5, 0.25)), hits
    )
    edges = []
    pix = np.asarray(im)
    for n in trial[key]:
        u, v = center(trial.nodes[n])
        if x != u and y != v:
            continue
        if g.degree(n) >= 4:
            continue
        seg = measure_segment(pix, (x, y), (u, v))
        kind = next(iter(trial[key][n].values()))["edge_label"]
        if seg.pattern != kind or (elbow and kind != "non-solid"):
            continue
        votes = rays(trial, key, n)
        if votes[1][0] < 0.62 or any(
            p < 0.94 or (d < 0.8 if kind == "non-solid" else d > 0.2)
            for _, p, d in votes
        ):
            continue
        if any(
            (x == u == a and min(y, v) < b < max(y, v))
            or (y == v == b and min(x, u) < a < max(x, u))
            for a, b in map(center, g.nodes.values())
        ):
            continue
        edges.append(
            {
                "to": n,
                "label": kind,
                "segment": seg.model_dump(mode="json"),
                "support": votes,
            }
        )
    if len(edges) < (minimum or (1 if elbow else 2)):
        return None
    return {"node": key, "box": nodes[key], "edges": edges}


def apply(g, patch):
    out = g.copy()
    key = patch["node"]
    if key in out:
        raise ValueError("Duplicate center")
    out.add_node(key, **patch["box"])
    for e in patch["edges"]:
        if e["to"] not in g or out.has_edge(key, e["to"]):
            raise ValueError("Invalid wire")
        out.add_edge(key, e["to"], edge_label=e["label"])
    return out


def lift(g, im, hits, scores):
    candidates = list(propose(g, hits, scores))
    events = []
    for i, elbow in candidates[:2]:
        patch = verify(im, g, hits, i, elbow)
        events.append({"i": i, "elbow": elbow, "patch": patch})
        if patch:
            g = apply(g, patch)
    return g, events


class ReviewRun(DirectionRun):
    def pending(self):
        queue = super().pending()

        def priority(item):
            _, op, u, v, _ = item
            if op != "add":
                return 1
            votes = rays(self.g, u, v)
            return (
                0
                if len(votes) == 2
                and all(score >= 0.65 and p >= 0.95 for score, p, _ in votes)
                and not blocked(self.g, u, v)
                else 2
            )

        return sorted(queue, key=priority)
