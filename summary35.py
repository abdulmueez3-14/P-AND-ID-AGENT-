"""Combine the unchanged Phase 3 arms with their extension and the new policies."""

import csv
import sys
from pathlib import Path

import numpy as np

POLICIES = ("E2", "E3", "fixed_contact", "ranked", "hybrid", "adaptive")
DEST = Path("results/phase35.csv")


def read(path):
    with path.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def assemble():
    root = Path("runs/phase35")
    controls = []
    for cap, file in ((8, "phase3.csv"), (12, "phase3_mixed12.csv")):
        for row in read(DEST.parent / file) + read(
            root / "baseline" / f"extra{cap}.csv"
        ):
            for policy in ("E2", "E3"):
                record = {k: row[k] for k in ("source", "drawing", "mode")}
                for k in (
                    "restored",
                    "removed",
                    "exact",
                    "harm",
                    "edge_f1",
                    "calls",
                    "seconds",
                    "stop",
                ):
                    record[k] = row[policy + "_" + k]
                record.update(
                    policy=policy,
                    cap=cap,
                    contacts=0,
                    strategies="",
                    tokens=int(row[policy + "_input_tokens"])
                    + int(row[policy + "_output_tokens"]),
                )
                controls.append(record)
    rows = (
        controls
        + read(root / "rules.csv")
        + read(root / "model.csv")
        + read(root / "adaptive.csv")
    )
    validate(rows)
    with DEST.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(controls[0]))
        writer.writeheader()
        writer.writerows(rows)


def key(r):
    return r["source"], r["drawing"]


def validate(rows):
    expected = {
        (drawing, policy, mode, cap)
        for drawing in {key(r) for r in rows}
        for policy in POLICIES
        for mode in ("clean", "aligned", "crossing", "mixed4")
        for cap in ((8, 12) if mode == "mixed4" else (8,))
    }
    assert len(rows) == len(expected) == 960
    assert {(key(r), r["policy"], r["mode"], int(r["cap"])) for r in rows} == expected
    assert all(
        int(r["calls"]) <= int(r["cap"]) and r["stop"] != "planner failure"
        for r in rows
    )


def total(rows, field):
    return sum(int(r[field]) for r in rows)


def fixed(rows):
    return total(rows, "removed") + total(rows, "restored")


def summarize(rows):
    validate(rows)
    keys = sorted({key(r) for r in rows})
    original = {(r["source"], r["drawing"]) for r in read(DEST.parent / "phase3.csv")}
    rng = np.random.default_rng(3501)
    sample = rng.integers(0, len(keys), (10000, len(keys)))
    for cap in (8, 12):
        rates = {}
        print("calls capped at", cap)
        for method in POLICIES:
            group = [r for r in rows if r["policy"] == method and int(r["cap"]) == cap]
            rates[method] = np.array(
                [fixed([r for r in group if key(r) == d]) for d in keys]
            ) / (6 if cap == 8 else 4)
            print(
                method,
                "fixed",
                fixed(group),
                "exact",
                total(group, "exact"),
                "harm",
                total(group, "harm"),
                "contacts",
                total(group, "contacts"),
                "calls",
                total(group, "calls"),
                "tokens",
                total(group, "tokens"),
                "seconds/case",
                round(np.mean([float(r["seconds"]) for r in group]), 3),
            )
            print(
                "extension",
                fixed([r for r in group if key(r) not in original]),
                "by task (fixed, exact)",
                {
                    m: (fixed(t), total(t, "exact"))
                    for m in ("clean", "aligned", "crossing", "mixed4")
                    if (t := [r for r in group if r["mode"] == m])
                },
            )
        for method in POLICIES[:-1]:
            gain = rates["adaptive"] - rates[method]
            print(
                "adaptive minus",
                method,
                "pp and paired 95% interval",
                np.round(
                    100
                    * np.r_[
                        gain.mean(),
                        np.percentile(gain[sample].mean(axis=1), [2.5, 97.5]),
                    ],
                    2,
                ),
            )
    contacts = read(DEST.parent / "phase35_contacts.csv")
    assert len(contacts) == 800
    for task in sorted({r["task"] for r in contacts}):
        group = [r for r in contacts if r["task"] == task]
        print(task, total(group, "supported"), len(group))


if __name__ == "__main__":
    if "--assemble" in sys.argv:
        assemble()
    summarize(read(DEST))
