"""Matched comparison with two attachment and ordering controls."""

import argparse
import csv
import hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import networkx as nx
from PIL import Image

from compare import audit
from experiment import elements, load, scores
from hybrid import Hybrid, PilotPlanner, StrategyPlanner
from phase35_cases import ROOT, all_drawings
from prepare import ROOT as DATA
from stress import cases, measure


def benchmark(item):
    name, group, policy = item
    path = DATA / name
    pic = Image.open(path).convert("L")
    gold = load(path.with_suffix(".graphml"), pic.size)
    ref = elements(gold)[1]
    planner = (
        {"hybrid": PilotPlanner, "adaptive": StrategyPlanner}[policy]()
        if policy in ("adaptive", "hybrid")
        else None
    )
    rows = []
    for mode, i, initial in cases(gold):
        if i or mode not in ("clean", "crossing", "aligned", "mixed4"):
            continue
        before = elements(initial)[1]
        old_path = (
            (ROOT / "baseline" if group == "extension" else Path("runs/phase3"))
            / path.parent.name
            / path.stem
            / mode
            / "initial.graphml"
        )
        if old_path.exists():
            assert elements(
                nx.read_graphml(old_path, force_multigraph=True)
            ) == elements(initial)
        for cap in [8, 12] if mode == "mixed4" else [8]:
            folder = ROOT / policy / path.parent.name / path.stem / f"{mode}-{cap}"
            run = Hybrid(
                pic, initial, folder, planner, cap, ranked=policy != "fixed_contact"
            )
            final, r = run.execute(False)
            if r["stop"] == "planner failure":
                raise RuntimeError(r["events"][-1])
            audit(initial, final, r)
            assert elements(initial)[1] == before
            assert elements(final)[0] == elements(gold)[0]
            events = r["events"]
            contacts = {
                e["evidence_id"]
                for e in events
                if e.get("tool") == "inspect_attachment"
            }
            for e in events:
                if "tool" not in e:
                    continue
                assert e["status"] == "ok"
                if "artifact" in e["result"]:
                    file = folder / "evidence" / e["session"] / e["result"]["artifact"]
                    assert (
                        hashlib.sha256(file.read_bytes()).hexdigest()
                        == e["result"]["sha256"]
                    )
            metric = measure(ref, before, elements(final)[1])
            rows.append(
                {
                    "source": path.parent.name,
                    "drawing": path.stem,
                    "mode": mode,
                    "cap": cap,
                    "policy": policy,
                    "calls": r["calls"],
                    "seconds": round(r["elapsed"], 4),
                    "edge_f1": round(scores(gold, initial, final)["edge"]["f1"], 9),
                    "contacts": sum(p["evidence_id"] in contacts for p in r["patches"]),
                    "strategies": "+".join(
                        e["strategy"] for e in events if "strategy" in e
                    ),
                    "tokens": sum(
                        e.get("prompt_tokens", 0) + e.get("output_tokens", 0)
                        for e in events
                    ),
                    "stop": r["stop"],
                    **metric,
                }
            )
    print(name, policy, flush=True)
    return rows


def main(arm):
    ROOT.mkdir(exist_ok=True, parents=True)
    policies = {
        "model": ["hybrid"],
        "adaptive": ["adaptive"],
        "rules": ["fixed_contact", "ranked"],
    }[arm]
    items = [
        (name, group, policy) for name, group in all_drawings() for policy in policies
    ]
    with (
        ProcessPoolExecutor(3 if arm == "rules" else 1) as pool,
        (ROOT / f"{arm}.csv").open("w", newline="", encoding="utf8") as f,
    ):
        for idx, rows in enumerate(pool.map(benchmark, items)):
            if not idx:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
            writer.writerows(rows)
            f.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arm", choices=["rules", "model", "adaptive"])
    main(parser.parse_args().arm)
