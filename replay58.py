"""Secondary replay on previously seen 5.7 drawings, junction stage only."""

import csv
import json
from pathlib import Path

from PIL import Image

from bench57 import roster
from dev57 import assess
from experiment import load
from fresh57 import OUT, ROOT
from graph56 import graph
from repair57 import lift as old
from repair58 import lift as new


def rows():
    for row in roster():
        parent = row["parent"]
        hits, raw, _ = json.loads((OUT / parent / "scan.json").read_text())
        scores = {int(k): v for k, v in raw.items()}
        im = Image.open(ROOT / row["image"]).convert("L")
        g = graph(im, hits, 0.5, 0.25, 0.1)
        gold = load(ROOT / row["graph"], im.size)
        for arm, update in [("previous", old), ("revised", new)]:
            result, events = update(g, im, hits, scores)
            yield {
                "parent": parent,
                "stage": arm,
                "inspections": len(events),
                **assess(gold, g, result),
            }


if __name__ == "__main__":
    records = list(rows())
    with Path("runs/retrospective58.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    for stage in ("previous", "revised"):
        print(
            stage,
            {
                k: sum(r[k] for r in records if r["stage"] == stage)
                for k in ("missing", "node_gain", "restored", "node_harm", "harm")
            },
        )
