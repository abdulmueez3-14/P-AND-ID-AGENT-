# Phase 5.17 | Filtering real drawing proposals

The filtered queue is an optional first pass for reviewers. Keep the full 5.16 queue available for omissions. Each version has separate decisions. Do not count the same path twice across versions.

## Method

For each of the original 510 raster images, cad517.py checks source hashes and maps native PDF strokes, rectangles and curved paths into the rotated display coordinates. 452 sheets contained qualifying strokes and 422 had curved symbol candidates. Equipment detection is geometric. It looks for rectangular outlines, possible instrument or equipment ports near the center of curved sides and wide strokes. It does not classify equipment or recover CAD layers. A curved symbol alone cannot identify a port.

filter517.py measures perpendicular runs, parallel rules, continuity and opposite sides in raster space. The strict variant also defers repeated rules and lines that continue through crossings. This suppressed plausible manifold connections in development. The default protects heavy native strokes and apparent ports at closed outlines, and defers long likely enclosures with parallel sides and native or broken-line evidence. Scans without vector evidence still receive raster checks. The decisions file includes both variants and evidence flags.

| Queue | Suggestions | Sheets with suggestions |
|---|---:|---:|
| Original 5.16 | 10,519 | 496 |
| Conservative 5.17 | 7,718 | 488 |

The 2,801 deferrals include 2,537 apparent closed outlines and 264 long enclosure candidates. A 26.6% smaller queue does not measure false positives. All deferred IDs remain available in 5.16. Check the 22 empty sheets manually.

## Paired visual checks

Samples were drawn uniformly by candidate from 5.16, excluding previously sampled sheets. The original 48-crop pilot informed design. Seed 51701 selected 96 development crops on 84 further sheets. After observing excessive losses with strict filtering, the conservative rule was fixed before inspecting 72 more crops on 56 other sheets with seed 51702. Crops showed endpoints and drawing context without filter decisions. One AI reader categorized them before joining decisions. Projects may overlap. No human adjudication, independent facility split or full-sheet recall measurement was performed.

| Sample and policy | Plausible | Likely graphic | Uncertain | Total shown |
|---|---:|---:|---:|---:|
| Development original | 58 | 23 | 15 | 96 |
| Development strict | 38 | 7 | 7 | 52 |
| Development conservative | 50 | 9 | 10 | 69 |
| Fresh original | 44 | 17 | 11 | 72 |
| Fresh strict | 31 | 7 | 7 | 45 |
| Fresh conservative | 38 | 8 | 8 | 54 |

The default deferred 9/17 likely graphics (52.9%) and 6/44 plausible segments (13.6%) on the fresh check. Likely graphics fell from 23.6% to 14.8% of displayed proposals. Strict filtering hid seven additional plausible segments to suppress one additional likely graphic. These are descriptive triage counts. They cannot establish connection precision, F1 or a verified false-positive rate. No new verified labels were added.

## Local use

Run `python annotate517.py` to open the filtered reviewer on port 8517. The full reviewer uses `python annotate516.py` on 8516. The filtered service reads original images and proposal IDs, validates the retained batch and writes only to data/annotations517/review.sqlite. Follow the [independent review protocol](PHASE516.md).

With the local 5.16 files and source PDFs available, run the following from the project environment.

```
python cad517.py
python filter517.py
python sample517.py
python summary517.py
python -m unittest
ruff check .
```

The [comparison](results/phase517/comparison.csv) is reproducible from the checked-in CSVs using summary517.py. Regenerating crops does not generate visual judgments. The summary checks sampled IDs and sheet separation against the recorded triage files. Reconcile blind traces and deferred paths before using any labels for evaluation.
