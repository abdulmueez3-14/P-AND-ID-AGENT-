"""Fixed-threshold full-sheet extraction. Score only marked regions."""

import json
import subprocess
import time
from pathlib import Path

import networkx as nx
import numpy as np

from audit510 import score
from benchmark5 import record
from detect56 import Detector
from fresh59 import check_weights
from graph56 import graph
from landmarks510 import POINTS
from prepare511 import TEST, VAL, enhance, sheet
from references511 import WINDOWS
from repair import center

OUT = Path("runs/phase511")


class TorchSession:
    def __init__(self, worker):
        self.worker = worker
        self.index = 0

    def run(self, _, inputs):
        a = inputs["ink"]
        n = len(a)
        self.worker.stdin.write(bytes([self.index, n]) + a.tobytes())
        self.worker.stdin.flush()
        raw = self.worker.stdout.read(4 * n * 19 * 128 * 128)
        return [np.frombuffer(raw, dtype=np.float32).reshape(n, 19, 128, 128)]


def evaluate_windows(g, windows):
    counts = {
        "points": 0,
        "found": 0,
        "links": 0,
        "linked": 0,
        "proposed": 0,
        "wires": 0,
    }
    for x, y, (a, b, c, d), pts, links in windows:
        selected = []
        for n, attrs in g.nodes(data=True):
            u, v = center(attrs)
            if x + 2 * a <= u < x + 2 * c and y + 2 * b <= v < y + 2 * d:
                selected.append(n)
        region = g.subgraph(selected)
        counts["proposed"] += len(region)
        counts["wires"] += region.number_of_edges()
        for k, v in score(region, (x, y, 2, pts, links)).items():
            counts[k] += v
    return counts


def run():
    check_weights()
    OUT.mkdir(exist_ok=True, parents=True)
    table = OUT / "scores.csv"
    table.unlink(missing_ok=True)
    detector = Detector()
    with subprocess.Popen(
        ["py", "-3.12", "worker511.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        session = TorchSession(proc)
        detector.session = session
        for p in sorted(VAL) + sorted(TEST):
            original = sheet(p)
            for name, index, pre in [
                ("baseline", 0, False),
                ("preprocess", 0, True),
                ("tuned_raw", 1, False),
                ("tuned", 1, True),
            ]:
                session.index = index
                im = enhance(original) if pre else original
                t = time.perf_counter()
                hits = detector.predict(im)
                g = graph(im, hits, 0.5, 0.25, 0.1)
                sec = time.perf_counter() - t
                path = OUT / p / name
                path.mkdir(parents=True, exist_ok=True)
                nx.write_graphml(g, path / "graph.graphml")
                (path / "hits.json").write_text(json.dumps(hits))
                stats = (
                    evaluate_windows(g, WINDOWS[p])
                    if p in TEST
                    else {**score(g, POINTS[p]), "proposed": "", "wires": ""}
                )
                row = {
                    "parent": p,
                    "arm": name,
                    "nodes": len(g),
                    "edges": g.number_of_edges(),
                    "seconds": round(sec, 3),
                    **stats,
                }
                record(table, row)
                print(p, name, len(g), stats, flush=True)
        proc.stdin.close()
        assert proc.wait() == 0


if __name__ == "__main__":
    run()
