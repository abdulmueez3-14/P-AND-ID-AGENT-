"""Use directional heads and predicted equipment interiors on image-only inputs."""

from lines55 import infer, junctions, mask_symbols
from repair import center


def projections(hits, threshold=0.4, box=0.20):
    return [
        [max(0.45 if k == "crossing" else 0.20, s), k, x, y, w, h]
        for s, k, x, y, w, h, _ in hits
        if s >= (threshold if k == "crossing" else box)
    ]


def directions(g, hits):
    out = g.copy()
    crossings = [r for r in hits if r[1] == "crossing"]
    for _, d in out.nodes(data=True):
        if d["label"] != "crossing":
            continue
        x, y = center(d)
        choices = [
            (s, arms)
            for s, _, a, b, _, _, arms in crossings
            if (x - a) ** 2 + (y - b) ** 2 <= 36
        ]
        score, arms = choices[0] if len(choices) == 1 else (0.0, [0.0] * 8)
        d["score56"] = score
        for i, z in enumerate(arms):
            d[f"ray{i}"] = z
    return out


def rays(g, u, v):
    x, y = center(g.nodes[u])
    a, b = center(g.nodes[v])
    i = (0 if a > x else 1) if abs(x - a) > abs(y - b) else (2 if b > y else 3)
    return [
        (g.nodes[n]["score56"], g.nodes[n][f"ray{k}"], g.nodes[n][f"ray{k + 4}"])
        for n, k in ((u, i), (v, i ^ 1))
        if g.nodes[n]["label"] == "crossing"
    ]


def graph(image, hits, threshold=0.4, box=0.2, cut=0.1):
    objects = projections(hits, threshold, box)
    g = directions(mask_symbols(infer(image, junctions(objects)), objects), hits)
    for u, v in list(g.edges()):
        if min(p for _, p, _ in rays(g, u, v)) < cut:
            g.remove_edge(u, v)
    return g
