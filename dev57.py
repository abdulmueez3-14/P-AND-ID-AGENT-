"""Screen proposed junction additions on validation only."""

import json
from pathlib import Path

from PIL import Image

from cohort import cohort
from detect56 import Detector
from experiment import elements, load
from extract5 import aligned_edges
from graph56 import graph
from prepare import ROOT, split
from repair57 import lift, scan
from stress import measure


def assess(gold, base, after):
    ref, before = aligned_edges(gold, base)
    _, final = aligned_edges(gold, after)
    n, e = elements(ref)
    bn, be = elements(before)
    fn, fe = elements(final)

    def f1(t, p):
        return 2 * (t & p).total() / (t.total() + p.total()) if t or p else 1.0

    return dict(
        initial=f1(e, be),
        final=f1(e, fe),
        node=f1(n, fn),
        missing=(e - be).total(),
        extra=(be - e).total(),
        node_harm=((fn - n) - (bn - n)).total() + ((bn & n) - fn).total(),
        node_gain=((n - bn) & fn).total(),
        **measure(e, be, fe),
    )


if __name__ == "__main__":
    det = Detector()
    for name in cohort(26):
        path = ROOT / name
        parent = path.parent.name + "/" + path.stem
        assert split(parent) == "validation"
        im = Image.open(path).convert("L")
        directory = Path("runs/dev57") / parent
        directory.mkdir(exist_ok=True, parents=True)
        hitsfile = Path("runs/dev56") / (parent + ".json")
        hits = (
            json.loads(hitsfile.read_text()) if hitsfile.exists() else det.predict(im)
        )
        base = graph(im, hits, 0.5, 0.25, 0.1)
        scores = scan(det, im, hits)
        result, ev = lift(base, im, hits, scores)
        (directory / "scan.json").write_text(json.dumps([hits, scores, ev]))
        stats = assess(load(path.with_suffix(".graphml"), im.size), base, result)
        print(
            parent,
            stats["restored"],
            stats["harm"],
            stats["node_harm"],
            len(ev),
            flush=True,
        )
