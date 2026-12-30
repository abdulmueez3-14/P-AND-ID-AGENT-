"""Reinspect candidate centers at 16 sampling phases using local crops."""

import numpy as np

from samples55 import raster


def rescore(model, im, hits):
    ink = np.pad(raster(im), 132)
    patches = []
    locations = []
    for i, (s, label, x, y, *_) in enumerate(hits):
        if label != "crossing" or s > 0.77:
            continue
        for dy in range(4):
            for dx in range(4):
                a, b = x // 2 + dx + 4, y // 2 + dy + 4
                patches.append(ink[b : b + 256, a : a + 256])
                locations.append((i, dx, dy))
    results = {}
    for start in range(0, len(patches), 32):
        batch = np.stack(patches[start : start + 32])[:, None].astype(np.float32) / 255
        packed = (
            batch.reshape(-1, 2, 2, 256, 256)
            .transpose(0, 1, 3, 2, 4)
            .reshape(-1, 1, 512, 512)
        )
        out = (
            model.session.run(None, {"ink": packed})[0]
            .reshape(-1, 19, 2, 64, 2, 64)
            .transpose(0, 2, 4, 1, 3, 5)
            .reshape(-1, 19, 64, 64)
        )
        for pred, (i, dx, dy) in zip(out, locations[start : start + 32], strict=False):
            score = float(1 / (1 + np.exp(-pred[0, 30:34, 30:34].max())))
            results.setdefault(i, []).append(score)
    return {i: round(float(np.mean(v)), 5) for i, v in results.items()}
