"""Diagnostic only. Evaluate single-junction proposals on development drawings."""

from detect56 import Detector
from dev56 import inputs
from extract5 import aligned_edges
from graph56 import directions, graph, projections, rays
from inspect57 import rescore
from lines55 import infer, mask_symbols
from repair import center

if __name__ == "__main__":
    d = Detector()
    for parent, im, gold, hits in inputs():
        scores = rescore(d, im, hits)
        ref, base = aligned_edges(gold, graph(im, hits, 0.5, 0.25, 0.1))
        for i, p in scores.items():
            s, label, x, y, w, h, a = hits[i]
            if s >= 0.5 or max(p, s) < 0.22:
                continue
            trial = base.copy()
            trial.add_node(
                "new", label="crossing", xmin=x - 4, xmax=x + 4, ymin=y - 4, ymax=y + 4
            )
            trial = directions(
                mask_symbols(
                    infer(im, dict(trial.nodes(data=True))),
                    projections(hits, 0.5, 0.25),
                ),
                hits,
            )
            if not trial.degree("new"):
                continue
            near, n = min(
                ((center(t)[0] - x) ** 2 + (center(t)[1] - y) ** 2, n)
                for n, t in ref.nodes(data=True)
            )
            meta = []
            for u in trial["new"]:
                v = rays(trial, "new", u)
                meta.append(
                    (
                        int(near <= 64 and ref.has_edge(n, u)),
                        *[round(x, 2) for x in (v[0][1], v[1][0], v[1][1])],
                    )
                )
            print(parent.split("/")[-1], i, round(s, 2), round(p, 2), meta, flush=True)
