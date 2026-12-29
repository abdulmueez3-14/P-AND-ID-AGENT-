"""Class-aware one-to-one localization scoring on independent parent drawings."""

import json
from collections import Counter
from pathlib import Path

from PIL import Image

from samples55 import CLASSES, ROOT, development, label_array, load


def matches(hits, targets):
    remaining = set(range(len(targets)))
    for score, label, x, y, w, h in hits:
        options = []
        for i in remaining:
            k, u, v, a, b = targets[i]
            if label != CLASSES[int(k)]:
                continue
            if label == "crossing":
                quality = 1 - ((u - x) ** 2 + (v - y) ** 2) / 128
            else:
                width = max(0, min(x + w / 2, u + a / 2) - max(x - w / 2, u - a / 2))
                height = max(0, min(y + h / 2, v + b / 2) - max(y - h / 2, v - b / 2))
                quality = width * height / (a * b + w * h - width * height)
            if quality >= 0.5:
                options.append((quality, i))
        if options:
            remaining.remove(max(options)[1])
        yield score, label, int(bool(options))


def calibrate():
    counts = Counter()
    for name in development():
        p = ROOT / name
        with Image.open(p) as im:
            truth = label_array(load(p.with_suffix(".graphml"), im.size))
        hits = json.loads(
            (Path("runs/dev55") / p.parent.name / (p.stem + ".json")).read_text()
        )
        for k, *_ in truth:
            counts["crossing" if k == 0 else "symbols"] += 1
        for score, label, tp in matches(hits, truth):
            target = "crossing" if label == "crossing" else "symbols"
            for t in range(1, 20):
                if score >= t / 20:
                    counts[target, t, "n"] += 1
                    counts[target, t, "tp"] += tp
    for target in ("crossing", "symbols"):
        print(target, counts[target])
        for t in range(1, 20):
            n = counts[target, t, "n"]
            tp = counts[target, t, "tp"]
            print(
                t / 20,
                n,
                tp,
                round(tp / max(n, 1), 3),
                round(2 * tp / (n + counts[target]), 3),
            )


if __name__ == "__main__":
    calibrate()
