"""Cross the two extraction and two repair versions on untouched image inputs."""

import hashlib
import json
import time

import networkx as nx
from PIL import Image

from bench55 import metrics
from benchmark5 import record
from compare import audit
from detect55 import Detector as Previous
from detect56 import Detector
from experiment import elements, load
from focus import ContextLibrary
from fresh56 import OUT, ROOT, check_previous, check_weights, selected_rows
from graph56 import graph
from hybrid import StrategyPlanner
from journal import restore
from probe56 import phase55
from protocol5 import BUDGET, DIGEST
from summary35 import read
from verify55 import EndpointRun
from verify56 import DirectionRun


def roster():
    check_weights()
    check_previous()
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


def graphs(im, old, new):
    yield "55", phase55(im, old)
    yield "56", graph(im, new, 0.50, 0.25, 0.10)


def predictions(folder, im, detectors):
    results = []
    for version, model in detectors:
        path = folder / (version + ".json")
        if not path.exists():
            t = time.perf_counter()
            hits = model.predict(im)
            path.write_text(
                json.dumps({"seconds": time.perf_counter() - t, "hits": hits})
            )
        results.append(json.loads(path.read_text())["hits"])
    return results


def benchmark():
    planner = StrategyPlanner()
    models = planner.http.get("http://127.0.0.1:11434/api/tags", timeout=10).json()[
        "models"
    ]
    assert any(m["name"] == planner.model and m["digest"] == DIGEST for m in models)
    lib = ContextLibrary()
    detectors = [("55", Previous()), ("56", Detector())]
    table = OUT / "results.csv"
    done = (
        {(r["parent"], r["extractor"], r["agent"]) for r in read(table)}
        if table.exists()
        else set()
    )
    for row in roster():
        parent = row["parent"]
        folder = OUT / parent
        folder.mkdir(exist_ok=True, parents=True)
        im = Image.open(ROOT / row["image"]).convert("L")
        lib.check_target(parent, im)
        old, new = predictions(folder, im, detectors)
        gold = load(ROOT / row["graph"], im.size)
        for extractor, g in graphs(im, old, new):
            for agent, cls, hits in (
                ("55", EndpointRun, old),
                ("56", DirectionRun, new),
            ):
                if (parent, extractor, agent) in done:
                    continue
                target = folder / extractor / agent
                target.mkdir(parents=True, exist_ok=True)
                nx.write_graphml(g, target / "initial.graphml")
                run = cls(
                    im,
                    g,
                    target,
                    planner,
                    BUDGET,
                    library=lib,
                    parent=parent,
                    rerank=True,
                    hits=hits,
                )
                final, r = run.execute(False)
                audit(g, final, r)
                assert elements(restore(g, r, r["version"])) == elements(final)
                nx.write_graphml(final, target / "final.graphml")
                events = r["events"]
                grid = sum(
                    e.get("result", {}).get("reason") == "visible title grid"
                    for e in events
                )
                record(
                    table,
                    dict(
                        parent=parent,
                        extractor=extractor,
                        agent=agent,
                        edits=r["version"],
                        grid=grid,
                        calls=r["calls"],
                        reviews=len(r["review"]),
                        seconds=round(r["elapsed"], 4),
                        stop=r["stop"],
                        tokens=sum(
                            e.get("prompt_tokens", 0) + e.get("output_tokens", 0)
                            for e in events
                        ),
                        errors=sum(e.get("status") == "error" for e in events),
                        **metrics("junctions", gold, g, final),
                    ),
                )
        print(parent, flush=True)


if __name__ == "__main__":
    benchmark()
