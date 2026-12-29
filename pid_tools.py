"""Read-only tool dispatcher for one fixed drawing and candidate graph."""

import hashlib
import json
import math
import time
from itertools import pairwise
from pathlib import Path
from typing import ClassVar
from uuid import uuid4

import networkx as nx
import numpy as np

import observations as obs
from repair import center


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bbox(d):
    return tuple(d[k] for k in ("xmin", "ymin", "xmax", "ymax"))


def validate(g, size):
    errors = []
    warnings = []
    for n, d in g.nodes(data=True):
        if not d.get("label"):
            errors.append(obs.Issue(code="missing_label", targets=[n]))
        try:
            a, b, c, e = bbox(d)
            if not all(
                math.isfinite(p) and 0 <= p <= limit
                for p, limit in zip((a, b, c, e), size * 2, strict=True)
            ):
                raise ValueError
            if (a > c or b > e) and d.get("label") != "background":
                raise ValueError
        except (KeyError, TypeError, ValueError):
            errors.append(obs.Issue(code="bad_box", targets=[n]))
        degree = g.degree(n)
        if (d.get("label") == "connector" and degree != 2) or (
            d.get("label") == "crossing" and not 2 <= degree <= 4
        ):
            warnings.append(obs.Issue(code="unusual_degree", targets=[n]))
    seen = set()
    for u, v, d in g.edges(data=True):
        label = d.get("edge_label")
        if label not in ("solid", "non-solid") or u == v:
            errors.append(obs.Issue(code="bad_edge", targets=[u, v]))
        key = (frozenset((u, v)), label)
        if key in seen:
            warnings.append(obs.Issue(code="parallel_same_type", targets=[u, v]))
        seen.add(key)
    return obs.Validation(errors=errors, warnings=warnings)


class Tools:
    trace_margin = 8
    registry: ClassVar = {
        "crop_image": obs.Crop,
        "inspect_region": obs.Evidence,
        "query_graph": obs.Query,
        "validate_graph": obs.Model,
        "trace_connection": obs.Trace,
        "verify_patch": obs.Patch,
    }

    def __init__(self, image, graph, out, *, version=0, budget=16):
        if (
            type(budget) is not int
            or type(version) is not int
            or min(budget, version) < 0
        ):
            raise ValueError("Expected nonnegative integer budget and version")
        if graph.is_directed() or not graph.is_multigraph():
            raise ValueError("Expected an undirected NetworkX MultiGraph")
        self._g = nx.freeze(graph.copy())
        self._image = image.convert("L")
        self._pixels = np.asarray(self._image)
        self._version = version
        self._remaining = budget
        self.directory = Path(out) / uuid4().hex
        self.directory.mkdir(parents=True)
        self._records = {}
        self._validation = validate(self._g, image.size)
        meta = {
            "version": version,
            "budget": budget,
            "size": image.size,
            "grayscale_sha256": digest(self._pixels),
            "graph_sha256": digest(
                json.dumps(nx.node_link_data(self._g), sort_keys=True).encode()
            ),
        }
        (self.directory / "snapshot.json").write_text(json.dumps(meta), encoding="utf8")

    def call(self, tool, **params):
        """Validate JSON-compatible input. Failures consume budget and are logged."""
        started = time.perf_counter()
        eid = uuid4().hex
        event = {
            "tool": tool,
            "evidence_id": eid,
            "version": self._version,
            "parameters": params,
        }
        try:
            if not self._remaining:
                raise ValueError("Budget exhausted")
            self._remaining -= 1
            if tool not in self.registry:
                raise ValueError("Unknown tool")
            request = self.registry[tool].model_validate_json(
                json.dumps(params, allow_nan=False)
            )
            result = getattr(self, "_" + tool)(request, eid)
            event.update(status="ok", result=result.model_dump(mode="json"))
            self._records[eid] = result
        except (ValueError, KeyError, TypeError, OSError, nx.NetworkXException) as exc:
            event.update(status="error", error=str(exc))
        event.update(
            remaining=self._remaining, elapsed_ms=(time.perf_counter() - started) * 1000
        )
        with (self.directory / "events.jsonl").open("a", encoding="utf8") as stream:
            stream.write(json.dumps(event, default=str) + "\n")
        return event

    def _save(self, region, eid):
        name = eid + ".png"
        file = self.directory / name
        self._image.crop(region).save(file)
        return obs.File(region=region, artifact=name, sha256=digest(file.read_bytes()))

    def _crop_image(self, q, eid):
        x, y, X, Y = q.region
        w, h = self._image.size
        if not (0 <= x < X <= w and 0 <= y < Y <= h):
            raise ValueError("Region outside drawing or empty")
        p = q.padding
        return self._save(
            (max(x - p, 0), max(y - p, 0), min(X + p, w), min(Y + p, h)), eid
        )

    def _evidence(self, eid):
        item = self._records.get(eid)
        if not isinstance(item, obs.File):
            raise TypeError("No local image evidence")
        if digest((self.directory / item.artifact).read_bytes()) != item.sha256:
            raise ValueError("Evidence changed")
        return item

    def _inspect_region(self, q, eid):
        f = self._evidence(q.evidence_id)
        x, y, X, Y = f.region
        return obs.inspect_pixels(self._pixels[y:Y, x:X], f.region)

    def _query_graph(self, q, eid):
        g = self._g
        paths = nx.single_source_shortest_path(g, q.node, cutoff=q.depth)
        if q.target is not None and q.target not in g:
            raise ValueError("Unknown target")
        local = g.subgraph(paths)
        return obs.Context(
            nodes=[
                obs.Node(
                    id=n,
                    label=g.nodes[n]["label"],
                    degree=g.degree(n),
                    box=bbox(g.nodes[n]),
                )
                for n in sorted(paths)
            ],
            edges=[
                obs.Edge(u=u, v=v, key=k, line_type=d["edge_label"])
                for u, v, k, d in local.edges(keys=True, data=True)
            ],
            path=paths.get(q.target),
        )

    def _validate_graph(self, q, eid):
        return self._validation

    def _visible(self, pt):
        x, y = pt
        area = self._pixels[max(0, y - 5) : y + 6, max(0, x - 5) : x + 6]
        return bool((area < 128).sum() >= 3 and (area >= 128).any())

    def _trace_connection(self, q, eid):
        if self._validation.errors:
            raise ValueError("Invalid candidate graph")
        g = self._g
        points = [center(g.nodes[q.u]), center(g.nodes[q.v])]
        if q.bend is not None:
            points.insert(1, q.bend)
            if points[0][0] == points[-1][0] or points[0][1] == points[-1][1]:
                raise ValueError("Bend requires nonaligned endpoints")
        if any(
            not (0 <= x < self._image.width and 0 <= y < self._image.height)
            for x, y in points
        ):
            raise ValueError("Point outside image")
        segments = [
            obs.measure_segment(self._pixels, a, b) for a, b in pairwise(points)
        ]
        xs, ys = zip(*points, strict=True)
        region = (
            max(0, min(xs) - self.trace_margin),
            max(0, min(ys) - self.trace_margin),
            min(self._image.width, max(xs) + self.trace_margin + 1),
            min(self._image.height, max(ys) + self.trace_margin + 1),
        )
        blockers = set()
        for n, d in g.nodes(data=True):
            if n in (q.u, q.v) or d["label"] == "background":
                continue
            l, t, r, b = bbox(d)
            for (x, y), (X, Y) in pairwise(points):
                if x == X:
                    hit = l <= x <= r and min(y, Y) + 3 < b and max(y, Y) - 3 > t
                else:
                    hit = t <= y <= b and min(x, X) + 3 < r and max(x, X) - 3 > l
                if hit:
                    blockers.add(n)
        f = self._save(region, eid)
        return obs.Connection(
            **f.model_dump(),
            u=q.u,
            v=q.v,
            segments=segments,
            blockers=sorted(blockers),
            endpoints_visible=all(self._visible(p) for p in points),
        )

    def _verify_patch(self, q, eid):
        def reject(reason):
            return obs.Verdict(supported=False, reason=reason)

        if q.base_version != self._version:
            return reject("stale version")
        trace = self._evidence(q.evidence_id)
        if not isinstance(trace, obs.Connection) or {q.u, q.v} != {trace.u, trace.v}:
            return reject("trace does not match endpoints")
        g = self._g
        if not trace.endpoints_visible or len(trace.segments) != 1:
            return reject("unclear endpoint or bend requires review")
        if any(
            g.nodes[n]["label"] not in ("connector", "crossing") for n in (q.u, q.v)
        ):
            return reject("unsupported endpoint class")
        seg = trace.segments[0]
        if q.operation == "add":
            if g.has_edge(q.u, q.v):
                return reject("edge already exists")
            if trace.blockers or seg.pattern != q.edge_label:
                return reject("blocked path or line type unsupported")
            for n in (q.u, q.v):
                if g.degree(n) >= (2 if g.nodes[n]["label"] == "connector" else 4):
                    return reject("endpoint degree conflict")
        else:
            if g.number_of_edges(q.u, q.v) != 1:
                return reject("missing or ambiguous edge")
            edge = next(iter(g[q.u][q.v].values()))
            if edge["edge_label"] != q.edge_label or q.edge_label != "solid":
                return reject("line type conflict")
            if min(g.degree(q.u), g.degree(q.v)) < 2:
                return reject("removal would isolate endpoint")
            skipped = any(
                g.nodes[n]["label"] in ("connector", "crossing")
                and (n in g[q.u] or n in g[q.v])
                and any(
                    a == b == c
                    for a, b, c in zip(
                        seg.start, seg.end, center(g.nodes[n]), strict=True
                    )
                )
                and self._visible(center(g.nodes[n]))
                for n in trace.blockers
            )
            overfull = any(
                g.degree(n) > (2 if g.nodes[n]["label"] == "connector" else 4)
                for n in (q.u, q.v)
            )
            # A scan dropout alone is not sufficient reason to delete a connection.
            if not skipped and not (
                overfull and seg.coverage < 0.35 and seg.max_gap >= 25
            ):
                return reject("no corroborating structural conflict")
        return obs.Verdict(supported=True, reason="local checks passed")
