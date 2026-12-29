"""Recheck the exact earlier 96 crossing deletions separately from stress.py."""

import csv
from pathlib import Path

from PIL import Image

from experiment import corrupt, elements, load
from prepare import ROOT
from robust import repair_many
from stress import OUT, measure


def replay():
    with Path("results/phase15.csv").open(encoding="utf8") as stream:
        rows = [
            r
            for r in csv.DictReader(stream)
            if r["mode"] == "missing-any" and r["kind"].startswith("crossing/crossing/")
        ]
    assert len(rows) == 96
    last = None
    for row in rows:
        base = ROOT / "PID2Graph/Complete" / row["source"] / row["drawing"]
        if base != last:
            image = Image.open(
                base.with_suffix(".jpg" if "Synthetic" in row["source"] else ".png")
            ).convert("L")
            g = load(base.with_suffix(".graphml"), image.size)
            last = base
        initial = corrupt(g, "missing-any", int(row["seed"]))
        ref = elements(g)[1]
        before = elements(initial)[1]
        u, v, _label = next(iter(ref - before))
        assert g.nodes[u]["label"] == g.nodes[v]["label"] == "crossing"
        result = {
            k: row[k] for k in ("source", "drawing", "seed", "kind", "plus_recovered")
        }
        for cap in (8, 24):
            out, _events = repair_many(image, initial, cap)
            m = measure(ref, before, elements(out)[1])
            result[f"exact_{cap}"] = m["exact"]
            result[f"harm_{cap}"] = m["harm"]
        yield result


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    rows = list(replay())
    with (OUT / "replay.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for key in ("plus_recovered", "exact_8", "exact_24", "harm_8", "harm_24"):
        print(key, sum(int(row[key]) for row in rows))
