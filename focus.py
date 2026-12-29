"""Phase 4.5. Screen crossing directions inside a bounded retrieval call."""

from typing import ClassVar

import cv2
from pydantic import Field

from observations import Connection, Model, Pair, Segment, measure_segment
from rag import Retrieval, RetrievalRun, Search, SearchTools
from repair import center
from retrieval import Library
from verification import ray


class ContextLibrary(Library):
    def combine(self, visual, geometry, graph):
        # A small tie-breaker limits the influence of incomplete candidate topology.
        return 0.98 * visual + 0.02 * graph


class Pool(Model):
    pairs: tuple[Pair, ...] = Field(min_length=1, max_length=128)


class Ranked(Retrieval):
    screen: list[dict]


def contrast(pixels, g, pair):
    u, v = pair.u, pair.v
    a, b = (center(g.nodes[n]) for n in (u, v))
    rays = [ray(pixels, a, b), ray(pixels, b, a)]
    if None in rays:
        return 0.0
    return 1 - max(rays) if g.has_edge(u, v) else min(rays)


class FocusTools(SearchTools):
    registry: ClassVar = {**SearchTools.registry, "visual_search": Pool}

    def _visual_search(self, q, eid):
        if any(
            self._g.nodes[n]["label"] != "crossing" for p in q.pairs for n in (p.u, p.v)
        ):
            raise ValueError("Expected crossing endpoints")
        scored = [(p, contrast(self._pixels, self._g, p)) for p in q.pairs]
        scored.sort(key=lambda t: -t[1])
        top = scored[:8]
        result = super()._visual_search(Search(pairs=tuple(p for p, _ in top)), eid)
        for row, (_, signal) in zip(result.pairs, top, strict=True):
            row["reference"] = row["priority"]
            row["priority"] = 0.75 * signal + 0.25 * row["reference"]
        return Ranked(
            pairs=result.pairs,
            rerank=result.rerank,
            screen=[{**p.model_dump(), "signal": s} for p, s in scored],
        )


class FocusRun(RetrievalRun):
    verifier_class = FocusTools

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.policy_name = "FocusGraph" if self.rerank else "FocusVisual"

    def shortlist(self, pool):
        return pool[:128]

    def commit(self, state):
        result = super().commit(state)
        # Never carry stale rankings across revisions.
        self.searched = False
        return result


class Filtered(Connection):
    raw: Segment
    method: str = "median3"


def retry_segment(pixels, region, seg):
    if (
        seg.pattern != "uncertain"
        or not 0.28 <= seg.coverage <= 0.90
        or len(seg.gaps) < 5
    ):
        return None
    x, y, r, b = region
    a, c = seg.start
    u, v = seg.end
    local = measure_segment(
        cv2.medianBlur(pixels[y:b, x:r], 3), (a - x, c - y), (u - x, v - y)
    )
    if local.pattern != "non-solid" or len(local.gaps) < 5:
        return None
    gaps = [((i + x, j + y), (k + x, l + y)) for (i, j), (k, l) in local.gaps]
    return local.model_copy(update={"start": seg.start, "end": seg.end, "gaps": gaps})


class RobustTools(FocusTools):
    def _trace_connection(self, q, eid):
        trace = super()._trace_connection(q, eid)
        if (
            self._g.has_edge(q.u, q.v)
            or trace.blockers
            or not trace.endpoints_visible
            or len(trace.segments) != 1
        ):
            return trace
        raw = trace.segments[0]
        clean = retry_segment(self._pixels, trace.region, raw)
        if clean is None:
            return trace
        return Filtered(
            **trace.model_dump(exclude={"segments"}), segments=[clean], raw=raw
        )


class RobustRun(FocusRun):
    verifier_class = RobustTools

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.policy_name = "MedianGraph"


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    from PIL import Image

    from experiment import load
    from hybrid import StrategyPlanner

    parser = argparse.ArgumentParser(description="Phase 4.5 crossing inspection")
    parser.add_argument("image", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--budget", type=int, default=12)
    parser.add_argument("--visual-only", action="store_true")
    parser.add_argument("--median", action="store_true")
    a = parser.parse_args()
    image = Image.open(a.image).convert("L")
    if a.median and a.visual_only:
        parser.error("MedianGraph requires graph context")
    cls = RobustRun if a.median else FocusRun
    run = cls(
        image,
        load(a.candidate, image.size),
        a.out,
        StrategyPlanner(),
        a.budget,
        library=ContextLibrary(),
        parent=a.image.parent.name + "/" + a.image.stem,
        rerank=not a.visual_only,
    )
    _, report = run.execute()
    print(report["policy"], report["stop"], report["version"])
