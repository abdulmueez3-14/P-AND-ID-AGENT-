"""Verify missing symbol-to-port links using graph and source-image evidence."""

from typing import ClassVar

import numpy as np

import observations as obs
from enhanced import WIRE, boundary
from pid_tools import bbox
from repair import center
from verification import Verifier, ray

SYMBOLS = {"valve", "general", "tank", "instrumentation", "pump", "arrow"}


class Contact(obs.File, obs.Pair):
    choices: list[str]
    degree: int
    facing: bool
    line_support: float
    symbol_ink: int
    contact_visible: bool


class AttachmentVerifier(Verifier):
    registry: ClassVar = {**Verifier.registry, "inspect_attachment": obs.Pair}

    def _inspect_attachment(self, q, eid):
        g = self._g
        if (
            self._validation.errors
            or g.nodes[q.u]["label"] != "connector"
            or g.nodes[q.v]["label"] not in SYMBOLS
        ):
            raise ValueError("Expected a connector and a supported symbol")
        p = center(g.nodes[q.u])
        x, y = p
        choices = sorted(
            n for n, d in g.nodes(data=True) if d["label"] in SYMBOLS and boundary(p, d)
        )
        l, t, r, b = map(round, bbox(g.nodes[q.v]))
        if l >= r or t >= b:
            raise ValueError("Degenerate symbol")
        region = (
            max(0, min(l, x) - 24),
            max(0, min(t, y) - 24),
            min(self._image.width, max(r, x) + 25),
            min(self._image.height, max(b, y) + 25),
        )
        file = self._save(region, eid)
        facing = False
        support = 0.0
        if g.degree(q.u) == 1:
            n = next(iter(g[q.u]))
            a, c = center(g.nodes[n])
            if g.nodes[n]["label"] in WIRE:
                facing = (c == y and ((x == l and a < x) or (x == r and a > x))) or (
                    a == x and ((y == t and c < y) or (y == b and c > y))
                )
                if facing:
                    support = ray(self._pixels, p, (a, c)) or 0.0
        # Require separate ink inside the symbol away from the incoming line.
        mask = self._pixels[t:b, l:r] < 128
        yy, xx = np.nonzero(mask)
        off_line = np.abs((yy + t - y) if x in (l, r) else (xx + l - x)) > 4
        return Contact(
            **file.model_dump(),
            u=q.u,
            v=q.v,
            choices=choices,
            degree=g.degree(q.u),
            facing=facing,
            line_support=support,
            symbol_ink=int(off_line.sum()),
            contact_visible=self._visible(p) and bool((~mask).any()),
        )

    def _verify_patch(self, q, eid):
        if not isinstance(self._records.get(q.evidence_id), Contact):
            return super()._verify_patch(q, eid)
        evidence = self._evidence(q.evidence_id)
        reason = None
        if q.base_version != self._version or (q.u, q.v) != (evidence.u, evidence.v):
            reason = "stale or mismatched contact"
        elif q.operation != "add" or q.edge_label != "solid":
            reason = "only solid attachment addition supported"
        elif (
            self._g.has_edge(q.u, q.v)
            or evidence.degree != 1
            or evidence.choices != [q.v]
        ):
            reason = "occupied or ambiguous port"
        elif (
            not evidence.facing
            or not evidence.contact_visible
            or evidence.line_support < 0.40
            or evidence.symbol_ink < 12
        ):
            reason = "insufficient port or symbol evidence"
        return obs.Verdict(
            supported=reason is None,
            reason=reason or "unique visible contact with incoming line",
        )
