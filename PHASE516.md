# Phase 5.16 local connection review

The goal is 5,000 distinct, independently verified connections. No new human decisions have been recorded. The earlier 30 single-reader connections remain separate.

## Review a drawing

1. From the repository with the project environment active, run `python annotate516.py`. The browser opens at http://127.0.0.1:8516/. Use `--no-browser` to launch only the server.
2. Choose a unique reviewer ID and sheet. For independent tracing, start the ID with `blind-` and use a reader who has not seen the suggestions. IDs separate local histories and provide no authentication.
3. Zoom with the wheel and pan by dragging empty space. Follow the path past both endpoints. Check for symbols, interrupted runs, crossings without junctions, vessel outlines, borders and tables. Drag endpoints to correct geometry. For missed paths, choose Draw connection and click the start, bends and end in order.
4. Select the line type, add a note if useful and choose a decision to save. Reject graphics. Mark ambiguous paths uncertain. Reopen mistakes. Check the whole drawing for omissions even when the queue is empty.
5. Export accepted paths per reviewer as JSON. Keep the append-only decision history in `data/annotations516/review.sqlite` with its local images and proposal files. Back up this directory with the service stopped before changing batches.

Before counting a connection, reconcile independent traces against the source, adjudicate disagreements and check endpoints, type and duplicate paths. Count each agreed connection once. This reconciliation is manual. A reader's acceptance counter alone cannot establish ground truth. Keep related projects and facility variants together before splitting data.

## Reproduction and limits

On a fresh local copy with the Phase 5.15 PDFs and manifest, run `python propose516.py` followed by `python audit516.py`. The CPU workflow renders grayscale images at 4,096 pixels on the long side and checks horizontal and vertical runs, ink gaps, endpoint evidence and clutter. The audit checks hash linkage, geometry, IDs and counts. The [queue](results/phase516/queue.csv) has 8,224 solid and 2,295 non-solid suggestions. Of 510 sheets, 496 yielded proposals and 14 yielded none.

A suggestion is a straight segment between apparent junctions. One physical connection may span several segments. The method misses bends and can follow frame, tank and cabinet outlines. The [48 sampled proposals](results/phase516/sample.csv) have separate [AI visual triage](results/phase516/triage.csv) based on crops. Of these, 22 looked plausible, 14 looked like graphics and 12 were unclear. These judgments are excluded from reviewer decisions. They cannot establish precision, recall or the total number of usable connections.
