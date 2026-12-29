"""Phase 3.5. Constrained strategy selection with immediate evidence verification."""

import argparse
from collections import Counter
from pathlib import Path

from PIL import Image

from agent import Run, issues
from attachment import SYMBOLS, AttachmentVerifier
from enhanced import proposals
from experiment import load
from planner import LocalPlanner
from repair import center


class PilotPlanner(LocalPlanner):
    system = """You are the single P&ID repair planner. Select a bounded investigation strategy by letter.
The executor ranks hypotheses within your selected strategy, traces the source and immediately
verifies supported proposals. You cannot commit edits. Prioritize explicit contradictions:
a port touching a unique symbol, a skipped point, a dangling endpoint, then possible missing
branches. If earlier investigations were inconclusive consider changing focus. Use balanced
for mixed evidence. Favor missing branches over speculative removals. Leave uncertain edits for review."""


class StrategyPlanner(LocalPlanner):
    system = """Plan a bounded P&ID investigation. Return one strategy letter.
A means balanced. B prioritizes missing connections and C prioritizes possible false links.
Use the graph signals, not the raw number of possible links. A straight degree-two crossing
can indicate a missing branch. A link joining two corners can be a shortcut. Skipped
points or overfull crossings suggest removal. Dangling ports suggest addition.
When evidence conflicts or neither direction has a concrete signal, select balanced.
After edits reassess the remaining graph. Never choose an edit directly."""


def ranking(g, item):
    rank, op, u, v, reason = item
    degrees = [g.degree(u), g.degree(v)]
    if reason == "symbol contact":
        return 0
    if reason == "skips point":
        return 1
    if reason in ("dangling", "port excess"):
        return 2
    if op == "add":
        return rank
    if reason == "overfull":
        return 5
    if degrees == [3, 3]:
        for n, other in ((u, v), (v, u)):
            arms = [center(g.nodes[k]) for k in g[n] if k != other]
            if len(arms) != 2 or arms[0][0] == arms[1][0] or arms[0][1] == arms[1][1]:
                return 9
        return 6
    return 9


class Hybrid(Run):
    verifier_class = AttachmentVerifier

    def __init__(self, *args, ranked=True, attachments=True, **kw):
        super().__init__(*args, **kw)
        self.ranked = ranked
        self.attachments = attachments
        self.policy_name = (
            "hybrid" if self.planner else "ranked" if ranked else "fixed_contact"
        )
        self.refined = isinstance(self.planner, StrategyPlanner)
        if self.refined:
            self.policy_name = "adaptive"
        self.strategy = None
        self.decisions = 0
        self.initial_strong = False

    def pending(self):
        queue = issues(self.g)
        if self.attachments:
            for action, u, v in proposals(self.g):
                if action == "attach" and self.g.nodes[v]["label"] in SYMBOLS:
                    queue.append((-1, "add", u, v, "symbol contact"))
        queue = [i for i in queue if tuple(sorted(i[2:4])) not in self.tried]
        if not self.ranked:
            return sorted(queue)

        def order(item):
            score = ranking(self.g, item)
            # Structural contradictions outrank speculative links for every strategy.
            if (
                score >= 3
                and self.strategy in ("add", "remove")
                and self.strategy != item[1]
            ):
                score += 4
            return score, item

        return sorted(queue, key=order)

    def plan(self, state):
        left = state["remaining"]
        if not left:
            return self.stop("budget")
        if self.observations:
            self.item = next(iter(self.observations.values()))[0]
            action = "verify"
        else:
            if left < 2:
                return self.stop("insufficient budget")
            queue = self.pending()
            if not queue:
                return self.stop("queue empty")
            counts = Counter(i[-1] for i in queue)
            strong = any(ranking(self.g, i) <= 2 for i in queue)
            if self.planner and (
                self.strategy is None
                or (self.decisions == 1 and self.initial_strong and not strong)
            ):
                text = f"Budget {left}. Counts {dict(counts)}. Previous observation: {self.last}"
                if self.refined:
                    signals = Counter(ranking(self.g, i) for i in queue)
                    text += f" Straight branch candidates={signals[3]}, links between two corners={signals[6]}. Next anomaly={queue[0][-1]}."
                choices = [
                    "balanced anomaly priority",
                    "prioritize missing branches",
                    "prioritize suspect existing links",
                ]
                try:
                    index, stats = self.planner.choose(text, choices)
                    if type(index) is not int or index not in range(3):
                        raise ValueError("Invalid strategy")
                except (OSError, RuntimeError, TypeError, ValueError, KeyError) as exc:
                    self.history.append({"planner_error": str(exc)})
                    return self.stop("planner failure")
                self.strategy = ("balanced", "add", "remove")[index]
                self.decisions += 1
                self.initial_strong = strong
                self.history.append(
                    {
                        "strategy": self.strategy,
                        "summary": text,
                        "menu": choices,
                        **stats,
                    }
                )
                queue = self.pending()
            self.item = queue[0]
            action = "trace"
        _, op, u, v, reason = self.item
        expected = (
            "gate decision"
            if action == "verify"
            else "visible port and incoming line"
            if reason == "symbol contact"
            else "line support or interruption"
        )
        self.history.append(
            {
                "plan": f"{action} {op} {u} {v}",
                "strategy_active": self.strategy,
                "hypothesis": reason,
                "expected": expected,
                "remaining": left,
            }
        )
        return self.state(action)

    def trace(self, state):
        _, _, u, v, reason = self.item
        if reason != "symbol contact":
            return super().trace(state)
        event = self.tool("inspect_attachment", u=u, v=v)
        self.tried.add(tuple(sorted((u, v))))
        if event["status"] != "ok":
            self.defer(self.item, event["error"])
        else:
            self.observations[u, v] = (self.item, event)
            self.last = "contact examined"
        return self.state("plan")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--budget", type=int, default=8)
    parser.add_argument("--rules", action="store_true")
    args = parser.parse_args()
    pic = Image.open(args.image).convert("L")
    controller = Hybrid(
        pic,
        load(args.candidate, pic.size),
        args.out,
        None if args.rules else StrategyPlanner(),
        args.budget,
    )
    _, report = controller.execute()
    print(report["stop"], report["calls"], report["version"])
