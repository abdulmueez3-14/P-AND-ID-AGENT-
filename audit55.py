"""Rebuild extraction inputs and verify decisions and typed edge scores."""

import csv
import hashlib
import json
from collections import Counter

from PIL import Image

from bench55 import candidates, metrics, symbol_rows
from compare import audit
from experiment import elements, load
from fresh55 import OUT, ROOT, check_weights, selected_rows
from journal import restore
from summary35 import read
from verify55 import localize, trusted


def check():
    check_weights()
    roster = read(OUT / "screen.csv")
    assert [r["parent"] for r in roster] == [r["parent"] for r in selected_rows()]
    stats = Counter()
    rows = read(OUT / "results.csv")
    scores = []
    for row in roster:
        if row["eligible"] != "1":
            continue
        parent = row["parent"]
        for key in ("image", "graph"):
            assert (
                hashlib.sha256((ROOT / row[key]).read_bytes()).hexdigest()
                == row[key + "_sha"]
            )
        im = Image.open(ROOT / row["image"]).convert("L")
        gold = load(ROOT / row["graph"], im.size)
        folder = OUT / parent
        hits = json.loads((folder / "hits.json").read_text())
        scores.extend(symbol_rows(parent, hits, gold))
        for mode, policy, g in candidates(im, gold, hits):
            (rec,) = [
                r
                for r in rows
                if (r["parent"], r["mode"], r["policy"]) == (parent, mode, policy)
            ]
            target = folder / mode / policy
            assert elements(g) == elements(load(target / "initial.graphml", im.size))
            final = load(target / "final.graphml", im.size)
            report = json.loads((target / "report.json").read_text())
            audit(g, final, report)
            assert report["calls"] == int(rec["calls"]) <= 12
            assert elements(restore(g, report, report["version"])) == elements(final)
            assert all(
                str(v) == rec[k] for k, v in metrics(mode, gold, g, final).items()
            )
            assert int(rec["edits"]) == sum(
                int(rec[k]) for k in ("restored", "removed", "harm")
            )
            stats["runs"] += 1
            stats["edits"] += report["version"]
            if policy != "legacy":
                for i, p in enumerate(report["patches"]):
                    prior = localize(restore(g, report, i), hits)
                    assert trusted(prior, p["u"], p["v"]) and trusted(
                        prior, p["v"], p["u"]
                    )
                    stats["endpoint checks"] += 2
            for e in report["events"]:
                if "tool" not in e:
                    continue
                assert e["status"] == "ok"
                data = e["result"]
                if "artifact" in data:
                    file = target / "evidence" / e["session"] / data["artifact"]
                    assert (
                        hashlib.sha256(file.read_bytes()).hexdigest() == data["sha256"]
                    )
                    stats["crops"] += 1
    assert stats["runs"] == len(rows) == 7 * sum(int(r["eligible"]) for r in roster)
    with (OUT / "objects.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(scores[0]))
        w.writeheader()
        w.writerows(scores)
    print(stats)


if __name__ == "__main__":
    check()
