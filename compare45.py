"""Paired mixed repairs and intact graph controls at twelve tool calls."""

import csv
import hashlib
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from compare import audit
from compare4 import PREVIOUS, ROOT, all_drawings
from experiment import elements, load
from focus import ContextLibrary, FocusRun, RobustRun
from hybrid import StrategyPlanner
from journal import restore
from prepare import split
from rag import RetrievalRun
from stress import measure

OUT = Path("runs/phase45")


def damage(image, name):
    rng = np.random.default_rng(
        int.from_bytes(hashlib.sha256(("hard45" + name).encode()).digest()[:8], "big")
    )
    a = cv2.GaussianBlur(np.asarray(image), (7, 7), 1.15)
    for i in range(0, len(a), 256):
        tile = a[i : i + 256]
        tile[:] = np.clip(
            tile.astype(np.float32)
            + rng.standard_normal(tile.shape, dtype=np.float32) * 34,
            0,
            255,
        )
        drop = rng.integers(0, 200, tile.shape, dtype=np.uint8)
        tile[drop == 0] = 0
        tile[drop == 1] = 255
    return Image.fromarray(a)


def inputs(name, group):
    p = ROOT / name
    parent = p.parent.name + "/" + p.stem
    assert split(parent) == "validation"
    im = Image.open(p).convert("L")
    base = PREVIOUS / "baseline" if group == "extension" else Path("runs/phase3")
    return (
        parent,
        im,
        base / parent,
        elements(load(p.with_suffix(".graphml"), im.size))[1],
    )


def run(policy):
    assert policy in ("E4", "FocusVisual", "FocusGraph", "MedianGraph")
    lib = ContextLibrary()
    planner = StrategyPlanner()
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / (policy + ".csv")).open("w", newline="", encoding="utf8") as f:
        writer = None
        for name, group in all_drawings():
            parent, im, base, ref = inputs(name, group)
            lib.check_target(parent, im)
            for condition in ("original", "hard"):
                if condition == "original" and policy == "E4":
                    continue
                image = im if condition == "original" else damage(im, name)
                for mode in ("mixed4", "clean"):
                    if mode == "clean" and policy == "FocusVisual":
                        continue
                    g = load(base / mode / "initial.graphml", image.size)
                    folder = OUT / policy / parent / condition / mode
                    cls = {"E4": RetrievalRun, "MedianGraph": RobustRun}.get(
                        policy, FocusRun
                    )
                    final, r = cls(
                        image,
                        g,
                        folder,
                        planner,
                        12,
                        library=lib,
                        parent=parent,
                        rerank=policy in ("FocusGraph", "MedianGraph"),
                    ).execute(False)
                    audit(g, final, r)
                    assert elements(restore(g, r, r["version"])) == elements(final)
                    assert r["stop"] in ("budget", "insufficient budget", "queue empty")
                    tools = [e for e in r["events"] if "tool" in e]
                    assert all(e["status"] == "ok" for e in tools)
                    searches = [
                        e["result"] for e in tools if e["tool"] == "visual_search"
                    ]
                    row = dict(
                        parent=parent,
                        condition=condition,
                        mode=mode,
                        policy=policy,
                        calls=r["calls"],
                        tokens=sum(
                            e.get("prompt_tokens", 0) + e.get("output_tokens", 0)
                            for e in r["events"]
                        ),
                        seconds=round(r["elapsed"], 4),
                        searches=len(searches),
                        screened=sum(len(s.get("screen", [])) for s in searches),
                        pairs=sum(len(s["pairs"]) for s in searches),
                        **measure(ref, elements(g)[1], elements(final)[1]),
                    )
                    if writer is None:
                        writer = csv.DictWriter(f, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()
            print(parent, flush=True)


if __name__ == "__main__":
    run(sys.argv[1])
