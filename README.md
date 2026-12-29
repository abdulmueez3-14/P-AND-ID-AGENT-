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

Drawings 0, 1 and 10 are development inputs. Drawing 100 is validation. Keep test drawings sealed. Each run writes initial and final GraphML, an overlay and report.json under runs/. Blue marks nodes. Green and red mark accepted and rejected inspections. A source crop is saved when a line is inspected. Repeating the same configuration replaces that run.

- **clean** leaves the input intact. **missing** samples a connector-to-connector edge. **missing-any** samples any edge. **false** inserts a solid edge between unconnected connectors. Use --count to set severity.
- **E0** scores the candidate directly. **E1** investigates at most one pair when exactly two connectors have abnormal degree and each remains attached to a different component. It requires near alignment, uninterrupted dark pixels and no intervening annotated object. It can only add a solid edge. Use --budget 0 to disable investigation. Larger budgets currently allow one inspection.
- Exact node IDs are valid for this edge-only experiment. Typed undirected edge counts retain multiplicity. Recovery measures initial errors fixed. False correction measures loss of initially correct elements. New extras are counted separately. Undefined ratios are null. Review lists abnormal connectors only. An empty queue cannot rule out undetected errors.

This is a deterministic baseline. The planner, retrieval and general extraction stages remain open. See the log for smoke tests and their limitations.
