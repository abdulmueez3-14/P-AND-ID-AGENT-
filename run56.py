"""Inspect one raster with the trained detector and endpoint-gated junction repair."""

import argparse
import json
from pathlib import Path

import networkx as nx
from PIL import Image, ImageDraw

from detect56 import Detector
from focus import ContextLibrary
from graph56 import graph as extract_graph
from graph56 import projections
from hybrid import StrategyPlanner
from verify56 import DirectionRun


def inspect(path, out):
    im = Image.open(path).convert("L")
    out.mkdir(parents=True, exist_ok=False)
    hits = Detector().predict(im)
    (out / "detections.json").write_text(
        json.dumps(projections(hits, 0.50, 0.25), indent=2)
    )
    graph = extract_graph(im, hits, 0.50, 0.25, 0.10)
    nx.write_graphml(graph, out / "initial.graphml")
    canvas = im.convert("RGB")
    pen = ImageDraw.Draw(canvas)
    for score, label, x, y, w, h in projections(hits, 0.50, 0.25):
        if label == "crossing":
            pen.ellipse(
                (x - 11, y - 11, x + 11, y + 11),
                outline="#008572" if score >= 0.65 else "#D97400",
                width=5,
            )
        else:
            pen.rectangle(
                (x - w / 2, y - h / 2, x + w / 2, y + h / 2), outline="#3858CC", width=5
            )
            pen.text(
                (x - w / 2, y - h / 2),
                label,
                fill="#203E96",
                font_size=24,
                stroke_width=2,
                stroke_fill="white",
            )
    canvas.save(out / "detections.png")
    run = DirectionRun(
        im,
        graph,
        out,
        StrategyPlanner(),
        12,
        hits=hits,
        library=ContextLibrary(),
        parent=path.parent.name + "/" + path.stem,
        rerank=True,
    )
    _, report = run.execute()
    print(report["stop"], report["version"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("image", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    inspect(args.image, args.out)
