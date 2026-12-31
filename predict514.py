"""Tiled CUDA inference with a context margin, no reference files."""

from pathlib import Path

import cv2
import numpy as np
import torch

from segment514 import WORK, UNet


def predict(model, im):
    h, w = im.shape
    ink = cv2.resize(255 - im, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    a = np.pad(ink, ((32, 288), (32, 288)))
    prob = np.zeros_like(a)
    tiles = [(y, x) for y in range(0, h // 2, 256) for x in range(0, w // 2, 256)]
    for start in range(0, len(tiles), 4):
        group = tiles[start : start + 4]
        batch = np.stack([a[y : y + 320, x : x + 320] for y, x in group])
        scores = []
        for gain in (1, 5):
            data = (torch.tensor(batch, device="cuda").float() * gain / 255).clamp(0, 1)
            scores.append(model(data[:, None]).sigmoid())
        mask = (torch.stack(scores).amax(0) * 255).byte().cpu().numpy()
        for (y, x), p in zip(group, mask, strict=True):
            prob[y : y + 256, x : x + 256] = p[0, 32:288, 32:288]
    return cv2.resize(prob[: h // 2, : w // 2], (w, h))


if __name__ == "__main__":
    model = UNet()
    model.load_state_dict(
        torch.load(WORK / "segment.pt", map_location="cpu", weights_only=True)
    )
    model.cuda().eval()
    with torch.inference_mode():
        for parent in [
            "Pahala/10",
            "Pahala/11",
            "Pahala/19",
            "Pahala/22",
            "RuttanVerified/50",
            "RuttanVerified/51",
        ]:
            out = Path("runs/phase514") / parent
            out.mkdir(exist_ok=True, parents=True)
            im = cv2.imread(f"runs/phase510/{parent}/sheet.png", 0)
            assert cv2.imwrite(str(out / "mask.png"), predict(model, im))
            print(parent, torch.cuda.max_memory_allocated(), flush=True)
