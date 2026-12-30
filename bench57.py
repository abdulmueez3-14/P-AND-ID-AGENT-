"""Paired image-only genuine repairs. Labels enter the scorer only."""

import hashlib
import json
import time

import networkx as nx
from PIL import Image

from benchmark5 import record
from compare import audit
from detect56 import Detector
from dev57 import assess
from experiment import elements, load
from focus import ContextLibrary
from fresh57 import OUT, ROOT, check_weights, selected_rows
from graph56 import graph
from hybrid import StrategyPlanner
from journal import restore
from protocol5 import BUDGET, DIGEST
from repair57 import ReviewRun, lift, scan
from summary35 import read
from verify56 import DirectionRun

ARMS = ("previous", "fixed", "agent")


def roster(OUT=OUT, selected_rows=selected_rows):
    check_weights()
    rows = read(OUT / "screen.csv")
    assert [r["parent"] for r in rows] == [r["parent"] for r in selected_rows()]
    for r in rows:
        if r["eligible"] != "1":
            continue
        for k in ("image", "graph"):
            assert (
                hashlib.sha256((ROOT / r[k]).read_bytes()).hexdigest() == r[k + "_sha"]
            )
        yield r


def policy(arm, revision):
    if isinstance(revision, dict):
        return revision[arm]
    return lift if arm == "previous" or revision is None else revision


def execute(arm, im, base, parent, hits, scores, folder, planner, lib, revision=None):
    start = time.perf_counter()
    if arm == "previous" and revision is None:
        cls = DirectionRun
        g, checks, cost = base, [], 0
    else:
        cls = ReviewRun
        update = policy(arm, revision)
        g, checks = update(base, im, hits, scores)
        cost = 1 + 2 * len(checks)
    run = cls(
        im,
        g,
        folder,
        None if arm == "fixed" else planner,
        BUDGET - cost,
        library=lib,
        parent=parent,
        rerank=True,
        hits=hits,
    )
    final, r = run.execute(False)
    elapsed = time.perf_counter() - start
    audit(g, final, r)
    assert elements(restore(g, r, r["version"])) == elements(final)
    assert cost + r["calls"] <= BUDGET
    nx.write_graphml(final, folder / "final.graphml")
    (folder / "junctions.json").write_text(json.dumps(checks, indent=2))
    return final, r, cost, elapsed


def benchmark(OUT=OUT, selected_rows=selected_rows, revision=None):
    planner = StrategyPlanner()
    models = planner.http.get("http://127.0.0.1:11434/api/tags", timeout=10).json()[
        "models"
    ]
    assert any(m["name"] == planner.model and m["digest"] == DIGEST for m in models)
    lib, det = ContextLibrary(), Detector()
    table = OUT / "results.csv"
    done = {(r["parent"], r["arm"]) for r in read(table)} if table.exists() else set()
    for row in roster(OUT, selected_rows):
        parent = row["parent"]
        folder = OUT / parent
        folder.mkdir(exist_ok=True, parents=True)
        im = Image.open(ROOT / row["image"]).convert("L")
        lib.check_target(parent, im)
        path = folder / "scan.json"
        if not path.exists():
            hits = det.predict(im)
            t = time.perf_counter()
            scores = scan(det, im, hits)
            path.write_text(json.dumps([hits, scores, time.perf_counter() - t]))
        hits, raw, seconds = json.loads(path.read_text())
        scores = {int(k): v for k, v in raw.items()}
        base = graph(im, hits, 0.5, 0.25, 0.1)
        nx.write_graphml(base, folder / "initial.graphml")
        gold = load(ROOT / row["graph"], im.size)
        for arm in ARMS:
            if (parent, arm) in done:
                continue
            final, r, cost, elapsed = execute(
                arm,
                im,
                base,
                parent,
                hits,
                scores,
                folder / arm,
                planner,
                lib,
                revision,
            )
            events = r["events"]
            record(
                table,
                dict(
                    parent=parent,
                    arm=arm,
                    calls=r["calls"] + cost,
                    review=len(r["review"]),
                    seconds=round(elapsed + (seconds if cost else 0), 4),
                    stop=r["stop"],
                    tokens=sum(
                        e.get("prompt_tokens", 0) + e.get("output_tokens", 0)
                        for e in events
                    ),
                    errors=sum(e.get("status") == "error" for e in events),
                    new_nodes=len(final) - len(base),
                    edge_patches=r["version"],
                    **assess(gold, base, final),
                ),
            )
        print(parent, flush=True)


if __name__ == "__main__":
    benchmark()
