"""Flagged-region validation. Gold constructs probes and scores decisions only."""

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import networkx as nx
import numpy as np
from PIL import Image

from cohort import cohort
from experiment import elements, load
from pid_tools import Tools
from prepare import ROOT
from repair import center
from stress import cases

OUT = Path("runs/tools")


def probe(image, g, u, v, label, operation, folder):
    session = Tools(image, g, folder, budget=8)

    def call(name, **args):
        event = session.call(name, **args)
        if event["status"] != "ok":
            raise RuntimeError(event)
        return event

    check = call("validate_graph")["result"]
    assert not check["errors"]
    x, y = center(g.nodes[u])
    crop = call("crop_image", region=[x, y, x + 1, y + 1], padding=32)
    file = crop["result"]
    region = tuple(file["region"])
    with Image.open(session.directory / file["artifact"]) as saved:
        assert np.array_equal(np.asarray(saved), np.asarray(image.crop(region)))
    quality = call("inspect_region", evidence_id=crop["evidence_id"])["result"]
    ctx = call("query_graph", node=u, target=v, depth=2)["result"]
    local = nx.ego_graph(g, u, radius=2)
    assert set(local) == {n["id"] for n in ctx["nodes"]}
    assert len(ctx["edges"]) == local.number_of_edges()
    assert ctx["path"] == nx.single_source_shortest_path(g, u, cutoff=2).get(v)
    trace = call("trace_connection", u=u, v=v)
    segment = trace["result"]["segments"][0]

    def verify(kind):
        return call(
            "verify_patch",
            u=u,
            v=v,
            edge_label=kind,
            operation=operation,
            base_version=0,
            evidence_id=trace["evidence_id"],
        )["result"]

    decision = verify(label)
    alternate = verify("solid" if label == "non-solid" else "non-solid")
    assert (
        session.call(
            "verify_patch",
            u=u,
            v=v,
            edge_label=label,
            operation=operation,
            base_version=1,
            evidence_id=trace["evidence_id"],
        )["result"]["supported"]
        is False
    )
    events = [
        json.loads(s)
        for s in (session.directory / "events.jsonl").read_text().splitlines()
    ]
    assert len(events) == 8 and all(e["status"] == "ok" for e in events)
    return {
        "label": label,
        "pattern": segment["pattern"],
        "quality": quality["quality"],
        "supported": int(decision["supported"]),
        "reason": decision["reason"],
        "other_label_supported": int(alternate["supported"]),
        "warnings": len(check["warnings"]),
        "blockers": len(trace["result"]["blockers"]),
    }


def evaluate(name):
    path = ROOT / name
    image = Image.open(path).convert("L")
    gold = load(path.with_suffix(".graphml"), image.size)
    ref = elements(gold)[1]
    rows = []
    for mode, i, g in cases(gold):
        if mode not in ("crossing", "aligned"):
            continue
        before = elements(g)[1]
        ((u, v, label),) = list((ref - before) + (before - ref))
        queries = (
            [("remove_false", g, "remove"), ("add_false", gold, "add")]
            if mode == "aligned"
            else [("add_missing", g, "add"), ("remove_true", gold, "remove")]
        )
        for task, graph, op in queries:
            row = {
                "source": path.parent.name,
                "drawing": path.stem,
                "task": task,
                "trial": i,
            }
            folder = OUT / path.parent.name / path.stem / f"{task}-{i}"
            row.update(probe(image, graph, u, v, label, op, folder))
            assert elements(g)[1] == before and elements(gold)[1] == ref
            rows.append(row)
    print(name, flush=True)
    return rows


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with (
        ProcessPoolExecutor(4) as pool,
        (OUT / "probes.csv").open("w", newline="", encoding="utf8") as f,
    ):
        for idx, rows in enumerate(pool.map(evaluate, cohort(24))):
            if idx == 0:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
            writer.writerows(rows)
            f.flush()
