"""Rebuild all stored graphs from cached detections and rescore."""

import json

import networkx as nx

from experiment import elements
from phase511 import (
    OUT,
    POINTS,
    WINDOWS,
    enhance,
    evaluate_windows,
    graph,
    score,
    sheet,
)
from summary35 import read


def audit():
    rows = read(OUT / "scores.csv")
    assert len(rows) == 20
    for row in rows:
        p = row["parent"]
        arm = row["arm"]
        folder = OUT / p / arm
        im = sheet(p)
        hits = json.loads((folder / "hits.json").read_text())
        g = graph(
            enhance(im) if arm in ("preprocess", "tuned") else im,
            hits,
            0.50,
            0.25,
            0.10,
        )
        saved = nx.read_graphml(folder / "graph.graphml", force_multigraph=True)
        assert elements(g) == elements(saved)
        assert len(saved) == int(row["nodes"]) and saved.number_of_edges() == int(
            row["edges"]
        )
        counts = (
            evaluate_windows(saved, WINDOWS[p])
            if p in WINDOWS
            else score(saved, POINTS[p])
        )
        assert all(int(row[k]) == v for k, v in counts.items())
        if arm == "baseline":
            original = nx.read_graphml(
                OUT.parent / "phase510" / p / "initial.graphml", force_multigraph=True
            )
            print(p, "same baseline topology", elements(g) == elements(original))
    print(len(rows), "graphs verified")


if __name__ == "__main__":
    audit()
