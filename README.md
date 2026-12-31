# PID-Agent

Can one adaptive planner recover more P&ID graph errors than a fixed procedure with the same tool budget? This repository implements the controlled experiment first. It is a research prototype for digitization and cannot certify engineering designs.

[Roadmap and handoff](AGENTS.md) · [Research log](LOG.md)

## Start locally

Use Python 3.12, uv and curl. From the project root in PowerShell run

```powershell
uv venv --python 3.12
uv pip install -r requirements.txt
.venv\Scripts\python prepare.py
```

The preparation script caches byte ranges from the pinned Zenodo ZIP, checks sample CRCs and builds data/manifest.csv. To use a complete local archive, place PID2Graph.zip under data/ first. The script checks its published MD5 and extracts the same sample. The source and original drawing ID determine a stable split via SHA-256. Overlapping patches stay together.

## Sources

- [PID2Graph v1](https://zenodo.org/records/14803338), Stürmer, Graumann and Koch, [DSAA 2025](https://doi.org/10.1109/DSAA65442.2025.11248012). The record lists CC BY-SA 4.0 and source-specific credits. Preserve attribution and review terms before distributing derived data.
- [IIT Bombay dataset exploration](https://github.com/LatentSpaceIITB/pid_drawings/tree/0e12843) informed inspection and visualization.
- The December 2026 PID-Agent proposal is a local research brief. No novelty or performance claim has been established.

## Run the controlled baseline

```powershell
.venv\Scripts\python -m unittest -v
.venv\Scripts\python experiment.py --drawing 100 --mode missing --seed 42
foreach ($id in 0,1,10,100) {
  foreach ($case in 'clean','missing','missing-any','false') {
    .venv\Scripts\python experiment.py --drawing $id --mode $case --seed 42
  }
}
```

Drawings 0, 1 and 10 are development inputs. Drawing 100 is validation. Preserve unevaluated test drawings. See Phase 5 for the screened cohort. Each run writes initial and final GraphML, an overlay and report.json under runs/. Blue marks nodes. Green and red mark accepted and rejected inspections. A source crop is saved when a line is inspected. Repeating the same configuration replaces that run.

- **clean** leaves the input intact. **missing** samples a connector-to-connector edge. **missing-any** samples any edge. **false** inserts a solid edge between unconnected connectors. Use --count to set severity.
- **E0** scores the candidate directly. **E1** investigates at most one pair when exactly two connectors have abnormal degree and each remains attached to a different component. It requires near alignment, uninterrupted dark pixels and no intervening annotated object. It can only add a solid edge. Use --budget 0 to disable investigation. Larger budgets currently allow one inspection.
- Exact node IDs are valid for this edge-only experiment. Typed undirected edge counts retain multiplicity. Recovery measures initial errors fixed. False correction measures loss of initially correct elements. New extras are counted separately. Undefined ratios are null. Review lists abnormal connectors only. An empty queue cannot rule out undetected errors.

This is a deterministic baseline. The planner, retrieval and general extraction stages remain open. See the log for smoke tests and their limitations.

## Phase 1.5 · Paired validation

Run after setup. The cohort script downloads additional Zenodo ranges and verifies member CRCs. Allow about 180 MB for ranges and extracted pairs in addition to the original sample.

```powershell
.venv\Scripts\python cohort.py
.venv\Scripts\python benchmark.py
.venv\Scripts\python summarize.py runs/phase15/validation.csv
.venv\Scripts\python -m unittest -v
```

[Recorded per-case metrics](results/phase15.csv) · [Method and limitations](LOG.md#phase-15--2026-12-29)

| Single-error task | Original E1 | Enhanced E1+ | E1+ drawing bootstrap 95% interval |
|---|---:|---:|---:|
| Missing edge, any type | 11/320 | 293/320 (91.6%) | 87.5–95.3% |
| Random false connector link | 0/320 | 312/320 (97.5%) | 95.6–99.1% |
| Nearest eligible false connector link | 0/320 | 317/320 (99.1%) | 97.8–100% |
| Clean graphs preserved | 32/32 | 32/32 | — |

E1+ checks attachments against symbol boundaries and local ink. It traces aligned segments between adjacent ports or crossings and looks for solid or dashed patterns. It removes a solid link between two overloaded connectors only when the direct segment lacks support off axis or both ports visibly belong to the same intervening symbol. It can commit one edit and abstains if candidates compete or exceed budget. Run traces are under runs/phase15 by source, drawing, mode and seed.

Each CSV row compares identical input graphs. Recovery requires the correct endpoints and edge type. Harm counts lost correct edges plus new extras. Calls count candidate image inspections, excluding graph scans. Time measures repair only and varies by machine. Budget exhaustion refers to E1+. Node F1 remained 1 because these trials change only edges.

These are development results on 32 validation drawings. Some seeds repeat nearby insertions. The benchmark assumes correct nodes and at most one corrupted edge. False insertions are restricted to connectors. Crossings, multiple errors, incorrect nodes and real extractor outputs need further evaluation.

## Robustness checkpoint · Phase 1.5

[Stress cases](results/robustness.csv) · [Original crossing replay](results/crossing_replay.csv) · [Protocol and caveats](LOG.md#robustness-checkpoint)

The revised deterministic rules can commit several independent edits. They check crossing links for skipped junctions and unsupported paths, prioritize missing branches, and require repeated gaps to infer a dashed line. Run after initial setup with the original Phase 1.5 CSV present.

```powershell
.venv\Scripts\python cohort.py --limit 24
.venv\Scripts\python stress.py
.venv\Scripts\python replay_crossings.py
.venv\Scripts\python stress_summary.py
.venv\Scripts\python -m unittest
```

Generated CSVs and per-case traces go under runs/robust. The summary reads the committed results/robustness.csv. Compare generated cases.csv with that file to verify reproduction. The three CSV prefixes are plus (original E1+, eight inspections), multi (revised, eight) and extended (revised, 24). The exact column requires the entire typed edge multiset to match. Harm counts lost correct edges and new extras.

| Case | Errors fixed at 8 checks | Graphs fully restored at 8 | Graphs fully restored at 24 |
|---|---:|---:|---:|
| Missing crossing link | 221/240 | 221/240 | 232/240 |
| Aligned false crossing link | 209/240 | 209/240 | 233/240 |
| Degree-preserving swap | 794/960 | 135/240 | 187/240 |
| Two missing and two extra | 864/960 | 161/240 | 205/240 |
| Four missing and four extra | 1,654/1,920 | 92/240 | 157/240 |

The 48 clean controls were unchanged. On the earlier 96 crossing deletions, exact recovery rose from 72 to 90 with eight checks and to 94 with 24. Those replay cases are reported separately. These validation results cover simulated corruptions of graphs with intact nodes.

## Phase 2 · Read-only tools

[Validation results](results/phase2.csv) · [Research notes](LOG.md#phase-2-tools)

Use the pinned requirements, including Pydantic. Each Tools instance snapshots one undirected NetworkX MultiGraph with string node IDs and a grayscale drawing. Coordinates use the original image, with right and bottom crop edges excluded. A new graph version requires a new session. No tool mutates the source or commits edits.

| Tool | Inputs | Returned evidence |
|---|---|---|
| crop_image | region [left, top, right, bottom], optional padding | PNG, bounds clipped for padding, scale, SHA-256 |
| inspect_region | evidence_id of a crop or trace | Ink fraction, intensity range, connected components and quality flag |
| query_graph | node, depth 0–4, optional target | Induced neighborhood with keyed edges, full degrees and shortest path within depth |
| validate_graph | No arguments | Errors for broken labels, coordinates and edges, warnings for unusual degrees and parallel edges |
| trace_connection | u, v, optional bend [x,y] | Pixel coverage, gaps, intervening nodes, line type and source crop |
| verify_patch | u, v, operation, edge_label, base_version, evidence_id | Support decision and reason for one proposed add or remove |

### Example

After prepare.py, run this Python snippet in the project root. It checks whether a real solid edge should be removed. The expected decision is false.

```python
from PIL import Image
from experiment import load
from prepare import ROOT
from pid_tools import Tools

path = ROOT / "PID2Graph/Complete/Dataset PID/0.png"
image = Image.open(path)
graph = load(path.with_suffix(".graphml"), image.size)
s = Tools(image, graph, "runs/demo", budget=8)
pair = {"u": "crossing1", "v": "crossing2"}
trace = s.call("trace_connection", **pair)
if trace["status"] == "ok":
    decision = s.call("verify_patch", **pair, operation="remove",
                      edge_label="solid", base_version=0,
                      evidence_id=trace["evidence_id"])
    print(decision)
else:
    print(trace["error"])
```

Tool calls accept JSON-compatible parameters. A successful call can return supported=false. Missing or altered files, invalid parameters and exhausted budgets return status=error. Failed attempts count against the budget. Each local session directory contains snapshot.json, events.jsonl and image evidence. Both event and evidence IDs belong to that session. The on-disk log is an audit trail, not a resumable session.

### Reproduce the flagged-region evaluation

```powershell
uv pip install -r requirements.txt
.venv\Scripts\python prepare.py
.venv\Scripts\python cohort.py --limit 24
.venv\Scripts\python -m unittest -v
.venv\Scripts\python tool_benchmark.py
.venv\Scripts\python tool_summary.py runs/tools/probes.csv
```

The benchmark specifies the endpoint pair. It checks whether evidence supports an edit, independently of whether a planner could discover that pair. The verifier supported 232/240 missing links and 203/240 false-link removals. It declined all 480 harmful controls. These are simulated, aligned crossing cases. The current implementation measures pixels and graph structure. It does not read text, infer drawing conventions, or verify general curved routes. A user-supplied right-angle bend can be measured but remains subject to review.

## Phase 2 verification improvement

[Direct-edge results](results/verification.csv) · [Bends and scan damage](results/bends.csv) · [Method and limitations](LOG.md#verification-improvement)

Use `from verification import Verifier` and initialize it like `Tools`. This opt-in verifier adds a removal check for visible turns at both endpoints with an alternative graph path. The original Phase 2 verifier remains available. For a proposed multi-turn route, call `session.call("inspect_route", nodes=ordered_ids)` with 4–10 distinct wire nodes in graph order. It checks each solid segment and returns an evidence crop, the bend count, segment measurements and a support decision. This does not authorize a direct shortcut between the endpoints.

| Condition | False links eligible for removal | Missing links supported | Intact routes supported |
|---|---:|---:|---:|
| Original | 223/240 | 232/240 | 223/237 |
| Blur and Gaussian noise | 221/240 | 231/240 | 221/237 |
| Salt-and-pepper noise | 223/240 | 225/240 | 223/237 |

No false additions or genuine-link removals were approved among 1,440 primary negative controls. All 711 interrupted route checks and 240 additional removal requests on damaged genuine links were declined. These are repeated measurements of flagged regions on 48 validation drawings. The observed rates exceed 90% for false-link removal, but the confidence intervals extend below that threshold.

After the Phase 2 environment and cohort setup, run

```powershell
.venv\Scripts\python -m unittest
.venv\Scripts\python verify_bench.py
.venv\Scripts\python bend_bench.py
.venv\Scripts\python verify_summary.py
.venv\Scripts\python -c "from verify_summary import summarize, Path; summarize(Path('runs/verification'))"
```

The first summary reads the committed results. The second reads the local rerun. Raw crops, snapshots and tool events stay under runs/verification.

## Phase 3 · Single-agent repair

[Paired metrics](results/phase3.csv) · [Trial details](LOG.md#phase-3-paired-comparison)

The CLI accepts a drawing and a candidate GraphML. One LangGraph planning node gets a short menu of validated next actions, observations and remaining calls. In E3, local Qwen chooses a menu item. Deterministic nodes query the graph, trace pixels, request verification and apply approved edits to a copy. In E2 the same workflow follows a fixed order, tracing the first eligible pair and requesting verification immediately when supported. Neither policy receives the reference graph, corruption location or mode.

### Run locally

Install the pinned requirements and prepare the earlier dataset sample. E3 requires Ollama running on 127.0.0.1:11434 with qwen3:8b available locally. Check with `ollama list`. E2 and the unit tests work without a model. Model inference stays local. Leave external tracing disabled for private inputs.

```powershell
uv pip install -r requirements.txt
.venv\Scripts\python -m unittest
.venv\Scripts\python prepare.py
.venv\Scripts\python cohort.py --limit 26
.venv\Scripts\python compare.py
.venv\Scripts\python phase3_summary.py runs/phase3/paired.csv --audit
.venv\Scripts\python agent.py "data/PID2Graph/Complete/Dataset PID/233.png" "runs/phase3/Dataset PID/233/mixed4/initial.graphml" --out runs/demo-phase3
```

Add `--fixed` and use a separate output directory to run E2. Set `--budget 8` to reproduce the cap. The CLI exports final.graphml, report.json and overlay.png. Green marks committed regions and orange marks other inspections. Each local evidence folder contains the source snapshot metadata, image crops and event stream for a graph version. A failed planner call stops the run and leaves unresolved candidates for review. The comparison script aborts on planner failure. Running phase3_summary.py without arguments summarizes the published CSV.

### Scope

The deterministic issue screen considers aligned wire links and potential shortcuts. The model can choose among the first four pending issues, query two-hop context, trace, request verification of a staged candidate or abstain. Each pair can be queried and traced at most once per version. Inconclusive traces are deferred. Accepted changes invalidate other pending evidence. The verifier and global budget remain outside model control. The review queue includes unexamined hypotheses and does not count actual errors. Node repair, direct symbol attachments, arbitrary diagonal routes, visual retrieval and rollback are outside this experiment.

### Paired validation outcome

At eight tool calls, E2 fixed 69/96 errors and E3 fixed 45/96. Both preserved 16/16 clean controls. The fixed policy averaged 0.33 seconds per graph and the Qwen policy averaged 1.78 seconds. The adaptive policy was slower and less accurate on these cases. See the log for limitations, including 13 symbol attachments beyond the current action set.

An eight-call cap allows only three verified edits after validation. We therefore also reran just the four-error cases at 12 calls. E2 recovered 44/64 errors and E3 recovered 29/64. [Supplemental results](results/phase3_mixed12.csv)

```powershell
.venv\Scripts\python compare.py --budget 12
.venv\Scripts\python phase3_summary.py runs/phase3/mixed12.csv --audit
```

## Phase 3.5 · Strategy planning and symbol attachments

[Paired results](results/phase35.csv) · [Attachment controls](results/phase35_contacts.csv) · [Research notes](LOG.md#phase-35-comparison)

The new LangGraph policy uses local Qwen3 to choose an investigation strategy. It can reconsider once after strong anomalies have been processed. Deterministic code ranks the remaining candidates, reserves one call for verification and immediately checks a supported trace. A model failure ends the run with issues for review.

Attachment verification requires an unoccupied degree-one port, one matching symbol boundary, an outward-facing wire, visible contact, incoming line support and ink inside the symbol away from the wire. The verifier supports solid attachment additions only. The original wire verifier remains active for all other changes.

### Run one drawing

After the Phase 3 setup, provide a drawing and an uncorrected GraphML with matching coordinates. This example uses the earlier mixed case.

```powershell
.venv\Scripts\python hybrid.py "data/PID2Graph/Complete/Dataset PID/233.png" "runs/phase3/Dataset PID/233/mixed4/initial.graphml" --budget 12 --out runs/demo35
```

Use --rules to run ranked deterministic checks without Ollama. The CLI writes final.graphml, report.json, overlay.png and source evidence. Green regions mark approved changes. Other inspected regions are orange.

### Reproduce the comparison

Run summary35.py without arguments to inspect the published results. To regenerate the extension, prepare the Phase 3 cohort with --limit 26. Retain the original Phase 3 CSVs. The final local audit also needs the two original compare.py runs and their local evidence directories.

```powershell
.venv\Scripts\python -m unittest
.venv\Scripts\python phase35_cases.py
.venv\Scripts\python contact_bench.py
.venv\Scripts\python compare35.py rules
.venv\Scripts\python compare35.py model
.venv\Scripts\python compare35.py adaptive
Copy-Item runs/phase35/contacts.csv results/phase35_contacts.csv
.venv\Scripts\python summary35.py --assemble
.venv\Scripts\python audit35.py
```

The assembly step replaces the published Phase 3.5 CSV. E2 and E3 use the original Phase 3 policies. The fixed_contact control adds attachment checks to fixed ordering. The ranked control also changes anomaly priorities. Hybrid is the first model prompt and adaptive is the revised Phase 3.5 prompt. The 12-call rows repeat only mixed cases and must be analyzed separately.

### Phase 3.5 outcome

On 32 drawings and 192 injected errors at eight calls, E3.5 recovered 151 (78.6%), E2 recovered 143 (74.5%) and E3 recovered 91 (47.4%). At twelve calls on the repeated mixed subset, E3.5 fully repaired 20/32 graphs, E2 repaired 4/32 and E3 repaired 0/32. The fixed control with attachment verification produced identical final graphs to E3.5 and ran faster. This experiment demonstrates the value of attachment verification. The added benefit of model planning remains unproven.

## Phase 4 · Visual retrieval and graph context

Run `.venv\Scripts\python summary4.py` for the published comparison. It pairs [new runs](results/rag.csv) with the Phase 3.5 fixed_contact and adaptive controls by drawing, corruption and budget. The twelve-call trial repeats the mixed cases. Keep it separate from the primary eight-call trial.

E4 uses normalized CLIP ViT-B/32 embeddings and FAISS inner product search over 2,431 crops from 16 complete training drawings. E5 reranks the visual shortlist using 55% CLIP similarity, 25% shape similarity and 20% agreement between directions and neighbor classes. The queried direction is excluded from crossing agreement. The experiment measures the combined effect of shape and graph context. Legend and OCR tag matching remain outside this evaluation.

The LangGraph agent can spend one call on up to eight uncertain crossing pairs after higher-priority checks. Each endpoint gets up to five references from distinct drawings among the first 48 eligible matches. Identical crops are excluded. Reference votes affect inspection order for the current graph version only. Edits still require evidence from the target and independent verification. Reports record source regions, scores, votes and approved patches.

[Symbol queries](results/symbols.csv) measure whether a known symbol's class appears first or anywhere in five results. The query omits its class and ID. E5 sees annotated neighboring context. Search expands beyond 48 when necessary to obtain five distinct drawings. These trials use the same 384 boxes twice, once clean and once with blur and noise. They do not test symbol detection or automated relabeling.

### Reproduce locally

Install the updated requirements. Prepare the Phase 3 cohort and run compare.py and phase35_cases.py as above to create the original candidate graphs. Keep the same local Ollama model. references.py downloads training pairs and checksum-pinned CLIP weights. Indexing and visual inference run on CPU. The copy commands replace the published Phase 4 tables with local measurements.

```powershell
uv pip install -r requirements.txt
.venv\Scripts\python references.py
.venv\Scripts\python visual_index.py
.venv\Scripts\python compare4.py
.venv\Scripts\python symbol_eval.py
.venv\Scripts\python audit4.py
Copy-Item runs/phase4/rag.csv results/rag.csv
Copy-Item runs/phase4/symbols.csv results/symbols.csv
.venv\Scripts\python summary4.py
```

To inspect one E5 repair and export its starting revision, use a fresh output directory. Omit --rerank for E4. journal.py accepts a revision number from zero through the last committed version and refuses to overwrite an existing file.

```powershell
$graph = "runs/phase3/Dataset PID/109/crossing/initial.graphml"
.venv\Scripts\python rag.py "data/PID2Graph/Complete/Dataset PID/109.png" $graph --out runs/demo4 --rerank
.venv\Scripts\python journal.py $graph runs/demo4/report.json 0 runs/demo4/before.graphml
```

### Phase 4 outcome

| Policy | Recovered at 8 calls /192 | Exact corrupted graphs /96 | Mixed at 12 calls /128 | Exact mixed graphs /32 |
|---|---:|---:|---:|---:|
| Fixed with attachment verification | 151 | 56 | 116 | 20 |
| E3.5 | 151 | 56 | 116 | 20 |
| E4 visual retrieval | 153 | 58 | 122 | 26 |
| E5 visual, shape and graph | 153 | 58 | 122 | 26 |

Both retrieval policies preserved every clean graph. All net gains came from false-edge removals. No harmful edits were observed. The primary gain of 1.04 percentage points has a paired 95% bootstrap interval of 0.00 to 2.60. E5 had lower clean symbol top-one accuracy than E4 (89.1% vs 94.0%). Retain E4 as the simpler retrieval candidate for further validation. See [the log](LOG.md) for the repeated mixed trial and timing limitations.

## Phase 4.5 · Prioritizing missing branches

The Phase 4 replay showed that some missing links never reached the verifier. FocusGraph screens up to 128 weak crossing pairs in one search call. For additions it takes the weaker of two directional ink measurements. For removals it takes the weaker indication of absent ink. It searches the visual index for the eight strongest candidates and combines the screen (75%) with the reference vote (25%). The planner may search again once the graph changes. Source tracing, attachment checks, approval and revision rules remain unchanged.

FocusVisual uses the same screen and CLIP. FocusGraph adds a small context adjustment (98% CLIP, 2% agreement on the remaining directions and edge types). The symbol experiment also tests a separate 2% shape adjustment. The earlier E5 used 20% graph and 25% shape. These weights are validation choices.

MedianGraph adds a second measurement to the same trace call for uncertain, unblocked missing links with visible endpoints, 28–90% coverage and at least five gaps. A 3×3 median filter suppresses isolated speckles. The filtered line must satisfy the existing non-solid classifier and have at least five gaps. Reports retain the original crop and both measurements when this succeeds. Existing edges are never filtered.

Use the Phase 4 prerequisites and this example to inspect a mixed case. Omit --median for FocusGraph or replace it with --visual-only for FocusVisual.

```powershell
.venv\Scripts\python focus.py "data/PID2Graph/Complete/Dataset PID/140.png" "runs/phase3/Dataset PID/140/mixed4/initial.graphml" --out runs/demo45 --median
```

Run summary45.py directly to read [published results](results/phase45). To regenerate locally, run the following from the repository root. The last copy replaces those tables.

```powershell
.venv\Scripts\python compare45.py E4
.venv\Scripts\python compare45.py FocusVisual
.venv\Scripts\python compare45.py FocusGraph
.venv\Scripts\python compare45.py MedianGraph
.venv\Scripts\python symbols45.py
.venv\Scripts\python negative45.py
.venv\Scripts\python audit45.py
Copy-Item runs/phase45/*.csv results/phase45/
.venv\Scripts\python summary45.py
```

Each mixed case has two deleted and two added edges. The 12-call experiment reuses the same 32 validation drawings and historical original-image E4 results. Hard images combine Gaussian blur (7×7, sigma 1.15), Gaussian noise (standard deviation 34 on an 8-bit scale) and 1% salt-and-pepper noise. A drawing-specific seed gives every policy identical damage. The original and damaged copies are paired observations. The original E4 and FocusVisual mixed cases have no additional intact controls in this phase. Candidate screening and repeat searches change the compute per call. See [the log](LOG.md) for results and limits.

### Phase 4.5 outcome

At twelve calls MedianGraph restored 61/64 missing edges on original drawings and 62/64 on damaged copies. E4 restored 59 and 58 respectively. MedianGraph removed 63/64 false edges on originals and 62/64 on damaged copies. It fully repaired 28/32 mixed graphs in each condition with zero observed harmful edits. Screening improved repair. The separate graph-context comparison showed no extra repairs. Median filtering was added after inspecting noisy failures on these same validation drawings. The results need independent confirmation.

## Phase 5 · Frozen held-out comparison

[Protocol at freeze](https://github.com/abdulmueez3-14/P-AND-ID-AGENT-/tree/5124f66) · [Measurements](results/phase5) · [Interpretation](LOG.md)

The protocol was committed before test download. It chose eight complete test parents per source by hash. Dataset PID/312 exceeded the preset similarity cutoff (0.981 against validation drawing 202). This left seven Dataset PID and eight PID2Graph Synthetic drawings. The screen is a thumbnail heuristic. Similar drawing families may still cross splits. Treat these parents as evaluated, including the excluded case. Preserve the remaining 87 test parents for future work.

| Policy | Implementation |
|---|---|
| E0 | Unchanged candidate |
| E1 | Original single-gap connector rule |
| E2 | Fixed order with attachment verification |
| E3 | Phase 3.5 adaptive strategy using Qwen3 8B |
| E4 | E3 with CLIP visual retrieval |
| E5 | E4 with the original shape and graph reranking |
| M45 | Phase 4.5 directional screening, light context and median retry |

Each policy sees the same input for a given case. Twelve calls is a ceiling. E0 uses none and E1 can inspect one pair. A retrieval batch counts once. Read the four tasks separately.

- **intact** checks preservation of reference graphs.
- **mixed4** deletes two typed edges and inserts two aligned false links.
- **lines** infers connections from scratch using pixels and supplied node boxes and classes. Its node F1 is 1 by construction. The extractor uses boundary contacts and axis-aligned ink measurements.
- **junctions** detects intersections of long horizontal and vertical strokes in the image alone. Predictions include equipment outlines and other incidental intersections. Scores use only reference crossing nodes and edges between them. Matching happens after inference. This tests a limited junction extractor without equipment recognition, OCR or node repair.

### Inspect or reproduce

The first command reads published measurements without downloading drawings. For a local replay use the Phase 4 environment, prior development drawings and training index, pinned Qwen model and NVIDIA telemetry. The duplicate screen uses the local development corpus. Compare its file hashes, nearest neighbors and eligibility with the published screen. Use a fresh runs/phase5 directory for a new benchmark. benchmark5.py skips completed rows on resumption. Keep the original published results intact.

```powershell
.venv\Scripts\python summary5.py
.venv\Scripts\python protocol5.py
.venv\Scripts\python benchmark5.py
.venv\Scripts\python audit5.py
.venv\Scripts\python -c "from protocol5 import OUT; from summary5 import summarize; from profile5 import profile; summarize(OUT); profile(OUT)"
```

The results table records typed multiset edge F1, class-aware node F1, recovered errors and adverse edits. exact counts edge equality and exact_graph requires node equality too. lost counts initially correct edges removed. added_wrong counts new extras. review counts unresolved hypotheses and can include many pairs for the same issue. E1 counts abnormal ports. The GPU trace samples the entire device. Very short runs may have no samples. Timings include controller startup and in-memory replay with warm caches, excluding candidate extraction and final scoring.

### Held-out outcomes

| Policy | Mixed repaired /60 | Exact mixed graphs /15 | Extracted line errors fixed /77 | Image-only junction harm | Mean seconds/run |
|---|---:|---:|---:|---:|---:|
| E0 | 0 | 0 | 0 | 0 | 0.006 |
| E1 | 0 | 0 | 0 | 0 | 0.008 |
| E2 | 53 | 10 | 14 | 10 | 0.460 |
| E3 | 53 | 10 | 14 | 10 | 0.763 |
| E4 | 56 | 12 | 14 | 10 | 1.057 |
| E5 | 56 | 12 | 14 | 10 | 0.994 |
| M45 | 58 | 13 | 14 | 11 | 1.061 |

Every policy preserved all 15 intact graphs. M45 recovered 29/30 missing and removed 29/30 false edges in mixed cases. On known-node extraction it restored 14/68 missing and removed 0/9 false edges. All 14 recoveries were on Dataset PID. No policy repaired a pixel-only junction error. Mean junction node F1 was 44.29%. Mean typed edge F1 fell from 34.83% to 34.67% under M45. Keep image-only results under human review. No adaptive planning or graph reranking benefit was demonstrated over the respective controls.

## Phase 5.5 · Learned localization and endpoint verification

[Frozen protocol](PHASE55.md) · [Measurements](results/phase55)

A compact convolutional detector predicts centers, offsets and box sizes for crossings and six symbol classes. Training uses half-resolution images and 256×256 object-centered crops with intensity augmentation. Inference stitches the interiors of overlapping 512×512 tiles. The detector scores are ranking signals. The pipeline checks junction localization and uses symbol interiors to block direct links. It does not infer symbol ports from the detected boxes. The image-only graph still represents crossings and their wires.

Use the Phase 4 dependencies and local reference index. The trained weights stay under data/detector55. With those weights installed, run on a raster using a new output directory.

```powershell
.venv\Scripts\python run55.py "data/PID2Graph/Complete/Dataset PID/109.png" --out runs/example55
.venv\Scripts\python summary55.py
```

In detections.png blue rectangles indicate symbols. Green circles mark high-scoring crossings and amber circles mark lower-scoring crossings. Approval also requires the existing trace and graph checks. See detections.json for scores, report.json for decisions, and initial.graphml and final.graphml for the extracted and reviewed graphs.

### Training and evaluation

Use the Phase 4 training drawings from references.py. Training requires a CUDA-enabled PyTorch environment separate from the existing evaluation environment. The recorded build used Python 3.14.4, torch 2.11.0+cu128, NumPy 2.4.2 and ONNX 1.24.0. Set TRAIN_PYTHON to that environment's Python executable. Preserve archived weights before retraining. GPU training can vary between runs. The frozen benchmark requires the exact recorded ONNX hash. Use summary55.py to read published measurements without local weights.

```powershell
.venv\Scripts\python samples55.py
& $env:TRAIN_PYTHON train55.py
.venv\Scripts\python detect55.py
.venv\Scripts\python score55.py
.venv\Scripts\python dev55.py
.venv\Scripts\python fresh55.py
.venv\Scripts\python bench55.py
.venv\Scripts\python audit55.py
.venv\Scripts\python -c "from fresh55 import OUT; from summary55 import report; report(OUT)"
```

The original evaluation used the Phase 5 local development and screened test corpus for duplicate checks. Replays must compare against the published screen. bench55.py reuses completed rows and cached predictions. Use a fresh local output directory for an independent run. The legacy arm uses Phase 5 extraction and M45. The gate arm changes only verification. The revised arm also changes extraction. Genuine extractions and injected mixed errors are separate tasks. A veto counts a rejected proposal that passed the older gate. It does not by itself indicate whether the proposal was wrong.

### Phase 5.5 outcome

On 16 fresh drawings, mean final junction edge F1 improved from 33.19% to 75.61%. With supplied nodes, the revised extractor found 351/354 non-solid links without a false non-solid prediction. The stricter gate prevented all 11 harmful additions on legacy junction inputs. The revised pipeline made no edits on genuine extracted graphs. On separate mixed controls it repaired 26/64 errors without an observed harmful edit. The extraction improvements and limited repair coverage should be reported together. See [the research log](LOG.md) for intervals and failure counts.

## Phase 5.6 · Directional detector

[Frozen protocol](PHASE56.md) · [Fresh measurements](results/phase56) · [Research log](LOG.md)

The expanded model learns crossing and equipment boxes, four incident directions and four non-solid line indicators. It uses two offset tile grids. A raster check identifies a page border and right-hand table divider. The detector excludes that margin. The controller separately checks for repeated table rows before accepting any grid deletion on an older graph. A short break can be retraced only when both detector endpoints, their predicted directions and the underlying raster support a solid wire. See verify56.py for the exact conditions.

The input image is the sole source for junction extraction. The scored graph includes crossings and their typed connections. Symbols can block unlikely links but the system does not reconstruct every equipment attachment, label or instrument loop.

### Inspect results or try a drawing

```powershell
.venv\Scripts\python summary56.py
.venv\Scripts\python run56.py "data/PID2Graph/Complete/Dataset PID/109.png" --out runs/example56
```

The summary uses only committed tables. The second command requires local data/detector56/detector.onnx, the Phase 4 reference index, the local Qwen model and a new output folder. It saves detections, annotated images, initial and final GraphML, evidence and the decision log. Green circles mark scores of at least 0.65. A green circle alone cannot authorize an edit.

### Training and evaluation

Use the environment described in Phase 5.5. Preserve both local weight directories before retraining. The frozen evaluation checks the original hashes. CUDA runs can produce different weights with the same seed. Use a clean output location for a new experiment. The benchmark reuses existing detections and completed rows. Retain all previous local drawings for the duplicate screen.

```powershell
.venv\Scripts\python samples56.py
.venv\Scripts\python arms56.py
& $env:TRAIN_PYTHON train56.py
.venv\Scripts\python detect56.py
.venv\Scripts\python dev56.py
.venv\Scripts\python probe56.py
.venv\Scripts\python fresh56.py
.venv\Scripts\python bench56.py
.venv\Scripts\python audit56.py
.venv\Scripts\python -c "from fresh56 import OUT; from summary56 import report; report(OUT)"
```

The probe requires Phase 5.5 validation predictions. In results.csv the extractor and agent columns independently select version 55 or 56. Initial and final F1 are averaged by drawing. The grid column is a subset of removal approvals. Harm measures lost correct edges plus newly introduced extras. Remaining extraction errors are counted separately.

### Phase 5.6 outcome

With 112 training parents and 15 eligible fresh drawings, mean image-only junction edge F1 rose from 82.16% under Phase 5.5 to 98.66% under Phase 5.6. The new extractor alone scored 98.58%. The new agent repaired one of 25 genuine errors on its own extractor and made no harmful edits. On the old extractor it removed 35 title-grid links and restored one missing link. Seven of 15 revised junction graphs matched their reference nodes and typed edges exactly. This is a result for the junction subgraph, with limited evidence of autonomous pipe repair.

## Phase 5.7 · Genuine repairs on fresh drawings

The [frozen protocol](PHASE57.md) compared three controllers on identical image-only junction graphs. Of 16 new parents, two exceeded the duplicate threshold. Nine of the 14 eligible drawings contained 36 missing and 10 extra typed edges in total. No errors were injected.

| Controller | Repaired | Harmful nodes / edges | Mean edge F1 | Mean seconds per drawing |
|---|---:|---:|---:|---:|
| Previous agent | 0/46 | 0 / 0 | 96.86% | 0.47 |
| Updated fixed | 1/46 | 0 / 0 | 96.91% | 0.70 |
| Updated agent | 1/46 | 0 / 0 | 96.91% | 0.88 |

Both updated controllers restored the same wire and removed no false edges. Node F1 averaged 98.15% throughout. The recovery target was missed. The agent gained 2.17 percentage points over the previous agent on these drawings (paired bootstrap 95% interval 0 to 15) and zero over fixed. One drawing accounted for 24 of 46 errors. A single correction gives little evidence about safety.

Run `python summary57.py` on [public scores](results/phase57/results.csv). Local replication with archived models and sources uses fresh57.py, bench57.py and audit57.py in order. See LOG.md for the separate validation follow-up. Phase 6 remains paused.

## Phase 5.8 · Missing endpoints

[Protocol](PHASE58.md) and [fresh results](results/phase58/results.csv). On 12 Dataset PID and two Synthetic drawings, only three drawings had any typed junction-edge errors. The raw detector missed four of 1,336 reference junctions and produced four extra junctions.

| Controller | Junctions restored | Missing wires restored | Extra wires removed | Harmful edits | Mean typed edge F1 |
|---|---:|---:|---:|---:|---:|
| Phase 5.7 agent | 0/4 | 1/5 | 0/3 | 0 | 99.60% |
| Phase 5.8 fixed | 1/4 | 2/5 | 0/3 | 0 | 99.66% |
| Phase 5.8 agent | 1/4 | 2/5 | 0/3 | 0 | 99.66% |

The shared endpoint check added one correct junction and wire on Dataset PID 3. Every arm restored the same wire on Synthetic 97. The revised agent and fixed pipeline produced identical graphs throughout. Eight genuine edge errors provide limited evidence. The recovery gain over the previous agent was 12.5 percentage points (paired 95% interval 0 to 33.33). Zero harmful edits observed does not establish safety.

Run python phase58.py summary on the public CSVs. Local reproduction uses python fresh58.py, python phase58.py benchmark and python phase58.py audit. The separate replay58.py comparison uses previously seen Phase 5.7 inputs and tests the junction stage alone. It gained five junctions and six wires with zero observed harm. Keep it separate from fresh evaluation.

## Phase 5.9 · False direct links

The [frozen protocol](PHASE59.md) tested replacing a direct edge only when both halves through a recovered junction passed verification. The [fresh evaluation](results/phase59/results.csv) contained 13 Dataset PID drawings and one Synthetic drawing. Three drawings accounted for all seven typed edge errors. All controllers abstained on every drawing.

| Fresh outcome | Previous agent | Fixed 5.9 | Agent 5.9 |
|---|---:|---:|---:|
| Missing edges restored | 0/3 | 0/3 | 0/3 |
| False edges removed | 0/4 | 0/4 | 0/4 |
| Harmful edits | 0 | 0 | 0 |
| Mean crossing F1 | 99.73% | 99.73% | 99.73% |
| Mean typed edge F1 | 99.60% | 99.60% | 99.60% |

All missing wires lacked a matched endpoint. Every false edge involved an unmatched predicted node. No junction reached inspection. The trial offers no evidence of safe editing or a planning advantage. The separate development comparison removed four false edges on 52 validation drawings. See LOG.md for limitations.

Run python phase59.py summary and python secondary59.py for public scores. Local reproduction uses python fresh59.py, python phase59.py benchmark, python phase59.py audit and python replay59.py. Keep replay results separate from the fresh cohort.

## Phase 5.10 · Real industrial pilot, local only

[Protocol](PHASE510.md) and [results](results/phase510/results.csv). No retraining. Across 29 real public facility sheets the frozen detector predicted 476 crossing nodes and 277 typed links. Twelve graphs contained no links. Neither controller edited any graph. A provisional visual sample on eight sheets matched 5/41 marked points and 2/20 marked links. These are positive-only checks without expert adjudication. Full industrial graph accuracy remains unknown. The earlier 99.60% typed edge F1 came from a synthetic cohort.

Run python summary510.py for descriptive counts. See LOG.md for provenance and reproducibility.

## Phase 5.11 · Local transfer pilot

[Protocol](PHASE511.md) and [scores](results/phase511/scores.csv). Fine-tuned the Phase 5.6 network for 300 CUDA steps on 33 visually checked Virden points from five pages. Pahala supplied validation only. Ruttan was excluded from fitting. Its two pages were previously seen during the Phase 5.10 pilot.

Within six selected Ruttan regions, original weights on raw inputs matched 1/23 nodes and 0/8 typed links. Contrast enhancement plus adaptation matched 17/23 and 4/8. There were two extra node predictions and one extra link. Mean per-page regional node and link F1 rose from 8.33% and 0% to 81.36% and 59.52%. These are provisional single-reviewer regions, with no independent expert review or whole-sheet accuracy claim. The production model remains unchanged.

Run python summary511.py to reproduce aggregates. See LOG.md for the training and evaluation environments.

## Phase 5.12 · Local expanded-region comparison

[Protocol](PHASE512.md) and [per-sheet results](results/phase512/scores.csv). Fourteen manually marked regions across two previously seen Ruttan sheets contained 62 junctions and 23 typed links. All numbers here are regional estimates. Single-reader labels still require independent review.

| Method | Node F1 | Connection F1 | True links | Extra links |
|---|---:|---:|---:|---:|
| Phase 5.11 on expanded regions | 69.38% | 40.66% | 8 | 9 |
| Geometry plus fixed repair | 70.04% | 45.56% | 11 | 14 |
| Geometry plus adaptive repair | 70.04% | 45.56% | 11 | 14 |
| Exploratory stricter extraction | 57.33% | 32.47% | 5 | 4 |

The main method missed the 85% connection target and increased false positives. Both controllers abstained. No checkpoint was promoted. The original six regions alone scored 59.52% under Phase 5.11 and 66.67% under Phase 5.12. Run python summary512.py to reproduce the primary comparison.

## Phase 5.13 · Local segmentation experiment

[Protocol](PHASE513.md) and [regional scores](results/phase513/scores.csv). Compared the frozen Phase 5.12 extractor and a U-Net foreground filter on 23 windows from two Ruttan sheets. The same samples were scored for both. Training used six manually marked Virden crops. Pahala supplied development data.

| Extractor | Node F1 | Typed edge F1 | Correct links | Extra links |
|---|---:|---:|---:|---:|
| Phase 5.12 | 56.76% | 34.06% | 13/30 | 33 |
| Phase 5.13 | 38.79% | 10.85% | 2/30 | 9 |

The model suppressed too many true pipes. Keep Phase 5.12 as the comparison baseline. Native PDF paths supported 76/78 point markers and 30/30 link corridors. This is an independent geometric check of the same source. Engineering interpretation and completeness remain unverified. Run python summary513.py to reproduce the summary.

## Phase 5.14 local PDF geometry experiment

Trained on 14 real Virden crops and developed on Pahala. The comparison uses 23 previously studied regions across two Ruttan sheets. F1 is the mean of the two sheet scores.

| Method | Junction F1 | Connection F1 | Correct connections | Extra connections |
|---|---:|---:|---:|---:|
| Preserved Phase 5.12 | 56.76% | 34.06% | 13/30 | 33 |
| PDF lines and computer vision | 69.46% | 44.70% | 15/30 | 26 |
| With segmentation support | 68.10% | 42.78% | 15/30 | 28 |

Fixed and agent verification made no edits to the last row. Neither improved extraction. PDF lines also informed earlier annotation checks, limiting independence. See [protocol](PHASE514.md) and [per-sheet results](results/phase514/scores.csv). Run `python summary514.py` to reproduce the comparison.

## Phase 5.15 local industrial collection

The [inventory](results/phase515/manifest.csv) includes 510 screened industrial P&IDs in 60 project groups, up from 229. See [screening and limitations](PHASE515.md) and the [source register](results/phase515/sources.csv). Group counts do not establish the number of independent facilities.

## Phase 5.16 connection annotation

Run `python annotate516.py` with the local data present. The [reviewer](http://127.0.0.1:8516/) supports assisted and blind tracing. The [queue](results/phase516/queue.csv) contains 10,519 machine suggestions on 496 sheets. Fourteen sheets need fully manual tracing. Progress toward 5,000 new verified connections is **0**. See the [review guide and spot-check](PHASE516.md) before using the queue.

## Phase 5.17 filtered review

Run `python annotate517.py` for the [filtered reviewer](http://127.0.0.1:8517/). Native PDF geometry, equipment outlines and neighboring lines reduced the first pass to 7,718 suggestions. On 72 fresh crops the filter deferred 9 of 17 likely graphics and 6 of 44 plausible segments. Keep the full 5.16 queue for omissions. [Methods and limitations](PHASE517.md) and [paired counts](results/phase517/comparison.csv) describe the AI spot-check. Human validation remains pending.

## Phase 5.18 learned filter

Keep Phase 5.17 as the default. In a paired check on 120 new crops, the learned filter showed 20.9% likely graphics and retained 91.8% of plausible segments. Phase 5.17 showed 18.4% and retained 95.1%. These are AI assessments. See [methods and limits](PHASE518.md) and [project results](results/phase518/comparison.csv). Run `python annotate518.py` for an isolated experimental review on port 8518.
