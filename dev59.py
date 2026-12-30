import json
from collections import Counter

from dev58 import inputs
from extract5 import aligned_edges
from graph56 import rays
from repair import center
from verify56 import blocked

if __name__ == "__main__":
    counts = Counter()
    for parent, im, g, hits, scores, gold in inputs():
        g.graph["predictions"] = json.dumps([h[:6] for h in hits])
        ref, b = aligned_edges(gold, g)
        for u, v, d in b.edges(data=True):
            label = d["edge_label"]
            ok = any(
                e["edge_label"] == label
                for e in ref.get_edge_data(u, v, default={}).values()
            )
            votes = rays(b, u, v)
            p = min(z[1] for z in votes)
            s = min(z[0] for z in votes)
            box = blocked(b, u, v)
            counts[(ok, box, p < 0.5, s < 0.6)] += 1
            if not ok:
                print(
                    parent.split("/")[-1],
                    label[0],
                    int(u in ref) + int(v in ref),
                    center(b.nodes[u]),
                    center(b.nodes[v]),
                    int(box),
                    [[round(a, 2) for a in z] for z in votes],
                    flush=True,
                )
    print(counts)
