"""Targeted port attachment checks separate from autonomous error discovery."""

import csv
import random
from concurrent.futures import ProcessPoolExecutor
from math import dist

from PIL import Image, ImageDraw

from attachment import SYMBOLS, AttachmentVerifier
from experiment import load
from phase35_cases import ROOT, all_drawings
from prepare import ROOT as DATA
from repair import center


def evaluate(name):
    p = DATA / name
    pic = Image.open(p).convert("L")
    gold = load(p.with_suffix(".graphml"), pic.size)
    symbols = sorted(n for n in gold if gold.nodes[n]["label"] in SYMBOLS)
    pool = sorted(
        (u, v)
        for u in gold
        if gold.nodes[u]["label"] == "connector"
        for v in gold[u]
        if v in symbols
    )
    links = random.Random(3501).sample(pool, 5)
    g = gold.copy()
    g.remove_edges_from(links)
    erased = pic.copy()
    for u, _ in links:
        x, y = center(g.nodes[u])
        ImageDraw.Draw(erased).rectangle((x - 7, y - 7, x + 7, y + 7), fill=255)
    out = ROOT / "contact" / p.parent.name / p.stem
    positive = AttachmentVerifier(pic, g, out, budget=25)
    occupied = AttachmentVerifier(pic, gold, out, budget=10)
    damaged = AttachmentVerifier(erased, g, out, budget=10)
    rows = []
    for i, (u, v) in enumerate(links):
        point = center(g.nodes[u])
        other = min(
            (n for n in symbols if n != v),
            key=lambda n, point=point: dist(point, center(g.nodes[n])),
        )
        for task, session, target in (
            ("real", positive, v),
            ("other", positive, other),
            ("existing", occupied, v),
            ("erased", damaged, v),
        ):
            evidence = session.call("inspect_attachment", u=u, v=target)
            assert evidence["status"] == "ok"
            for label in ["solid", "non-solid"] if task == "real" else ["solid"]:
                ev = session.call(
                    "verify_patch",
                    operation="add",
                    base_version=0,
                    evidence_id=evidence["evidence_id"],
                    u=u,
                    v=target,
                    edge_label=label,
                )
                assert ev["status"] == "ok"
                rows.append(
                    {
                        "source": p.parent.name,
                        "drawing": p.stem,
                        "trial": i,
                        "task": task if label == "solid" else "wrong_type",
                        "class": g.nodes[v]["label"],
                        "supported": int(ev["result"]["supported"]),
                        "reason": ev["result"]["reason"],
                    }
                )
    return rows


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True, parents=True)
    with (
        ProcessPoolExecutor(2) as pool,
        (ROOT / "contacts.csv").open("w", encoding="utf8", newline="") as f,
    ):
        for i, rows in enumerate(pool.map(evaluate, [n for n, _ in all_drawings()])):
            if not i:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
            writer.writerows(rows)
