"""Frozen image-only inference on locally verified public facility PDFs."""

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import networkx as nx
import pymupdf
from PIL import Image

from bench57 import (
    DIGEST,
    ContextLibrary,
    Detector,
    StrategyPlanner,
    elements,
    execute,
    graph,
    scan,
)
from benchmark5 import record
from fresh59 import check_weights
from protocol5 import signature
from repair59 import policies
from summary35 import read

ROOT = Path("data/industrial")
OUT = Path("runs/phase510")
DOCS = {
    "RuttanVerified": (
        "fd2aa661cccfb92a05a82232f773f8d92be033e83e47e5bb6da14fa73a7a183c",
        (50, 51),
    ),
    "Pahala": (
        "6b61266b4fc32d6bd209648d8509d9e75be2d9bc584f499d855c2d4f16b8d0af",
        range(9, 26),
    ),
    "Virden": (
        "41bdff902a2651f00869a1ed7e67ec16d6d027bda701210ee10486fd58160df0",
        range(5, 15),
    ),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def screen():
    OUT.mkdir(exist_ok=True, parents=True)
    paths = sorted(
        p
        for p in Path("data/PID2Graph/Complete").glob("*/*")
        if p.suffix in (".png", ".jpg")
    )
    assert paths
    with ThreadPoolExecutor(4) as pool:
        seen = {
            p.parent.name + "/" + p.stem: s
            for p, s in zip(paths, pool.map(signature, paths), strict=True)
        }
    for site, (sha, pages) in sorted(
        DOCS.items(), key=lambda kv: kv[0] == "RuttanVerified"
    ):
        path = ROOT / (site + ".pdf")
        if digest(path) != sha:
            raise ValueError(site)
        with pymupdf.open(path) as doc:
            assert not doc.is_repaired
            for page in pages:
                parent = f"{site}/{page}"
                folder = OUT / parent
                folder.mkdir(exist_ok=True, parents=True)
                image = folder / "sheet.png"
                sheet = doc[page - 1]
                zoom = 5100 / sheet.rect.width
                sheet.get_pixmap(
                    matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY
                ).save(image)
                sig = signature(image)
                sim, key = max((float(sig @ v), k) for k, v in seen.items())
                seen[parent] = sig
                yield {
                    "parent": parent,
                    "pdf_sha": sha,
                    "image_sha": digest(image),
                    "nearest": key,
                    "similarity": sim,
                    "eligible": int(sim < 0.98),
                }


def benchmark():
    check_weights()
    table = OUT / "screen.csv"
    rows = list(screen())
    table.unlink(missing_ok=True)
    for row in rows:
        record(table, row)
    planner = StrategyPlanner()
    models = planner.http.get("http://127.0.0.1:11434/api/tags", timeout=10).json()[
        "models"
    ]
    assert any(m["name"] == planner.model and m["digest"] == DIGEST for m in models)
    lib, det = ContextLibrary(), Detector()
    print(det.session.get_providers(), flush=True)
    results = OUT / "results.csv"
    done = (
        {(r["parent"], r["image_sha"]) for r in read(results)}
        if results.exists()
        else set()
    )
    for row in rows:
        parent = row["parent"]
        if not row["eligible"] or (parent, row["image_sha"]) in done:
            continue
        folder = OUT / parent
        im = Image.open(folder / "sheet.png").convert("L")
        lib.check_target(parent, im)
        t = time.perf_counter()
        hits = det.predict(im)
        base = graph(im, hits, 0.5, 0.25, 0.1)
        elapsed = time.perf_counter() - t
        nx.write_graphml(base, folder / "initial.graphml")
        t = time.perf_counter()
        scores = scan(det, im, hits)
        scan_time = time.perf_counter() - t
        (folder / "scan.json").write_text(json.dumps([hits, scores]))
        result = {
            "parent": parent,
            "image_sha": row["image_sha"],
            "nodes": len(base),
            "edges": base.number_of_edges(),
            "extract_s": round(elapsed, 4),
        }
        states = []
        for arm in ("fixed", "agent"):
            final, r, cost, seconds = execute(
                arm,
                im,
                base,
                parent,
                hits,
                scores,
                folder / arm,
                planner,
                lib,
                policies,
            )
            states.append(elements(final))
            stats = {
                "nodes": len(final),
                "edges": final.number_of_edges(),
                "calls": r["calls"] + cost,
                "review": len(r["review"]),
                "seconds": round(seconds + scan_time, 4),
                "tokens": sum(
                    e.get("prompt_tokens", 0) + e.get("output_tokens", 0)
                    for e in r["events"]
                ),
                "errors": sum(e.get("status") == "error" for e in r["events"]),
                "edits": r["version"] + len(final) - len(base),
                "stop": r["stop"],
            }
            result.update({arm + "_" + k: v for k, v in stats.items()})
        result["same"] = int(states[0] == states[1])
        record(results, result)
        print(parent, flush=True)


if __name__ == "__main__":
    benchmark()
