"""CUDA fine-tuning using local supervision and frozen-teacher regularization."""

import copy
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

import train56

WORK = Path("data/detector511")


def main():
    torch.manual_seed(511)
    batch = 24
    data = np.load(WORK / "virden.npz")
    assert all(p.startswith("Virden/") for p in data["parents"])
    imgs = torch.tensor(data["patches"], device="cuda").float() / 255
    coords = torch.tensor(data["offsets"], device="cuda").float()
    net = train56.model()
    net.load_state_dict(
        torch.load(
            Path("data/detector56/weights.pt"), map_location="cpu", weights_only=True
        )
    )
    net.cuda().eval()
    teacher = copy.deepcopy(net).requires_grad_(False)
    for layer in net[:15]:
        layer.requires_grad_(False)
    opt = torch.optim.AdamW(
        [p for p in net.parameters() if p.requires_grad], lr=0.00008
    )
    stats = {
        "gpu": torch.cuda.get_device_name(),
        "version": str(torch.__version__),
        "loss": [],
    }
    print(stats, flush=True)
    t = time.perf_counter()
    ids = torch.arange(batch, device="cuda")
    pixels = torch.arange(128, device="cuda")
    cells = torch.arange(32, device="cuda")
    for step in range(1, 301):
        k = torch.randint(len(imgs), (batch,), device="cuda")
        shift = torch.randint(0, 33, (batch, 2), device="cuda")
        a = imgs[
            k[:, None, None],
            (pixels[None, :, None] + shift[:, 1, None, None]),
            (pixels[None, None, :] + shift[:, 0, None, None]),
        ]
        xy = coords[k] - shift
        if step % 2:
            a = a.flip(2)
            xy[:, 0] = 128 - xy[:, 0]
        if step % 4 >= 2:
            a = a.flip(1)
            xy[:, 1] = 128 - xy[:, 1]
        if step % 8 >= 4:
            a = a.transpose(1, 2)
            xy = xy.flip(1)
        inp = (
            a[:, None] * torch.empty(batch, 1, 1, 1, device="cuda").uniform_(0.65, 1.2)
        ).clamp(0, 1)
        pred = net(inp)
        old = teacher(inp)
        ij = (xy / 4).long()
        x, y = ij.unbind(1)
        logits = pred[:, 0]
        labels = torch.zeros_like(logits)
        labels[ids, y, x] = 1
        dist = (cells[None, None, :] - x[:, None, None]).square() + (
            cells[None, :, None] - y[:, None, None]
        ).square()
        # Unmarked locations beyond three cells are unknown.
        focal = (
            F.binary_cross_entropy_with_logits(logits, labels, reduction="none")
            * (labels - logits.sigmoid()).square()
        )
        loc = F.smooth_l1_loss(pred[ids, 7:9, y, x], xy / 4 - ij - 0.5, beta=0.2)
        preserve = ((pred - old).square().mean(1) * (dist > 9)).mean()
        loss = (focal * (dist <= 9)).sum() / batch + 2 * loc + 0.15 * preserve
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 2)
        opt.step()
        if step in (1, 50, 100, 200, 300):
            stats["loss"].append([step, loss.item()])
            print(stats["loss"][-1], flush=True)
            torch.save(net.state_dict(), WORK / f"step{step}.pt")
    stats.update(
        seconds=time.perf_counter() - t, peak_bytes=torch.cuda.max_memory_allocated()
    )
    (WORK / "training.json").write_text(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
