"""Opt-in learned queue. Reuse original images with isolated reviewer history."""

from annotate516 import serve
from annotate517 import FilteredStore
from io518 import CACHE, OUT


def experimental(cache=CACHE):
    store = FilteredStore(report=OUT, cache=cache)
    for r in store.queue.values():
        r["version"] = "5.18 experimental"
    return store


if __name__ == "__main__":
    serve(experimental(), 8518)
