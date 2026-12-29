"""One LangGraph decision node with deterministic tools and a fail-closed gate."""

import argparse
import json
import time
from pathlib import Path
from typing import TypedDict

import networkx as nx
from langgraph.graph import END, START, StateGraph
from PIL import Image, ImageDraw

from enhanced import proposals
from experiment import load
from planner import LocalPlanner
from repair import center
from robust import priority, suspect_segments
from verification import Verifier


class State(TypedDict):
    route: str
    remaining: int
    version: int


def issues(g):
    """Deterministic candidate-only screen shared by both arms."""
    queue = []
    for rank, u, v, via in suspect_segments(g):
        x, y = center(g.nodes[u])
        X, Y = center(g.nodes[v])
        if x != X and y != Y or abs(x - X) + abs(y - Y) < 10:
            continue
        queue.append(
            (
                rank if rank < 5 else 7,
                "remove",
                u,
                v,
                "skips point" if via else "overfull" if rank == 1 else "possible extra",
            )
        )
    for action, u, v in proposals(g):
        if action == "attach":
            continue
        x, y = center(g.nodes[u])
        X, Y = center(g.nodes[v])
        if x != X and y != Y:
            continue
        score = priority(g, (action, u, v))
        queue.append(
            (
                score + 1,
                "add" if action == "trace" else "remove",
                u,
                v,
                "port excess"
                if action == "remove"
                else "dangling"
                if score == 1
                else "unused ray",
            )
        )
    return sorted(queue)


class Run:
    verifier_class = Verifier
    policy_name = None

    def __init__(self, image, candidate, out, planner=None, budget=8):
        if type(budget) is not int or not 0 <= budget <= 128:
            raise ValueError("Budget must be 0..128")
        self.image = image
        self.g = candidate.copy()
        self.folder = Path(out)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.planner = planner
        self.budget = budget
        self.used = 0
        self.version = 0
        self.tried = set()
        self.queries = {}
        self.observations = {}
        self.review = []
        self.history = []
        self.patches = []
        self.reason = ""
        self.tools = None
        self.last = "start"

    def state(self, route):
        return State(
            route=route, remaining=self.budget - self.used, version=self.version
        )

    def stop(self, reason):
        self.reason = reason
        return self.state("end")

    def tool(self, name, **args):
        if self.used >= self.budget:
            raise RuntimeError("Budget exceeded")
        if self.tools is None:
            self.tools = self.verifier_class(
                self.image,
                self.g,
                self.folder / "evidence",
                version=self.version,
                budget=self.budget - self.used,
            )
        self.used += 1
        event = self.tools.call(name, **args)
        self.history.append({"session": self.tools.directory.name, **event})
        return event

    def start(self, state):
        if not self.budget:
            return self.stop("budget")
        ev = self.tool("validate_graph")
        if ev["status"] != "ok" or ev["result"]["errors"]:
            return self.stop("invalid graph")
        return self.state("plan")

    def pending(self):
        return [
            item
            for item in issues(self.g)
            if tuple(sorted(item[2:4])) not in self.tried
        ]

    def plan(self, state):
        left = state["remaining"]
        if left <= 0:
            return self.stop("budget")
        queue = self.pending()
        if not queue and not self.observations:
            return self.stop("queue empty")
        options = []
        for pair, (item, ev) in list(self.observations.items())[:16]:
            seg = ev["result"]["segments"][0]
            options.append(
                (
                    "verify",
                    item,
                    f"verify {item[1]} {pair}: {seg['pattern']} coverage={seg['coverage']:.2f} gap={seg['max_gap']} blockers={len(ev['result']['blockers'])}",
                )
            )
        for item in queue[:4]:
            _rank, op, u, v, reason = item
            pair = (u, v)
            desc = (
                f"{op} {u} {v} degrees {self.g.degree(u)},{self.g.degree(v)} {reason}"
            )
            if pair in self.queries:
                desc += f" context={self.queries[pair]}"
            if left >= 2:
                options.append(("trace", item, "trace " + desc))
            if left >= 3 and pair not in self.queries:
                options.append(("query", item, "query " + desc))
        if not options:
            return self.stop("insufficient budget")
        options.append(("end", None, "stop for human review"))
        summary = f"Remaining calls {left}. Pending {len(queue)}. Last observation: {self.last}"
        stats = {}
        if self.planner is None:
            idx = 0
        else:
            try:
                idx, stats = self.planner.choose(summary, [o[2] for o in options])
                if type(idx) is not int or not 0 <= idx < len(options):
                    raise ValueError("Invalid selection")
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
                self.history.append({"planner_error": str(exc)})
                return self.stop("planner failure")
        action, item, description = options[idx]
        self.history.append(
            {
                "plan": description,
                "menu": [o[2] for o in options],
                "summary": summary,
                "expected": {
                    "trace": "source continuity or gap",
                    "query": "local topology",
                    "verify": "verified evidence or veto",
                    "end": "review",
                }[action],
                "hypotheses": ["connection present", "connection absent", "uncertain"],
                **stats,
            }
        )
        if action == "end":
            return self.stop("planner abstained")
        self.item = item
        return self.state(action)

    def query(self, state):
        _, _, u, v, _ = self.item
        event = self.tool("query_graph", node=u, target=v, depth=2)
        if event["status"] == "ok":
            result = event["result"]
            self.last = f"two-hop nodes={len(result['nodes'])}, path={result['path']}"
        else:
            self.last = "query failed"
        self.queries[u, v] = self.last
        return self.state("plan")

    def defer(self, item, reason):
        self.review.append({"pair": item[2:4], "hypothesis": item[1], "reason": reason})
        self.last = reason

    def trace(self, state):
        _, op, u, v, _ = self.item
        ev = self.tool("trace_connection", u=u, v=v)
        self.tried.add(tuple(sorted((u, v))))
        if ev["status"] != "ok":
            self.defer(self.item, ev["error"])
        else:
            t = ev["result"]
            seg = t["segments"][0]
            self.last = f"{op} {u} {v}: {seg['pattern']}, coverage {seg['coverage']:.2f}, blockers {len(t['blockers'])}"
            if not t["endpoints_visible"] or (
                op == "add" and (t["blockers"] or seg["pattern"] == "uncertain")
            ):
                self.defer(self.item, "inconclusive: " + self.last)
            elif op == "remove" and not t["blockers"] and seg["coverage"] >= 0.35:
                self.defer(self.item, "source supports keeping edge: " + self.last)
            else:
                self.observations[u, v] = (self.item, ev)
        return self.state("plan")

    def verify(self, state):
        _, op, u, v, _ = self.item
        _, ev = self.observations.pop((u, v))
        label = (
            (
                "solid"
                if ev["tool"] == "inspect_attachment"
                else ev["result"]["segments"][0]["pattern"]
            )
            if op == "add"
            else next(iter(self.g[u][v].values()))["edge_label"]
        )
        patch = {
            "u": u,
            "v": v,
            "operation": op,
            "edge_label": label,
            "base_version": self.version,
            "evidence_id": ev["evidence_id"],
        }
        decision = self.tool("verify_patch", **patch)
        if decision["status"] != "ok" or not decision["result"]["supported"]:
            self.defer(self.item, decision.get("error") or decision["result"]["reason"])
            return self.state("plan")
        self.patch = {**patch, "approval": decision["evidence_id"]}
        return self.state("commit")

    def commit(self, state):
        p = self.patch
        if state["version"] != p["base_version"] or self.version != state["version"]:
            return self.stop("stale patch")
        g = self.g.copy()
        if p["operation"] == "add":
            g.add_edge(p["u"], p["v"], edge_label=p["edge_label"])
        else:
            g.remove_edge(p["u"], p["v"])
        self.g = g
        self.version += 1
        self.patches.append(p)
        self.last = f"committed {p['operation']} {p['u']} {p['v']}"
        self.tools = None
        self.queries.clear()
        for item, _ in self.observations.values():
            self.defer(item, "superseded evidence")
        self.observations.clear()
        return self.state("plan")

    def execute(self, export=True):
        start = time.perf_counter()
        workflow = StateGraph(State)
        names = ("start", "plan", "query", "trace", "verify", "commit")
        for name in names:
            workflow.add_node(name, getattr(self, name))
        workflow.add_edge(START, "start")
        for name in names:
            workflow.add_conditional_edges(
                name, lambda s: s["route"], {**{n: n for n in names}, "end": END}
            )
        workflow.compile().invoke(
            self.state("start"), {"recursion_limit": 5 * self.budget + 10}
        )
        elapsed = time.perf_counter() - start
        if self.reason != "invalid graph":
            for item in self.pending() + [
                item for item, _ in self.observations.values()
            ]:
                self.defer(item, self.reason)
        report = {
            "stop": self.reason,
            "budget": self.budget,
            "calls": self.used,
            "version": self.version,
            "policy": self.policy_name or ("E3" if self.planner is not None else "E2"),
            "elapsed": elapsed,
            "patches": self.patches,
            "review": self.review,
            "events": self.history,
        }
        (self.folder / "report.json").write_text(
            json.dumps(report, indent=2), encoding="utf8"
        )
        if export:
            nx.write_graphml(self.g, self.folder / "final.graphml")
            canvas = self.image.convert("RGB")
            draw = ImageDraw.Draw(canvas)
            committed = {p["evidence_id"] for p in self.patches}
            for event in self.history:
                if (
                    event.get("tool") in {"trace_connection", "inspect_attachment"}
                    and event["status"] == "ok"
                ):
                    draw.rectangle(
                        event["result"]["region"],
                        outline="green"
                        if event["evidence_id"] in committed
                        else "orange",
                        width=4,
                    )
            canvas.thumbnail((2400, 1800))
            canvas.save(self.folder / "overlay.png")
        return self.g, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--budget", type=int, default=8)
    parser.add_argument("--fixed", action="store_true")
    args = parser.parse_args()
    image = Image.open(args.image).convert("L")
    run = Run(
        image,
        load(args.candidate, image.size),
        args.out,
        None if args.fixed else LocalPlanner(),
        args.budget,
    )
    _, report = run.execute()
    print(report["stop"], report["calls"], report["version"])
