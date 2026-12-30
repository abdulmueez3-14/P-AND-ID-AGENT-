import json
from pathlib import Path

from PIL import Image

from cohort import cohort
from dev57 import assess
from experiment import load
from graph56 import graph
from prepare import ROOT, split
from repair58 import apply, inspect, options


def inputs():
    for name in cohort(26):
        path = ROOT / name
        parent = path.parent.name + "/" + path.stem
        assert split(parent) == "validation"
        hits, raw, _ = json.loads(
            (Path("runs/dev57") / parent / "scan.json").read_text()
        )
        im = Image.open(path).convert("L")
        g = graph(im, hits, 0.5, 0.25, 0.1)
        yield (
            parent,
            im,
            g,
            hits,
            {int(k): v for k, v in raw.items()},
            load(path.with_suffix(".graphml"), im.size),
        )


if __name__ == "__main__":
    for parent, im, g, hits, scores, gold in inputs():
        for i, h, v, active in options(g, im, hits, scores):
            patch = inspect(g, im, hits, i, h)
            if patch:
                stats = assess(gold, g, apply(g, patch))
                print(
                    parent.split("/")[-1],
                    i,
                    round(h[0], 2),
                    round(scores[i], 2),
                    "".join(str(int(x > 0.9)) for x in h[-1]),
                    "".join(str(round(x * 9)) for x in v),
                    stats["restored"],
                    stats["harm"],
                    stats["node_harm"],
                    flush=True,
                )
