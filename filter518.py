"""Learn to defer graphics from prior weak judgments, split by project."""

import json
from collections import Counter, defaultdict

import numpy as np

from io518 import BASE, OUT, WORK, digest, rows, save
from sample518 import previous


def cutoff(scores, y):
    # Highest threshold preserving strictly more than 95% in grouped predictions.
    positive = np.sort(scores[y == 1])
    return float(positive[(len(positive) - 1) // 20])


def fit(x, idx, y, groups):
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.model_selection import GroupKFold, cross_val_predict

    clf = ExtraTreesClassifier(
        n_estimators=512, min_samples_leaf=2, random_state=518, n_jobs=1
    )
    oof = cross_val_predict(
        clf, x[idx], y, cv=GroupKFold(5), groups=groups, method="predict_proba"
    )[:, 1]
    threshold = cutoff(oof, y)
    print(
        "threshold",
        threshold,
        "OOF retained",
        Counter(y[oof >= threshold].tolist()),
        "of",
        Counter(y.tolist()),
    )
    return clf.fit(x[idx], y).predict_proba(x)[:, 1], threshold


def main():
    feats = rows(OUT / "features.csv")
    queue = rows(BASE / "queue.csv")
    project = {r["sheet"]: r["project"] for r in queue}
    index = {(r["sheet"], r["edge"]): i for i, r in enumerate(feats)}
    train = [r for r in previous() if r["visual_triage"] != "uncertain"]
    idx = [index[r["sheet"], r["edge"]] for r in train]
    y = np.array([int(r["visual_triage"] == "plausible_segment") for r in train])
    groups = [project[r["sheet"]] for r in train]
    names = list(feats[0])[2:]
    x = np.array([[float(r[k]) for k in names] for r in feats])
    control, t0 = fit(x[:, : names.index("junction")], idx, y, groups)
    scores, t = fit(x, idx, y, groups)
    keep = defaultdict(set)
    log = []
    for r, c, s in zip(feats, control, scores, strict=True):
        if s >= t:
            keep[r["sheet"]].add(r["edge"])
        log.append(
            {
                "sheet": r["sheet"],
                "edge": r["edge"],
                "geometry_only": int(c >= t0),
                "score": float(s),
                "reason": "retain" if s >= t else "likely_graphic",
            }
        )
    save("decisions.csv", log)
    result = []
    for row in queue:
        k = row["sheet"]
        raw = (WORK / k / "proposals.json").read_bytes()
        if digest(raw) != row["batch"]:
            raise ValueError(k)
        edges = json.loads(raw)
        kept = [e for e in edges if e["id"] in keep[k]]
        n = Counter(e["kind"] for e in kept)
        result.append(
            row
            | {
                "batch": digest(json.dumps(kept, sort_keys=True).encode()),
                "baseline": len(edges),
                "candidates": len(kept),
                "solid": n["solid"],
                "dashed": n["non-solid"],
            }
        )
    save("queue.csv", result)
    save(
        "fit.csv",
        [
            {
                "geometry_threshold": t0,
                "full_threshold": t,
                "examples": len(train),
                "projects": len(set(groups)),
                "decisions_sha256": digest((OUT / "decisions.csv").read_bytes()),
            }
        ],
    )
    print(
        sum(r["candidates"] for r in result), sum(r["candidates"] > 0 for r in result)
    )


if __name__ == "__main__":
    main()
