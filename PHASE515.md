# Phase 5.15 real industrial drawing inventory

**Acquisition target reached.** 510 unique rendered P&ID sheets passed the local screen, including all [229 previously accepted sheets](results/phase515/initial229.csv). The extension added 281. The 60 groups are industrial projects or facilities. Combined projects such as Peterhead and the Winnipeg packages are grouped conservatively. They cannot establish 60 independent operating sites.

## What was counted

Public utility, regulator, permit, design and tender PDFs provided project provenance. They include proposed facilities, design studies, bid sheets and existing equipment drawings. This is a real engineering document collection. It has no synthetic augmentation, training patches or claim that every design was constructed. The Visual RAG index, synthetic graphs and mixed-origin symbol datasets were excluded.

The [source register](results/phase515/sources.csv) records 178 distinct URLs across 181 acquisition keys including retries. 111 URLs yielded 110 distinct readable PDF files with 18,989 pages. A file-level duplicate was found in the Flint downloads. The 67 remaining URLs yielded no complete usable PDF. 63 documents contributed accepted sheets. Other documents contained specifications, maps, ambiguous material, restricted markings or no confirmed eligible pages. Source hashes pin local bytes. They are not publisher checksums.

1. Use project indexes, page text, shape and contact sheets to select candidates. Cross-check ambiguous examples against title blocks. Pages are one-based. The review covered candidates, not a visual audit of every page of every report.
2. Reject general arrangements, simple flow diagrams, symbol legends, electrical pages, site plans and schedules. For example, Yuengling page 78 is a general arrangement. Keep Peterhead's 54 retained engineering flow schemes (PEFS) out of the strict inventory.
3. Render in grayscale at 1,600 pixels on the long side for screening. Compare SHA-256 of rendered content and normalized central ink patterns across quarter turns. Hold sheets outside the 0.2 to 48 percent ink range or at similarity of 0.86 or higher to retained sheets. Compare title blocks separately when equipment trains or design variants appear repeated. The central region was narrowed during review to reduce false flags from common Pahala framing.
4. Across 645 candidates, exclude one identical page (Chino Valley 38 repeats 37), 71 possible repeats or design variants and two additional high-similarity layouts. Quarantine seven Preble County pages with PDF syntax warnings. These are conservative decisions. The 54 separate PEFS are also outside the 510. Distinct layouts can share equipment and some repeated designs may escape detection. No independent second reviewer has verified the selection.

## Reproduce locally

Use the project virtual environment. The original three PDFs stay in data/industrial. New project files and private previews stay in data/industrial515. Keep original resolution for annotation. Screening images are previews.

- Run `python collect515.py` to fetch missing reviewed new sources from the register. URL availability and versions may change.
- Run `python review515.py j0:1-26` for an example local contact sheet.
- Run `python screen515.py --fresh` to verify PDF hashes and render again from original documents. The default reuses the local preview cache.
- Run `python -m unittest test_phase515` to check inventory integrity.

Join [accepted sheets](results/phase515/manifest.csv) to the source register by source and key. The [screening table](results/phase515/screen.csv) includes held rows and the closest page among all candidates, including those excluded. [Project totals](results/phase515/projects.csv) show concentration. The three largest groups contribute 116 of 510 sheets. Use whole-project splits and check shared design templates across groups before training. Do not publish source drawings without checking permissions.

## Research limits

No new connection ground truth, model training, benchmark runs or independent test cohort in this phase. The previous 30 typed connections remain the scored real-world reference. A future test set needs independently traced labels, disagreements resolved by a second reviewer and a project split frozen before tuning. See PHASE516.md for the separate proposal and annotation workflow.
