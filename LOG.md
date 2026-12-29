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

## Robustness checkpoint

2026-12-29 · Phase 1.5 extension. Preserved E1+ at 292eea1. No Phase 2 work or test split evaluation.

**Inputs and protocol.** Ran cohort.py --limit 24, stress.py, replay_crossings.py, stress_summary.py and unittest per README. Selected the first 24 eligible validation drawings per source using the previous ordering. The 32 prior and 16 additional drawings each contribute one clean control and five trials per corruption type. Each drawing starts with RNG seed 1506. Identical cases go to E1+ and the new rules. The controller receives only the candidate, image and cap. Each trace is replayed and checked against its output. Exact recovery includes edge type and multiplicity. Node labels and IDs remain unchanged.

- Single deletions sample five distinct crossing edges. Single false links connect aligned, unconnected crossings from the shortest third of candidate distances (minimum pool of eight).
- Swaps replace two disjoint solid crossing links with two nonedges, preserving degrees. Sample five of the 25 shortest replacement pairs. Each swap counts as four errors.
- Mixed cases remove two or four arbitrary edges and insert equally many aligned solid crossing links. Trials can overlap. This is a controlled benchmark with accurate nodes and orthogonal drawing conventions.
- E1+ has a single-edit ceiling. Its low aggregate recovery reflects that structural limitation as well as its connector-specific removal logic. At the same eight-inspection ceiling E1+ used 4,638 image checks on corrupted cases and the revised rules used 9,565. The 24-check run used 23,568. A check is a candidate inspection, not a fixed amount of compute.

**Development observations.** The pilot misclassified one solid segment as dashed in two swap cases. It also kept checking resolved high-degree crossings. Rechecked current degree before spending those inspections. Requiring all gap intervals to match too closely led to extra abstentions. Final rules require at least three gaps and median absolute deviation no greater than 35% of the median interval. The validation cohort was reused for these changes, including the 16 additional drawings. Intervals are descriptive and do not adjust for this tuning.

**Final results.** Across 1,200 corrupted graphs with 4,320 errors, E1+ recovered 180 errors and exactly restored 149 graphs. At eight checks the new rules restored 1,892 missing links and removed 1,850 extras, fixing 86.62% of errors and exactly restoring 818 graphs (68.2%). At 24 checks the counts were 2,020 and 2,013, fixing 93.36% and exactly restoring 1,014 graphs (84.5%). No new erroneous edges or lost correct edges were observed in the final runs. All methods preserved all 48 clean graphs. Drawing bootstrap with 10,000 paired resamples, seed 1506, gave 95% recovery intervals of 84.68–88.50% and 91.85–94.79%. On the 16 additional drawings recovery was 1,242/1,440 and 1,330/1,440 respectively.

**Limitations.** The original 96 crossing deletions improved from 72 to 90 to 94 exact repairs. Separate stress cases have different denominators and may overlap the replay. Eight simultaneous errors still left 148/240 graphs incomplete at eight checks and 83/240 at 24. Clean preservation and reference matching do not independently establish evidence quality. Twenty unit tests and lint passed. Stop here pending review.

## Phase 2 tools

2026-12-29 · Implemented strict Pydantic request and observation models, bounded image crops, OpenCV region inspection, keyed NetworkX neighborhood and path retrieval, graph validation, orthogonal strip tracing and a read-only patch verifier. Added snapshot hashes, source artifacts, event timing, version binding and per-session budgets. Preserved the earlier repair baselines. No planner or automatic patch commit is included.

**Test design.** Ran the README Phase 2 commands on the existing 48 validation drawings. Five crossing deletions and five aligned false insertions per drawing were each paired with the opposite control on the original graph. This gives 960 probe sessions over 480 target pairs. Controllers receive the current graph and flagged endpoints. The harness tests both line labels and a stale version. These trials measure decisions at known locations. They do not test autonomous discovery or provide independent test estimates.

**Development finding.** The initial 720 probes included no false-addition controls. The verifier supported 239/240 true removals of injected links. A deliberately erased portion of a genuine line showed why low coverage alone could mislead deletion. Added a structural requirement for a visible skipped point or an overfull endpoint together with a substantial interruption. Added a scan-damage regression and 240 false-addition controls. Kept the stricter rule despite lower acceptance.

| Final proposed operation | Supported | Declined |
|---|---:|---:|
| Restore a true crossing link | 232 | 8 |
| Remove an injected aligned edge | 203 | 37 |
| Add a nonexistent link | 0 | 240 |
| Remove a genuine link | 0 | 240 |

**Checks.** All 7,680 calls returned structured success records, including negative decisions. All 960 source crops matched the expected pixels, all depth-two query node sets, edge counts and bounded paths agreed with NetworkX, and all 960 stale-version requests were declined. No alternate-label proposal was supported. Of 240 actual missing links, trace patterns correctly matched 192/195 solid and 42/45 non-solid labels. Six traces were uncertain and two further proposals lacked clear endpoint evidence. Of 37 deferred false removals, 36 lacked structural corroboration and one lacked clear endpoint evidence. The final 435/480 supported legitimate proposals and 0/480 supported harmful controls describe this selected cohort only.

**Artifacts and limits.** See results/phase2.csv for all primary decisions, runs/tools for local PNGs and logs. All 37 unit tests and Ruff passed. Unit coverage includes blank and low-contrast crops, clipping, reversed dashed traces, bends, interrupted lines, parallel edges, stale versions, corrupted and cross-session artifacts, unknown tools and exhausted budgets. The image quality flag is a coarse contrast check. It cannot establish legibility. Trace measurements use a seven-pixel band and assume orthogonal links of at least ten pixels. Verification handles direct connector and crossing links only. Benchmarks did not exercise real extractor errors or independent engineering review. Stop before Phase 3.

## Verification improvement

2026-12-29 · Phase 2 extension. Kept the original Tools decision rules and added an opt-in Verifier with a 24-pixel trace margin. No graph mutation, model training, test split access or Phase 3 implementation.

**What changed.** Inspected the 37 previously deferred false links. Many connected two visible elbows across a nearly blank span. For a solid link that failed only the structural corroboration check, require low direct coverage, a long gap, two degree-three crossings, perpendicular remaining arms with local pixel support, no meaningful forward stubs and connectivity after excluding the suspect edge. A missing stretch alone remains insufficient. The new route inspector measures ordered orthogonal legs through existing nodes and reports support for the entire proposed walk. Route evidence cannot support a direct edge patch.

**Protocol.** Reused the 48 validation drawings and Phase 2 flagged endpoint pairs. Applied deterministic full-image conditions using per-filename seeds. Gaussian condition uses 5×5 blur with sigma 0.85 followed by additive Gaussian noise with standard deviation 24 on 8-bit grayscale. Speckle condition uses 0.5% black and 0.5% white impulses. The same underlying drawings and pairs recur across conditions. Reproduction commands are in README.md. The 2,880 direct records include one alternate-label decision each.

| Condition | False links supported for removal | Drawing bootstrap 95% interval | Valid additions supported | Harmful primary approvals |
|---|---:|---:|---:|---:|
| Original | 223/240 (92.9%) | 89.58–95.83% | 232/240 | 0/480 |
| Gaussian and blur | 221/240 (92.1%) | 88.33–95.42% | 231/240 | 0/480 |
| Salt and pepper | 223/240 (92.9%) | 89.58–95.83% | 225/240 | 0/480 |

Clean removal support increased from 203 to 223 of 240 (+8.33 percentage points). All 2,880 alternate-label requests were declined. Bootstrap used 10,000 whole-drawing resamples with seed 2027. Intervals are descriptive because this cohort informed development. Observed zero harmful approvals cannot guarantee zero risk. In particular, a completely erased connection in a loop can be visually indistinguishable from two independent turns.

**Complex bends.** Selected one eligible solid walk per drawing and available bend count (2–6), using seed 2027. Legs are at least 35 pixels, alternate axes, visit distinct nodes and fit within an 800,000-square-pixel bounding area. There were 237 routes, including 45 six-bend routes. Clean support by count was 47/48, 46/48, 46/48, 45/48 and 39/45 respectively. Aggregate intact support was 223/237 clean, 221/237 Gaussian and 223/237 impulse noise. All 711 interrupted variants were declined. For each drawing and condition we masked the middle 60% of a central leg per route on a shared copy, so overlapping routes can receive multiple interruptions. A separate dropout control masked five sampled solid crossing links per drawing (seed 1507). All 240 requests to remove these genuine links were declined.

**Checkpoint.** The 47 unit tests and Ruff passed. Results are in results/verification.csv and results/bends.csv. The stressors are synthetic. This benchmark measures verification given proposed paths and endpoints, not autonomous route discovery. Six-turn paths and uncertain noisy regions remain review candidates. Stop for review before Phase 3.
