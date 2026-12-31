"""Paired assessment on projects excluded from weak supervision."""

from collections import Counter

from io518 import BASE, OUT, PRIOR, digest, rows, save
from sample518 import eligible, previous


def key(r):
    return r["sheet"], r["edge"]


def main():
    q = rows(BASE / "queue.csv")
    projects = {r["sheet"]: r["project"] for r in q}
    hold = eligible(q, previous())
    sample = rows(OUT / "triage.csv")
    assert rows(OUT / "sample.csv") == [
        {k: v for k, v in r.items() if k != "visual_triage"} for r in sample
    ]
    assert all(r["sheet"] in hold for r in sample)
    assert len({key(r) for r in sample}) == 120
    assert (
        digest((OUT / "decisions.csv").read_bytes().replace(b"\r\n", b"\n"))
        == rows(OUT / "fit.csv")[0]["decisions_sha256"]
    )
    old = {key(r): r for r in rows(PRIOR / "decisions.csv")}
    new = {key(r): r for r in rows(OUT / "decisions.csv")}
    assert old.keys() == new.keys() and len(old) == sum(int(r["candidates"]) for r in q)
    arms = {
        "5.16": set(old),
        "5.17": {k for k, r in old.items() if r["reason"] == "retain"},
        "geometry_model": {k for k, r in new.items() if r["geometry_only"] == "1"},
        "5.18": {k for k, r in new.items() if r["reason"] == "retain"},
    }
    for name, path in [("5.17", PRIOR), ("5.18", OUT)]:
        totals = Counter(k for k, e in arms[name])
        assert all(
            totals[r["sheet"]] == int(r["candidates"]) for r in rows(path / "queue.csv")
        )
    results = []
    for group in ["ALL", *sorted({projects[r["sheet"]] for r in sample})]:
        subset = [r for r in sample if group == "ALL" or projects[r["sheet"]] == group]
        for name, ids in arms.items():
            n = Counter(r["visual_triage"] for r in subset if key(r) in ids)
            rec = {
                "project": group,
                "policy": name,
                "all_queue": len(ids),
                "sheets_sampled": len({r["sheet"] for r in subset}),
                "shown": sum(n.values()),
                "plausible": n["plausible_segment"],
                "graphics": n["likely_graphic"],
                "uncertain": n["uncertain"],
            }
            results.append(rec)
            if group == "ALL":
                print(*rec.values())
    save("comparison.csv", results)
    # Descriptive only. Never feed this sweep back into the fitted policy.
    sweep = []
    scores = {key(r): float(new[key(r)]["score"]) for r in sample}
    for t in sorted(set(scores.values())):
        n = Counter(r["visual_triage"] for r in sample if scores[key(r)] >= t)
        sweep.append(
            {
                "threshold": t,
                "shown": sum(n.values()),
                "plausible": n["plausible_segment"],
                "graphics": n["likely_graphic"],
                "uncertain": n["uncertain"],
            }
        )
    save("diagnostic.csv", sweep)
    viable = [r for r in sweep if r["plausible"] > 0.95 * results[0]["plausible"]]
    print(
        "lowest graphic share at >95% retention",
        min(r["graphics"] / r["shown"] for r in viable),
    )


if __name__ == "__main__":
    main()
