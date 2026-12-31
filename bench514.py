"""Run both policies without any access to reference labels."""

import hashlib
import json
import subprocess
import time
from pathlib import Path

import networkx as nx

from bench57 import DIGEST, ContextLibrary, StrategyPlanner, execute, record, scan
from experiment import elements
from filter513 import probabilities
from fusion514 import build, extract
from phase511 import TEST, Detector, TorchSession, enhance, sheet
from repair59 import policies

OUT = Path("runs/phase514")


def run():
    planner = StrategyPlanner()
    models = planner.http.get("http://127.0.0.1:11434/api/tags", timeout=10).json()[
        "models"
    ]
    assert any(m["name"] == planner.model and m["digest"] == DIGEST for m in models)
    assert (
        hashlib.sha256(Path("data/detector511/step300.pt").read_bytes()).hexdigest()
        == "ac2d6ee1a96fbc47b1e3ee9fb0e24f8219bb6b30789784bbd9c33966132f22b8"
    )
    lib = ContextLibrary()
    table = OUT / "runs.csv"
    OUT.mkdir(exist_ok=True, parents=True)
    table.unlink(missing_ok=True)
    with subprocess.Popen(
        ["py", "-3.12", "worker511.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        det = Detector()
        det.session = TorchSession(proc)
        det.session.index = 1
        for parent in sorted(TEST):
            folder = OUT / parent
            folder.mkdir(parents=True, exist_ok=True)
            im = enhance(sheet(parent))
            lib.check_target(parent, im)
            old = json.loads(
                (Path("runs/phase511") / parent / "tuned/hits.json").read_text()
            )
            start = time.perf_counter()
            lines = extract(parent, (im.height, im.width))
            mask = probabilities(folder)
            assert mask is not None and mask.shape == (im.height, im.width)
            _, g = build(im, old, lines, mask)
            hits = old
            elapsed = time.perf_counter() - start
            nx.write_graphml(g, folder / "initial.graphml")
            print(parent, len(g), g.number_of_edges(), flush=True)
            start = time.perf_counter()
            scores = scan(det, im, hits)
            seconds = time.perf_counter() - start
            (folder / "scan.json").write_text(json.dumps([hits, scores]))
            for arm in ("fixed", "agent"):
                final, r, cost, t = execute(
                    arm,
                    im,
                    g,
                    parent,
                    hits,
                    scores,
                    folder / arm,
                    planner,
                    lib,
                    policies,
                )
                events = r["events"]
                row = {
                    "parent": parent,
                    "arm": arm,
                    "nodes": len(final),
                    "edges": final.number_of_edges(),
                    "calls": r["calls"] + cost,
                    "seconds": round(t + seconds, 4),
                    "geometry_seconds": round(elapsed, 4),
                    "tokens": sum(
                        ev.get("prompt_tokens", 0) + ev.get("output_tokens", 0)
                        for ev in events
                    ),
                    "review": len(r["review"]),
                    "edits": r["version"] + len(final) - len(g),
                    "unchanged": int(elements(g) == elements(final)),
                    "stop": r["stop"],
                    "errors": sum(e.get("status") == "error" for e in events),
                }
                record(table, row)
                print(row, flush=True)
        proc.stdin.close()
        assert proc.wait() == 0


if __name__ == "__main__":
    run()
