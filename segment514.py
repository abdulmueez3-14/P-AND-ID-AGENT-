"""Compact two-level U-Net, trained only on fourteen hand-marked real patches."""

import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

WORK = Path("data/segment514")


def block(a, b):
    return nn.Sequential(
        nn.Conv2d(a, b, 3, padding=1),
        nn.BatchNorm2d(b),
        nn.SiLU(),
        nn.Conv2d(b, b, 3, padding=1),
        nn.BatchNorm2d(b),
        nn.SiLU(),
    )


class UNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.first = block(1, 12)
        self.second = block(12, 24)
        self.bottom = block(24, 48)
        self.up = block(72, 24)
        self.last = nn.Sequential(block(36, 12), nn.Conv2d(12, 1, 1))

    def forward(self, x):
        a = self.first(x)
        b = self.second(F.max_pool2d(a, 2))
        c = self.bottom(F.max_pool2d(b, 2))
        d = self.up(torch.cat([b, F.interpolate(c, scale_factor=2)], 1))
        return self.last(torch.cat([a, F.interpolate(d, scale_factor=2)], 1))


def train():
    torch.manual_seed(514)
    model = UNet().cuda()
    data = torch.tensor(np.load(WORK / "training.npy"), device="cuda").float() / 255
    opt = torch.optim.AdamW(model.parameters(), lr=0.002)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, 800)
    stats = {
        "gpu": torch.cuda.get_device_name(),
        "seed": 514,
        "loss": [],
        "parameters": sum(p.numel() for p in model.parameters()),
    }
    print(stats, flush=True)
    start = time.perf_counter()
    for i in range(800):
        grid = F.affine_grid(
            torch.eye(2, 3, device="cuda").expand(12, -1, -1),
            (12, 2, 128, 128),
            align_corners=False,
        )
        size = torch.empty(12, 1, 1, 1, device="cuda").uniform_(90, 220)
        scale = size / torch.tensor([400, 240], device="cuda")
        grid = grid * scale + (1 - scale) * torch.empty(
            12, 1, 1, 2, device="cuda"
        ).uniform_(-1, 1)
        a = F.grid_sample(
            data[torch.randint(len(data), (12,), device="cuda")],
            grid,
            align_corners=False,
        )
        a = torch.rot90(a, i % 4, (2, 3))
        if i % 8 < 4:
            a = a.flip(3)
        ink = a[:, :1]
        if i % 3 == 0:
            ink = F.max_pool2d(ink, 3, 1, 1)
        ink = (ink * torch.empty(12, 1, 1, 1, device="cuda").uniform_(0.35, 2.4)).clamp(
            0, 1
        )
        target = a[:, 1:]
        pred = model(ink)
        prob = pred.sigmoid()
        loss = (
            F.binary_cross_entropy_with_logits(
                pred, target, pos_weight=pred.new_tensor(4.0)
            )
            + 1
            - (2 * (prob * target).sum() + 1) / (prob.sum() + target.sum() + 1)
        )
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        if (i + 1) % 100 == 0:
            stats["loss"].append([i + 1, loss.item()])
            print(stats["loss"][-1], flush=True)
    stats.update(
        seconds=time.perf_counter() - start,
        peak_bytes=torch.cuda.max_memory_allocated(),
    )
    torch.save(model.state_dict(), WORK / "segment.pt")
    (WORK / "training.json").write_text(json.dumps(stats, indent=2))


if __name__ == "__main__":
    train()
