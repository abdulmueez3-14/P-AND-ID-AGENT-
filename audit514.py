"""Replay both controllers. Evaluate reference regions only after inference."""

import json
from pathlib import Path

import networkx as nx
import numpy as np

from bench513 import BANDS, pixels
from bench514 import (
    OUT,
    TEST,
    build,
    elements,
    enhance,
    policies,
    probabilities,
    record,
    sheet,
)
from compare import audit
from journal import restore
from phase511 import evaluate_windows
from references513 import ALL, EXPANDED, EXTRA
from summary35 import read
from visual_index import hash_bytes


def load(path):
    return nx.read_graphml(path, force_multigraph=True)


def main():
    counts = 0
    rows = read(OUT / "runs.csv")
    assert len(rows) == 4
    table = OUT / "scores.csv"
    table.unlink(missing_ok=True)
    (OUT / "pixels.csv").unlink(missing_ok=True)
    for parent in sorted(TEST):
        folder = OUT / parent
        im = enhance(sheet(parent))
        hits, raw = json.loads((folder / "scan.json").read_text())
        mask = probabilities(folder)
        lines = np.load(folder / "segments.npy")
        _, base = build(im, hits, lines, mask)
        _, without = build(im, hits, lines, None)
        print(parent, len(lines), "native strokes", flush=True)
        for i, spec in enumerate(BANDS[parent]):
            record(
                OUT / "pixels.csv",
                {"parent": parent, "region": i, **pixels(mask, spec)},
            )
        assert elements(base) == elements(load(folder / "initial.graphml"))
        graphs = {
            "phase512": load(Path("runs/phase512") / parent / "initial.graphml"),
            "no_mask": without,
            "geometry": base,
        }
        for arm in ("fixed", "agent"):
            target = folder / arm
            g, checks = policies[arm](
                base, im, hits, {int(k): v for k, v in raw.items()}
            )
            assert json.loads(json.dumps(checks)) == json.loads(
                (target / "junctions.json").read_text()
            )
            report = json.loads((target / "report.json").read_text(encoding="utf8"))
            row = next(r for r in rows if r["parent"] == parent and r["arm"] == arm)
            assert report["calls"] + 1 + 2 * len(checks) == int(row["calls"]) <= 12
            final = load(target / "final.graphml")
            audit(g, final, report)
            assert elements(restore(g, report, report["version"])) == elements(final)
            for ev in report["events"]:
                if "tool" in ev:
                    assert ev["status"] == "ok"
                    t = ev["result"]
                    if "artifact" in t:
                        assert (
                            hash_bytes(
                                (
                                    target / "evidence" / ev["session"] / t["artifact"]
                                ).read_bytes()
                            )
                            == t["sha256"]
                        )
                        counts += 1
            graphs[arm] = final
        for arm, g in graphs.items():
            for subset, refs in [
                ("prior", ALL),
                ("new", EXTRA),
                ("combined", EXPANDED),
            ]:
                values = evaluate_windows(g, refs[parent])
                record(
                    table, {"parent": parent, "arm": arm, "subset": subset, **values}
                )
    print("Verified evidence hashes", counts)


if __name__ == "__main__":
    main()
