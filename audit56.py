"""Verify every approved prefix against truth and recheck all local trace files."""

import csv
import json
from collections import Counter

from PIL import Image

from bench55 import metrics, symbol_rows
from bench56 import graphs, roster
from benchmark5 import assess
from compare import audit
from experiment import elements, load
from fresh56 import OUT, ROOT
from journal import restore
from summary35 import read
from visual_index import hash_bytes


def check():
    stats = Counter()
    rows = read(OUT / "results.csv")
    records = []
    for row in roster():
        parent = row["parent"]
        im = Image.open(ROOT / row["image"]).convert("L")
        gold = load(ROOT / row["graph"], im.size)
        folder = OUT / parent
        old, new = [
            json.loads((folder / (v + ".json")).read_text()) for v in ("55", "56")
        ]
        hits = [
            h[:6] for h in new["hits"] if h[0] >= (0.5 if h[1] == "crossing" else 0.25)
        ]
        for version, det, selected in [("55", old, old["hits"]), ("56", new, hits)]:
            for r in symbol_rows(parent, selected, gold):
                records.append(
                    {
                        "version": version,
                        "detector_seconds": round(det["seconds"], 5),
                        **r,
                    }
                )
        for extractor, g in graphs(im, old["hits"], new["hits"]):
            for agent in ("55", "56"):
                (rec,) = [
                    r
                    for r in rows
                    if (r["parent"], r["extractor"], r["agent"])
                    == (parent, extractor, agent)
                ]
                target = folder / extractor / agent
                initial = load(target / "initial.graphml", im.size)
                assert elements(initial) == elements(g)
                final = load(target / "final.graphml", im.size)
                report = json.loads((target / "report.json").read_text(encoding="utf8"))
                audit(g, final, report)
                assert elements(restore(g, report, report["version"])) == elements(
                    final
                )
                assert (
                    int(rec["edits"]) == report["version"]
                    and report["calls"] == int(rec["calls"]) <= 12
                )
                assert all(
                    str(v) == rec[k]
                    for k, v in metrics("junctions", gold, g, final).items()
                )
                for i in range(1, report["version"] + 1):
                    prefix = assess(gold, g, restore(g, report, i), "junctions")
                    assert prefix["harm"] + prefix["restored"] + prefix["removed"] == i
                    stats["harmful prefixes"] += int(prefix["harm"] > 0)
                stats["runs"] += 1
                stats["edits"] += report["version"]
                for e in report["events"]:
                    if "tool" not in e:
                        continue
                    assert e["status"] == "ok"
                    t = e["result"]
                    if "artifact" in t:
                        path = target / "evidence" / e["session"] / t["artifact"]
                        assert hash_bytes(path.read_bytes()) == t["sha256"]
                        stats["crops"] += 1
    assert len(rows) == stats["runs"]
    with (OUT / "objects.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    print(stats)


if __name__ == "__main__":
    check()
