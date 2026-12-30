"""Supervise the four incident directions and dash types at annotated crossings."""

import networkx as nx
import numpy as np

from repair import center
from samples55 import CLASSES
from samples56 import ROOT, WORK, names, split


def arms(g):
    for n, d in g.nodes(data=True):
        if d["label"] not in CLASSES:
            continue
        row = np.zeros(8, np.float32)
        if d["label"] == "crossing":
            x, y = center(d)
            for _, m, edge in g.edges(n, data=True):
                a, b = center(g.nodes[m])
                k = (
                    (0 if a > x else 1)
                    if abs(x - a) > abs(y - b)
                    else (2 if b > y else 3)
                )
                row[k] = 1
                row[k + 4] = int(edge["edge_label"] == "non-solid")
        yield row


if __name__ == "__main__":
    for i, name in enumerate(names()):
        p = ROOT / name
        assert split(p.parent.name + "/" + p.stem) == "train"
        g = nx.read_graphml(p.with_suffix(".graphml"), force_multigraph=True)
        arr = np.stack(list(arms(g)))
        with np.load(WORK / f"train{i:03}.npz") as d:
            assert (
                len(arr) == len(d["labels"])
                and str(d["parent"]) == p.parent.name + "/" + p.stem
            )
        np.save(WORK / f"arms{i:03}.npy", arr)
