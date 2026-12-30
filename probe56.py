"""Exercise repair gates on real development extractions without model decisions."""

import json
from pathlib import Path

from benchmark5 import assess
from dev56 import inputs
from focus import ContextLibrary
from graph56 import graph
from lines55 import infer, junctions, mask_symbols
from verify56 import DirectionRun


def phase55(im, hits):
    return mask_symbols(infer(im, junctions(hits)), hits)


if __name__ == "__main__":
    lib = ContextLibrary()
    for parent, im, gold, hits in inputs():
        old = json.loads((Path("runs/dev55") / (parent + ".json")).read_text())
        for label, g in (
            ("previous", phase55(im, old)),
            ("expanded", graph(im, hits, 0.50, 0.25, 0.1)),
        ):
            final, r = DirectionRun(
                im,
                g,
                Path("runs/check56") / parent / label,
                None,
                12,
                library=lib,
                parent=parent,
                rerank=True,
                hits=hits,
            ).execute(False)
            stats = assess(gold, g, final, "junctions")
            print(
                parent,
                label,
                stats["restored"],
                stats["removed"],
                stats["harm"],
                flush=True,
            )
