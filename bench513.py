"""Frozen paired extraction scores and a small mask check."""

import json
from pathlib import Path

import cv2
import networkx as nx
import numpy as np

from benchmark5 import record
from filter513 import fuse, probabilities
from phase511 import evaluate_windows
from prepare511 import TEST, enhance, sheet
from references513 import ALL, EXPANDED, EXTRA

ROOT = Path("runs/phase513")
# Origin, half-size rectangle, manually read centerlines. Empty list = negative control.
BANDS = {
    "RuttanVerified/50": [
        (
            2110,
            0,
            (14, 40, 315, 132),
            [(130, 132, 130, 62), (130, 62, 293, 62), (293, 62, 293, 132)],
        ),
        (2800, 0, (322, 50, 609, 229), []),
    ],
    "RuttanVerified/51": [
        (220, 930, (235, 128, 842, 349), [(235, k, 842, k) for k in (159, 225, 291)]),
        (
            2680,
            670,
            (303, 74, 451, 161),
            [
                (343, 74, 343, 111),
                (343, 111, 432, 111),
                (432, 74, 432, 111),
                (387, 111, 387, 150),
                (387, 150, 451, 150),
            ],
        ),
    ],
}


def pixels(mask, spec):
    x, y, (a, b, c, d), lines = spec
    crop = (
        cv2.resize(
            mask[y + 2 * b : y + 2 * d, x + 2 * a : x + 2 * c],
            (c - a, d - b),
            interpolation=cv2.INTER_AREA,
        )
        >= 128
    )
    truth = np.zeros(crop.shape, np.uint8)
    for u, v, s, t in lines:
        cv2.line(truth, (u - a, v - b), (s - a, t - b), 1, 3)
    return {
        "pixels": crop.size,
        "positive": int(truth.sum()),
        "predicted": int(crop.sum()),
        "matched": int((crop & truth.astype(bool)).sum()),
    }


def main():
    for name in ("scores", "pixels"):
        (ROOT / (name + ".csv")).unlink(missing_ok=True)
    for parent in sorted(TEST):
        src = Path("runs/phase512") / parent
        folder = ROOT / parent
        im = enhance(sheet(parent))
        base = nx.read_graphml(src / "initial.graphml", force_multigraph=True)
        hits, _ = json.loads((src / "scan.json").read_text())
        mask = probabilities(folder)
        final = fuse(base, im, mask, hits, 0.5)
        nx.write_graphml(final, folder / "segment.graphml")
        for i, spec in enumerate(BANDS[parent]):
            record(
                ROOT / "pixels.csv",
                {"parent": parent, "region": i, **pixels(mask, spec)},
            )
        for arm, g in [("phase512", base), ("phase513", final)]:
            for group, refs in [
                ("previous", ALL),
                ("additional", EXTRA),
                ("combined", EXPANDED),
            ]:
                row = {
                    "parent": parent,
                    "arm": arm,
                    "group": group,
                    **evaluate_windows(g, refs[parent]),
                }
                record(ROOT / "scores.csv", row)
                if group == "combined":
                    print(row)


if __name__ == "__main__":
    main()
