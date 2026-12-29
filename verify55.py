"""Require independent localization evidence in addition to the Phase 4.5 gate."""

import json

from attachment import SYMBOLS
from enhanced import boundary
from focus import RobustRun, RobustTools
from lines55 import facing, selected
from observations import Verdict
from repair import center


def localize(g, hits):
    out = g.copy()
    for n, d in out.nodes(data=True):
        if d["label"] != "crossing":
            continue
        x, y = center(d)
        nearby = [
            s
            for s, label, u, v, _, _ in hits
            if label == "crossing" and (x - u) ** 2 + (y - v) ** 2 <= 6**2
        ]
        d["local_score"] = nearby[0] if len(nearby) == 1 else 0.0
    out.graph["symbol_interiors"] = json.dumps(
        [
            (x, y, w * 0.36, h * 0.36)
            for _, label, x, y, w, h in selected(hits)
            if label != "crossing"
        ]
    )
    return out


def trusted(g, n, other):
    d = g.nodes[n]
    if d["label"] == "crossing":
        return 0.9 <= d.get("local_score", 0) <= 1.0
    if d["label"] == "connector":
        p = center(d)
        choices = [
            v for v, b in g.nodes(data=True) if b["label"] in SYMBOLS and boundary(p, b)
        ]
        if len(choices) != 1:
            return False
        owner = choices[0]
        return owner == other or (
            g.has_edge(n, owner) and facing(p, center(g.nodes[other]), g.nodes[owner])
        )
    return (
        d["label"] in SYMBOLS
        and g.nodes[other]["label"] == "connector"
        and boundary(center(g.nodes[other]), d)
    )


class EndpointTools(RobustTools):
    def _verify_patch(self, q, eid):
        verdict = super()._verify_patch(q, eid)
        if not verdict.supported:
            return verdict
        if not all(trusted(self._g, a, b) for a, b in ((q.u, q.v), (q.v, q.u))):
            return Verdict(supported=False, reason="insufficient endpoint localization")
        if q.operation == "add" and all(
            self._g.nodes[n]["label"] == "crossing" for n in (q.u, q.v)
        ):
            a, b = center(self._g.nodes[q.u])
            c, d = center(self._g.nodes[q.v])
            if any(
                min(a, c) < x + w
                and max(a, c) > x - w
                and min(b, d) < y + h
                and max(b, d) > y - h
                for x, y, w, h in json.loads(self._g.graph["symbol_interiors"])
            ):
                return Verdict(
                    supported=False, reason="detected symbol blocks direct link"
                )
        return verdict


class EndpointRun(RobustRun):
    verifier_class = EndpointTools

    def __init__(self, *args, hits, **kw):
        super().__init__(*args, **kw)
        self.g = localize(self.g, hits)
        self.policy_name = "Endpoint55"
