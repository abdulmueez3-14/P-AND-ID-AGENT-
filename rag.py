"""E4 and E5 retrieval is for ordering only. Only source traces can pass the gate."""

import argparse
from pathlib import Path
from typing import ClassVar

from PIL import Image
from pydantic import Field

from attachment import AttachmentVerifier
from experiment import load
from hybrid import Hybrid, StrategyPlanner, ranking
from observations import Model, Pair
from repair import center
from retrieval import Library
from visual_index import context, crop, direction


class Search(Model):
    pairs: tuple[Pair, ...] = Field(min_length=1, max_length=8)


class Retrieval(Model):
    pairs: list[dict]
    rerank: bool


class SearchTools(AttachmentVerifier):
    registry: ClassVar = {**AttachmentVerifier.registry, "visual_search": Search}

    def _visual_search(self, q, eid):
        g = self._g
        nodes = sorted({n for pair in q.pairs for n in (pair.u, pair.v)})
        if any(g.nodes[n]["label"] != "crossing" for n in nodes):
            raise ValueError("Expected crossing endpoints")
        pics = {n: crop(self._image, g.nodes[n]) for n in nodes}
        self.library.prepare([p for p, _ in pics.values()])
        pairs = []
        for pair in q.pairs:
            u, v = pair.u, pair.v
            ends = []
            for a, b in ((u, v), (v, u)):
                ray = direction(center(g.nodes[a]), center(g.nodes[b]))
                if ray == "?":
                    raise ValueError("Expected aligned pair")
                arms = context(g, a, b) if self.rerank else {}
                pic, region = pics[a]
                hits = self.library.search(pic, arms, ray, rerank=self.rerank)
                if not hits:
                    raise ValueError("No eligible visual reference")
                weight = sum(h["score"] for h in hits)
                support = sum(h["score"] for h in hits if ray in h["context"]) / max(
                    weight, 1e-8
                )
                ends.append(
                    {
                        "node": a,
                        "region": region,
                        "ray": ray,
                        "context": arms,
                        "hits": hits,
                        "support": support,
                    }
                )
            vote = sum(e["support"] for e in ends) / 2
            pairs.append(
                {
                    "u": u,
                    "v": v,
                    "ends": ends,
                    "priority": 1 - vote if g.has_edge(u, v) else vote,
                }
            )
        return Retrieval(pairs=pairs, rerank=self.rerank)


class RetrievalRun(Hybrid):
    verifier_class = SearchTools

    def __init__(self, *args, library, parent, rerank=False, **kw):
        super().__init__(*args, **kw)
        self.library = library
        library.check_target(parent, self.image)
        self.rerank = rerank
        self.policy_name = "E5" if rerank else "E4"
        self.searched = False
        self.votes = {}
        self.vote_version = None

    def tool(self, name, **args):
        if self.tools is None:
            self.tools = self.verifier_class(
                self.image,
                self.g,
                self.folder / "evidence",
                version=self.version,
                budget=self.budget - self.used,
            )
            self.tools.library = self.library
            self.tools.rerank = self.rerank
        return super().tool(name, **args)

    def pending(self):
        items = super().pending()
        if self.vote_version == self.version:

            def key(item):
                if ranking(self.g, item) <= 2:
                    return -2
                return -self.votes.get(item[2:4], 0.0)

            items.sort(key=key)
        return items

    def shortlist(self, pool):
        # Reserve two places for potential shortcuts even on dense plans.
        return pool[:6] + sorted(pool[6:], key=lambda i: i[1] != "remove")[:2]

    def plan(self, state):
        if not self.searched and not self.observations and state["remaining"] >= 3:
            queue = self.pending()
            if not any(ranking(self.g, item) <= 2 for item in queue):
                pool = [
                    item
                    for item in queue
                    if all(self.g.nodes[n]["label"] == "crossing" for n in item[2:4])
                ]
                if pool:
                    pairs = self.shortlist(pool)
                    self.searched = True
                    ev = self.tool(
                        "visual_search", pairs=[{"u": i[2], "v": i[3]} for i in pairs]
                    )
                    if ev["status"] != "ok":
                        return self.stop("retrieval failure")
                    rows = ev["result"]["pairs"]
                    self.votes = {(r["u"], r["v"]): r["priority"] for r in rows}
                    self.vote_version = self.version
                    best = max(rows, key=lambda r: r["priority"])
                    op = "remove" if self.g.has_edge(best["u"], best["v"]) else "add"
                    self.last += f". Reference vote for {op}: {best['priority']:.2f}; ordering only."
                    return self.state("plan")
        return super().plan(state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--budget", type=int, default=8)
    parser.add_argument("--rerank", action="store_true")
    a = parser.parse_args()
    image = Image.open(a.image).convert("L")
    system = RetrievalRun(
        image,
        load(a.candidate, image.size),
        a.out,
        StrategyPlanner(),
        a.budget,
        library=Library(),
        parent=a.image.parent.name + "/" + a.image.stem,
        rerank=a.rerank,
    )
    _, report = system.execute()
    print(report["policy"], report["stop"], report["version"])
