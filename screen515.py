"""Screen reviewed real-project sheets, keeping entire related projects together."""

import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from collect515 import ROOT, pdf

OUT = Path("results/phase515")
# One-based source page ranges, checked against project indexes and thumbnails.
# PEFS are separate engineering flow schemes. Never pool them into the strict count.
ROSTER = {
    "ad4": ("Yadadri", "PID", "83-84"),
    "ab5": ("Lower Poplar", "PID", "27-30"),
    "ab2": ("Copper Cove", "PID", "46-48"),
    "ac0": ("Millidgeville", "PID", "122-127"),
    "a4": ("Polokwane", "PID", "7-61"),
    "ac6": ("Winnipeg", "PID", "2,7-9"),
    "ac1": ("Winnipeg", "PID", "1"),
    "e4": ("Winkler", "PID", "142-161"),
    "q1": ("Woodfibre LNG", "PID", "1139-1144"),
    "z3": ("Gunlock", "PID", "110,112"),
    "Pahala": ("Pahala", "PID", "9-25"),
    "Virden": ("Virden", "PID", "5-14"),
    "RuttanVerified": ("Ruttan", "PID", "50-51"),
    "a0": ("San Diego PS1", "PID", "320-324"),
    "a5": ("Chino Valley", "PID", "36-40"),
    "c1": ("Yadadri", "PID", "66-67"),
    "c2": ("Khurja", "PID", "2-3"),
    "c5": ("Wanakbori", "PID", "2-3"),
    "d14": ("Roca Honda", "PID", "6-11"),
    "g0": ("Peterhead", "PID", "41-81"),
    "g2": ("Peterhead", "PEFS", "15-25"),
    "g4": ("Peterhead", "PEFS", "87-128"),
    "n1": ("Peterhead", "PEFS", "7-8"),
    "j0": ("Waskada", "PID", "1-22,24-25"),
    "k0": ("Yuengling", "PID", "77"),
    "k4": ("Howard Curren", "PID", "90-99"),
    "ad1": ("O Fallon", "PID", "72-75"),
    "ab3": ("Tulsa Third River", "PID", "51"),
    "an0": ("Souris", "PID", "184-191"),
    "b3": ("Thompson", "PID", "118-127"),
    "m1": ("Lynnwood", "PID", "32-33"),
    "ac3": ("Gameti", "PID", "39-47"),
    "be3": ("King County South", "PID", "16-21"),
    "bd1": ("Owosso", "PID", "12"),
    "bd3": ("Cambria", "PID", "28-57"),
    "bg0": ("WSSU", "PID", "4-5"),
    "bg5": ("Lower Greasewood", "PID", "73-74"),
    "bh0": ("Rancho Murieta", "PID", "46"),
    "bh2": ("Palm Coast", "PID", "133-140"),
    "bj0": ("Model City", "PID", "63-75"),
    "bj1": ("Valdosta", "PID", "91-102"),
    "bj3": ("Salem Indiana", "PID", "120-124"),
    "bj4": ("Lebanon", "PID", "72-75"),
    "bk1": ("Heritage Ranch", "PID", "26-28"),
    "bl3": ("Tallevast", "PID", "94-103"),
    "bp0": ("Stockton Delta", "PID", "126-164"),
    "bp2": ("Giant Mine", "PID", "4-39"),
    "bp4": ("Idyllwild", "PID", "40-52"),
    "bq4": ("North Cultus", "PID", "113-133"),
    "cb0": ("Norman Wells", "PID", "42-43"),
    "cb1": ("Inuvik", "PID", "186"),
    "cb4": ("Prairie Creek", "PID", "11"),
    "ca1": ("Iqaluit", "PID", "70-76,129,307-313"),
    "bg3": ("Roxana", "PID", "146-147"),
    "cg2": ("Flint", "PID", "85-91"),
    "ci3": ("OR Tambo", "PID", "1"),
    "cl4": ("Heritage Ranch", "PID", "69-88"),
    "cl5": ("West Nyack", "PID", "69-70"),
    "bd4": ("Lacey", "PID", "33-38"),
    "bn0": ("Preble County", "PID", "99-105"),
    "dc1": ("Des Moines", "PID", "51-56"),
    "da4": ("Cayucos", "PID", "44-45"),
    "da0": ("Cypress Ridge", "PID", "184"),
    "cj2": ("KSM", "PID", "79-83"),
    "db1": ("East Greenwich", "PID", "18-19"),
    "cb5": ("Gahcho Kue", "PID", "136-141"),
    "i0": ("White Rose", "PID", "22-34,37-39,47-52,54,56-58,60-65,67-68"),
}
HOLD = {
    "dc1": {53, 54},
    "cj2": {82, 83},
    "ca1": {307, 308, 309, 310, 311, 312, 313},
    "bd4": {34, 35},
    "bp2": {7, 9, 13, 14, 18, 19, 20, 21},
    "bp4": {47, 49},
    "bq4": {124, 127},
    "bd3": {43, 46, 51},
    "bj1": {92, 99, 100},
    "be3": {18, 19, 20, 21},
    "bj0": {75},
    "ab5": {29},
    "a4": {10, 12, 14, 18, 20, 23, 26, 27, 32, 33, 34, 35, 40, 45, 49, 50, 55, 57},
    "e4": {149, 156},
    "q1": {1141},
    "j0": {12, 17, 20},
    "i0": {24, 26, 27, 30, 32, 38, 39, 52},
    "g0": {80},
    "g4": {126},
}


def pages(spec):
    for part in spec.split(","):
        bounds = part.split("-")
        yield from range(int(bounds[0]), int(bounds[-1]) + 1)


def features(im):
    # Remove most borders and title blocks. Compare ink in multiple orientations.
    x = cv2.resize(im, (384, 384), interpolation=cv2.INTER_AREA)
    ink = 255 - x[38:342, 28:320]
    f = cv2.resize(ink, (48, 48), interpolation=cv2.INTER_AREA).astype("float32")
    f -= f.mean()
    return f / max(float(np.linalg.norm(f)), 1e-6)


def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(name, rows):
    with (OUT / name).open("w", newline="", encoding="utf8") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def render(p):
    scale = 1600 / max(p.rect.width, p.rect.height)
    pix = p.get_pixmap(
        matrix=pdf.Matrix(scale, scale), colorspace=pdf.csGRAY, alpha=False
    )
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)


def similarity(bank):
    a = np.stack(bank)
    sim = np.maximum.reduce(
        [
            a.reshape(len(a), -1) @ np.rot90(a, k, axes=(1, 2)).reshape(len(a), -1).T
            for k in range(4)
        ]
    )
    np.fill_diagonal(sim, -2)
    return sim


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / "sources.csv").open(encoding="utf8") as stream:
        sources = {r["key"]: r for r in csv.DictReader(stream)}
    rows = []
    bank = []
    known = set()
    for key, (site, kind, spec) in ROSTER.items():
        prior = key in ("Pahala", "Virden", "RuttanVerified")
        path = (Path("data/industrial") if prior else ROOT) / (key + ".pdf")
        src = sources[key]
        if not src["sha256"] or fingerprint(path) != src["sha256"]:
            raise ValueError(key)
        with pdf.open(path) as d:
            if d.needs_pass or d.is_repaired:
                raise ValueError(key)
            for i in pages(spec):
                p = d[i - 1]
                cache = ROOT / "qa" / src["sha256"] / f"{i}.png"
                if cache.exists() and "--fresh" not in sys.argv:
                    im = cv2.imdecode(
                        np.frombuffer(cache.read_bytes(), np.uint8),
                        cv2.IMREAD_GRAYSCALE,
                    )
                else:
                    im = render(p)
                    cache.parent.mkdir(exist_ok=True, parents=True)
                    cache.write_bytes(cv2.imencode(".png", im)[1].tobytes())
                sha = hashlib.sha256(im.tobytes()).hexdigest()
                den = float((im < 195).mean())
                why = ""
                if key == "bn0":
                    why = "pdf_warning"
                elif i in HOLD.get(key, set()):
                    why = "repeat_or_variant"
                elif sha in known:
                    why = "identical"
                elif den < 0.002 or den > 0.48:
                    why = "ink_review"
                known.add(sha)
                bank.append(features(im))
                rows.append(
                    {
                        "source": key,
                        "page": i,
                        "project": site,
                        "kind": kind,
                        "history": "prior" if prior else "new",
                        "image_sha256": sha,
                        "width": im.shape[1],
                        "height": im.shape[0],
                        "ink": round(den, 5),
                        "status": why,
                    }
                )
    sim = similarity(bank)
    keep = []
    for i, row in enumerate(rows):
        j = int(sim[i].argmax())
        row["nearest"] = str(rows[j]["source"]) + "/" + str(rows[j]["page"])
        row["similarity"] = round(float(sim[i, j]), 5)
        if not row["status"] and keep and sim[i, keep].max() >= 0.86:
            row["status"] = "similar_layout"
        if not row["status"]:
            row["status"] = "accepted" if row["kind"] == "PID" else "separate_PEFS"
            keep.append(i)
    write("screen.csv", rows)
    good = [r for r in rows if r["status"] == "accepted"]
    write("manifest.csv", good)
    print(
        Counter(r["status"] for r in rows),
        len({r["project"] for r in good}),
        Counter(r["history"] for r in good),
    )
    print(Counter(r["project"] for r in good))
    write(
        "projects.csv",
        [
            {"project": k, "drawings": v}
            for k, v in Counter(r["project"] for r in good).most_common()
        ],
    )


if __name__ == "__main__":
    main()
