"""Phase 2 verification extension. The original Tools remains the reference."""

from itertools import pairwise
from typing import ClassVar

import networkx as nx
import numpy as np
from pydantic import Field

import observations as obs
from pid_tools import Tools
from repair import center


class Route(obs.Model):
    nodes: tuple[str, ...] = Field(min_length=4, max_length=10)


class RouteEvidence(obs.File):
    nodes: tuple[str, ...]
    legs: list[obs.Segment]
    bends: int
    supported: bool
    reason: str


def ray(pixels, origin, target):
    """Fraction of the first 16 pixels with ink, beyond the crossing glyph."""
    x, y = origin
    X, Y = target
    if (X == x) == (Y == y):
        return None
    distance = max(abs(x - X), abs(y - Y))
    if distance < 15:
        return None
    i = np.arange(6, min(22, distance - 2))
    offsets = np.arange(-2, 3)[:, None]
    dx, dy = (X - x) // distance, (Y - y) // distance
    a = (x + dx * i + dy * offsets).clip(0, pixels.shape[1] - 1)
    b = (y + dy * i + dx * offsets).clip(0, pixels.shape[0] - 1)
    # Require neighboring ink along the ray to reduce sensitivity to speckles.
    samples = pixels[b, a] < 128
    return float((samples[:, 1:] & samples[:, :-1]).any(axis=0).mean())


class Verifier(Tools):
    trace_margin = 24
    registry: ClassVar = {**Tools.registry, "inspect_route": Route}

    def _verify_patch(self, q, eid):
        verdict = super()._verify_patch(q, eid)
        if (
            verdict.supported
            or verdict.reason != "no corroborating structural conflict"
        ):
            return verdict
        trace = self._evidence(q.evidence_id)
        seg = trace.segments[0]
        if seg.coverage > 0.2 or seg.max_gap < 25:
            return verdict
        g = self._g
        for n, other in ((q.u, q.v), (q.v, q.u)):
            if g.nodes[n]["label"] != "crossing" or g.degree(n) != 3 or len(g[n]) != 3:
                return verdict
            p = center(g.nodes[n])
            arms = [center(g.nodes[w]) for w in g[n] if w != other]
            if arms[0][0] == arms[1][0] or arms[0][1] == arms[1][1]:
                return verdict
            forward = ray(self._pixels, p, center(g.nodes[other]))
            if forward is None or forward > 0.1:
                return verdict
            if any((ray(self._pixels, p, arm) or 0) < 0.65 for arm in arms):
                return verdict
        alternate = nx.restricted_view(g, [], [(q.u, q.v, k) for k in g[q.u][q.v]])
        if not nx.has_path(alternate, q.u, q.v):
            return verdict
        return obs.Verdict(
            supported=True, reason="two visible turns and alternate graph path"
        )

    def _inspect_route(self, q, eid):
        """Verify a proposed walk along solid graph edges, never a direct shortcut."""
        g = self._g
        if self._validation.errors or len(set(q.nodes)) != len(q.nodes):
            raise ValueError("Invalid graph or repeated route node")
        if any(g.nodes[n]["label"] not in ("crossing", "connector") for n in q.nodes):
            raise ValueError("Expected wire nodes")
        points = [center(g.nodes[n]) for n in q.nodes]
        if any(
            not (0 <= x < self._image.width and 0 <= y < self._image.height)
            for x, y in points
        ):
            raise ValueError("Route point outside image")
        legs = [obs.measure_segment(self._pixels, p, t) for p, t in pairwise(points)]
        axes = [a.start[0] == a.end[0] for a in legs]
        bends = sum(a != b for a, b in pairwise(axes))
        if bends < 2:
            raise ValueError("Expected at least two turns")
        xs, ys = zip(*points, strict=True)
        region = (
            max(0, min(xs) - 8),
            max(0, min(ys) - 8),
            min(self._image.width, max(xs) + 9),
            min(self._image.height, max(ys) + 9),
        )
        artifact = self._save(region, eid)
        reason = "supported"
        for u, v in pairwise(q.nodes):
            if (
                g.number_of_edges(u, v) != 1
                or next(iter(g[u][v].values()))["edge_label"] != "solid"
            ):
                reason = "missing, ambiguous or non-solid leg"
                break
        if any(leg.pattern != "solid" for leg in legs) or not all(
            self._visible(p) for p in points
        ):
            reason = "incomplete visual support"
        return RouteEvidence(
            **artifact.model_dump(),
            nodes=q.nodes,
            legs=legs,
            bends=bends,
            supported=reason == "supported",
            reason=reason,
        )
