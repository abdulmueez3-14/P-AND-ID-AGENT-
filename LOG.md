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
