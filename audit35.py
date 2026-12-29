"""Replay all Phase 3.5 outputs and classify repairable attachment opportunities."""

import json
from collections import Counter
from pathlib import Path

import networkx as nx

from attachment import SYMBOLS
from compare import audit
from experiment import elements
from phase35_cases import ROOT, all_drawings
from prepare import ROOT as DATA
from stress import measure
from summary35 import DEST, read, validate


def audit_runs():
    rows = read(DEST)
    validate(rows)
    counts = Counter()
    for name, group in all_drawings():
        p = DATA / name
        gold = nx.read_graphml(p.with_suffix(".graphml"), force_multigraph=True)
        ref = elements(gold)[1]
        base = ROOT / "baseline" if group == "extension" else Path("runs/phase3")
        stem = Path(p.parent.name) / p.stem
        for mode in ("clean", "aligned", "crossing", "mixed4"):
            initial = nx.read_graphml(
                base / stem / mode / "initial.graphml", force_multigraph=True
            )
            before = elements(initial)[1]
            for u, v, _ in (ref - before).elements():
                if any(gold.nodes[n]["label"] in SYMBOLS for n in (u, v)):
                    counts["missing contacts"] += 1
            for cap in [8, 12] if mode == "mixed4" else [8]:
                final_edges = {}
                directory = (base if cap == 8 else base / "budget12") / stem / mode
                if cap == 12:
                    assert elements(initial) == elements(
                        nx.read_graphml(
                            directory / "initial.graphml", force_multigraph=True
                        )
                    )
                for row in rows:
                    if (
                        row["source"],
                        row["drawing"],
                        row["mode"],
                        int(row["cap"]),
                    ) != (p.parent.name, p.stem, mode, cap):
                        continue
                    policy = row["policy"]
                    folder = (
                        directory / policy
                        if policy in ("E2", "E3")
                        else ROOT / policy / stem / f"{mode}-{cap}"
                    )
                    r = json.loads((folder / "report.json").read_text(encoding="utf8"))
                    assert r["budget"] == cap and r["calls"] == int(row["calls"])
                    result = initial.copy()
                    for change in r["patches"]:
                        u, v = change["u"], change["v"]
                        if change["operation"] == "add":
                            result.add_edge(u, v, edge_label=change["edge_label"])
                        else:
                            result.remove_edge(u, v)
                    audit(initial, result, r)
                    final_edges[policy] = elements(result)[1]
                    for k, value in measure(ref, before, final_edges[policy]).items():
                        assert value == int(row[k])
                    counts["runs"] += 1
                    counts["edits"] += len(r["patches"])
                for arm in ("fixed_contact", "ranked", "hybrid"):
                    counts[f"adaptive differs from {arm} at {cap}"] += int(
                        final_edges[arm] != final_edges["adaptive"]
                    )
    print(dict(counts))


if __name__ == "__main__":
    audit_runs()
