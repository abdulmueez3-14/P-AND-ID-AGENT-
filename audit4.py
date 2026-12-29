"""Recheck held-out provenance and replay every revision in local Phase 4 runs."""

import json
from collections import Counter

from PIL import Image

from compare import audit
from compare4 import OUT, PREVIOUS
from experiment import elements, load
from journal import restore
from phase35_cases import all_drawings
from prepare import ROOT, split
from retrieval import Library
from stress import measure
from summary35 import read
from visual_index import INDEX, hash_bytes, image_hash


def check():
    library = Library()
    refs = {r["artifact"]: r for r in library.meta["items"]}
    for file, row in refs.items():
        with Image.open(INDEX / file) as pic:
            assert image_hash(pic) == row["hash"]
    stats = Counter()
    rows = read(OUT / "rag.csv")
    assert len(rows) == 320
    for name, group in all_drawings():
        p = ROOT / name
        parent = p.parent.name + "/" + p.stem
        assert split(parent) == "validation"
        image = Image.open(p).convert("L")
        library.check_target(parent, image)
        ref = elements(load(p.with_suffix(".graphml"), image.size))[1]
        base = PREVIOUS / "baseline" if group == "extension" else OUT.parent / "phase3"
        paired = {}
        for row in rows:
            if (row["source"], row["drawing"]) != (p.parent.name, p.stem):
                continue
            mode, policy, cap = row["mode"], row["policy"], row["cap"]
            initial = load(base / parent / mode / "initial.graphml", image.size)
            folder = OUT / parent / f"{mode}-{cap}" / policy
            report = json.loads((folder / "report.json").read_text(encoding="utf8"))
            assert report["policy"] == policy and report["budget"] == int(cap)
            final = restore(initial, report, report["version"])
            paired[mode, cap, policy] = elements(final)
            for version in range(report["version"]):
                prior = restore(initial, report, version)
                assert elements(prior)[0] == elements(initial)[0]
            audit(initial, final, report)
            for k, v in measure(ref, elements(initial)[1], elements(final)[1]).items():
                assert v == int(row[k])
            stats["cases"] += 1
            stats["edits"] += report["version"]
            for e in report["events"]:
                if "tool" not in e:
                    continue
                data = e["result"]
                if "artifact" in data:
                    file = folder / "evidence" / e["session"] / data["artifact"]
                    assert hash_bytes(file.read_bytes()) == data["sha256"]
                    stats["source crops"] += 1
                if e["tool"] != "visual_search":
                    continue
                assert data["rerank"] == (policy == "E5")
                for pair in data["pairs"]:
                    for end in pair["ends"]:
                        crop = image_hash(image.crop(end["region"]))
                        assert len({h["parent"] for h in end["hits"]}) == len(
                            end["hits"]
                        )
                        for h in end["hits"]:
                            assert all(
                                h[k] == v for k, v in refs[h["artifact"]].items()
                            )
                            assert h["parent"] != parent and h["hash"] != crop
                            assert (h["graph"] is None) == (policy == "E4")
                            stats["reference hits"] += 1
        assert len(paired) == 10
        for (mode, cap, policy), elements4 in paired.items():
            if policy == "E4":
                stats["paired graphs"] += 1
                stats["different final graphs"] += elements4 != paired[mode, cap, "E5"]
    print(stats)


if __name__ == "__main__":
    check()
