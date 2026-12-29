"""Paired genuine extraction and controlled repairs under the frozen Phase 5.5 protocol."""

import json
import time

import networkx as nx
from PIL import Image

from benchmark5 import assess, record
from compare import audit
from detect55 import Detector
from experiment import elements, load
from extract5 import aligned_edges, detect, extract
from focus import ContextLibrary, RobustRun
from fresh55 import OUT, ROOT, check_weights
from hybrid import StrategyPlanner
from journal import restore
from lines55 import infer, junctions, mask_symbols, selected
from protocol5 import BUDGET, DIGEST
from samples55 import CLASSES, label_array
from score55 import matches
from stress import cases
from summary35 import read
from verify55 import EndpointRun


def candidates(im, gold, hits):
    nodes = {
        n: {k: d[k] for k in ("label", "xmin", "ymin", "xmax", "ymax")}
        for n, d in gold.nodes(data=True)
    }
    for mode in ("lines", "junctions"):
        legacy = extract(im, nodes if mode == "lines" else detect(im))
        revised = infer(im, nodes if mode == "lines" else junctions(hits))
        if mode == "junctions":
            revised = mask_symbols(revised, hits)
        yield mode, "legacy", legacy
        yield mode, "gate", legacy
        yield mode, "revised", revised
    yield (
        "mixed4",
        "revised",
        next(g for mode, i, g in cases(gold) if mode == "mixed4" and i == 0),
    )


def symbol_rows(parent, hits, gold):
    truth = label_array(gold)
    paired = list(matches(selected(hits), truth))
    for i, label in enumerate(CLASSES):
        yield {
            "parent": parent,
            "class": label,
            "targets": int((truth[:, 0] == i).sum()),
            "predicted": sum(k == label for _, k, _ in paired),
            "matched": sum(ok for _, k, ok in paired if k == label),
        }


def metrics(mode, gold, g, final):
    a = assess(gold, g, g, mode)
    b = assess(gold, g, final, mode)
    if mode == "junctions":
        _, g = aligned_edges(gold, g)
        gold, final = aligned_edges(gold, final)
    ref, base, after = [elements(t)[1] for t in (gold, g, final)]

    def dashed(counts):
        return sum(n for (_, _, k), n in counts.items() if k == "non-solid")

    return {
        "initial_f1": a["edge_f1"],
        "dash_true": dashed(ref),
        "dash_initial": dashed(base),
        "dash_initial_tp": dashed(base & ref),
        "dash_final": dashed(after),
        "dash_final_tp": dashed(after & ref),
        **b,
    }


def benchmark():
    check_weights()
    planner = StrategyPlanner()
    models = planner.http.get("http://127.0.0.1:11434/api/tags", timeout=10).json()[
        "models"
    ]
    assert any(m["name"] == planner.model and m["digest"] == DIGEST for m in models)
    detector = Detector()
    lib = ContextLibrary()
    table = OUT / "results.csv"
    done = (
        {(r["parent"], r["mode"], r["policy"]) for r in read(table)}
        if table.exists()
        else set()
    )
    for row in read(OUT / "screen.csv"):
        if row["eligible"] != "1":
            continue
        parent = row["parent"]
        folder = OUT / parent
        folder.mkdir(exist_ok=True, parents=True)
        im = Image.open(ROOT / row["image"]).convert("L")
        lib.check_target(parent, im)
        path = folder / "hits.json"
        if not path.exists():
            start = time.perf_counter()
            hits = detector.predict(im)
            record(
                OUT / "runtime.csv",
                {"parent": parent, "detector_seconds": time.perf_counter() - start},
            )
            path.write_text(json.dumps(hits))
        hits = json.loads(path.read_text())
        gold = load(ROOT / row["graph"], im.size)
        for mode, policy, g in candidates(im, gold, hits):
            if (parent, mode, policy) in done:
                continue
            target = folder / mode / policy
            target.mkdir(parents=True, exist_ok=True)
            nx.write_graphml(g, target / "initial.graphml")
            cls = RobustRun if policy == "legacy" else EndpointRun
            kwargs = {} if policy == "legacy" else {"hits": hits}
            run = cls(
                im,
                g,
                target,
                planner,
                BUDGET,
                library=lib,
                parent=parent,
                rerank=True,
                **kwargs,
            )
            final, r = run.execute(False)
            audit(g, final, r)
            assert elements(restore(g, r, r["version"])) == elements(final)
            nx.write_graphml(final, target / "final.graphml")
            events = r["events"]
            veto = sum(
                e.get("result", {}).get("reason")
                in (
                    "insufficient endpoint localization",
                    "detected symbol blocks direct link",
                )
                for e in events
            )
            record(
                table,
                dict(
                    parent=parent,
                    mode=mode,
                    policy=policy,
                    edits=r["version"],
                    veto=veto,
                    calls=r["calls"],
                    seconds=round(r["elapsed"], 4),
                    stop=r["stop"],
                    tokens=sum(
                        e.get("prompt_tokens", 0) + e.get("output_tokens", 0)
                        for e in events
                    ),
                    errors=sum(e.get("status") == "error" for e in events),
                    **metrics(mode, gold, g, final),
                ),
            )
        print(parent, flush=True)


if __name__ == "__main__":
    benchmark()
