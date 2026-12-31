"""Select threshold on Pahala without reading Ruttan outputs."""

import json
from collections import Counter
from pathlib import Path

from filter513 import fuse, probabilities
from geometry512 import refine, trace
from landmarks510 import POINTS
from phase511 import evaluate_windows, score
from prepare511 import enhance, sheet
from references512 import DEV

if __name__ == "__main__":
    stats = {cut: Counter() for cut in [0, 0.25, 0.5, 0.65, 0.75, 0.85]}
    for p in [*DEV, "Pahala/22"]:
        im = enhance(sheet(p))
        mask = probabilities(Path("runs/phase513") / p)
        hits = refine(
            im, json.loads((Path("runs/phase512") / p / "hits.json").read_text())
        )
        base = trace(im, hits)
        for cut, c in stats.items():
            g = fuse(base, im, mask, hits, cut) if cut else base
            if p in DEV:
                c.update(evaluate_windows(g, DEV[p]))
            else:
                z = score(g, POINTS[p])
                c.update(probe=z["found"], edges=z["linked"])
    for cut, c in stats.items():
        print(cut, c)
