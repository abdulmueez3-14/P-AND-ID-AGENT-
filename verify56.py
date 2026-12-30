"""Cross-check the source trace with two directional predictions before repair."""

import json

import numpy as np

from detect56 import frame
from focus import RobustRun, RobustTools
from graph56 import directions, rays
from observations import Connection, Segment, Verdict
from repair import center
from samples55 import raster
from verify55 import trusted


class Bridge(Connection):
    raw: Segment
    method: str = "short-break"
    support: list[tuple[float, float, float]]


def table(im):
    ink = raster(im)
    _, top, x, bottom = frame(ink)
    if x >= im.width - 16:
        return None
    region = ink[top // 2 : bottom // 2, x // 2 + 10 :]
    cols = np.where((region > 80).mean(axis=0) > 0.79)[0]
    if not len(cols):
        return None
    right = int(cols[-1])
    if right < im.width * 0.045:
        return None
    rows = np.where((region[:, :right] > 80).mean(axis=1) > 0.88)[0]
    if (np.diff(rows) > 5).sum() < 3:
        return None
    return x - 4, top, x + 20 + 2 * right + 8, bottom


def grid_link(g, u, v, rect):
    if (
        not rect
        or g.number_of_edges(u, v) != 1
        or next(iter(g[u][v].values()))["edge_label"] != "solid"
    ):
        return False
    l, t, r, b = rect
    for n in (u, v):
        d = g.nodes[n]
        x, y = center(d)
        if (
            d["label"] != "crossing"
            or g.degree(n) < 2
            or not (l <= x <= r and t <= y <= b)
        ):
            return False
    x, y = center(g.nodes[u])
    a, c = center(g.nodes[v])
    return (x == a or y == c) and max(abs(x - a), abs(y - c)) >= 20


class GridTrace(Connection):
    rectangle: tuple[int, int, int, int]


def blocked(g, u, v):
    x, y = center(g.nodes[u])
    a, b = center(g.nodes[v])
    for s, label, c, d, w, h in json.loads(g.graph["predictions"]):
        if label == "crossing":
            if (
                s < 0.45
                or min((x - c) ** 2 + (y - d) ** 2, (a - c) ** 2 + (b - d) ** 2) <= 64
            ):
                continue
            w = h = 4
        elif s >= 0.25:
            w, h = w * 0.36, h * 0.36
        else:
            continue
        if (
            min(x, a) < c + w
            and max(x, a) > c - w
            and min(y, b) < d + h
            and max(y, b) > d - h
        ):
            return True
    return False


def agree(votes, label):
    return bool(votes) and all(
        s >= 0.65 and p >= 0.95 and (d < 0.15 if label == "solid" else d > 0.85)
        for s, p, d in votes
    )


class DirectionTools(RobustTools):
    def _trace_connection(self, q, eid):
        trace = super()._trace_connection(q, eid)
        if self._g.has_edge(q.u, q.v):
            rect = json.loads(self._g.graph.get("table", "null"))
            if grid_link(self._g, q.u, q.v, rect) and tuple(rect) == table(self._image):
                return GridTrace(**trace.model_dump(), rectangle=tuple(rect))
        if (
            self._g.has_edge(q.u, q.v)
            or trace.blockers
            or not trace.endpoints_visible
            or len(trace.segments) != 1
        ):
            return trace
        seg = trace.segments[0]
        support = rays(self._g, q.u, q.v)
        if (
            len(support) == 2
            and agree(support, "solid")
            and seg.pattern == "uncertain"
            and seg.coverage >= 0.93
            and 5 <= seg.max_gap <= 12
            and len(seg.gaps) <= 5
            and not blocked(self._g, q.u, q.v)
        ):
            return Bridge(
                **trace.model_dump(exclude={"segments"}),
                raw=seg,
                support=support,
                segments=[seg.model_copy(update={"pattern": "solid"})],
            )
        return trace

    def _verify_patch(self, q, eid):
        verdict = super()._verify_patch(q, eid)
        ev = self._records.get(q.evidence_id)
        if isinstance(ev, GridTrace):
            ok = (
                q.operation == "remove"
                and q.base_version == self._version
                and q.edge_label == "solid"
                and (q.u, q.v) == (ev.u, ev.v)
                and ev.endpoints_visible
                and len(ev.segments) == 1
                and ev.segments[0].pattern == "solid"
                and grid_link(self._g, q.u, q.v, ev.rectangle)
            )
            return Verdict(
                supported=ok, reason="visible title grid" if ok else "unverified grid"
            )
        if not verdict.supported:
            return verdict
        g = self._g
        votes = rays(g, q.u, q.v)
        for n, m in ((q.u, q.v), (q.v, q.u)):
            if g.nodes[n]["label"] != "crossing" and not trusted(g, n, m):
                return Verdict(supported=False, reason="ambiguous port")
        if q.operation == "remove":
            if any(s < 0.65 for s, _, _ in votes):
                return Verdict(supported=False, reason="unlocalized removal")
        elif votes and (not agree(votes, q.edge_label) or blocked(g, q.u, q.v)):
            return Verdict(supported=False, reason="direction or interior conflict")
        return verdict


class DirectionRun(RobustRun):
    verifier_class = DirectionTools

    def __init__(self, *args, hits, **kw):
        super().__init__(*args, **kw)
        self.g = directions(self.g, hits)
        self.g.graph["predictions"] = json.dumps([h[:6] for h in hits])
        self.rect = table(self.image)
        self.g.graph["table"] = json.dumps(self.rect)
        self.policy_name = "Direction56"

    def pending(self):
        items = super().pending()
        grid = [
            (0, "remove", u, v, "title grid")
            for u, v in self.g.edges()
            if self.rect
            and tuple(sorted((u, v))) not in self.tried
            and grid_link(self.g, u, v, self.rect)
        ]

        def priority(item):
            _, op, u, v, _reason = item
            if op == "add":
                votes = rays(self.g, u, v)
                if agree(votes, "solid") or agree(votes, "non-solid"):
                    return 0
            return 1

        return grid + sorted(items, key=priority)

    def trace(self, state):
        if self.item[-1] != "title grid":
            return super().trace(state)
        _, _, u, v, _ = self.item
        ev = self.tool("trace_connection", u=u, v=v)
        self.tried.add(tuple(sorted((u, v))))
        if ev["status"] == "ok" and "rectangle" in ev["result"]:
            self.observations[u, v] = (self.item, ev)
        else:
            self.defer(self.item, "title grid not confirmed")
        return self.state("plan")
