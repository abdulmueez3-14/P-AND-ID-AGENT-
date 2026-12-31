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

## Phase 3 paired comparison

2026-12-29 · Implemented E2 and E3 in a shared LangGraph workflow. A single model picks one constrained menu action each turn. The screen, tool arguments, evidence IDs, line classification, budget, commit checks and stop handling are deterministic. Input is the source drawing and candidate MultiGraph. The model receives summarized observations and candidate hypotheses. Graph changes require a same-session approved trace on the current version. No model training or retrieval was performed.

**Environment.** Python 3.12, langgraph 1.3.6, Ollama 0.40.26, local qwen3:8b Q4_K_M manifest digest 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41. RTX 5060 Laptop, 100% GPU placement reported by Ollama. Temperature 0, seed 1508, context 2048, thinking disabled, JSON-enumerated action with eight output tokens maximum. No external inference. The initial cold load and warm-up were excluded. Expect timing and inference variation across environments.

**Protocol.** Ran compare.py following the README. Per source select zero-based eligible validation positions 0, 4, 8, 12, 16, 20, 24, 25. Twelve drawings appeared in earlier validation and four were newly accessed (Dataset PID 233 and 236, Synthetic 71 and 84). Corrected the reporting group to use the full previous 24-per-source cohort. Group labels do not enter model or policy decisions. Kept the test split sealed. One clean case and trial 0 from stress.py (seed 1506) for a crossing deletion, aligned insertion and two arbitrary deletions plus two aligned insertions. Thus 64 paired cases, 96 initial errors. Evaluation alone accesses reference graphs. The model and fixed controller receive identical candidates. Unlike Phase 2 probes, no location is supplied.

**Primary comparison.** Eight calls including validation, graph queries, tracing and verification. Each change requires a separate trace and verification. E2 always takes the first eligible action. E3 can change order, query context, stage multiple traces or stop. All calls are counted equally, even though costs differ. Model decisions are counted separately. Mean elapsed times cover workflow execution and evidence writes, excluding input loading, model warm-up, scoring and final artifact export. E2 ran first on each pair.

| Metric | E2 fixed | E3 Qwen |
|---|---:|---:|
| Crossing deletions restored | 15/16 | 9/16 |
| Aligned false edges removed | 12/16 | 11/16 |
| Mixed errors repaired | 42/64 | 25/64 |
| All errors repaired | 69/96 | 45/96 |
| Fully restored corrupted graphs | 27/48 | 20/48 |
| Clean graphs preserved | 16/16 | 16/16 |
| New errors observed | 0 | 0 |
| Mean typed edge F1 over all cases | 0.998953 | 0.997831 |
| Mean seconds per graph | 0.327 | 1.778 |
| Tool calls | 449 | 440 |

Node F1 was 1 throughout because nodes are fixed. E3 selected a non-first menu option 277 times in 379 decisions. It used 19 graph queries, 311 traces and 46 verification attempts compared to 316 traces and 69 verification attempts in E2. One E3 proposal was vetoed. E3 used 115,479 prompt tokens and 1,204 generated tokens. The newer four drawings yielded 17/24 E2 and 12/24 E3 recoveries. Paired bootstrap over 16 drawings, 10,000 draws, seed 1508, estimated E3 minus E2 at −25.0 percentage points (95% percentile interval −36.46 to −15.62). This comparison did not support the adaptive advantage hypothesis. It tests one model, prompt, action menu and corruption seed on a small cohort. High F1 mostly reflects unchanged edges.

**Trace audit.** Replayed all edits from initial GraphML, checked graph versions and verifier evidence links, and verified SHA-256 hashes of 627 trace images across both arms. On drawing 233 mixed4, E3 queried topology, inspected the image and removed two spurious links. Two missing edges remained. The CLI reproduces that local example and exports an overlay.

**Supplemental budget experiment.** The primary budget cannot fully repair four errors since validation plus four trace/verify pairs requires at least nine calls. Reran the same 16 mixed cases with compare.py --budget 12, followed by phase3_summary.py runs/phase3/mixed12.csv --audit. E2 improved from 42 to 44/64, fully restoring 1/16. E3 improved from 25 to 29/64, fully restoring 0/16. No new errors observed. Verified another 224 images and replayed all commits. These are repeated cases, not additional independent drawings.

**Coverage limit.** Of 32 mixed-case deletions, 13 were symbol attachments (seven general, five valve, one instrumentation). The current wire-link gate excludes them, setting a ceiling of 51/64 recoveries in the mixed subset even with unlimited calls. Kept them in the denominator. The comparison is against an E2 fixed-order pipeline using the same gate and screen, not the broader Phase 1.5 heuristics. Prioritize attachment verification and planner ranking experiments before attributing the observed gap to LLMs in general.

**Checkpoint.** All 58 unit tests and Ruff passed. The first local model warm-up took about 203 seconds. Extended the request timeout to 300 seconds and bounded queued verification choices for unusually large budgets. Neither change affects the recorded 8- or 12-call menus. Phase 4 remains paused.

## Phase 3.5 comparison

2026-12-29 · Extended the paired trial to 32 complete validation drawings, 16 each from Dataset PID and PID2Graph Synthetic. Preserved all original 16 Phase 3 E2 and E3 measurements. Reran those policies on 16 additional drawings at eligible positions 1, 3, 6, 9, 11, 14, 18 and 22 per source. These are additional to Phase 3 and appeared in earlier tool development. No sealed test drawing was used.

**Design.** Identical stress.py trial 0, seed 1506, with one clean, crossing deletion, aligned insertion and four-error case per drawing. Eight calls on 128 paired inputs (192 errors), plus 12 calls on the same 32 mixed inputs (128 errors). Each inspection and gate costs one call. Multiple policies evaluated on the same drawing are paired observations. Six policies yield 960 run records. Model, inference settings and hardware follow Phase 3. Timing is indicative only because the original measurements were reused, some local processes overlapped and rules controls ran in parallel.

**Policies.** E2 follows the original fixed queue, E3 makes local Qwen choices per action. Fixed_contact adds high-priority attachment inspections to E2. Ranked also orders by topology. Both hybrid prompts use that ranking with at most two model strategy choices. Clear evidence receives immediate verification. The first prompt always chose missing branches first across 241 choices, so a revised prompt removed this instruction and supplied counts of straight-branch and two-corner candidates. Both runs are retained. Comparisons are exploratory because the revised prompt was introduced after the pilot.

**Attachment checks.** The inspector measures a unique port boundary, wire orientation, forward ink and separate symbol ink. A second tool checks the same session, evidence hash, typed endpoints, graph version, degree, operation and visual support. Sampled five attachments per drawing using seed 3501, removed all five in the targeted candidate and tested the specified links. Supported 151/160 (94.4%). Declined all 160 nearest wrong symbols, 160 existing links, 160 erased-contact proposals and 160 wrong line types. These are known-location checks. The autonomous benchmark below receives no target pair.

**Reproduction.** See README for commands. The unchanged E2 and E3 controller defaults are retained via overridable verifier and prompt attributes. Earlier negative results remain in the Phase 3 CSVs. The 233 mixed demonstration at 12 calls added the missing valve and instrument contacts and removed the two false crossing links in 11 calls.

**Results.** All six arms preserved all 32 clean graphs and introduced zero observed new errors. Replayed 1,455 approved edits across 960 runs with gate and version checks. Phase 3.5 restored all 24 missing equipment contacts in the mixed benchmark at each budget.

| Policy | Errors fixed at 8 / 192 | Mixed errors fixed at 12 / 128 | Exact mixed at 12 / 32 | Mean seconds at 8 |
|---|---:|---:|---:|---:|
| E2 | 143 | 93 | 4 | 0.308 |
| E3 | 91 | 60 | 0 | 1.718 |
| Fixed with attachment | 151 | 116 | 20 | 0.286 |
| Ranked rules | 151 | 116 | 20 | 0.287 |
| First hybrid prompt | 151 | 116 | 20 | 0.522 |
| Phase 3.5 adaptive | 151 | 116 | 20 | 0.532 |

At eight calls, E3.5 recovered 29/32 crossing deletions, 27/32 false links and 95/128 mixed errors. Equivalent E2 counts were 29, 27 and 87. E3 recovered 19, 24 and 48. The cap permits at most three repairs after validation. E2 and E3.5 fully restored 56/96 corrupted graphs and E3 restored 43/96. On the 16-drawing extension alone the respective E2, E3 and E3.5 recovery counts were 74, 46 and 77 out of 96. Input plus output tokens fell from 228,957 for E3 to 35,357 for E3.5. Tool usage increased from 849 to 901 calls. Drawing-level bootstrap (seed 3501, 10,000 paired resamples) gave 95% intervals for E3.5 gains over E2 of 2.08–6.77 percentage points at eight and 12.50–23.44 at twelve, conditional on this cohort and protocol.

**Interpretation.** The revised prompt changed strategy choices. It did not change any final graph compared with either rules control or the first hybrid prompt. The attachment-enabled fixed policy accounts for the observed gain over E2. There is no evidence here of an additional model planning benefit. Preserve this control for future work. Tests passed (71 total) and lint passed. Pause before Phase 4.

## Phase 4 comparison · 2026-12-29

Resumed from 10252fe. Built the CLIP/FAISS index with references.py and visual_index.py (1,299 crossings and 1,132 symbols). Used compare4.py and symbol_eval.py, copied the two tables to results, then ran summary4.py and audit4.py. See README for commands and scoring weights. The index contains 16 training drawings. The 32 validation drawings reuse Phase 3.5 candidates and published controls. Parent and exact image checks leave possible template overlap. The test split remains sealed.

| Budget and policy | Restored | Removed | Exact including clean | Harm | Calls | Model tokens | Mean seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| 8 fixed with attachment | 71/96 | 80/96 | 88/128 | 0 | 901 | 0 | 0.286 |
| 8 E3.5 | 71/96 | 80/96 | 88/128 | 0 | 901 | 35357 | 0.532 |
| 8 E4 | 71/96 | 82/96 | 90/128 | 0 | 904 | 36790 | 0.747 |
| 8 E5 | 71/96 | 82/96 | 90/128 | 0 | 904 | 36780 | 0.615 |
| 12 fixed with attachment | 59/64 | 57/64 | 20/32 | 0 | 353 | 0 | 0.617 |
| 12 E3.5 | 59/64 | 57/64 | 20/32 | 0 | 352 | 13260 | 0.961 |
| 12 E4 | 59/64 | 63/64 | 26/32 | 0 | 352 | 13683 | 1.127 |
| 12 E5 | 59/64 | 63/64 | 26/32 | 0 | 352 | 13677 | 1.101 |

At eight calls the two additional repairs were isolated false links (29/32 vs 27/32). Crossing recovery stayed at 29/32 and mixed recovery at 95/128. At twelve calls the same mixed inputs yielded six more removals. Paired recovery gains over E3.5 were 1.04 percentage points (95% interval 0.00–2.60) and 4.69 (1.56–8.59), respectively, using 10,000 drawing resamples with seed 4003. Each retrieval arm made 97 searches covering 751 pairs at eight calls and 29 covering 223 pairs at twelve. A batch counts as one call. Compute varies, controls are historical and E5 benefits from cached E4 embeddings. Treat timings as descriptive.

Known-box symbol retrieval used seed 4002. Clean top-one and top-five counts were 361 and 381 for E4, 342 and 380 for E5. With synthetic noise these were 334 and 378 for E4, 335 and 371 for E5. Each denominator is 384. General and valve account for 323 boxes. The first diagnostic stopped when 48 matches lacked five distinct parents. Expanded symbol search and reran all queries. E5 combines shape and graph cues, so these data cannot isolate the effect of graph context.

All 80 tests and Ruff passed. Audited 2,431 reference files, 19,384 returned hits, 1,384 source crops and 550 edits across 320 runs. Replayed revisions and found identical E4 and E5 final graphs in all 160 pairs. CLI rollback on Dataset PID/109 restored the original graph exactly. Retain E4 for further studies. Missing-link recovery remains unchanged. Await review before Phase 5.

## Phase 4.5 · 2026-12-29 to 2026-12-30

Resumed at 74fdbc5. Inspected the five Phase 4 missed additions on the 12-call mixed validation cohort. Three were queued but never inspected. One had a one-pixel offset and one had a short dashed pattern. The goal was to exceed 95% missing-edge recovery on this same task while measuring harmful edits at every revision. No test drawings were used.

Ran compare45.py with E4 on damaged images, FocusVisual on both mixed conditions and FocusGraph on both mixed and intact inputs. Used original E4 mixed results from results/rag.csv. Added MedianGraph after examining noisy validation failures on Synthetic/84 and Dataset PID/219. This is an exploratory follow-up on the same cases. The weights, screening changes and filter need independent testing before generalization claims. Noisy copies reuse the same graph errors. Jobs overlapped on one PC, so use the recorded seconds only as diagnostics. Search can inspect 128 pairs before retrieving eight and can repeat after a commit. Equal call limits do not imply equal compute.

### Symbol retrieval

Ran symbols45.py with the same known boxes as Phase 4. The 384 clean and 384 hard queries use neighboring graph annotations for the context variants. Counts show top-one / top-five hits.

| Scoring | Clean | Hard |
|---|---:|---:|
| E4 visual | 361 / 381 | 284 / 350 |
| E5 visual, shape and context | 342 / 380 | 301 / 347 |
| 2% shape | 363 / 381 | 288 / 350 |
| 2% context | 361 / 379 | 291 / 354 |

Compared with E5, the light context adjustment recovered 19 clean first-place hits and seven hard top-five hits. It lost ten hard first-place hits and one clean top-five hit. E5 remains strongest on hard top-one. Known boxes and annotated neighbors make this an optimistic diagnostic for real extraction.

### Safety and interpretation

negative45.py screened every proposed missing wire on intact inputs. None of 388 absent pairs or their 388 damaged copies passed the median retry. This tests only the fallback on proposed pairs. It does not cover all possible absent edges. On Dataset PID/219 the original trace recognized a dashed line but the endpoint visibility check failed. Damage changed that visibility result and the filtered trace matched the reference. Treat the extra noisy recovery cautiously. A pixel-count visibility check can be sensitive to speckles. The one-pixel offset and short dashed link still need review.

### Mixed graph repair at twelve calls

| Policy | Original restored /64 | Original removed /64 | Original exact /32 | Hard restored /64 | Hard removed /64 | Hard exact /32 |
|---|---:|---:|---:|---:|---:|---:|
| E4 | 59 | 63 | 26 | 58 | 55 | 19 |
| FocusVisual | 61 | 63 | 28 | 60 | 62 | 26 |
| FocusGraph | 61 | 63 | 28 | 60 | 62 | 26 |
| MedianGraph | 61 | 63 | 28 | 62 | 62 | 28 |

MedianGraph restored 95.31% of missing edges on original drawings and 96.88% under synthetic noise. Both conditions recovered 124/128 total errors. All intact controls remained unchanged. Versus E4, paired missing-edge gains were 3.13 percentage points (95% bootstrap interval 0.00–7.81) and 6.25 (1.56–12.50) respectively. summary45.py resamples 32 drawings 10,000 times with seed 4501. These exploratory intervals measure change on this cohort. They do not establish a population recovery rate above 95%. MedianGraph screened 1,258 pairs on original mixed cases and 1,273 on hard mixed cases. It used 352 calls in each condition, as did E4.

audit45.py replayed all 853 edits across 384 new runs, checked 2,548 crop hashes, 28,883 reference hits and both filtered traces. Zero harmful edits appeared at any revision. FocusVisual and FocusGraph produced identical graphs in all 64 paired mixed cases. The evidence supports better screening and two additional damaged-line recoveries from filtering. It does not show a graph-repair advantage for contextual reranking. All 90 unit tests and Ruff passed. Pause before Phase 5.

## Phase 5 · 2026-12-30

Committed and pushed 5124f66 before fetching held-out contents. PHASE5.md fixes policy versions, budget, engine, threshold choices, cohort selection and analysis. Kept the original E4/E5 reranker separate from M45. Used the current fixed_contact and adaptive controls as E2 and E3. Before opening test data, ran the two extractors on training drawing 0 in both sources and a junction smoke test on validation drawing 109. No pre-existing extractor predictions were available. Built a node-conditioned line extractor and a pixel-only crossing detector using OpenCV. The second intentionally addresses just the junction subgraph. Neither receives reference edges. No YOLO training or OCR. Publish all performance failures.

Used protocol5.py with existing ZIP byte-range extraction. Zenodo returned transient HTTP 504s. Retries of the selected ranges succeeded and all 16 complete pairs passed ZIP CRC verification. A secondary download of two ranges was unnecessary. Excluded Dataset PID/312 before scoring because its thumbnail cosine was 0.980997 against Dataset PID/202. No replacements or tuning. The other 15 complete drawings remained eligible. Extensions of this experiment must not treat these 16 parents as unseen.

Ran benchmark5.py sequentially with local Ollama, then audit5.py, summary5.py and profile5.py. Use results/phase5/screen.csv for hashes and nearest neighbors and environment.json for the exact model and index. The initial graph, per-policy final GraphML, local decision trace and source evidence are retained under runs/phase5. The screen is sensitive to the available development corpus. The public repository omits source drawings, derived crops and weights.

### Held-out outcomes and uncertainty

All 420 policy runs completed without tool or planner failures. Each task had 15 paired drawings. Reported F1 is the unweighted drawing mean. Recovery and harm are counts summed within task.

| Arm | Mixed restored /30 | Mixed removed /30 | Mixed edge F1 | Exact mixed /15 | Lines edge F1 | Junction edge F1 | Junction harm | Calls | Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E0 | 0 | 0 | .989958 | 0 | .985691 | .348261 | 0 | 0 | 0 |
| E1 | 0 | 0 | .989958 | 0 | .985691 | .348261 | 0 | 5 | 0 |
| E2 | 28 | 25 | .998410 | 10 | .986750 | .346732 | 10 | 646 | 0 |
| E3 | 28 | 25 | .998410 | 10 | .986750 | .346732 | 10 | 646 | 17605 |
| E4 | 28 | 28 | .999207 | 12 | .986750 | .346732 | 10 | 650 | 18255 |
| E5 | 28 | 28 | .999207 | 12 | .986750 | .346732 | 10 | 650 | 18250 |
| M45 | 29 | 29 | .999509 | 13 | .986750 | .346705 | 11 | 650 | 18244 |

All 15 intact controls were preserved by every arm. No harmful edits in intact, mixed or known-node extraction. E3 minus E2 and E5 minus E4 mean typed edge F1 differences were zero on every task. E4 minus E3 on mixed was +0.07968 percentage points (95% paired interval 0.00000 to 0.16631). M45 minus E2 was +0.10985 (0.03017 to 0.20249) on mixed and −0.00270 (−0.00809 to 0.00000) on junctions. Other frozen contrasts were zero. These intervals use 10,000 paired drawing resamples, seed 5001. The cohort is small, similar templates remain possible, and comparisons are unadjusted.

Known-node extraction yielded 68 missing and nine extra typed edges. E2 through M45 each restored 14 and removed none. Exact graphs increased from two to five. Dataset PID accounted for all 14 restorations among its 26 errors. None of the 51 Synthetic errors was repaired. Post hoc inspection of the M45 residuals found 36 non-solid links among the 44 remaining missing Synthetic edges. The other ten missing edges were solid connector-to-crossing links on Dataset PID. Investigate dashed line extraction and endpoint localization on development data.

The image-only extractor produced 208 missing and 3,557 extra typed edges against the crossing subgraph. Mean node F1 was 0.44291. No arm corrected a junction error. The high number of detected intersections limits the applicability of the existing degree and pixel checks. Treat automatic edits on these outputs as unsafe for unattended use.

### Audit and GPU profile

Rebuilt all candidates and checked 420 outputs, 397 committed edits, 2,409 evidence hashes and 10,252 retrieval hits. Every bad addition involved an endpoint unmatched under the eight-pixel one-to-one rule. E2 through E5 each added ten incorrect links on seven drawings. M45 added eleven on eight. No correct edge was deleted. E3 and E2 had identical final graphs on all 60 inputs, as did E5 and E4. E4 differed from E3 on three inputs and M45 differed from E2 on six. All 98 tests and Ruff passed.

NVIDIA RTX 5060 Laptop, 8,151 MiB, driver 592.27, Ollama 0.40.26. Ollama reported 5,274,117,078 bytes fully GPU resident with 2,048 context after every drawing. NVIDIA telemetry before the timed runs averaged 5,430 MiB with the model already loaded (81 samples including setup). During the benchmark 697 samples averaged 5,413 MiB, 11.91% utilization, 17.15 W and 50.18 °C. Sampled peaks were 5,679 MiB, 69%, 25.34 W and 56 °C. Whole-device measurements include desktop activity. Sampling can miss brief peaks. Per-run controller seconds averaged 0.460 for E2, 0.763 for E3, 1.057 for E4, 0.994 for E5 and 1.061 for M45. E5 shares E4 embedding cache. No training or throughput sweep was performed.

Stop for review before Phase 6. Keep the frozen cohort for reporting. Investigate unmatched junctions and non-solid line extraction on development data before considering a fresh independent evaluation.

## Phase 5.5 · 2026-12-30

Trained a seven-class convolutional center and box detector from scratch on the local RTX 5060 Laptop GPU using PyTorch 2.11.0+cu128. Verified CUDA capability 12.0. Reused an installed CUDA environment without modifying it. The 16 complete training drawings contained 1,299 crossing and 1,132 symbol labels. Used seed 5501, bfloat16 autocast, focal classification and smooth L1 regression losses, AdamW, 1,800 steps of 16 crops, peak PyTorch allocation 556 MB. The optimization loop took 39.8 seconds excluding loading and export. Training loss fell from 9.875 on the first batch to 0.039 on the last. Local outputs are weights.pt and detector.onnx in data/detector55. See results/phase55/training.json for the trace.

On 16 validation parents, junction center F1 was 88.6% at score 0.45. Same-class symbol box F1 was 81.7% at 0.20. Selected 0.90 for endpoint verification. Inspected missed non-solid links, added short-gap classification, widened the axis tolerance to two pixels and required outward-facing symbol ports. Conditional extraction errors fell from 92 to 12. Image-only junction edge F1 increased from 34.89% to 76.03%, then to 81.42% when detected equipment interiors blocked direct links. The development outcomes informed the design and thresholds.

Pushed eded5d4 before downloading new test content. The protocol locks the code and ONNX hash. All 16 sampled fresh parents passed the 0.98 thumbnail similarity screen against previous local data and earlier selected images. Eight came from each studied source. None appeared on the Phase 5 roster. Keep both rosters out of future unseen evaluations. Use the remaining 71 test parents only under a new protocol. We did not tune after opening the new cohort.

### Fresh results

| Input and policy | Initial errors | Correct edits | Harmful edits | Vetoes | Exact graphs /16 | Mean final edge F1 |
|---|---:|---:|---:|---:|---:|---:|
| Known nodes, legacy | 56 | 6 | 0 | 0 | 8 | 98.91% |
| Known nodes, gate only | 56 | 2 | 0 | 4 | 6 | 98.89% |
| Known nodes, revised | 10 | 0 | 0 | 0 | 12 | 99.75% |
| Image junctions, legacy | 4204 | 0 | 11 | 0 | 0 | 33.19% |
| Image junctions, gate only | 4204 | 0 | 0 | 11 | 0 | 33.33% |
| Image junctions, revised | 528 | 0 | 0 | 19 | 0 | 75.61% |
| Injected mixed, revised | 64 | 26 | 0 | 31 | 0 | 99.39% |

The revised extractor improved initial mean edge F1 by 0.880 percentage points with known nodes (paired 95% interval 0.302–1.614) and 42.279 points on junctions (36.478–48.121). Corresponding final differences versus legacy were 0.842 (0.259–1.587) and 42.423 (36.685–48.206). Junction graph node F1 rose from 45.49% to 86.76%. The revised image-only graph still missed 182 links and contained 346 extras. No junction graph was exact.

Non-solid extraction with known nodes found 351/354 true edges with zero extras versus legacy 325/354 with two extras. The revised image-only graph found 151/228 with 36 extras (80.75% precision and 66.23% recall). Same-class detection F1 was 85.72% for raw crossings and 77.79% for all other symbols combined. Raw localization and snapped graph coordinates use different matching rules. Symbol precision was 87.21%, recall 70.21%. Tanks were weakest at 9 correct among 26 predictions and 29 targets. Detector time averaged 0.463 seconds per image excluding initialization.

The stricter checks prevented 11 bad additions on legacy junction inputs, but known-node repairs fell from six to two. The revised pipeline made zero edits across 32 genuine extraction inputs. Its zero observed harm there reflects abstention. On the separate control it edited 14/16 graphs, restored 18/32 missing and removed 8/32 false edges. No mixed graph was fully restored. The control tests activity with trusted node positions. It does not establish safety on genuine inputs. The Phase 5 cohort differs, so avoid an unpaired causal comparison. Review endpoint calibration on development data before considering deployment.

All 108 unit tests passed and Ruff was clean. Replayed 45 edits across 112 runs, rechecked 56 endpoint decisions and 934 evidence hashes. No tool or planner failures. PyTorch and ONNX maximum absolute output difference on one training tile was 0.00001145. The validation CLI exported an annotated detection preview and graph trace. Pause before Phase 6.

## Phase 5.6 · 2026-12-30

Ran samples56.py and arms56.py on 112 complete training parents (56 per studied source, including the previous 16). Checked SHA-based split membership and ZIP member CRCs. Used 17,345 object labels plus directional supervision at junctions. Ran train56.py on RTX 5060 Laptop with PyTorch 2.11 CUDA 12.8. Seed 5601, 4,800 batches of 16 including three random background crops. Training loop 83.33 s, peak PyTorch allocation 3,372,537,856 bytes. Local weights are in data/detector56. See training.json for the complete parent list and losses. Detector scores are uncalibrated.

Used detect56.py, dev56.py and probe56.py on the 16 existing development drawings. Many earlier false crossings came from page furniture. Introduced image-based frame screening, two tile offsets, new directional predictions, short-break verification and a separate title-grid check. Validation threshold sweep reached 98.70% edge F1 with crossing 0.50, symbol 0.20 and ray 0.10. Fixed the symbol threshold at 0.25 to reduce cases where weak symbol detections blocked real links. Dry runs used deterministic planning. Committed fb53acc with the model hash, policy and test protocol before fetching new drawings. See PHASE56.md for the predeclared comparisons.

Ran fresh56.py, bench56.py, audit56.py and summary56.py. All 16 selected parents were separate from the previous 32 screened parents. Excluded Dataset PID/356 (thumbnail similarity 0.9861 to training drawing Dataset PID/14) before scoring. Seven Dataset PID and eight Synthetic drawings remained. The 55 and 56 identifiers mean Phase 5.5 and Phase 5.6 respectively. All results below use the same 15 drawings. No injected errors. Agent budgets were 12 calls each, excluding detector and layout preprocessing.

| Extractor | Agent | Initial edge F1 | Final edge F1 | Correct edits | Harm | Edited graphs | Exact graphs |
|---|---|---:|---:|---:|---:|---:|---:|
| 55 | 55 | 82.195% | 82.163% | 0 | 1 | 1 | 0 |
| 55 | 56 | 82.195% | 83.354% | 36 | 0 | 8 | 0 |
| 56 | 55 | 98.581% | 98.519% | 0 | 1 | 1 | 6 |
| 56 | 56 | 98.581% | 98.661% | 1 | 0 | 1 | 7 |

The full revised pipeline exceeded 90% mean typed edge F1 (95% drawing bootstrap interval 97.844–99.390%). Its advantage over the previous pipeline was 16.498 percentage points (11.283–21.732). Switching agents on the older input yielded 1.190 points (0.611–1.793), on the newer input 0.142 (0.000–0.365). Seed 5602, 10,000 paired resamples. Mean snapped node F1 rose from 89.497% to 99.446%. Micro raw junction detection F1 increased from 87.99% to 99.52%, six-class symbol F1 from 82.81% to 96.13%, and tank F1 from 22.22% to 69.23% (18/29 predictions correct, 23 targets). Revised non-solid connection counts were 166 true positives among 171 predictions and 168 targets.

The new controller fixed 36/400 previous extraction errors. Of these, 35 were page table lines. On the revised extractor it fixed just 1/25 errors, leaving 13 missing and 11 extra edges. Both restorations occurred on Synthetic/91. The previous controller added a wrong edge on Dataset PID/181 with the old extractor and Dataset PID/34 with the new extractor. No observed harm with the new agent. Limited coverage and common drawing layouts preclude general safety claims. Gains primarily reflect extraction and layout handling. The study does not isolate an LLM planning benefit or evaluate complete equipment topology.

Replayed all 39 edits across 60 runs, checked 493 crop hashes and found no tool or planner failures. The 115 unit tests and Ruff passed. run56.py exported a validation example under runs/demo56. Keep all three rosters out of future unseen tests, including excluded parents. 55 test parents remain reserved across all sources. Pause before Phase 6.

### Phase 5.7 validation and freeze
Ran python probe57.py and python dev57.py locally. The junction stage alone recovered five genuine wires across two of 52 validation parents, no observed node or edge harm. Four centers reviewed. Validation was used for development. Freeze PHASE57.md before fresh57.py and bench57.py.

### Phase 5.7 results • 30 December 2026

Frozen d7e75f7 before fetching fresh drawings. Ran python fresh57.py, python -u bench57.py, copied screen.csv and results.csv from runs/phase57 to results/phase57, then ran python summary57.py and python audit57.py. All inference and scoring local. Sampled system-wide RTX 5060 Laptop GPU peak 65% utilization and 5,867 MiB used, including other processes. Times include shared rescan per updated arm and exclude common extraction. No timing randomization.

Excluded Dataset PID 363 and 326 by the frozen similarity screen. Retire all 16, leaving 34 Dataset PID, three Synthetic and two OPEN100 test parents outside the four rosters. Across 42 runs, previous/fixed/agent used 159/155/155 calls, 2732/0/2737 local model tokens and produced 542/541/541 review entries. No recorded errors. Replayed two edit prefixes and verified 322 crop hashes. No harmful node or wire edits. The single junction candidate failed verification. Both updated arms restored one missing wire on Synthetic 113 through ordinary line repair. Zero false edges removed out of ten. All 14 final agent graphs matched fixed. Previous recovered 0/46, both revised arms 1/46 (2.17%, paired drawing bootstrap interval for gain over previous 0 to 15 percentage points, versus fixed 0 to 0). Mean typed edge F1 96.86% to 96.91%, mean node F1 unchanged at 98.15%. Historical 1/25 was a different cohort. Target missed. Synthetic 193 contributed 19 missing and five extra edges. Of 35 remaining missing links, 28 had at least one absent endpoint and seven had both present under the eight-pixel matcher. No evidence of a planning advantage or general safety.

Post-evaluation exploratory check only, python align57.py on cached validation proposals from dev57.py. Retried failed junctions by snapping within four pixels to a unique graph axis. Six wires and three junctions recovered versus five and two for the frozen stage, no observed validation harm. One additional wire on Synthetic 141. No fresh evaluation of this variant. Preserve the test result and prioritize independent endpoint detection validation. Ran python -m unittest and ruff check . before push. Stop before Phase 6.

### Phase 5.8 development
Ran python dev58.py to examine permissive proposals on validation only. Unfiltered proposals included false junctions. Added local ink and direction checks, unique-axis snapping and a minimum of one verified link for eligible elbows and mixed tees. Ran python validate58.py on cached dev57.py inputs. On 52 development drawings the junction stage recovered 16 nodes and 26/109 missing wires in 19 inspections with no observed harm versus five restored wires under the original 5.7 junction stage. Development results reflect tuning. Freeze PHASE58.md before fresh evaluation.

### Phase 5.8 fresh evaluation • 30 December 2026

Frozen f6d1ba4. Ran python fresh58.py, python phase58.py benchmark, copied screen.csv and results.csv from runs/phase58 to results/phase58, then ran python phase58.py summary and python phase58.py audit. All inference local. Of 14 Dataset PID and two Synthetic selections, Dataset PID 261 and 92 exceeded the similarity limit. Reserve all 16. Across five rosters 80 parents have been screened. Remaining outside these rosters are 20 Dataset PID, one Synthetic and two OPEN100 parents.

42 runs on 14 drawings. Five missing and three extra wires across three drawings. Raw typed edge F1 averaged 99.53%. Previous agent restored 1/5, revised fixed and agent each 2/5. None removed extra wires. Revised total recovery 2/8 (25%, 95% paired drawing bootstrap interval 0 to 50%), gain over previous 12.5 points (0 to 33.33), zero over fixed. Mean edge F1 previous 99.60%, revised 99.66%. Mean node F1 99.72% to 99.75%. Of 1,336 reference nodes four were initially missed, three remained missed, four extras unchanged. One new endpoint bundle on Dataset PID 3, common line fix on Synthetic 97. Two remaining missing wires lacked endpoints. Identical fixed and agent graphs on 14/14. No planning advantage demonstrated. The changed source mix and very small error count limit inference.

Previous/fixed/agent each used 156 calls, 2778/0/2777 local tokens, 769/771/771 review entries, 1.05/0.92/1.05 mean repair seconds. No recorded errors. RTX 5060 Laptop GPU sampled system-wide maxima 65% utilization and 5,595 MiB over 75 samples. Audited 304 crop hashes and replayed five approved prefixes across all arms with no node or edge harm. This is a junction-only comparison with few approvals.

Secondary python replay58.py used previously seen Phase 5.7 inputs. Copied runs/retrospective58.csv to results/phase58. Junction stage alone recovered five nodes and six of 36 missing wires on four parents versus zero under the old stage, no observed harm. Exclude from fresh estimates. Added pixel-level broken-wire regression test. All 123 unit tests and ruff check . passed. Pause before Phase 6.

### Phase 5.9 development
Ran python dev59.py and python validate59.py on the 52 cached dev57 validation drawings. Almost all false edges had strong directional agreement. Tested atomic replacement of direct links that bypass a verified new junction. Initial rule 24 missing wires restored and four false wires removed. Expanded weak elbow checks with corroboration. Final development run restored 26/109 wires, removed 4/24 extras and recovered 16 junctions in 27 inspections, no observed harm. Freeze PHASE59.md before fetching. These are tuning results only.

### Phase 5.9 results • 30 December 2026

Protocol frozen dd3a0c4. Ran python fresh59.py, python phase59.py benchmark, python replay59.py. Local Ollama was offline at model preflight. Started ollama serve and repeated the benchmark after digest verification on the unchanged screen. No rows had been scored before retry. Copied runs/phase59/*.csv and runs/replay59.csv to results/phase59. Ran python phase59.py summary, python phase59.py audit and python secondary59.py.

Screened 15 Dataset PID and one Synthetic. Excluded 393 and 105 at the duplicate threshold. Retire all 16. Six rosters reserve 96 drawings. Five Dataset PID and two OPEN100 remain outside these rosters and no unseen Synthetic parents remain. Obtain independent material before a larger confirmatory study.

Fresh trial, 14 eligible parents and 42 runs. Previous, fixed and adaptive each repaired 0/7 genuine errors and made no edits. No junction candidate reached inspection. Coverage 0%, edit precision undefined, no harm observed. No safety inference. On 1,316 reference crossings, two missed and four extra. Unchanged mean node F1 99.73%, typed edge F1 99.60%. All graphs matched across arms. Paired gain zero points with degenerate bootstrap interval [0,0] because all paired differences were zero. Only three parents had edge errors. Post hoc aligned_edges check found that all three missing edges on Dataset PID 333 and 472 lacked a matched endpoint. All four extras on Synthetic 3 involved unmatched predictions, two at both ends. The bypass rule did not address these cases. Investigate false junction detection on development images before further testing.

Each arm used 155 calls and logged 735 review entries. Previous/fixed/agent used 2804/0/2804 local model tokens and averaged 1.71/0.81/0.93 repair seconds. Previous includes cold start. Sampled system-wide GPU peaks 43% and 5,595 MiB across 73 samples. Audited all 42 runs, 333 crop hashes and zero approved edits. No recorded errors after restart.

Secondary junction-only replay at four inspections on 52 validation drawings recovered 26 missing wires and 16 nodes in each arm. Revised policies removed 4/24 false edges versus zero previously. On the previously seen Phase 5.7 and 5.8 cohorts every arm restored six and one wires respectively and removed no extras. No harmful prefixes. Adaptive vs fixed gain zero points [0,0] in each cohort at both one and four inspections. No evidence of a planning benefit. These are development and retrospective results. Ran python -m unittest (129 passed) and ruff check . before push. Pause before Phase 6.
Phase 5.10 resumed locally. Reviewed code dependencies and source thumbnails. Selected positive landmarks before inference and froze PHASE510.md. No retraining or GitHub push.

### Phase 5.10 · Local industrial pilot

Resumed at 604507a. Reviewed the dependency graph of 113 tracked Python modules and traced the detector, graph thresholding, controller and audit code. Used the public facility index https://github.com/ScottDuncanAI/public-chemical-manufacturing-datasets and direct government URLs in sources510.py. Downloaded with curl.exe -fLsS to data/industrial. Verified source SHA-256 against local manifests during rendering, checked page content and visually inspected rendered sheets. Hashes establish local identity only. Pahala.pdf pages 9–25, Virden.pdf 5–14 and RuttanVerified.pdf 50–51. The Manitoba report completed on retry (18,874,266 bytes). Excluded page 52 mechanical layout and 62–63 likely prior revisions. Haile and Salina returned HTTP 403. No verified alternate copy obtained. Keep all source material private to the workspace. Preserve whole facilities as evaluation groups.

Gupta Zenodo 8028570 is mixed industry/web. Downloaded raw ZIP ranges 0–14756195 and 6680294325–6685294324 as raw and tail5. Ran python sources510.py to CRC-check and decode all 92 distinct sheet/label pairs. Single Symbol class. No verified per-sheet origin or graph labels, so excluded all. Full archive checksum unavailable for partial downloads. No synthetic material admitted. Dataset-P&ID in prior phases is synthetic per https://arxiv.org/abs/2109.03794 and https://arxiv.org/abs/2411.13929.

Used PyMuPDF 1.26.7 and restored onnxruntime-directml 1.24.4 after a PDF dependency introduced CPU runtime conflicts. Ran python industrial510.py on Pahala and Virden, then resumed after adding verified Ruttan. All 29 passed the 0.98 screen. Ran python audit510.py and copied the three CSVs to results/phase510. Ran python summary510.py. Local RTX 5060 via DirectML with CPU fallback. First 27 drawings sampled system-wide peaks of 59% GPU and 5,981 MiB. Ruttan outside monitoring window. Detector and local Qwen digests checked. Extraction 23.09 s total. Fixed/agent 27.42/39.79 repair seconds, 129 calls and 81 review entries each, 0/2303 local planner tokens. Audited 58 runs and 102 crop hashes. Both abstained throughout, so edit precision undefined. No evidence of safety or planning benefit.

Pahala 17 sheets, 68 nodes, 28 links. Virden 10 sheets, 402 nodes, 249 links. Ruttan two sheets, six nodes, no links. 12 graphs without links. Before model inference selected positive examples on eight Pahala/Virden sheets in landmarks510.py. Initial, fixed and agent each matched 5/41 points and 2/20 typed links. Paired difference zero with degenerate [0,0] percentile intervals. Convenience sample only. No complete independent labels, precision, graph F1 or reliable harm estimate. Obtain blind reviewed annotations before accuracy claims. Ran python -m unittest (131 passed) and ruff check . (passed). No training, Git staging, commit or push. Remain paused.

### Phase 5.11 · Local RTX 5060 fine-tuning

Continued without Haile and Salina. User authorized adaptation, superseding the earlier training reservation only for Virden. Inspected all 41 prior point positions in source crops. Used 33 Virden points from sheets 6, 7, 8, 12 and 13. Pahala 9, 22 and 24 retained for validation. No Gupta or synthetic sheets in the adaptation data. Both Ruttan pages excluded from training and validation. Marked 23 points and eight typed links in six selected regions from raw-sheet crops before adapted inference. Single-reader annotations, no independent signoff. Phase 5.10 had already examined both sheets.

Ran .venv/Scripts/python prepare511.py, py -3.12 train511.py, .venv/Scripts/python phase511.py, audit511.py and summary511.py (last three under .venv). Python 3.12 PyTorch 2.12.0.dev20260408+cu128 on RTX 5060 Laptop GPU. Seed 511, 300 steps, batch 24, 10.38 seconds training, peak allocated 122000896 bytes. Original SHA256 db8925c4e3b3b371a7ffa5298be6a2a71ee53f6a08dfc52ed10fd1d2d9eac13d. Adapted data/detector511/step300.pt ac2d6ee1a96fbc47b1e3ee9fb0e24f8219bb6b30789784bbd9c33966132f22b8. Optional ONNX export failed after checkpoint save. Retried package download but DNS and transfer failures persisted. Removed export step and used native CUDA for all four arms via worker511.py. All five original topologies matched archived results. Rebuilt and rescored all 20 saved graphs.

Pahala positive checks improved from 3/8 to 7/8 points, links unchanged at 2/4. Ruttan baseline 1/23 and 0/8, preprocessing alone 3/23 and 0/8, adapted raw 1/23 and 0/8, combined 17/23 and 4/8. Combined predicted 19 points and five links in regions. Mean regional F1 by drawing 8.33 to 81.36% nodes and 0 to 59.52% links. Paired improvements 73.03 and 59.52 percentage points. Exact two-drawing bootstrap percentile ranges 72.73 to 73.33 and 33.33 to 85.71 points respectively. One facility is insufficient for population inference. Full-page predictions rose from 6 to 250 nodes and need independent review. No controller comparison or safety inference. All 133 tests passed and Ruff passed. No deployment, staging, commit or push.
Phase 5.12 development. Reviewed source crops before adapted scoring. Ran python dev512.py. The first geometry attempt increased spurious nodes on Pahala. Suppression of double walls reduced extra junctions from 26 to 6 vs Phase 5.11 in three provisional tank windows. Freeze PHASE512.md before Ruttan comparison.

### Phase 5.12 · Local results

Added eight Ruttan windows with 39 junctions and 15 typed connections to six existing windows, plus three Pahala tank regions with five junctions. Visual check used contrast-adjusted source crops and coordinate overlays before scoring. Removed one proposed direct link across a valve. Labels remain provisional. Ruttan data were seen in earlier pilots and excluded from training and development. No new model training. Reused local Phase 5.11 step 300 image predictions.

Ran python dev512.py and froze PHASE512.md before the primary run. Ran python bench512.py and python audit512.py in .venv with py -3.12 worker511.py for CUDA rescan. Copied runs/phase512 CSVs to results/phase512 and ran python summary512.py. Replayed four controller runs and verified 34 evidence hashes. Both arms used 22 calls and 55 review entries each. Fixed 7.59 s and zero model tokens. Agent 41.89 s and 401 local tokens including cold start. Shared geometry 3.28 s, excludes cached inference. GPU samples peaked at 59% and 5865 MiB system-wide. No tool errors, edits or measurable planning benefit. Zero approvals preclude claims of edit accuracy or safety.

Ruttan combined regions, primary versus previous. Correct junctions rose from 43 to 51 of 62, false junctions 19 to 33. Correct typed links 8 to 11 of 23, false links 9 to 14. Mean per-sheet node F1 69.38 to 70.04%, connection F1 40.66 to 45.56%. Paired two-sheet bootstrap intervals for changes in percentage points span -4.21 to 5.54 and 1.59 to 8.21 respectively. Both agent minus fixed differences and intervals zero. Old six windows only 59.52 to 66.67% connection F1, new eight 20 to 25%. Small correlated samples cannot support population claims.

Ran python ablation512.py separately after observing the primary tradeoff. The conservative rule reduced false junctions to 10 and false links to four but found only 29 true junctions and five links. Regional edge F1 32.47%. No deployment. Pahala tank development improvements did not generalize. Retain results including negative outcomes. Ran python -m unittest (137 passed) and ruff check . (passed). No staging, commit, push or Phase 6 work.
Phase 5.13 setup. Trained from real Virden centerlines only. Marked nine more regions, corrected a tee position on sheet 51 after visual linework review and ran the independent PDF path check. Two prior points flagged, no original labels changed. Selected gate on Pahala. Freeze PHASE513.md before scoring.

### Phase 5.13 local results

Ran .venv/Scripts/python pipes513.py to generate six partial centerline masks from Virden pages 6, 7, 8, 12 and 13. Ran py -3.12 segment513.py and py -3.12 predict513.py on RTX 5060 Laptop GPU. Two-level U-Net, 66,937 parameters, 500 steps, seed 513. 15.64 seconds training, 297,793,024 peak allocated bytes, 206,147,584 during inference. Native checkpoint data/segment513/segment.pt SHA256 99b68c3b0bc8ba3ddef9249bbd4db1eaa4ed49a204a128e65c7702590e6217a6. No synthetic sources. Half-scale bands, sparse real supervision, no expert masks.

Added nine windows, 16 points and seven links to Ruttan. Visually checked raster overlays and corrected an offset in one new sloping branch. Ran python verify513.py against vector primitives from the original PDF separately from segmentation. Of 78 points, 76 had both stroke orientations. All 30 links passed corridor support thresholds. Sheet 51 zero-based window 1 point 0 (dashed corner) and window 4 point 10 (control line at a symbol) remain provisional. Retained both for matched comparisons. No second human review. The vector test cannot establish semantic connectivity, missed labels or correct equipment interpretation. Same previously seen facility, held out of fitting.

Ran python dev513.py on Pahala and froze 0.50 before comparison. Ran python bench513.py, copied scores.csv, pixels.csv, check.csv and training.json to results/phase513 and ran python summary513.py. Phase 5.12 to 5.13 across 23 windows, 61 to 23 true nodes, 76 to 21 false nodes, 13 to 2 true typed links, 33 to 9 extra links. Mean regional F1 by sheet 56.76 to 38.79% nodes and 34.06 to 10.85% links. Paired differences -17.97 and -23.21 percentage points. Two-sheet bootstrap ranges [-28.38,-7.55] and [-27.38,-19.05]. Original 14-window connection F1 reproduced at 45.56%, falling to 14.35%. Added nine windows 14.58% to 0%. One facility cannot support population estimates. Separate four-crop foreground band precision 96.88%, recall 39.08%, Dice 55.69%. A hard mask removes true signal. Keep model experimental. No controller trial this phase. Ran python -m unittest (141 passed) and ruff check . (passed). No staging, commit, push or deployment.
Phase 5.14 development. Ran pipes514.py then segment514.py and predict514.py locally. Increased Virden supervision to 14 crops. Ran dev514.py on Pahala and tightened the CAD-only junction rule after extra tank detections. Frozen PHASE514.md before Ruttan scoring.

## Phase 5.14 local replay and comparison

Ran .venv/Scripts/python pipes514.py, py -3.12 segment514.py and py -3.12 predict514.py. Eight new partial masks plus six original crops across ten real Virden sheets. Seed 514, 800 steps, RTX 5060 Laptop GPU, 23.00 s, 303153664 peak allocated bytes. Checkpoint SHA256 453c8ac2d531271e3c7479eed711ebabf0fda47c33ec7b586aaa14c4211fe2af. Four Ruttan bands had precision 98.15%, recall 54.86% and Dice 70.38% vs Phase 5.13 Dice 55.69%. Training duration, seed and supervision changed together.

Ran dev514.py on Pahala, then bench514.py and audit514.py in the project environment. Extracted 4143 and 4906 native PDF strokes on Ruttan 50 and 51. No original CAD files. Rebuilt graphs, replayed both controllers and verified 36 evidence hashes. Copied runs.csv, scores.csv, pixels.csv and training.json to results/phase514. Ran python summary514.py.

Across 23 regions on two sheets, Phase 5.12, vectors plus vision, and optional segmentation support respectively matched 61/78 junctions each with 76, 38 and 41 extras. Sheet mean junction F1 56.76%, 69.46%, 68.10%. Typed links 13/30, 15/30, 15/30 with 33, 26 and 28 extras. Mean connection F1 34.06%, 44.70%, 42.78%. Full fusion gained 8.72 points over baseline (paired two-sheet bootstrap range +0.77 to +16.67) and lost 1.92 points against unmasked extraction. For the original 14 regions full fusion reached 56.58% vs 45.56%, and for the nine added regions 16.99% vs 14.58%. Two provisional points remain. Same PDF geometry informed earlier checks. Single-reader labels and two reused sheets preclude independent generalization claims.

Each policy used 11 of 12 calls per sheet and left 49 reviews total. Fixed 6.73 s and zero tokens, Qwen3 17.94 s and 400 reported tokens across two runs each. Shared geometry 5.89 s. Device sampling peaked at 38% utilization and 5674 MiB during benchmarking. Zero edits, zero observed controller harm, no repair benefit. No controller comparison on the unmasked variant. Ran python -m unittest (146 passed) and ruff check . (passed). No staging, commit, push or deployment.

## Phase 5.15 local acquisition and review

Searched government, procurement, regulator and project archives. Ran .venv/Scripts/python collect515.py with local acquisition batches, retried interrupted transfers using curl.exe and checked overlap on resumed bytes. Used review515.py contact sheets, extracted text, project indexes and selected title blocks. Excluded a general arrangement at Yuengling 78, legends, simple process flows, standalone layouts and uncertain sources. No synthetic or mixed-origin dataset admitted.

89 distinct source URLs including three prior sources. 40 readable PDFs containing 8528 pages. 49 URLs yielded no usable complete file including denials, resets, incomplete responses, certificate errors and timeouts. Local data/industrial515/freeze.py recorded hashes and source decisions. Only reviewed subsets of 27 PDFs contributed candidates. Narrowed the similarity crop after common title framing flagged distinct Pahala sheets. Of 319 screened candidates, excluded one identical sheet and held 35 possible repeats or alternate designs. Kept 54 engineering flow schemes separate. Final strict inventory 229/500, 29 prior and 200 new in 22 project groups. Shortfall 271. Manual screening and visual similarity cannot rule out all duplicates or establish operating status. No independent audit or new graph labels. Original 30 scored connections unchanged.

Ran python screen515.py and python screen515.py --fresh. Both produced manifest SHA256 f0f6d425aa4202863934952b133eee253236de7318e2b803c6ecd2d453f495fe. Ran python -m unittest (151 passed) and ruff check . (passed). See PHASE515.md and results/phase515. No training, staging, commit, push or deployment.

## Phase 5.15 continued locally

Used collect515.py, public source search, curl range retries with byte overlap checks, review515.py, PDF title blocks, project indexes and source checks. Updated the source register using local data/industrial515/freeze.py. Kept 229 prior sheets in initial229.csv. The extension added 281 for 510 unique rendered P&IDs across 60 project groups. The 178 distinct URLs yielded 110 unique readable documents across 111 URLs, with 18,989 pages including non-drawing material. Only 63 documents contributed accepted P&IDs. Flint downloads cg1 and cg2 had the same hash. Kept one. Restricted or ambiguous source material was excluded. Additional candidate sources included municipal bids, mine remediation plans and public water treatment design reports.

Ran python screen515.py on 645 candidate sheets. Exclusions comprised 71 repeat or variant holds, two high-similarity pages, one identical page, seven PDF warning holds and 54 separately classified PEFS. No phase split has been assigned. Review does not establish full semantic uniqueness, construction status, legibility of every annotation or independent expert verification. No publication, training or push.

## Phase 5.15 reproducibility and Phase 5.16 local review

Rebuilt with `python screen515.py --fresh`. The 510-sheet manifest reproduced SHA-256 2196c6daa58e712c3b0de0fb00d1094e85fbf7736072b9f9fc88f5b0eabac6db.

Ran `python -u propose516.py` on 504 sheets and `python propose516.py --append` for six more, then `python audit516.py`. Earlier pilot suggestions included many boxes, prompting tighter margin and clutter checks. The local CPU run produced 10,519 suggestions on 496 sheets, including 8,224 solid and 2,295 non-solid. Fourteen had none. The source and raster links, proposal hashes, geometry and queue totals passed checks. AI inspection of 48 sampled crops found 22 plausible segments, 14 likely graphics and 12 unclear. See results/phase516/triage.csv. No measured accuracy or new ground truth. Zero of 5,000 new verified connections.

Ran `python -m unittest` (157 passed), `ruff check .` (passed) and local Edge smoke test `python data/browser516.py` (review, reload, blind tracing and export passed on isolated data). Started `python annotate516.py --no-browser` in a terminal session. Local queue returned 510 sheets and reader1 had zero decisions. See PHASE516.md for restart and reconciliation. No training, Phase 6 or push.

## Phase 5.17 | Local proposal filtering

Ran python cad517.py, python filter517.py, python sample517.py and python summary517.py on CPU. Preserved 5.16 and all source IDs. 452/510 sheets had usable native strokes and 422 had curved symbol candidates. Strict rules deferred 20/58 plausible segments on 96 development crops. Conservative rules protect crossings, repeated rules, heavy strokes and likely equipment ports. The revised queue has 7,718 suggestions on 488 sheets. A repeated run gave an identical decisions file hash.

On 72 fresh crops from 56 previously unsampled sheets, likely graphics fell from 17 to 8, plausible segments from 44 to 38 and uncertain from 11 to 8. This is AI triage without verified labels. Preserve deferred paths for manual checks. See PHASE517.md and results/phase517/comparison.csv.

Ran python -m unittest (163 passed), ruff check . (passed), and local python data/browser517.py on an isolated database. Checked all 510 filtered batches, blind views, review, reload, manual trace and export. Started python annotate517.py --no-browser and checked both loopback queues. No model retraining or Phase 6.

## Phase 5.18 | Learned evidence, targets missed

Ran py -3.12 detect518.py with local detector56 weights SHA-256 db8925c4e3b3b371a7ffa5298be6a2a71ee53f6a08dfc52ed10fd1d2d9eac13d. RTX 5060 Laptop GPU, 284376064 peak allocated bytes, 15542 endpoint locations in 510 sheets. Ran .venv/Scripts/python features518.py and py -3.12 filter518.py. Trained two Extra Trees filters on 178 prior AI judgments with project-grouped calibration. Reused frozen detector weights. No new human labels.

Ran sample518.py and summary518.py in the project environment. Frozen multithreaded decisions SHA-256 71d1b0e62d05194f726d01ce0968d620a63d74817c828a8ceb75d6914f5f5ca4 before visual assessment. Single-thread refit for reproducibility changed scores by at most 1.12e-16, with zero decision changes across 10,519 proposals. See results/phase518/fit.csv. Fresh sample of 120 proposals on 16 sheets from nine previously unsampled project groups. Phase 5.18 retained 56/61 plausible, 18 likely graphics and 12 uncertain. Phase 5.17 retained 58/61, 16 and 13. Post hoc sweep found no threshold meeting both targets. Keep 5.17. See PHASE518.md.

Ran python -m unittest (168 passed), ruff check . (passed), data/browser518.py with a temporary history (510 batches, blind views, accept, reload, manual trace and export passed). Experimental reviewer uses port 8518. No Phase 6 work.
