"""Pahala-only development."""

import json
from pathlib import Path

from filter513 import probabilities
from fusion514 import OUT, build, extract
from landmarks510 import POINTS
from phase511 import evaluate_windows, score
from prepare511 import enhance, sheet
from references512 import DEV

if __name__ == "__main__":
    for p in [*DEV, "Pahala/22"]:
        im = enhance(sheet(p))
        raw = json.loads((Path("runs/phase512") / p / "hits.json").read_text())
        lines = extract(p, (im.height, im.width))
        for prob in [None, probabilities(OUT / p)]:
            hits, g = build(im, raw, lines, prob)
            print(
                p,
                len(lines),
                len(g),
                evaluate_windows(g, DEV[p]) if p in DEV else score(g, POINTS[p]),
                flush=True,
            )
