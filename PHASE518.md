# Phase 5.18 | Learned equipment and symbol evidence

Keep Phase 5.17 as the default. The learned filter missed both targets on a fresh, project-separated AI assessment. Do not use these assessments as human ground truth.

## Paired results

| Policy | Full queue | Shown from 120 | Plausible retained | Likely graphics among shown | Uncertain shown |
|---|---:|---:|---:|---:|---:|
| Original 5.16 | 10,519 | 120 | 61/61 | 40/120 (33.3%) | 19 |
| Conservative 5.17 | 7,718 | 87 | 58/61 (95.1%) | 16/87 (18.4%) | 13 |
| Learned geometry and raster control | 8,897 | 93 | 58/61 (95.1%) | 18/93 (19.4%) | 17 |
| Learned filter with detector | 8,256 | 86 | 56/61 (91.8%) | 18/86 (20.9%) | 12 |

The target was under 10% likely graphics among displayed proposals, including uncertain proposals in the denominator, and over 95% retention of plausible segments from the original pool. This proxy differs from the statistical false-positive rate. Relative to 5.17, the learned policy displayed two more likely graphics and lost two plausible paths in aggregate. The score sweep after assessment found a minimum graphic share of 20.7% at retention over 95%. No threshold was changed using this sweep. See [comparison by project](results/phase518/comparison.csv) and [diagnostic](results/phase518/diagnostic.csv).

## Experiment

The original 510 sheets supplied 15,542 distinct endpoint locations within sheets. At each location the frozen Phase 5.6 center and box detector ran on two crop sizes on the RTX 5060 Laptop GPU. For each scale it localized the strongest interior peak per class for crossings, valves, general symbols, instrumentation, arrows, tanks and pumps. Local caches contain confidences, relative centers and sizes. Distance-weighted scores are supporting features. This is endpoint inspection, so equipment far from proposals can be missed. No new equipment boxes were labeled or detector weights trained. Detector transfer to industrial drawings remains unverified.

Two Extra Trees models used 512 trees, seed 518, minimum leaf size two and the same geometric, PDF and raster evidence. Only the full model received learned detector features. Prior AI triage supplied 124 plausible and 54 likely graphic examples from 46 project groups. The 38 uncertain examples were excluded from fitting. Five-fold grouped predictions determined the highest threshold retaining over 95% of plausible training examples for each model. Both retained 118/124 during calibration. Scores are ranking signals without probability calibration. The full queues include development sheets and cannot measure generalization.

The sample excluded all 48 project groups represented in earlier triage, including uncertain examples. Twelve groups remained across 25 drawings. Ten had proposals. Seed 51801 selected 120 of 295 proposals uniformly without replacement. They covered 16 sheets from nine groups. Scores and decisions were frozen before one AI reader viewed the crops without policy overlays. Some crops repeat designs, including mixer tanks and title blocks. Candidate sampling gives more weight to busy sheets. These project groups do not establish independent facilities. The comparison cannot estimate full-sheet recall, equipment detection accuracy or connection F1.

## Reproduction

Use the existing 5.16 and 5.17 files and local detector checkpoint. The CUDA Python 3.12 environment has PyTorch and scikit-learn 1.8.0. The project environment provides the PDF dependencies.

```
py -3.12 detect518.py
.venv\Scripts\python features518.py
py -3.12 filter518.py
.venv\Scripts\python sample518.py
.venv\Scripts\python summary518.py
.venv\Scripts\python annotate518.py
```

The summary alone runs on committed tables. The sample script regenerates crops separately from the judgments. The experimental reviewer uses port 8518 and a separate history in data/annotations518. Keep the original 8516 queue for omissions. Retain the 8517 reviewer for routine work. Future work needs independent equipment boxes and hard negative examples of vessel walls, control panels and title blocks. Reserve new projects for another evaluation.
