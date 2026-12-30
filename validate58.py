from collections import Counter

from dev57 import assess
from dev58 import inputs
from repair58 import lift

totals = Counter()
for parent, im, g, hits, scores, gold in inputs():
    final, ev = lift(g, im, hits, scores)
    st = assess(gold, g, final)
    totals.update(
        {
            k: st[k]
            for k in ("missing", "extra", "restored", "harm", "node_gain", "node_harm")
        }
    )
    totals.update(drawings=1, checks=len(ev))
    if ev:
        print(
            parent,
            len(ev),
            st["restored"],
            st["harm"],
            st["node_gain"],
            st["node_harm"],
            flush=True,
        )
print(totals)
