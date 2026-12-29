"""Fixed validation probes with reproducible image degradation and negative controls."""

import csv
import hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from cohort import cohort
from experiment import elements, load
from prepare import ROOT
from stress import cases
from verification import Verifier

OUT = Path("runs/verification")
CONDITIONS = ("clean", "gaussian", "speckle")


def degrade(image, name, condition):
    if condition == "clean":
        return image
    seed = int.from_bytes(
        hashlib.sha256((name + condition).encode()).digest()[:8], "big"
    )
    rng = np.random.default_rng(seed)
    data = np.array(image)
    if condition == "gaussian":
        data = cv2.GaussianBlur(data, (5, 5), 0.85)
        for j in range(0, len(data), 256):
            tile = data[j : j + 256]
            tile[:] = np.clip(
                tile.astype(np.float32)
                + rng.standard_normal(tile.shape, dtype=np.float32) * 24,
                0,
                255,
            )
    elif condition == "speckle":
        mask = rng.integers(0, 200, data.shape, dtype=np.uint8)
        data[mask == 0] = 0
        data[mask == 1] = 255
    else:
        raise ValueError(condition)
    return Image.fromarray(data)


def call(session, tool, **params):
    e = session.call(tool, **params)
    if e["status"] != "ok":
        raise ValueError(e)
    return e


def check(session, u, v, label, operation):
    ev = call(session, "trace_connection", u=u, v=v)

    def decide(kind):
        return call(
            session,
            "verify_patch",
            u=u,
            v=v,
            operation=operation,
            base_version=0,
            edge_label=kind,
            evidence_id=ev["evidence_id"],
        )["result"]

    decision = decide(label)
    wrong = decide("solid" if label == "non-solid" else "non-solid")
    return {
        "supported": int(decision["supported"]),
        "reason": decision["reason"],
        "wrong_type": int(wrong["supported"]),
    }


def probes(name):
    cv2.setNumThreads(1)
    path = ROOT / name
    image = Image.open(path).convert("L")
    gold = load(path.with_suffix(".graphml"), image.size)
    ref = elements(gold)[1]
    plans = []
    for mode, i, g in cases(gold):
        if mode not in ("crossing", "aligned"):
            continue
        before = elements(g)[1]
        ((u, v, label),) = list((ref - before) + (before - ref))
        plans.append((mode, i, g, u, v, label))
    rows = []
    base = OUT / path.parent.name / path.stem
    for condition in CONDITIONS:
        pic = degrade(image, name, condition)
        folder = base / condition
        control = Verifier(pic, gold, folder, budget=30)
        for mode, i, g, u, v, label in plans:
            trial = Verifier(pic, g, folder, budget=3)
            choices = (
                (("remove_false", trial, "remove"), ("add_false", control, "add"))
                if mode == "aligned"
                else (("add_missing", trial, "add"), ("remove_true", control, "remove"))
            )
            for task, session, op in choices:
                rows.append(
                    {
                        "source": path.parent.name,
                        "drawing": path.stem,
                        "condition": condition,
                        "task": task,
                        "trial": i,
                        "label": label,
                        **check(session, u, v, label, op),
                    }
                )
    print(name, flush=True)
    return rows


def run(fn, filename):
    OUT.mkdir(parents=True, exist_ok=True)
    with (
        ProcessPoolExecutor(5) as pool,
        (OUT / filename).open("w", newline="", encoding="utf8") as f,
    ):
        for i, rows in enumerate(pool.map(fn, cohort(24))):
            if i == 0:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
            writer.writerows(rows)
            f.flush()


if __name__ == "__main__":
    run(probes, "verification.csv")
