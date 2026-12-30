"""Train a convolutional center and box detector on a CUDA GPU. Export to ONNX."""

import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

WORK = Path("data/detector56")
SEED = 5601
STEPS = 4800
BATCH = 16


def model():
    layers = []
    c = 1
    for out, stride, dilation in [
        (16, 2, 1),
        (24, 1, 1),
        (32, 2, 1),
        (48, 1, 1),
        (48, 1, 2),
        (64, 1, 3),
        (64, 1, 2),
        (64, 1, 1),
        (48, 1, 1),
    ]:
        layers.extend(
            [
                nn.Conv2d(
                    c, out, 3, stride, padding=dilation, dilation=dilation, bias=False
                ),
                nn.BatchNorm2d(out),
                nn.SiLU(),
            ]
        )
        c = out
    head = nn.Conv2d(c, 19, 1)
    with torch.no_grad():
        head.bias[:7].fill_(-4)
    return nn.Sequential(*layers, head)


def load():
    files = sorted(WORK.glob("train*.npz"))
    assert len(files) == 112
    images = torch.zeros((112, 2304, 3584), device="cuda", dtype=torch.uint8)
    targets = torch.zeros((112, 576, 896, 19), device="cuda", dtype=torch.float16)
    anchors = []
    parents = []
    for i, f in enumerate(files):
        with np.load(f) as d:
            parents.append(str(d["parent"]))
            im = d["ink"]
            images[i, : im.shape[0], : im.shape[1]] = torch.from_numpy(im)
            t = np.zeros((576, 896, 19), np.float16)
            for (k, x, y, w, h), arms in zip(
                d["labels"], np.load(WORK / f"arms{i:03}.npy"), strict=True
            ):
                a, b = int(x // 8), int(y // 8)
                t[b, a, int(k)] = 1
                t[b, a, 11:] = arms
                t[b, a, 7:11] = [
                    x / 8 - a - 0.5,
                    y / 8 - b - 0.5,
                    np.log(max(1, w) / 64),
                    np.log(max(1, h) / 64),
                ]
                anchors.append((i, b, a))
            targets[i] = torch.from_numpy(t)
    assert len(set(parents)) == 112
    return images, targets, torch.tensor(anchors, device="cuda"), parents


def batch(images, targets, anchors):
    i, b, a = anchors[torch.randint(len(anchors), (BATCH,), device="cuda")].T
    y = (b - torch.randint(8, 56, (BATCH,), device="cuda")).clamp(0, 512)
    x = (a - torch.randint(8, 56, (BATCH,), device="cuda")).clamp(0, 832)

    # Include drawing margins and annotation tables as hard background examples.
    x[:3] = torch.randint(833, (3,), device="cuda")
    y[:3] = torch.randint(513, (3,), device="cuda")

    def crops(arr, scale):
        r = torch.arange(64 * scale, device="cuda")
        return arr[
            i[:, None, None],
            y[:, None, None] * scale + r[None, :, None],
            x[:, None, None] * scale + r[None, None, :],
        ]

    ink = crops(images, 4).float()[:, None] / 255
    ink = (
        ink * (0.82 + 0.36 * torch.rand((BATCH, 1, 1, 1), device="cuda"))
        + torch.randn_like(ink) * 0.025
    ).clamp(0, 1)
    return ink, crops(targets, 1).permute(0, 3, 1, 2).float()


def train():
    torch.manual_seed(SEED)
    torch.set_num_threads(4)
    net = model().cuda().to(memory_format=torch.channels_last)
    images, targets, anchors, parents = load()
    opt = torch.optim.AdamW(net.parameters(), lr=0.002, fused=True)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        opt, 0.002, total_steps=STEPS, pct_start=0.08
    )
    metrics = {
        "parents": parents,
        "seed": SEED,
        "gpu": torch.cuda.get_device_name(),
        "torch": str(torch.__version__),
        "objects": len(anchors),
        "steps": STEPS,
        "batch": BATCH,
        "loss": [],
    }
    print(metrics, flush=True)
    start = time.perf_counter()
    for step in range(1, STEPS + 1):
        ink, t = batch(images, targets, anchors)
        opt.zero_grad(set_to_none=True)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            pred = net(ink).float()
        logits = pred[:, :7]
        label = t[:, :7]
        n = label.sum().clamp(min=1)
        loss = (
            F.binary_cross_entropy_with_logits(logits, label, reduction="none")
            * (logits.sigmoid() - label).square()
        ).sum() / n
        reg = F.smooth_l1_loss(pred[:, 7:11], t[:, 7:11], reduction="none", beta=0.2)
        loss = loss + (reg * label.amax(dim=1, keepdim=True)).sum() / n
        arm_loss = F.binary_cross_entropy_with_logits(
            pred[:, 11:], t[:, 11:], reduction="none"
        )
        loss = loss + 0.2 * (arm_loss * label[:, 0:1]).sum() / n
        loss.backward()
        opt.step()
        schedule.step()
        if step % 100 == 0 or step == 1:
            value = float(loss.detach())
            assert np.isfinite(value)
            metrics["loss"].append([step, value])
            print(step, value, time.perf_counter() - start, flush=True)
            if step % 600 == 0:
                torch.save(net.state_dict(), WORK / "weights.pt")
    metrics["seconds"] = time.perf_counter() - start
    metrics["peak_bytes"] = torch.cuda.max_memory_allocated()
    (WORK / "training.json").write_text(json.dumps(metrics, indent=2))
    export(net)


def export(net):
    net = net.cpu().eval()
    torch.onnx.export(
        net,
        torch.zeros(1, 1, 512, 512),
        WORK / "detector.onnx",
        input_names=["ink"],
        output_names=["out"],
        opset_version=17,
        dynamo=False,
        dynamic_axes={"ink": {0: "batch"}, "out": {0: "batch"}},
    )


if __name__ == "__main__":
    train()
