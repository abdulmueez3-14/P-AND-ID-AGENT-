"""Paired E2/E3 trial. Only candidate copies and source pixels enter the controller."""

import csv
from pathlib import Path

import networkx as nx
from PIL import Image

from agent import Run
from cohort import cohort
from experiment import elements, load, scores
from planner import LocalPlanner
from prepare import ROOT
from stress import cases, measure

OUT = Path("runs/phase3")


def selection():
    old = set(cohort(24))
    for index, name in enumerate(cohort(26)):
        if index % 26 in (0, 4, 8, 12, 16, 20, 24, 25):
            yield name, "prior" if name in old else "new"


def audit(initial, final, report):
    copy = initial.copy()
    events = {e["evidence_id"]: e for e in report["events"] if "tool" in e}
    assert len(events) == report["calls"] <= report["budget"]
    for version, p in enumerate(report["patches"]):
        ev = events[p["evidence_id"]]
        gate = events[p["approval"]]
        assert (
            ev["tool"] in {"trace_connection", "inspect_attachment"}
            and gate["tool"] == "verify_patch"
        )
        assert (
            gate["result"]["supported"]
            and gate["parameters"]["evidence_id"] == p["evidence_id"]
        )
        assert gate["parameters"] == {k: v for k, v in p.items() if k != "approval"}
        assert ev["parameters"] == {"u": p["u"], "v": p["v"]}
        assert ev["session"] == gate["session"]
        assert ev["version"] == gate["version"] == p["base_version"] == version
        if p["operation"] == "add":
            copy.add_edge(p["u"], p["v"], edge_label=p["edge_label"])
        else:
            copy.remove_edge(p["u"], p["v"])
    assert elements(copy) == elements(final)


def evaluate(name, group, planner, budget=8):
    path = ROOT / name
    image = Image.open(path).convert("L")
    gold = load(path.with_suffix(".graphml"), image.size)
    ref = elements(gold)[1]
    for mode, trial, initial in cases(gold):
        if trial or mode not in ("clean", "crossing", "aligned", "mixed4"):
            continue
        if budget == 12 and mode != "mixed4":
            continue
        before = elements(initial)[1]
        row = {
            "source": path.parent.name,
            "drawing": path.stem,
            "group": group,
            "mode": mode,
            "errors": sum((ref - before).values()) + sum((before - ref).values()),
        }
        directory = (
            (OUT if budget == 8 else OUT / "budget12")
            / path.parent.name
            / path.stem
            / mode
        )
        directory.mkdir(parents=True, exist_ok=True)
        nx.write_graphml(initial, directory / "initial.graphml")
        for key, policy in (("E2", None), ("E3", planner)):
            target = directory / key
            run = Run(image, initial, target, policy, budget)
            final, r = run.execute(export=False)
            if r["stop"] == "planner failure":
                raise RuntimeError(r["events"][-1])
            audit(initial, final, r)
            assert elements(initial)[1] == before
            assert elements(final)[0] == elements(gold)[0]
            metric = measure(ref, before, elements(final)[1])
            plans = [e for e in r["events"] if "plan" in e]
            fields = {
                **metric,
                "calls": r["calls"],
                "seconds": round(r["elapsed"], 4),
                "edge_f1": round(scores(gold, initial, final)["edge"]["f1"], 9),
                "decisions": len(plans),
                "queries": sum(e.get("tool") == "query_graph" for e in r["events"]),
                "input_tokens": sum(e.get("prompt_tokens", 0) for e in plans),
                "output_tokens": sum(e.get("output_tokens", 0) for e in plans),
                "stop": r["stop"],
            }
            row.update({key + "_" + k: v for k, v in fields.items()})
            nx.write_graphml(final, target / "final.graphml")
        yield row


def main(budget):
    planner = LocalPlanner()
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / ("paired.csv" if budget == 8 else "mixed12.csv")).open(
        "w", newline="", encoding="utf8"
    ) as f:
        writer = None
        for name, group in selection():
            for row in evaluate(name, group, planner, budget):
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                f.flush()
                print(
                    name,
                    row["mode"],
                    row["E2_exact"],
                    row["E3_exact"],
                    row["E3_queries"],
                    flush=True,
                )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--budget", type=int, choices=[8, 12], default=8)
    main(parser.parse_args().budget)
