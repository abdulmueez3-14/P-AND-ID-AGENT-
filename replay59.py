"""Secondary junction-stage comparisons only, grouped by historical cohort."""

import csv
import json
from pathlib import Path

from PIL import Image

from bench57 import roster
from dev57 import assess
from dev58 import inputs
from experiment import elements, load
from fresh57 import ROOT
from fresh57 import selected_rows as roster57
from fresh58 import selected_rows as roster58
from graph56 import graph
from repair59 import apply, policies


def history(phase, selection):
    root = Path("runs") / phase
    for row in roster(root, selection):
        parent = row["parent"]
        hits, raw, _ = json.loads((root / parent / "scan.json").read_text())
        im = Image.open(ROOT / row["image"]).convert("L")
        yield (
            parent,
            im,
            graph(im, hits, 0.5, 0.25, 0.1),
            hits,
            {int(k): v for k, v in raw.items()},
            load(ROOT / row["graph"], im.size),
        )


def replay():
    for group, source in [
        ("validation", inputs()),
        ("phase57", history("phase57", roster57)),
        ("phase58", history("phase58", roster58)),
    ]:
        for parent, im, g, hits, scores, gold in source:
            for arm, update in policies.items():
                final, checks = update(g, im, hits, scores)
                state = g
                first = g
                unsafe = 0
                for j, event in enumerate(checks):
                    if event["patch"]:
                        state = apply(state, event["patch"])
                        stats = assess(gold, g, state)
                        unsafe += int(stats["harm"] + stats["node_harm"] > 0)
                    if j == 0:
                        first = state
                assert elements(state) == elements(final)
                for limit, result in [(1, first), (4, final)]:
                    stats = assess(gold, g, result)
                    yield {
                        "group": group,
                        "parent": parent,
                        "arm": arm,
                        "limit": limit,
                        "checks": min(limit, len(checks)),
                        "unsafe_prefixes": unsafe
                        if limit == 4
                        else int(stats["harm"] + stats["node_harm"] > 0),
                        **stats,
                    }


if __name__ == "__main__":
    with Path("runs/replay59.csv").open("w", newline="") as f:
        for i, r in enumerate(replay()):
            if i == 0:
                writer = csv.DictWriter(f, fieldnames=list(r))
                writer.writeheader()
            writer.writerow(r)
            f.flush()
