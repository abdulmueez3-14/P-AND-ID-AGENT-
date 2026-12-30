from collections import Counter

from dev57 import assess
from dev58 import inputs
from repair59 import lift

if __name__ == "__main__":
    totals = Counter()
    for parent, im, g, hits, scores, gold in inputs():
        final, events = lift(g, im, hits, scores, True)
        st = assess(gold, g, final)
        totals.update(
            {
                k: st[k]
                for k in (
                    "missing",
                    "extra",
                    "restored",
                    "removed",
                    "harm",
                    "node_gain",
                    "node_harm",
                )
            }
        )
        totals.update(drawings=1, checks=len(events))
        if events:
            print(
                parent,
                len(events),
                st["restored"],
                st["removed"],
                st["harm"],
                st["node_gain"],
                st["node_harm"],
                flush=True,
            )
    print(totals)
