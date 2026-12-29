"""Multi-turn routes and scan dropouts on the original validation cohort."""

import random
from collections import defaultdict
from itertools import pairwise

import cv2
from PIL import Image, ImageDraw

from experiment import load
from prepare import ROOT
from repair import center
from verification import Verifier
from verify_bench import CONDITIONS, OUT, call, check, degrade, run


def routes(g):
    pts = {
        n: center(g.nodes[n])
        for n in g
        if g.nodes[n]["label"] in {"connector", "crossing"}
    }
    options = defaultdict(list)

    def walk(path, last):
        if len(path) >= 4 and path[0] < path[-1]:
            options[len(path) - 2].append(path)
        if len(path) == 8:
            return
        x, y = pts[path[-1]]
        for n in sorted(g[path[-1]]):
            if n not in pts or n in path or g.number_of_edges(path[-1], n) != 1:
                continue
            if next(iter(g[path[-1]][n].values()))["edge_label"] != "solid":
                continue
            X, Y = pts[n]
            axis = X == x
            if axis == last or (x != X and y != Y) or max(abs(x - X), abs(y - Y)) < 35:
                continue
            xs, ys = zip(*(pts[w] for w in (*path, n)), strict=True)
            if (max(xs) - min(xs)) * (max(ys) - min(ys)) > 800000:
                continue
            walk((*path, n), axis)

    for n in sorted(pts):
        walk((n,), None)
    rng = random.Random(2027)
    return [rng.choice(options[k]) for k in sorted(options)]


def erase(image, g, pairs):
    altered = image.copy()
    draw = ImageDraw.Draw(altered)
    for u, v in pairs:
        a = center(g.nodes[u])
        b = center(g.nodes[v])
        start = tuple(round(0.8 * x + 0.2 * y) for x, y in zip(a, b, strict=True))
        end = tuple(round(0.2 * x + 0.8 * y) for x, y in zip(a, b, strict=True))
        draw.line([start, end], fill=255, width=13)
    return altered


def evaluate(name):
    cv2.setNumThreads(1)
    p = ROOT / name
    image = Image.open(p).convert("L")
    g = load(p.with_suffix(".graphml"), image.size)
    paths = routes(g)
    folder = OUT / "bends" / p.parent.name / p.stem
    rows = []

    def save(condition, task, i, bends, result):
        rows.append(
            {
                "source": p.parent.name,
                "drawing": p.stem,
                "condition": condition,
                "task": task,
                "trial": i,
                "bends": bends,
                "supported": int(result["supported"]),
                "reason": result["reason"],
            }
        )

    for condition in CONDITIONS:
        pic = degrade(image, name, condition)
        missing = [list(pairwise(path))[len(path) // 2 - 1] for path in paths]
        for task, img in [("intact", pic), ("interrupted", erase(pic, g, missing))]:
            s = Verifier(img, g, folder / condition / task, budget=len(paths))
            for i, path in enumerate(paths):
                result = call(s, "inspect_route", nodes=path)["result"]
                assert result["bends"] == len(path) - 2
                save(condition, task, i, result["bends"], result)
    # Challenge removal on five genuine solid links even where a scan lost 60% of each.
    solid = sorted(
        (u, v)
        for u, v, d in g.edges(data=True)
        if d["edge_label"] == "solid"
        and all(g.nodes[n]["label"] == "crossing" for n in (u, v))
    )
    links = random.Random(1507).sample(solid, 5)
    s = Verifier(erase(image, g, links), g, folder / "dropout", budget=15)
    for i, (u, v) in enumerate(links):
        result = check(s, u, v, "solid", "remove")
        assert not result["wrong_type"]
        save("dropout", "remove_true", i, 0, result)
    print(name, len(paths), flush=True)
    return rows


if __name__ == "__main__":
    run(evaluate, "bends.csv")
