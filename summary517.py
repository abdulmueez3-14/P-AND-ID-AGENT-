"""Recompute paired counts from score-hidden crop triage, without using gold labels."""

import csv
from collections import Counter

from cad517 import REPORT
from filter517 import save
from propose516 import REPORT as BASE


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def main():
    data = rows(REPORT / "decisions.csv")
    d = {(r["sheet"], r["edge"]): r for r in data}
    assert len(d) == len(data)
    q = rows(REPORT / "queue.csv")
    orig = rows(BASE / "queue.csv")
    assert len(q) == len(orig)
    by_sheet = Counter(r["sheet"] for r in data)
    kept = Counter(r["sheet"] for r in data if r["reason"] == "retain")
    for r, b in zip(q, orig, strict=True):
        k = r["sheet"]
        assert k == b["sheet"] and r["raster"] == b["raster"]
        assert by_sheet[k] == int(b["candidates"]) == int(r["baseline"])
        assert kept[k] == int(r["candidates"])
    policies = {
        "5.16": lambda r: True,
        "strict": lambda r: r["strict"] == "retain",
        "5.17": lambda r: r["reason"] == "retain",
    }
    out = []
    seen = set()
    for name, p in [
        ("pilot", BASE),
        ("development", REPORT),
        ("fresh", REPORT / "check"),
    ]:
        sample = rows(p / "sample.csv")
        labels = rows(p / "triage.csv")
        assert sample == [
            {k: v for k, v in r.items() if k != "visual_triage"} for r in labels
        ]
        sheets = {r["sheet"] for r in labels}
        assert seen.isdisjoint(sheets)
        seen.update(sheets)
        for arm, keep in policies.items():
            counts = Counter(
                r["visual_triage"] for r in labels if keep(d[r["sheet"], r["edge"]])
            )
            row = {
                "sample": name,
                "arm": arm,
                "sheets": len(sheets),
                "all_queue": sum(keep(r) for r in data),
                "sample_retained": sum(counts.values()),
                "plausible": counts["plausible_segment"],
                "graphics": counts["likely_graphic"],
                "uncertain": counts["uncertain"],
            }
            out.append(row)
            print(*row.values())
    save("comparison.csv", out)


if __name__ == "__main__":
    main()
