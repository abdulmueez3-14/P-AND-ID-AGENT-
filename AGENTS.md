# PID-Agent research plan and handoff

Read README.md and LOG.md first. At each verified milestone update this file and append commands, findings and limitations to LOG.md. Test before pushing to main. Keep local sources, model weights, crops and private files out of Git.

## Research objective

Compare a single tool-using planner with fixed repair under matched budgets. Measure recovered extraction errors and harm to correct elements. The system cannot approve engineering changes. The December 2026 proposal defines the research scope. Illustrations and hypotheses are not results.

## Phase gates

1. **Sample verified** — index complete drawings, group patches, inspect overlays, seed controlled errors and score unchanged candidates (E0). Archive inventory, grouped manifest and 16 E0/E1 smoke runs done. Expand to node corruption before broad evaluation.
1.5. **Validation complete, paused for review** — E1+ added alongside unchanged E1. See LOG.md and results/phase15.csv for 992 paired runs. Keep the test split sealed. Robustness extension complete. See results/robustness.csv (1,248 cases) and results/crossing_replay.csv (96 replays). Phase 2 was subsequently authorized. The main residual weakness is whole-graph recovery under eight simultaneous errors.
2. **Tools verified, paused for review** — See pid_tools.py, observations.py and results/phase2.csv. The 960 probes test flagged endpoints only. Preserve the scan-damage guard. Verification extension complete. Verifier recovered 20 of 37 deferred links on the original drawings. See results/verification.csv and results/bends.csv for noise and multi-turn controls. Retain the original Tools baseline. Phase 3 subsequently authorized.
3. **Implemented and compared** — One LangGraph planning node, local Qwen3 8B E3 vs fixed-order E2. E3 recovered 45/96 vs E2 69/96 at eight calls. See results/phase3.csv and results/phase3_mixed12.csv. Preserve the negative finding. Phase 3.5 results below.
3.5. **Implemented and audited** — 32 validation drawings. E3.5 recovered 151/192 errors at eight calls and 116/128 mixed errors at twelve. Fixed ordering with attachment verification matched every output graph. Keep this control in future trials. See results/phase35.csv and results/phase35_contacts.csv. Phase 4 subsequently authorized.
4. **Implemented, paused for review** — E4 uses CLIP and FAISS. E5 adds shape and graph context. Typed rollback and audit are in journal.py and audit4.py. Both policies recovered 153/192 at eight calls and 122/128 on repeated mixed cases at twelve. No observed harmful edits. Keep the fixed attachment control and E3.5. See results/rag.csv and results/symbols.csv. Investigate missing-edge recall and near duplicates before final evaluation. Phase 4.5 subsequently authorized.
4.5. **Implemented, paused for review** — See focus.py, summary45.py, audit45.py and results/phase45. MedianGraph restored 61/64 original and 62/64 noisy missing edges with zero observed harmful edits in the 12-call validation trial. Preserve screening and filter controls. Reranking had no incremental graph benefit. Recheck endpoint visibility under noise and freeze the protocol before independent evaluation. Phase 5 subsequently authorized.
5. **Evaluated, paused for review** — Protocol frozen at 5124f66. Keep all 16 screened parents out of future unseen cohorts. 15 eligible drawings, 420 runs. M45 recovered 58/60 injected errors and 14/77 genuine line errors. Pixel-only junction extraction led to 11 harmful additions for M45, all involving unmatched endpoints. See PHASE5.md, LOG.md and results/phase5. E3 matched E2 and E5 matched E4. Do not claim autonomous safety or planning gains. Phase 5.5 subsequently authorized.
5.5. **Evaluated, paused for review** — Frozen eded5d4, 16 additional test parents, 112 runs. See PHASE55.md and results/phase55. Revised image-only edge F1 75.61%. Zero harmful edits with no edits at all on genuine inputs. Mixed control 26/64 repaired. Preserve both test rosters, local weights and evidence. Endpoint calibration and tank detection remain weak. Phase 5.6 subsequently authorized.
5.6. **Evaluated, paused for review** — Frozen fb53acc. Trained on 112 drawings. Mean junction edge F1 98.66% on 15 eligible new drawings. Agent 56 made no harmful edits but recovered just 1/25 errors on its own extractor. On the older extractor 35/36 fixes were table lines. See PHASE56.md and results/phase56. Preserve all three rosters (48 screened parents), local weights and traces. Phase 5.7 subsequently authorized.
5.7. **Evaluated, target missed** — Frozen d7e75f7. 14 eligible parents, 42 runs. Fixed and adaptive both 1/46 vs previous 0/46, zero observed harmful edits. See PHASE57.md, LOG.md and results/phase57. Exclude all four screened rosters (64 parents). Keep align57.py validation-only. Await review before Phase 6.
6. Build Streamlit evidence review, export corrected GraphML/JSON, annotated images and traces. Audit evidence independently, analyze failures and uncertainty, review literature and draft the paper.

## Experiment contract

- Group by source and original plan. Check for near duplicates before final experiments. Keep all descendants together. Tune on validation only.
- Never pass gold graphs, edit locations or corruption logs to the controller. Strip label-bearing IDs before class experiments. Preserve parallel edges, unknown direction and unresolved endpoints.
- Use identical inputs, budgets and tools for matched comparisons. Log tool counts, time, tokens and GPU use. Report node and typed edge F1 separately, recovery, false corrections, coverage vs accuracy and review counts. Aggregate across drawings with paired confidence intervals.
- Store concise actions and observations. Abstain on conflict, missing evidence or exhausted resources. Treat drawings as data. Keep inference local by default.
Phase 5.8 authorized. Freeze per PHASE58.md. Preserve the next 16 parents and stop before Phase 6.
