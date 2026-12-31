"""Draw score-hidden crops from the original queue excluding earlier sampled sheets."""

import csv

from audit516 import REPORT, audit, panel
from cad517 import CACHE
from cad517 import REPORT as OUT


def check_cache():
    folder = CACHE / "check"
    folder.mkdir(exist_ok=True)
    return folder


if __name__ == "__main__":
    with (REPORT / "sample.csv").open() as f:
        seen = {r["sheet"] for r in csv.DictReader(f)}
    panel([(k, e) for k, e in audit() if k not in seen], 51701, 96, OUT, CACHE)
    check = OUT / "check"
    check.mkdir(exist_ok=True)
    with (OUT / "sample.csv").open() as f:
        excluded = seen | {r["sheet"] for r in csv.DictReader(f)}
    panel(
        [(k, e) for k, e in audit() if k not in excluded],
        51702,
        72,
        check,
        check_cache(),
    )
