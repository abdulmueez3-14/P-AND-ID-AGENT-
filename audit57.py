"""Replay junction bundles, line edits and evidence hashes against archived local inputs."""

import json
from collections import Counter

import networkx as nx
from PIL import Image

from bench57 import ARMS, roster
from compare import audit
from dev57 import assess
from experiment import elements, load
from extract5 import aligned_edges
from fresh57 import OUT, ROOT
from graph56 import graph
from journal import restore
from repair57 import apply, lift
from summary35 import read
from visual_index import hash_bytes


def main(OUT=OUT, revision=None, selection=None):
    rows = read(OUT / "results.csv")
    index = {(r["parent"], r["arm"]): r for r in rows}
    stats = Counter()
    for row in roster() if selection is None else roster(OUT, selection):
        parent = row["parent"]
        folder = OUT / parent
        im = Image.open(ROOT / row["image"]).convert("L")
        gold = load(ROOT / row["graph"], im.size)
        hits, raw, _ = json.loads((folder / "scan.json").read_text())
        base = graph(im, hits, 0.5, 0.25, 0.1)
        assert elements(base) == elements(nx.read_graphml(folder / "initial.graphml"))
        scores = {int(k): v for k, v in raw.items()}
        results = {}
        for arm in ARMS:
            original = arm == "previous" and revision is None
            update = lift if arm == "previous" or revision is None else revision
            lifted, checks = (base, []) if original else update(base, im, hits, scores)
            rec = index[parent, arm]
            target = folder / arm
            saved = json.loads((target / "junctions.json").read_text())
            assert saved == (json.loads(json.dumps(checks)))
            g = base

            def inspect_prefix(state, gold=gold, base=base):
                prefix = assess(gold, base, state)
                stats["prefixes"] += 1
                stats["unsafe_prefixes"] += int(
                    prefix["harm"] + prefix["node_harm"] > 0
                )

            for c in saved:
                if c["patch"]:
                    g = apply(g, c["patch"])
                    inspect_prefix(g)
            if not original:
                assert elements(g) == elements(lifted)
            report = json.loads((target / "report.json").read_text(encoding="utf8"))
            final = nx.read_graphml(target / "final.graphml", force_multigraph=True)
            results[arm] = elements(final)
            if arm == "agent":
                ref, pred = aligned_edges(gold, final)
                _, initial = aligned_edges(gold, base)
                nodes = elements(ref)[0]
                stats["reference_nodes"] += nodes.total()
                for label, state in (("before", initial), ("after", pred)):
                    observed = elements(state)[0]
                    stats[label + "_missed"] += (nodes - observed).total()
                    stats[label + "_extra"] += (observed - nodes).total()
                missing = elements(ref)[1] - elements(pred)[1]
                for (u, v, _), count in missing.items():
                    key = (
                        "absent_endpoint"
                        if u not in pred or v not in pred
                        else "both_present"
                    )
                    stats[key] += count
                stats["candidates"] += len(saved)
            audit(g, final, report)
            assert elements(restore(g, report, report["version"])) == results[arm]
            for i in range(1, report["version"] + 1):
                inspect_prefix(restore(g, report, i))
            cost = 0 if original else 1 + 2 * len(saved)
            assert report["calls"] + cost == int(rec["calls"]) <= 12
            assert len(final) - len(base) == int(rec["new_nodes"])
            assert report["version"] == int(rec["edge_patches"])
            for k, v in assess(gold, base, final).items():
                assert float(rec[k]) == v, (parent, arm, k)
            stats["runs"] += 1
            for e in report["events"]:
                if "tool" not in e:
                    continue
                assert e["status"] == "ok"
                t = e["result"]
                if "artifact" in t:
                    path = target / "evidence" / e["session"] / t["artifact"]
                    assert hash_bytes(path.read_bytes()) == t["sha256"]
                    stats["crops"] += 1
        stats["matched_fixed"] += int(results["agent"] == results["fixed"])
        stats["matched_previous"] += int(results["agent"] == results["previous"])
    assert len(rows) == stats["runs"]
    print(stats)


if __name__ == "__main__":
    main()
