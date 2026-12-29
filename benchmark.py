"""Paired Phase 1.5 validation. Run after cohort.py."""

import csv
import json
import random
from pathlib import Path
from time import perf_counter

from PIL import Image

from cohort import cohort
from enhanced import improve
from experiment import corrupt, elements, load, scores
from prepare import ROOT
from repair import center, repair

OUT = Path("runs/phase15")
BUDGET = 8
SEEDS = range(42, 52)


def nearby(gold, seed):
    ports = sorted(n for n, d in gold.nodes(data=True) if d["label"] == "connector")
    rng = random.Random(seed)
    u = rng.choice(ports)
    x, y = center(gold.nodes[u])

    def distance(n):
        a, b = center(gold.nodes[n])
        return (x - a) ** 2 + (y - b) ** 2

    v = min((n for n in ports if n != u and n not in gold[u]), key=distance)
    g = gold.copy()
    g.add_edge(u, v, edge_label="solid")
    return g


def cases(gold):
    yield "clean", 0, gold.copy()
    for seed in SEEDS:
        for mode in ("missing-any", "false"):
            yield mode, seed, corrupt(gold, mode, seed)
        yield "nearby", seed, nearby(gold, seed)


def evaluate(name):
    path = ROOT / name
    image = Image.open(path).convert("L")
    gold = load(path.with_suffix(".graphml"), image.size)
    for mode, seed, initial in cases(gold):
        target = OUT / path.parent.name / path.stem / f"{mode}-{seed}"
        target.mkdir(parents=True, exist_ok=True)
        start = perf_counter()
        old, events, _ = repair(image, initial, BUDGET, target)
        oldtime = perf_counter() - start
        start = perf_counter()
        new, trace, exhausted = improve(image, initial, BUDGET)
        elapsed = perf_counter() - start
        (target / "trace.json").write_text(json.dumps(trace, indent=2))
        ref = elements(gold)[1]
        before = elements(initial)[1]
        diff = (ref - before) + (before - ref)
        kind = "clean"
        if diff:
            u, v, label = next(iter(diff))
            kind = (
                "/".join(sorted([gold.nodes[u]["label"], gold.nodes[v]["label"]]))
                + "/"
                + label
            )
        row = {
            "source": path.parent.name,
            "drawing": path.stem,
            "mode": mode,
            "seed": seed,
            "kind": kind,
            "budget_exhausted": int(exhausted),
            "e1_calls": len(events),
            "plus_calls": len(trace),
            "e1_ms": round(oldtime * 1000, 3),
            "plus_ms": round(elapsed * 1000, 3),
        }
        for method, graph in (("e0", initial), ("e1", old), ("plus", new)):
            metric = scores(gold, initial, graph)
            assert metric["node"]["f1"] == 1
            edge = metric["edge"]
            row[method + "_f1"] = round(edge["f1"], 9)
            row[method + "_recovered"] = edge["recovered"]
            row[method + "_harm"] = (
                sum(((ref & before) - elements(graph)[1]).values()) + edge["new_extras"]
            )
        yield row


def run(names, filename):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / filename).open("w", newline="", encoding="utf8") as f:
        writer = None
        for name in names:
            rows = list(evaluate(name))
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
            writer.writerows(rows)
            f.flush()
            print(
                name,
                sum(r["plus_recovered"] for r in rows),
                sum(r["plus_harm"] for r in rows),
                flush=True,
            )


if __name__ == "__main__":
    run(cohort(), "validation.csv")
