"""Ablate context and shape on matched symbol boxes, with target class hidden."""

import csv
import random

from PIL import Image

from attachment import SYMBOLS
from compare45 import OUT, ROOT, all_drawings, damage
from experiment import load
from focus import ContextLibrary
from retrieval import Library
from visual_index import context, crop


class Comparisons(ContextLibrary):
    mode = "E4"

    def combine(self, visual, geometry, graph):
        if self.mode == "E5":
            return Library.combine(self, visual, geometry, graph)
        if self.mode == "Shape":
            return 0.98 * visual + 0.02 * geometry
        return super().combine(visual, geometry, graph)


def queries(lib, name):
    p = ROOT / name
    parent = p.parent.name + "/" + p.stem
    image = Image.open(p).convert("L")
    lib.check_target(parent, image)
    g = load(p.with_suffix(".graphml"), image.size)
    nodes = sorted(n for n, d in g.nodes(data=True) if d["label"] in SYMBOLS)
    selected = random.Random(4002).sample(nodes, 12)
    for condition in ("clean", "hard"):
        im = image if condition == "clean" else damage(image, name)
        pics = [crop(im, {**g.nodes[n], "label": "unknown"})[0] for n in selected]
        lib.prepare(pics)
        for i, (n, pic) in enumerate(zip(selected, pics, strict=True)):
            label = g.nodes[n]["label"]
            row = {"parent": parent, "condition": condition, "trial": i, "truth": label}
            for mode in ("E4", "E5", "Shape", "Context"):
                lib.mode = mode
                arms = context(g, n) if mode in ("Context", "E5") else {}
                hits = lib.search(pic, arms, junction=False, rerank=mode != "E4")
                assert len({h["parent"] for h in hits}) == 5
                labels = [h["label"] for h in hits]
                row[mode + "_first"] = labels[0]
                row[mode + "_top5"] = int(label in labels)
            yield row


if __name__ == "__main__":
    lib = Comparisons()
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / "symbols45.csv").open("w", newline="", encoding="utf8") as f:
        writer = None
        for name, _ in all_drawings():
            for row in queries(lib, name):
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
            f.flush()
            print(name, flush=True)
