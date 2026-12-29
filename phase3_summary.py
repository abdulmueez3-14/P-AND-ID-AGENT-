"""Paired drawing bootstrap and local trace integrity checks for Phase 3."""

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np


def read(path):
    with path.open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    keys = sorted({(r["source"], r["drawing"]) for r in rows})
    modes = ["clean", "aligned", "crossing", "mixed4"]
    if len(rows) == 16:
        modes = ["mixed4"]
    assert len(keys) == 16 and len(rows) == len(modes) * 16
    assert len({(r["source"], r["drawing"]) for r in rows if r["group"] == "new"}) == 4
    assert {(r["source"], r["drawing"], r["mode"]) for r in rows} == {
        (*k, m) for k in keys for m in modes
    }
    return rows, keys, modes


def summary(path):
    rows, keys, modes = read(path)
    rates = []
    for policy in ["E2", "E3"]:
        print(policy)

        def value(r, k, policy=policy):
            return int(r[policy + "_" + k])

        def recovered(r, value=value):
            return value(r, "restored") + value(r, "removed")

        for mode in modes + ["all", "new", "prior"]:
            group = [r for r in rows if mode in (r["mode"], r["group"], "all")]
            print(
                mode,
                "errors fixed",
                sum(map(recovered, group)),
                "/",
                sum(int(r["errors"]) for r in group),
                "exact",
                sum(value(r, "exact") for r in group),
                "/",
                len(group),
                "harm",
                sum(value(r, "harm") for r in group),
            )
        rates.append(
            np.array(
                [
                    sum(recovered(r) for r in rows if (r["source"], r["drawing"]) == k)
                    / (6 if len(modes) > 1 else 4)
                    for k in keys
                ]
            )
        )
        for k in ["calls", "decisions", "queries", "input_tokens", "output_tokens"]:
            print(k, sum(value(r, k) for r in rows))
        for k in ["seconds", "edge_f1"]:
            print(k, "mean", np.mean([float(r[policy + "_" + k]) for r in rows]))
    idx = np.random.default_rng(1508).integers(0, len(keys), (10000, len(keys)))
    for name, rate in zip(
        ("E2", "E3", "E3 minus E2"), [*rates, rates[1] - rates[0]], strict=True
    ):
        print(
            name,
            "mean and 95% interval",
            np.round(
                100
                * np.r_[
                    rate.mean(), np.percentile(rate[idx].mean(axis=1), [2.5, 97.5])
                ],
                2,
            ),
        )


def audit_local(path):
    import networkx as nx

    from compare import audit

    rows, _, _ = read(path)
    checked = 0
    for row in rows:
        base = path.parent / "budget12" if len(rows) == 16 else path.parent
        folder = base / row["source"] / row["drawing"] / row["mode"]
        initial = nx.read_graphml(folder / "initial.graphml", force_multigraph=True)
        for policy in ("E2", "E3"):
            target = folder / policy
            report = json.loads((target / "report.json").read_text(encoding="utf8"))
            final = nx.read_graphml(target / "final.graphml", force_multigraph=True)
            audit(initial, final, report)
            for event in report["events"]:
                if "tool" not in event:
                    continue
                assert event["status"] == "ok"
                result = event["result"]
                if "artifact" in result:
                    image = target / "evidence" / event["session"] / result["artifact"]
                    assert (
                        hashlib.sha256(image.read_bytes()).hexdigest()
                        == result["sha256"]
                    )
                    checked += 1
    print("verified trace images", checked)


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results/phase3.csv")
    summary(source)
    if "--audit" in sys.argv:
        audit_local(source)
