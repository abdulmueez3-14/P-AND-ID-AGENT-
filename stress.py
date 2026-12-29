"""Paired robustness experiment. The repair functions see no labels from scoring."""

import csv
import json
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

from PIL import Image

from cohort import cohort
from enhanced import improve
from experiment import elements, load
from prepare import ROOT
from repair import center
from robust import repair_many

OUT = Path("runs/robust")
MODES = {
    "clean": (0, 0),
    "crossing": (1, 0),
    "aligned": (0, 1),
    "swap": (2, 2),
    "mixed4": (2, 2),
    "mixed8": (4, 4),
}


def cases(g):
    yield "clean", 0, g.copy()
    c = sorted(n for n in g if g.nodes[n]["label"] == "crossing")
    xy = {n: center(g.nodes[n]) for n in c}
    edges = sorted(g.edges(keys=True))
    cc = [(u, v, k) for u, v, k in edges if u in xy and v in xy]
    solid = [e for e in cc if g.edges[e]["edge_label"] == "solid"]
    aligned = [
        (u, v)
        for u, v in combinations(c, 2)
        if v not in g[u] and any(a == b for a, b in zip(xy[u], xy[v], strict=True))
    ]
    # Prefer local false edges, including plausible links that skip an intervening junction.
    aligned.sort(
        key=lambda pair: sum(
            abs(a - b) for a, b in zip(xy[pair[0]], xy[pair[1]], strict=True)
        )
    )
    pool = aligned[: max(8, len(aligned) // 3)]
    swaps = []
    for (a, b, k), (x, y, j) in combinations(solid, 2):
        if len({a, b, x, y}) != 4:
            continue
        for u, v in ((x, y), (y, x)):
            if u not in g[a] and v not in g[b]:
                cost = sum(
                    abs(i - jj)
                    for n, m in ((a, u), (b, v))
                    for i, jj in zip(xy[n], xy[m], strict=True)
                )
                swaps.append((cost, (a, b, k), (x, y, j), (a, u), (b, v)))
    swaps.sort()
    rng = random.Random(1506)
    for trial, (edge, pair, swap) in enumerate(
        zip(
            rng.sample(cc, 5),
            rng.sample(pool, 5),
            rng.sample(swaps[:25], 5),
            strict=True,
        )
    ):
        graph = g.copy()
        graph.remove_edge(*edge)
        yield "crossing", trial, graph
        graph = g.copy()
        graph.add_edge(*pair, edge_label="solid")
        yield "aligned", trial, graph
        graph = g.copy()
        _, first, second, left, right = swap
        graph.remove_edges_from([first, second])
        for link in (left, right):
            graph.add_edge(*link, edge_label="solid")
        assert dict(graph.degree()) == dict(g.degree())
        yield "swap", trial, graph
        for count in (2, 4):
            graph = g.copy()
            graph.remove_edges_from(rng.sample(edges, count))
            for link in rng.sample(pool, count):
                graph.add_edge(*link, edge_label="solid")
            yield f"mixed{count * 2}", trial, graph


def measure(ref, initial, after):
    lost = ref - initial
    extra = initial - ref
    restored = sum((lost & (after - initial)).values())
    removed = sum((extra & (initial - after)).values())
    harm = sum(((ref & initial) - after).values()) + sum(
        ((after - ref) - extra).values()
    )
    return {
        "restored": restored,
        "removed": removed,
        "harm": harm,
        "exact": int(after == ref),
    }


def evaluate(item):
    name, group = item
    path = ROOT / name
    image = Image.open(path).convert("L")
    g = load(path.with_suffix(".graphml"), image.size)
    nodes, ref = elements(g)
    rows = []
    target = OUT / path.parent.name / path.stem
    target.mkdir(parents=True, exist_ok=True)
    for mode, trial, initial in cases(g):
        before = elements(initial)[1]
        missing, extra = MODES[mode]
        assert (sum((ref - before).values()), sum((before - ref).values())) == (
            missing,
            extra,
        )
        row = {
            "group": group,
            "source": path.parent.name,
            "drawing": path.stem,
            "mode": mode,
            "trial": trial,
            "missing": missing,
            "extra": extra,
        }
        logs = {}
        for key, fn, budget in (
            ("plus", improve, 8),
            ("multi", repair_many, 8),
            ("extended", repair_many, 24),
        ):
            final, trace, *_ = fn(image, initial, budget)
            assert len(trace) <= budget
            assert elements(final)[0] == nodes
            replay = initial.copy()
            for ev in trace:
                if ev["accepted"]:
                    u, v = ev["pair"]
                    if ev["action"] == "remove":
                        replay.remove_edge(u, v, ev["key"])
                    else:
                        replay.add_edge(u, v, edge_label=ev["edge_label"])
            _, after = elements(final)
            assert elements(replay)[1] == after
            for metric, value in measure(ref, before, after).items():
                row[key + "_" + metric] = value
            row[key + "_calls"] = len(trace)
            logs[key] = trace
        (target / f"{mode}-{trial}.json").write_text(json.dumps(logs), encoding="utf8")
        rows.append(row)
    print(name, flush=True)
    return rows


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    known = set(cohort())
    items = [(name, "previous" if name in known else "new") for name in cohort(24)]
    with (
        ProcessPoolExecutor(5) as pool,
        (OUT / "cases.csv").open("w", newline="", encoding="utf8") as f,
    ):
        for i, rows in enumerate(pool.map(evaluate, items)):
            if i == 0:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
            writer.writerows(rows)
            f.flush()
