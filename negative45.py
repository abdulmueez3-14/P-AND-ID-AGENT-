"""Check every proposed missing wire on intact drawings for unsafe median retries."""

import csv

import numpy as np

from agent import issues
from compare45 import OUT, all_drawings, damage, inputs
from experiment import load
from focus import RobustTools, retry_segment
from observations import measure_segment
from repair import center


def check():
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / "negative45.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "parent",
                "condition",
                "absent_pairs",
                "uncertain",
                "median_candidates",
                "median_approved",
            ]
        )
        for name, group in all_drawings():
            parent, im, base, _ = inputs(name, group)
            g = load(base / "clean/initial.graphml", im.size)
            probes = [(u, v) for _, op, u, v, _ in issues(g) if op == "add"]
            for condition in ("original", "hard"):
                image = im if condition == "original" else damage(im, name)
                pixels = np.asarray(image)
                uncertain = candidates = approved = 0
                for u, v in probes:
                    assert not g.has_edge(u, v)
                    a, b = center(g.nodes[u]), center(g.nodes[v])
                    raw = measure_segment(pixels, a, b)
                    uncertain += raw.pattern == "uncertain"
                    region = (
                        max(0, min(a[0], b[0]) - 24),
                        max(0, min(a[1], b[1]) - 24),
                        min(im.width, max(a[0], b[0]) + 25),
                        min(im.height, max(a[1], b[1]) + 25),
                    )
                    if retry_segment(pixels, region, raw) is None:
                        continue
                    candidates += 1
                    tools = RobustTools(image, g, OUT / "negative" / parent / condition)
                    t = tools.call("trace_connection", u=u, v=v)
                    assert t["status"] == "ok"
                    gate = tools.call(
                        "verify_patch",
                        u=u,
                        v=v,
                        operation="add",
                        edge_label="non-solid",
                        base_version=0,
                        evidence_id=t["evidence_id"],
                    )
                    assert gate["status"] == "ok"
                    approved += gate["result"]["supported"]
                writer.writerow(
                    [parent, condition, len(probes), uncertain, candidates, approved]
                )
                stream.flush()
            print(parent, flush=True)


if __name__ == "__main__":
    check()
