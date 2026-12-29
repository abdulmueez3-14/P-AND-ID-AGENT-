# Research log

## 2026-12-29 · Session 1 · Scope and inventory

- Read all 13 proposal pages. The initial experiment isolates graph repair from detection errors. The false junction example is hypothetical.
- Reviewed LatentSpaceIITB/pid_drawings at 0e12843, including notebook structure, GraphML reference and dataset analysis. Used the exploration workflow as inspiration. No upstream implementation or data imported into Git.
- Verified local NVIDIA GeForce RTX 5060 Laptop GPU, 8151 MiB, driver 592.27. No training required for the first experiment.
- Inspected Zenodo 14803338 v1 ZIP64 directory through HTTP ranges. Complete/patch pair counts are Dataset PID 500/19,462, Synthetic 250/14,708 and OPEN100 12/1,629. Paths reuse numeric IDs between sources.
- Ran prepare.py. Complete train/validation/test counts are 544/115/103. Patch counts are 25,667/5,230/4,902. This verifies names and pairings across the archive. Only sampled contents have been read.
- Complete Dataset PID 0, 1 and 10 use pixel coordinates, undirected edges and edge_label values solid and non-solid. Background rectangles may have reversed bounds. Retain raw attributes.

## 2026-12-29 · Controlled edge baseline

- Added validation drawing 100. Four sampled complete plans have 836 connectors, each with degree two. This observation motivates a local heuristic, not a universal drawing rule. Checked overlay regions and source crops visually.
- Fixed an initial false abstention on training drawing 0. Endpoint component boundaries touched the trace. Restrict obstacle checks to the interior and retain a crossing regression test.
- Ran the README matrix with Python 3.12.10, seed 42, one edit, budget 8. Across 16 runs, E1 restored 4/4 connector-pair deletions, 0/4 unrestricted deletions and 0/4 false insertions. All four clean graphs were unchanged. No extra edges were introduced relative to E0. Eight unresolved runs flagged connector anomalies. These tiny development checks reuse a seed and one source. They do not establish generalization or an agent advantage.
- Six unit tests passed, Ruff clean. Reran preparation and the validation repair after formatting. The sample uses range lengths and ZIP CRCs. Full archive checksum verification and cross-drawing duplicate analysis remain outstanding.
- Next investigate failures with typed tool results, explicit graph queries and independent evidence checks. Preserve E1 for comparison.

## Phase 1.5 · 2026-12-29

**Scope.** Kept E1 unchanged at d2c61a2 and introduced E1+ in enhanced.py. Replayed the initial four drawings with seed 42. E1+ restored all four unrestricted deletions (all symbol attachments), removed all four false links, restored all four restricted deletions and preserved all four clean controls. These inputs are excluded from the expanded comparison.

**Protocol.** Ran cohort.py, benchmark.py and summarize.py per README. Selected the first 16 complete validation filenames lexicographically from each of Dataset PID and PID2Graph Synthetic after excluding 100 from Dataset PID. No test drawings evaluated. Each of 32 drawings has one clean control and ten single-edit trials per corruption family, seeds 42–51. A nearby insertion links a seeded connector to its nearest eligible connector by center distance. The controller receives only grayscale image, candidate graph and budget. Both methods allowed eight candidate inspections. They use different operations and actual costs. Raw metrics are in results/phase15.csv.

**Development history.** The original sample showed that unrestricted errors often involve a connector touching a component. Unrelated crossings exhausted the first rule's budget, so E1+ narrows its search to pairs explaining all observed degree anomalies. An initial validation pass recovered 293 arbitrary deletions and removed 309 random and 35 nearby insertions. Training examples revealed nearby shortcuts across a single symbol. Added a shared-symbol boundary and off-axis ink check, then reran all validation cases. This reuse makes the estimates exploratory. No frozen test claim.

| Task | E1 recovered | E1+ recovered | Dataset PID | Synthetic | Mean typed edge F1, E0 / E1 / E1+ |
|---|---:|---:|---:|---:|---|
| Arbitrary deletion | 11/320 | 293/320 | 139/160 | 154/160 | 0.9976204 / 0.9976516 / 0.9998563 |
| Random insertion | 0/320 | 312/320 | 158/160 | 154/160 | 0.9976358 / 0.9976358 / 0.9999229 |
| Nearby insertion | 0/320 | 317/320 | 160/160 | 157/160 | 0.9976358 / 0.9976358 / 0.9999653 |

**Audit.** Across 992 paired cases, 922 accepted E1+ edits replayed to the exact reference edge multiset. No initially correct edges were lost and no new extras were introduced. All 32 clean inputs remained unchanged, including 27 where the budget prevented a decision. Clean preservation does not imply complete inspection. The 320 nearby trials included 297 distinct drawing/edge pairs. Each other corruption family had 320 distinct pairs. Resampled whole drawings with replacement 10,000 times (NumPy seed 15). The paired recovery gain for arbitrary deletion was 88.1 percentage points with a 95% percentile interval of 83.4–92.5 points. Intervals describe this cohort and do not account for tuning. Thirteen tests and Ruff passed.

**Residual errors.** Missing edges recovered by endpoint type were 92/92 symbol attachments, 12/12 connector pairs, 117/120 connector–crossing and 72/96 crossing–crossing. Twenty-four deletion runs exhausted the budget. Eight random and three nearby false edges remained. Local pixel heuristics and degree assumptions are specific to these two sources. Annotation agreement is not independent visual evidence review. Real extraction errors, missing nodes, multi-error cases and cross-drawing duplicate checks remain untested.

**Checkpoint.** Stop after Phase 1.5 for review. No planner, training or Phase 2 work started in this session.
