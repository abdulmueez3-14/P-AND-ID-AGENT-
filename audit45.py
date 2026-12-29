"""Replay each approved edit and compare every revision with the reference."""

import json
from collections import Counter

import cv2
import numpy as np
from PIL import Image

from compare import audit
from compare45 import OUT, all_drawings, inputs
from experiment import elements, load
from journal import restore
from observations import measure_segment
from stress import measure
from summary45 import groups
from visual_index import INDEX, hash_bytes


def check():
    _, groups45 = groups(OUT)
    refs = {
        h["artifact"]: h for h in json.loads((INDEX / "meta.json").read_text())["items"]
    }
    stats = Counter()
    for name, group in all_drawings():
        parent, im, base, ref = inputs(name, group)
        initial = {
            mode: load(base / mode / "initial.graphml", im.size)
            for mode in ("clean", "mixed4")
        }
        assert elements(initial["clean"])[1] == ref
        outputs = {}
        for (condition, policy, mode), rows in groups45.items():
            if condition == "original" and policy == "E4":
                continue
            row = next(r for r in rows if r["parent"] == parent)
            g = initial[mode]
            folder = OUT / policy / parent / condition / mode
            report = json.loads((folder / "report.json").read_text(encoding="utf8"))
            assert (
                report["policy"] == policy
                and report["calls"] == int(row["calls"])
                and report["budget"] == 12
            )
            final = restore(g, report, report["version"])
            audit(g, final, report)
            outputs[condition, policy, mode] = elements(final)[1]
            before = elements(g)[1]
            for i in range(report["version"] + 1):
                score = measure(ref, before, elements(restore(g, report, i))[1])
                assert score["harm"] == 0 and score["restored"] + score["removed"] == i
            assert all(int(row[k]) == v for k, v in score.items())
            stats["runs"] += 1
            stats["edits"] += report["version"]
            for ev in report["events"]:
                if "tool" not in ev:
                    continue
                result = ev["result"]
                if "artifact" in result:
                    file = folder / "evidence" / ev["session"] / result["artifact"]
                    assert hash_bytes(file.read_bytes()) == result["sha256"]
                    stats["crops"] += 1
                    if result.get("method") == "median3":
                        assert (
                            policy == "MedianGraph"
                            and result["raw"]["pattern"] == "uncertain"
                        )
                        assert not result["blockers"] and result["endpoints_visible"]
                        x, y, _, _ = result["region"]
                        a, b = result["raw"]["start"]
                        c, d = result["raw"]["end"]
                        with Image.open(file) as img:
                            pic = np.asarray(img)
                        for source, key in (
                            (pic, result["raw"]),
                            (cv2.medianBlur(pic, 3), result["segments"][0]),
                        ):
                            measured = measure_segment(
                                source, (a - x, b - y), (c - x, d - y)
                            )
                            assert (
                                measured.pattern == key["pattern"]
                                and measured.coverage == key["coverage"]
                            )
                        stats["filtered traces"] += 1
                if ev["tool"] != "visual_search":
                    continue
                assert len(result["pairs"]) <= 8
                if policy != "E4":
                    assert 1 <= len(result["screen"]) <= 128
                    assert [(p["u"], p["v"]) for p in result["screen"][:8]] == [
                        (p["u"], p["v"]) for p in result["pairs"]
                    ]
                for pair in result["pairs"]:
                    for end in pair["ends"]:
                        for h in end["hits"]:
                            assert h["parent"] != parent and all(
                                h[k] == v for k, v in refs[h["artifact"]].items()
                            )
                            expected = (
                                0.98 * h["visual"] + 0.02 * h["graph"]
                                if policy in ("FocusGraph", "MedianGraph")
                                else h["visual"]
                            )
                            assert abs(expected - h["score"]) < 1e-7
                            stats["hits"] += 1
        for cond in ("hard", "original"):
            stats["changed by graph"] += (
                outputs[cond, "FocusGraph", "mixed4"]
                != outputs[cond, "FocusVisual", "mixed4"]
            )
    assert stats["runs"] == 384
    print(stats)


if __name__ == "__main__":
    check()
