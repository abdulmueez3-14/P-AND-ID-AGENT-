"""Post hoc replay and partial-label scoring. No references enter inference."""

import json
from collections import Counter

import networkx as nx
from PIL import Image

from benchmark5 import record
from compare import audit
from industrial510 import OUT, digest, elements, graph, policies, read
from journal import restore
from landmarks510 import POINTS
from repair import center


def score(g, spec):
    x, y, z, pts, links = spec
    pairs = []
    for i, (a, b) in enumerate(pts):
        for n, d in g.nodes(data=True):
            u, v = center(d)
            dist = (x + a * z - u) ** 2 + (y + b * z - v) ** 2
            if dist <= 64:
                pairs.append((dist, i, n))
    matched = {}
    for _, i, n in sorted(pairs):
        if i not in matched and n not in matched.values():
            matched[i] = n
    hits = sum(
        i in matched
        and j in matched
        and any(
            d["edge_label"] == kind
            for d in g.get_edge_data(matched[i], matched[j], default={}).values()
        )
        for i, j, kind in links
    )
    return {
        "points": len(pts),
        "found": len(matched),
        "links": len(links),
        "linked": hits,
    }


def main():
    rows = read(OUT / "results.csv")
    assert [r["parent"] for r in rows] == [
        r["parent"] for r in read(OUT / "screen.csv") if r["eligible"] == "1"
    ]
    path = OUT / "landmarks.csv"
    path.unlink(missing_ok=True)
    counts = Counter()
    for row in rows:
        parent = row["parent"]
        folder = OUT / parent
        assert digest(folder / "sheet.png") == row["image_sha"]
        im = Image.open(folder / "sheet.png").convert("L")
        hits, raw = json.loads((folder / "scan.json").read_text())
        base = graph(im, hits, 0.5, 0.25, 0.10)
        assert elements(base) == elements(nx.read_graphml(folder / "initial.graphml"))
        for arm in ("initial", "fixed", "agent"):
            final = base
            if arm != "initial":
                target = folder / arm
                lifted, checks = policies[arm](
                    base, im, hits, {int(k): v for k, v in raw.items()}
                )
                assert json.loads(json.dumps(checks)) == json.loads(
                    (target / "junctions.json").read_text()
                )
                r = json.loads((target / "report.json").read_text(encoding="utf8"))
                assert (
                    r["calls"] + 1 + 2 * len(checks) == int(row[arm + "_calls"]) <= 12
                )
                final = nx.read_graphml(target / "final.graphml", force_multigraph=True)
                audit(lifted, final, r)
                assert elements(restore(lifted, r, r["version"])) == elements(final)
                for e in r["events"]:
                    if "tool" not in e:
                        continue
                    assert e["status"] == "ok"
                    t = e["result"]
                    if "artifact" in t:
                        assert (
                            digest(target / "evidence" / e["session"] / t["artifact"])
                            == t["sha256"]
                        )
                        counts["crops"] += 1
                counts["runs"] += 1
            if parent in POINTS:
                metrics = score(final, POINTS[parent])
                record(path, {"parent": parent, "arm": arm, **metrics})
                if arm == "initial":
                    counts.update(metrics)
    print(counts)


if __name__ == "__main__":
    main()
