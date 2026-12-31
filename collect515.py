"""Local acquisition of public project documents. No auto-admission."""

import csv
import hashlib
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf as pdf

ROOT = Path("data/industrial515")
RX = re.compile(
    r"\bP\s*(?:&|AND|\+)\s*I\s*\.?D\b|(?:PIPING|PROCESS)\s+(?:AND|&)\s+INSTRUMENT(?:ATION)?\s+(?:DIA|DRAW|FLOW)",
    re.IGNORECASE,
)


def fetch(pair):
    name, url = pair
    p = ROOT / (name + ".pdf")
    if p.exists() and b"%%EOF" not in p.read_bytes()[-2048:]:
        p.replace(p.with_suffix(".part"))
    if not p.exists():
        tmp = p.with_suffix(".part")
        r = subprocess.run(
            [
                "curl.exe",
                "-fLsS",
                "--connect-timeout",
                "35",
                "--max-time",
                "1200",
                "--max-filesize",
                "450000000",
                "-o",
                str(tmp),
                url,
            ],
            capture_output=True,
            check=False,
        )
        if r.returncode or not tmp.exists() or tmp.stat().st_size < 8:
            print(name, "failed", r.stderr[:95])
            return
        if b"%%EOF" not in tmp.read_bytes()[-2048:]:
            print(name, "short")
            return
        with pdf.open(tmp, filetype="pdf") as doc:
            if not len(doc) or doc.is_repaired or doc.needs_pass:
                print(name, "invalid")
                return
        tmp.replace(p)
    print(name, p.stat().st_size)
    subprocess.run(
        [sys.executable, "-c", f"from collect515 import index; index({name!r})"],
        check=True,
    )


def index(name):
    p = ROOT / (name + ".pdf")
    if not p.exists():
        return
    with pdf.open(p) as doc:
        nums = []
        with p.with_suffix(".txt").open("w", encoding="utf8") as f:
            for page in doc:
                t = " ".join(page.get_text().split())
                if RX.search(t):
                    nums.append(page.number + 1)
                print(t, file=f)
        print(name, len(doc), len(nums), nums[:30])
    with p.open("rb") as f:
        p.with_suffix(".sha").write_text(hashlib.file_digest(f, "sha256").hexdigest())


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 2 and (ROOT / (sys.argv[1] + ".json")).exists():
        urls = json.loads((ROOT / (sys.argv[1] + ".json")).read_text())
    else:
        with Path("results/phase515/sources.csv").open(encoding="utf8") as f:
            ledger = {r["key"]: r for r in csv.DictReader(f)}
        urls = {
            k: r["url"]
            for k, r in ledger.items()
            if k not in {"Pahala", "Virden", "RuttanVerified"}
            and r["decision"] == "reviewed_subset"
            and (len(sys.argv) == 1 or k in sys.argv[1:])
        }
    if not urls:
        raise ValueError("No matching reviewed sources")
    if any(
        not re.fullmatch("[a-z]+[0-9]+", k) or not u.startswith("https://")
        for k, u in urls.items()
    ):
        raise ValueError("Check source key and URL")
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, urls.items()))
