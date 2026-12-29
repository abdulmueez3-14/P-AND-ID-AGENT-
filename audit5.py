"""Reconstruct frozen candidates, scores, approved revisions and evidence hashes."""

import csv
import hashlib
import json
from collections import Counter

from PIL import Image

from benchmark5 import assess, inputs
from compare import audit
from experiment import elements, load
from extract5 import aligned_edges
from journal import restore
from protocol5 import ARMS, DIGEST, OUT, ROOT, selection
from summary5 import paired
from summary35 import read
from visual_index import INDEX, hash_bytes, image_hash


def check():
    groups = paired(OUT)
    adverse = []
    stats = Counter()
    env = json.loads((OUT / "environment.json").read_text())
    assert env["digest"] == DIGEST and env["index"] == hash_bytes(
        (INDEX / "meta.json").read_bytes()
    )
    refs = {
        x["artifact"]: x for x in json.loads((INDEX / "meta.json").read_text())["items"]
    }
    roster = read(OUT / "screen.csv")
    for r, info in zip(selection(), roster, strict=True):
        parent = r["parent"]
        assert parent == info["parent"]
        if info["eligible"] != "1":
            continue
        for key in ("image", "graph"):
            assert (
                hashlib.sha256((ROOT / r[key]).read_bytes()).hexdigest()
                == info[key + "_sha"]
            )
        im = Image.open(ROOT / r["image"]).convert("L")
        gold = load(ROOT / r["graph"], im.size)
        for mode, initial in inputs(im, gold):
            base = OUT / parent / mode
            assert elements(initial) == elements(
                load(base / "initial.graphml", im.size)
            )
            finals = {}
            for arm in ARMS:
                row = next(x for x in groups[mode][arm] if x["parent"] == parent)
                folder = base / arm
                final = load(folder / "final.graphml", im.size)
                finals[arm] = elements(final)
                report = json.loads((folder / "report.json").read_text(encoding="utf8"))
                assert report["calls"] == int(row["calls"]) and report[
                    "version"
                ] == int(row["edits"])
                for key, v in assess(gold, initial, final, mode).items():
                    assert str(v) == row[key], (parent, mode, arm, key)
                if int(row["harm"]):
                    ref, before, after = gold, initial, final
                    if mode == "junctions":
                        ref, before = aligned_edges(gold, initial)
                        _, after = aligned_edges(gold, final)
                    target, start, end = (elements(g)[1] for g in (ref, before, after))
                    additions = (end - target) - (start - target)
                    losses = (start & target) - end
                    unmatched = sum(
                        count
                        for (u, v, _), count in additions.items()
                        if u.startswith("unmatched:") or v.startswith("unmatched:")
                    )
                    assert additions.total() + losses.total() == int(row["harm"])
                    adverse.append(
                        {
                            "parent": parent,
                            "mode": mode,
                            "arm": arm,
                            "unmatched_endpoint": unmatched,
                            "other_bad_addition": additions.total() - unmatched,
                            "lost_correct": losses.total(),
                        }
                    )
                if arm in ("E0", "E1"):
                    copy = initial.copy()
                    for event in report["events"]:
                        if event["accepted"]:
                            copy.add_edge(*event["pair"], edge_label="solid")
                    assert elements(copy) == elements(final)
                else:
                    audit(initial, final, report)
                    assert elements(
                        restore(initial, report, report["version"])
                    ) == elements(final)
                    for event in report["events"]:
                        if "tool" not in event or event["status"] != "ok":
                            continue
                        t = event["result"]
                        if "artifact" in t:
                            file = (
                                folder / "evidence" / event["session"] / t["artifact"]
                            )
                            assert hash_bytes(file.read_bytes()) == t["sha256"]
                            stats["evidence"] += 1
                        if event["tool"] != "visual_search":
                            continue
                        assert arm in ("E4", "E5", "M45")
                        for p in t["pairs"]:
                            for end in p["ends"]:
                                query = image_hash(im.crop(end["region"]))
                                for h in end["hits"]:
                                    assert (
                                        h["parent"] != parent
                                        and h["hash"] != query
                                        and all(
                                            h[k] == v
                                            for k, v in refs[h["artifact"]].items()
                                        )
                                    )
                                    stats["hits"] += 1
                stats["runs"] += 1
                stats["edits"] += report["version"]
            for a, b in (("E3", "E2"), ("E4", "E3"), ("E5", "E4"), ("M45", "E2")):
                stats[f"{a} vs {b} different"] += finals[a] != finals[b]
    assert stats["runs"] == len(read(OUT / "results.csv"))
    with (OUT / "adverse.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "parent",
                "mode",
                "arm",
                "unmatched_endpoint",
                "other_bad_addition",
                "lost_correct",
            ],
        )
        writer.writeheader()
        writer.writerows(adverse)
    print(stats)


if __name__ == "__main__":
    check()
