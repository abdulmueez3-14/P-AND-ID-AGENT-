"""Controlled edge experiments. Gold is used only for construction and scoring."""

import argparse
import json
import random
import time
from collections import Counter
from itertools import combinations
from pathlib import Path

import networkx as nx
from PIL import Image, ImageDraw

from prepare import ROOT, split
from repair import repair


def load(path, size):
    graph = nx.read_graphml(path, force_multigraph=True)
    if graph.is_directed():
        raise ValueError("This experiment requires undirected drawings")
    for node, d in graph.nodes(data=True):
        if not d.get("label"):
            raise ValueError(node)
        for axis, limit in zip("xy", size):
            for end in ("min", "max"):
                if not 0 <= d[axis + end] <= limit:
                    raise ValueError(f"Outside image: {node}")
    if any(not d.get("edge_label") for *_, d in graph.edges(data=True)):
        raise ValueError("Missing edge type")
    return graph


def corrupt(gold, mode, seed, count=1):
    graph = gold.copy()
    rng = random.Random(seed)
    if mode == "clean":
        return graph
    if count < 1:
        raise ValueError("Positive count required")
    connectors = sorted(n for n in graph if graph.nodes[n]["label"] == "connector")
    if mode == "false":
        choices = [
            (u, v) for u, v in combinations(connectors, 2) if not graph.has_edge(u, v)
        ]
        for u, v in rng.sample(choices, count):
            graph.add_edge(u, v, edge_label="solid")
    elif mode in ("missing", "missing-any"):
        pool = [
            (u, v, k)
            for u, v, k in graph.edges(keys=True)
            if mode == "missing-any" or (u in connectors and v in connectors)
        ]
        graph.remove_edges_from(rng.sample(sorted(pool), count))
    else:
        raise ValueError(mode)
    return graph


def elements(g):
    nodes = Counter((n, d["label"]) for n, d in g.nodes(data=True))
    edges = Counter(
        (min(u, v), max(u, v), d["edge_label"]) for u, v, d in g.edges(data=True)
    )
    return nodes, edges


def total(c):
    return sum(c.values())


def scores(gold, initial, final):
    result = {}
    for kind, ref, before, after in zip(
        ("node", "edge"), elements(gold), elements(initial), elements(final)
    ):
        correct = ref & before
        errors = total(ref - before) + total(before - ref)
        recovered = total((ref - before) & (after - before)) + total(
            (before - ref) & (before - after)
        )
        result[kind] = {
            "f1": 2 * total(ref & after) / (total(ref) + total(after))
            if ref or after
            else 1.0,
            "initial_errors": errors,
            "recovered": recovered,
            "recovery": recovered / errors if errors else None,
            "false_correction": total(correct - after) / total(correct)
            if correct
            else None,
            "new_extras": total((after - ref) - (before - ref)),
        }
    return result


def overlay(image, graph, trace, target):
    canvas = image.convert("RGB")
    pen = ImageDraw.Draw(canvas)
    for _, d in graph.nodes(data=True):
        if d["label"] == "background":
            continue
        x, X = sorted((d["xmin"], d["xmax"]))
        y, Y = sorted((d["ymin"], d["ymax"]))
        pen.rectangle((x, y, X, Y), outline="#008bcc", width=2)
    for event in trace:
        if "region" in event:
            pen.rectangle(
                event["region"],
                outline="green" if event["accepted"] else "red",
                width=4,
            )
    canvas.thumbnail((2400, 1800))
    canvas.save(target)


def run(drawing, mode, seed, count, budget):
    base = ROOT / "PID2Graph" / "Complete" / "Dataset PID" / str(drawing)
    image = Image.open(base.with_suffix(".png")).convert("L")
    gold = load(base.with_suffix(".graphml"), image.size)
    initial = corrupt(gold, mode, seed, count)
    out = Path("runs") / f"{drawing}-{mode}-{seed}-{count}-{budget}"
    out.mkdir(parents=True, exist_ok=True)
    nx.write_graphml(initial, out / "initial.graphml")
    start = time.perf_counter()
    final, events, review = repair(image, initial, budget, out)
    elapsed = time.perf_counter() - start
    nx.write_graphml(final, out / "final.graphml")
    overlay(image, final, events, out / "overlay.png")
    report = {
        "drawing": drawing,
        "split": split(f"Dataset PID/{drawing}"),
        "mode": mode,
        "seed": seed,
        "count": 0 if mode == "clean" else count,
        "budget": budget,
        "E0": scores(gold, initial, initial),
        "E1": scores(gold, initial, final),
        "seconds": elapsed,
        "trace": events,
        "review": review,
    }
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(out, report["E1"]["edge"], "review", len(review))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--drawing", type=int, default=0)
    parser.add_argument(
        "--mode",
        choices=["clean", "missing", "false", "missing-any"],
        default="missing",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--budget", type=int, default=8)
    run(**vars(parser.parse_args()))
