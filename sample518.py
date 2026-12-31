"""Sample from project groups with no prior crop judgments."""

from io518 import BASE, CACHE, OUT, PRIOR, rows


def previous():
    return [r for p in (BASE, PRIOR, PRIOR / "check") for r in rows(p / "triage.csv")]


def eligible(queue, history):
    project = {r["sheet"]: r["project"] for r in queue}
    seen = {project[r["sheet"]] for r in history}
    return {k for k, v in project.items() if v not in seen}


if __name__ == "__main__":
    from audit516 import audit, panel

    keep = eligible(rows(BASE / "queue.csv"), previous())
    pool = [(k, e) for k, e in audit() if k in keep]
    print(len(keep), len(pool))
    OUT.mkdir(exist_ok=True, parents=True)
    CACHE.mkdir(exist_ok=True, parents=True)
    panel(pool, 51801, 120, OUT, CACHE)
