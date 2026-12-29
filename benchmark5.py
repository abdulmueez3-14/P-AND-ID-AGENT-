"""Frozen sequential evaluation. Candidate files and evidence stay local."""

import csv
import hashlib
import json
import subprocess
import threading
import time

import networkx as nx
from PIL import Image

from compare import audit
from experiment import elements, load, scores
from extract5 import aligned_edges, detect, extract
from focus import ContextLibrary, RobustRun
from hybrid import Hybrid, StrategyPlanner
from journal import restore
from protocol5 import ARMS, BUDGET, DIGEST, OUT, ROOT, screen, selection
from rag import Library, RetrievalRun
from repair import repair
from stress import cases, measure
from summary35 import read


def record(path, row):
    exists = path.exists()
    with path.open("a", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(row))
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def monitor(stop):
    while not stop.is_set():
        data = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,utilization.gpu,power.draw,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
        )
        used, busy, watts, temp = data.strip().splitlines()[0].split(", ")
        record(
            OUT / "gpu.csv",
            {
                "epoch": time.time(),
                "MiB": used,
                "busy": busy,
                "watts": watts,
                "celsius": temp,
            },
        )
        stop.wait(0.3)


def inputs(image, gold):
    yield "intact", gold.copy()
    try:
        candidate = next(g for m, i, g in cases(gold) if m == "mixed4" and i == 0)
    except (ValueError, StopIteration) as e:
        print("mixed4 unavailable", e, flush=True)
    else:
        yield "mixed4", candidate
    yield (
        "lines",
        extract(
            image,
            {
                n: {k: d[k] for k in ("label", "xmin", "ymin", "xmax", "ymax")}
                for n, d in gold.nodes(data=True)
            },
        ),
    )
    yield "junctions", extract(image, detect(image))


def assess(gold, g, final, mode):
    assert elements(g)[0] == elements(final)[0]
    if mode == "junctions":
        _, g = aligned_edges(gold, g)
        gold, final = aligned_edges(gold, final)
    ref, before, after = [elements(t)[1] for t in (gold, g, final)]
    score = scores(gold, g, final)
    return dict(
        nodes=gold.number_of_nodes(),
        pred_nodes=len(g),
        node_f1=score["node"]["f1"],
        exact_graph=int(elements(gold) == elements(final)),
        edges=sum(ref.values()),
        edge_f1=score["edge"]["f1"],
        missing=sum((ref - before).values()),
        extra=sum((before - ref).values()),
        lost=sum(((before & ref) - after).values()),
        added_wrong=score["edge"]["new_extras"],
        **measure(ref, before, after),
    )


def run_arm(arm, image, g, parent, target, planner, lib, ctx):
    target.mkdir(parents=True, exist_ok=True)
    if arm in ("E0", "E1"):
        final, events, reviews = (
            (g.copy(), [], []) if arm == "E0" else repair(image, g, BUDGET, target)
        )
        rep = {
            "policy": arm,
            "events": events,
            "calls": len(events),
            "review": reviews,
            "stop": "native",
            "version": sum(e["accepted"] for e in events),
        }
        (target / "report.json").write_text(json.dumps(rep))
    else:
        args = image, g, target, planner if arm != "E2" else None, BUDGET
        if arm in ("E2", "E3"):
            run = Hybrid(*args, ranked=arm == "E3")
        else:
            cls = RobustRun if arm == "M45" else RetrievalRun
            run = cls(
                *args,
                parent=parent,
                library=ctx if arm == "M45" else lib,
                rerank=arm != "E4",
            )
        final, rep = run.execute(False)
        audit(g, final, rep)
        assert elements(restore(g, rep, rep["version"])) == elements(final)
    return final, rep


def evaluate():
    planner = StrategyPlanner()

    def api(path):
        return planner.http.get("http://127.0.0.1:11434/api/" + path, timeout=10).json()

    assert any(
        m["name"] == planner.model and m["digest"] == DIGEST
        for m in api("tags")["models"]
    )
    lib, ctx = Library(), ContextLibrary()
    meta = ROOT / "visual/meta.json"
    env = {
        "model": planner.model,
        "digest": DIGEST,
        "ollama": api("version"),
        "index": hashlib.sha256(meta.read_bytes()).hexdigest(),
        "gpu": subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.total",
                "--format=csv",
            ],
            text=True,
        ).strip(),
    }
    path = OUT / "environment.json"
    if path.exists():
        assert json.loads(path.read_text()) == env
    else:
        path.write_text(json.dumps(env, indent=2))
    table = OUT / "results.csv"
    done = (
        {(r["parent"], r["mode"], r["arm"]) for r in read(table)}
        if table.exists()
        else set()
    )
    roster = read(OUT / "screen.csv")
    assert [{k: str(v) for k, v in r.items()} for r in screen()] == roster
    time.sleep(2)
    for r, info in zip(selection(), roster, strict=True):
        parent = r["parent"]
        if info["eligible"] != "1":
            continue
        image = Image.open(ROOT / r["image"]).convert("L")
        lib.check_target(parent, image)
        gold = load(ROOT / r["graph"], image.size)
        for mode, g in inputs(image, gold):
            folder = OUT / parent / mode
            folder.mkdir(exist_ok=True, parents=True)
            path = folder / "initial.graphml"
            if path.exists():
                assert elements(load(path, image.size)) == elements(g)
            else:
                nx.write_graphml(g, path)
            for arm in ARMS:
                if (parent, mode, arm) in done:
                    continue
                start = time.time()
                final, rep = run_arm(
                    arm, image, g, parent, folder / arm, planner, lib, ctx
                )
                end = time.time()
                nx.write_graphml(final, folder / arm / "final.graphml")
                events = rep["events"]
                record(
                    table,
                    dict(
                        parent=parent,
                        mode=mode,
                        arm=arm,
                        start=start,
                        seconds=end - start,
                        calls=rep["calls"],
                        review=len(rep["review"]),
                        stop=rep["stop"],
                        edits=rep["version"],
                        tokens=sum(
                            e.get("prompt_tokens", 0) + e.get("output_tokens", 0)
                            for e in events
                        ),
                        inference_ms=sum(e.get("inference_ms", 0) for e in events),
                        tool_errors=sum(e.get("status") == "error" for e in events),
                        **assess(gold, g, final, mode),
                    ),
                )
            print(parent, mode, flush=True)
        loaded = next(m for m in api("ps")["models"] if m["digest"] == DIGEST)
        record(
            OUT / "resident.csv",
            {
                "parent": parent,
                "bytes": loaded["size"],
                "vram": loaded["size_vram"],
                "context": loaded.get("context_length"),
            },
        )


if __name__ == "__main__":
    stop = threading.Event()
    thread = threading.Thread(target=monitor, args=(stop,), daemon=True)
    thread.start()
    try:
        evaluate()
    finally:
        stop.set()
        thread.join()
