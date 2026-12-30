"""Junction center, symbol and incident-ray inference with a raster frame check."""

import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

from samples55 import CLASSES, development, raster
from samples56 import ROOT, WORK


def frame(ink):
    h, w = ink.shape
    vertical = np.where((ink > 80).mean(axis=0) > 0.79)[0]
    horizontal = np.where((ink > 80).mean(axis=1) > 0.72)[0]
    left = vertical[vertical < 0.15 * w]
    right = vertical[vertical > 0.9 * w]
    divider = vertical[(vertical > 0.68 * w) & (vertical < 0.89 * w)]
    top = horizontal[horizontal < 0.15 * h]
    bottom = horizontal[horizontal > 0.85 * h]
    if all(len(a) for a in (left, right, divider, top, bottom)):
        return (
            2 * int(left.max()) + 12,
            2 * int(top.max()) + 12,
            2 * int(divider.min()) - 12,
            2 * int(bottom.min()) - 12,
        )
    return 0, 0, 2 * w, 2 * h


class Detector:
    def __init__(self):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 5
        self.session = ort.InferenceSession(
            str(WORK / "detector.onnx"),
            opts,
            providers=["DmlExecutionProvider", "CPUExecutionProvider"],
        )

    def predict(self, im):
        ink = raster(im)
        left, top, right, bottom = frame(ink)
        h, w = ink.shape
        padded = np.pad(ink, ((64, 512), (64, 512)))
        tiles = [
            (x, y)
            for off in (0, 2)
            for y in range(off, h, 384)
            for x in range(off, w, 384)
        ]
        found = []
        for start in range(0, len(tiles), 4):
            group = tiles[start : start + 4]
            batch = (
                np.stack([padded[y : y + 512, x : x + 512] for x, y in group])[
                    :, None
                ].astype(np.float32)
                / 255
            )
            for (x, y), out in zip(
                group, self.session.run(None, {"ink": batch})[0], strict=True
            ):
                region = out[:, 16:112, 16:112]
                for k, i, j in zip(*np.where(region[:7] > -2.2), strict=True):
                    a, b, l, r = region[7:11, i, j]
                    u = round(2 * x + 8 * (j + 0.5 + float(a)))
                    v = round(2 * y + 8 * (i + 0.5 + float(b)))
                    if max(4, left) <= u < min(im.width - 4, right) and max(
                        4, top
                    ) <= v < min(im.height - 4, bottom):
                        arms = (
                            1 / (1 + np.exp(-region[11:, i, j].clip(-40, 40)))
                        ).tolist()
                        found.append(
                            (
                                float(1 / (1 + np.exp(-region[k, i, j]))),
                                CLASSES[k],
                                u,
                                v,
                                float(64 * np.exp(l.clip(-3, 2))),
                                float(64 * np.exp(r.clip(-3, 2))),
                                arms,
                                x % 4,
                            )
                        )
        groups = []
        for hit in sorted(found, reverse=True):
            _, label, x, y, w, h, _, _ = hit
            for group in groups:
                _, other, u, v, *_ = group[0]
                if (x - u) ** 2 + (y - v) ** 2 < max(12, min(w, h) * 0.35) ** 2 and (
                    (label == "crossing") == (other == "crossing")
                ):
                    if len(group) == 1 and group[0][-1] != hit[-1]:
                        group.append(hit)
                    break
            else:
                groups.append([hit])
        results = []
        for group in groups:
            s, label, x, y, w, h, arms, _ = group[0]
            if len(group) == 2:
                t, _, a, b, _, _, other, _ = group[1]
                s = 0.6 * s + 0.4 * t
                x, y = round((x + a) / 2), round((y + b) / 2)
                arms = ((np.array(arms) + other) * 0.5).tolist()
            else:
                s *= 0.70
            results.append([s, label, x, y, w, h, arms])
        return sorted(results, reverse=True)


if __name__ == "__main__":
    model = Detector()
    for n in development():
        p = ROOT / n
        target = Path("runs/dev56") / p.parent.name / (p.stem + ".json")
        target.parent.mkdir(exist_ok=True, parents=True)
        hits = model.predict(Image.open(p).convert("L"))
        target.write_text(json.dumps(hits))
        print(n, len(hits), flush=True)
