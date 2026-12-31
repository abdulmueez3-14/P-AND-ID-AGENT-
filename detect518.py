"""CUDA endpoint-centric learned symbol and equipment detection, no review labels."""

import json
from pathlib import Path

import cv2
import numpy as np
import torch

from io518 import BASE, CACHE, WORK, digest, rows
from train56 import model

WEIGHTS = Path("data/detector56/weights.pt")
NAMES = ("crossing", "valve", "general", "instrumentation", "arrow", "tank", "pump")


def crop(im, pt, r):
    x, y = pt
    h, w = im.shape
    patch = im[max(0, y - r) : y + r, max(0, x - r) : x + r]
    patch = cv2.copyMakeBorder(
        patch,
        max(0, r - y),
        max(0, y + r - h),
        max(0, r - x),
        max(0, x + r - w),
        cv2.BORDER_CONSTANT,
        value=255,
    )
    return cv2.resize(255 - patch, (192, 192), interpolation=cv2.INTER_AREA)


@torch.inference_mode()
def infer(net, im, pts):
    res = {}
    for start in range(0, len(pts), 48):
        group = pts[start : start + 48]
        batch = np.stack([crop(im, p, r) for p in group for r in (96, 192)])
        t = torch.from_numpy(batch).cuda().float()[:, None] / 255
        out = net((t * 1.6).clamp(max=1)).float()
        score = out[:, :7].sigmoid()
        peaks = score.eq(torch.nn.functional.max_pool2d(score, 3, 1, 1))
        # Best peak per class and scale, away from the padding boundary.
        peak = (score * peaks)[:, :, 6:-6, 6:-6].flatten(2)
        conf, idx = peak.max(2)
        x = idx % 36 + 6
        y = idx // 36 + 6
        params = out.permute(0, 2, 3, 1)[
            torch.arange(len(batch), device="cuda")[:, None], y, x, 7:11
        ]
        coords = (torch.stack([x, y], -1) + 0.5 + params[:, :, :2]) * 4 - 96
        size = params[:, :, 2:].clamp(-4, 4).exp() * 32
        pred = torch.cat([conf[:, :, None], coords, size], -1).cpu().numpy()
        for i, p in enumerate(group):
            boxes = pred[2 * i : 2 * i + 2].copy()
            boxes[1, :, 1:] *= 2
            res[p] = boxes
    return res


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    net = model()
    net.load_state_dict(torch.load(WEIGHTS, map_location="cpu", weights_only=True))
    net.cuda().eval()
    cv2.setNumThreads(1)
    print(torch.cuda.get_device_name(), digest(WEIGHTS.read_bytes()), flush=True)
    count = 0
    for i, r in enumerate(rows(BASE / "queue.csv")):
        key = r["sheet"]
        f = WORK / key
        blob = (f / "proposals.json").read_bytes()
        raw = (f / "image.png").read_bytes()
        if digest(blob) != r["batch"] or digest(raw) != r["raster"]:
            raise ValueError(key)
        edges = json.loads(blob)
        pts = sorted({tuple(pt) for e in edges for pt in e["points"]})
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
        pred = infer(net, im, pts)
        boxes = np.array(
            [[pred[tuple(pt)] for pt in e["points"]] for e in edges], dtype="f"
        ).reshape(-1, 2, 2, 7, 5)
        np.savez(
            CACHE / (key + ".npz"), boxes=boxes, batch=r["batch"], raster=r["raster"]
        )
        count += len(pts)
        if i % 50 == 0:
            print(i, count, flush=True)
    print("endpoints", count, "peak_bytes", torch.cuda.max_memory_allocated())


if __name__ == "__main__":
    main()
