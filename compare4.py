"""Replay the 32-drawing comparison with reference-assisted prioritization."""

import csv
from pathlib import Path

from PIL import Image

from compare import audit
from experiment import elements, load, scores
from hybrid import StrategyPlanner
from journal import restore
from phase35_cases import ROOT as PREVIOUS
from phase35_cases import all_drawings
from prepare import ROOT, split
from rag import Library, RetrievalRun
from stress import measure

OUT = Path("runs/phase4")


def evaluate(lib, name, group, planner):
    p = ROOT / name
    im = Image.open(p).convert("L")
    parent = p.parent.name + "/" + p.stem
    assert split(parent) == "validation"
    ref = elements(load(p.with_suffix(".graphml"), im.size))[1]
    base = PREVIOUS / "baseline" if group == "extension" else Path("runs/phase3")
    for mode in ("clean", "crossing", "aligned", "mixed4"):
        candidate = base / p.parent.name / p.stem / mode / "initial.graphml"
        initial = load(candidate, im.size)
        before = elements(initial)[1]
        for cap in [8, 12] if mode == "mixed4" else [8]:
            for policy in ("E4", "E5"):
                folder = OUT / parent / f"{mode}-{cap}" / policy
                run = RetrievalRun(
                    im,
                    initial,
                    folder,
                    planner,
                    cap,
                    library=lib,
                    parent=parent,
                    rerank=policy == "E5",
                )
                final, r = run.execute(False)
                if r["stop"] in ("planner failure", "retrieval failure"):
                    raise RuntimeError(r["events"][-1])
                audit(initial, final, r)
                assert elements(restore(initial, r, r["version"])) == elements(final)
                assert elements(restore(initial, r, 0)) == elements(initial)
                assert all(e["status"] == "ok" for e in r["events"] if "tool" in e)
                searches = [e for e in r["events"] if e.get("tool") == "visual_search"]
                row = {
                    "source": p.parent.name,
                    "drawing": p.stem,
                    "mode": mode,
                    "cap": cap,
                    "policy": policy,
                    "calls": r["calls"],
                    "seconds": round(r["elapsed"], 4),
                    "edge_f1": round(
                        scores(
                            load(p.with_suffix(".graphml"), im.size), initial, final
                        )["edge"]["f1"],
                        9,
                    ),
                    "tokens": sum(
                        e.get("prompt_tokens", 0) + e.get("output_tokens", 0)
                        for e in r["events"]
                    ),
                    "searches": len(searches),
                    "pairs": sum(len(e["result"]["pairs"]) for e in searches),
                    **measure(ref, before, elements(final)[1]),
                }
                yield row
    print(parent, flush=True)


if __name__ == "__main__":
    lib = Library()
    planner = StrategyPlanner()
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "rag.csv").open("w", newline="", encoding="utf8") as f:
        writer = None
        for name, group in all_drawings():
            for row in evaluate(lib, name, group, planner):
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                f.flush()
