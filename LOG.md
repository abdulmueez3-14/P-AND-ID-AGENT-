# Research log

## 2026-12-29 · Session 1 · Scope and inventory

- Read all 13 proposal pages. The initial experiment isolates graph repair from detection errors. The false junction example is hypothetical.
- Reviewed LatentSpaceIITB/pid_drawings at 0e12843, including notebook structure, GraphML reference and dataset analysis. Used the exploration workflow as inspiration. No upstream implementation or data imported into Git.
- Verified local NVIDIA GeForce RTX 5060 Laptop GPU, 8151 MiB, driver 592.27. No training required for the first experiment.
- Inspected Zenodo 14803338 v1 ZIP64 directory through HTTP ranges. Complete/patch pair counts are Dataset PID 500/19,462, Synthetic 250/14,708 and OPEN100 12/1,629. Paths reuse numeric IDs between sources.
- Ran prepare.py. Complete train/validation/test counts are 544/115/103. Patch counts are 25,667/5,230/4,902. This verifies names and pairings across the archive. Only sampled contents have been read.
- Complete Dataset PID 0, 1 and 10 use pixel coordinates, undirected edges and edge_label values solid and non-solid. Background rectangles may have reversed bounds. Retain raw attributes.
