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
