"""Retrieval diagnostic only. Query known boxes without target class or node ID."""

import csv
import random
from pathlib import Path

from PIL import Image

from attachment import SYMBOLS
from experiment import load
from phase35_cases import all_drawings
from prepare import ROOT
from retrieval import Library
from verify_bench import degrade
from visual_index import context, crop, image_hash


def evaluate(lib, name):
    p = ROOT / name
    image = Image.open(p).convert("L")
    parent = p.parent.name + "/" + p.stem
    lib.check_target(parent, image)
    g = load(p.with_suffix(".graphml"), image.size)
    rng = random.Random(4002)
    nodes = sorted(n for n, d in g.nodes(data=True) if d["label"] in SYMBOLS)
    selected = rng.sample(nodes, min(12, len(nodes)))
    for condition in ("clean", "gaussian"):
        im = degrade(image, name, condition)
        pics = [crop(im, {**g.nodes[n], "label": "unknown"})[0] for n in selected]
        lib.prepare(pics)
        for i, (n, pic) in enumerate(zip(selected, pics, strict=True)):
            result = {
                "parent": parent,
                "condition": condition,
                "trial": i,
                "class": g.nodes[n]["label"],
            }
            for policy in ("E4", "E5"):
                hits = lib.search(
                    pic,
                    context(g, n) if policy == "E5" else {},
                    junction=False,
                    rerank=policy == "E5",
                )
                assert len(hits) == 5
                assert all(
                    h["hash"] != image_hash(pic) and h["parent"] != parent for h in hits
                )
                labels = [h["label"] for h in hits]
                result[policy + "_prediction"] = labels[0]
                result[policy + "_top1"] = int(labels[0] == result["class"])
                result[policy + "_top5"] = int(result["class"] in labels)
            yield result


if __name__ == "__main__":
    lib = Library()
    out = Path("runs/phase4")
    out.mkdir(exist_ok=True, parents=True)
    with (out / "symbols.csv").open("w", newline="", encoding="utf8") as f:
        writer = None
        for name, _ in all_drawings():
            for row in evaluate(lib, name):
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
            f.flush()
