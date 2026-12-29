"""Tiled heatmap inference. No annotation or graph inputs."""

import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

from prepare import ROOT, split
from samples55 import CLASSES, WORK, development, raster


class Detector:
    def __init__(self):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 6
        self.session = ort.InferenceSession(
            str(WORK / "detector.onnx"),
            opts,
            providers=["DmlExecutionProvider", "CPUExecutionProvider"],
        )

    def predict(self, image):
        ink = raster(image)
        h, w = ink.shape
        padded = np.pad(ink, ((64, 512), (64, 512)))
        tiles = [(x, y) for y in range(0, h, 384) for x in range(0, w, 384)]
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
                for k, i, j in zip(*np.where(region[:7] > -2.94), strict=True):
                    a, b, l, r = region[7:, i, j]
                    u = round(2 * x + 8 * (j + 0.5 + float(a)))
                    v = round(2 * y + 8 * (i + 0.5 + float(b)))
                    if 4 <= u < image.width - 4 and 4 <= v < image.height - 4:
                        found.append(
                            (
                                float(1 / (1 + np.exp(-region[k, i, j]))),
                                CLASSES[k],
                                u,
                                v,
                                float(64 * np.exp(l.clip(-3, 2))),
                                float(64 * np.exp(r.clip(-3, 2))),
                            )
                        )
        kept = []
        for hit in sorted(found, reverse=True):
            _, label, x, y, w, h = hit
            if not any(
                (x - u) ** 2 + (y - v) ** 2 < max(12, min(w, h) * 0.35) ** 2
                and ((label == "crossing") == (other == "crossing"))
                for _, other, u, v, _, _ in kept
            ):
                kept.append(hit)
        return kept


def predict_all(names, folder, partition):
    det = Detector()
    for name in names:
        p = ROOT / name
        key = p.parent.name + "/" + p.stem
        assert split(key) == partition
        path = folder / (key + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(p).convert("L")
        hits = det.predict(im)
        path.write_text(json.dumps(hits))
        print(key, len(hits), flush=True)


if __name__ == "__main__":
    predict_all(development(), Path("runs/dev55"), "validation")
