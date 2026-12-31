"""Validation only. Assess added detection coverage and false positives on Pahala."""

import json
import subprocess
from pathlib import Path

from audit510 import score
from geometry512 import refine, trace
from landmarks510 import POINTS
from phase511 import Detector, TorchSession, enhance, evaluate_windows, graph, sheet
from references512 import DEV

if __name__ == "__main__":
    with subprocess.Popen(
        ["py", "-3.12", "worker511.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        det = Detector()
        det.session = TorchSession(proc)
        det.session.index = 1
        for p in [*DEV, "Pahala/9", "Pahala/22", "Pahala/24"]:
            im = enhance(sheet(p))
            path = Path("runs/phase512") / p / "hits.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_text(json.dumps(det.predict(im)))
            hits = json.loads(path.read_text())
            for name, g in [
                ("old", graph(im, hits, 0.5, 0.25, 0.1)),
                ("new", trace(im, refine(im, hits))),
            ]:
                print(
                    p,
                    name,
                    len(g),
                    evaluate_windows(g, DEV[p]) if p in DEV else score(g, POINTS[p]),
                    flush=True,
                )
        proc.stdin.close()
        proc.wait()
