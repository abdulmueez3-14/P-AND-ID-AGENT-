"""Validate approved typed changes and rebuild earlier versions without mutating the source."""

from observations import Patch


class Approved(Patch):
    approval: str


def restore(initial, report, version):
    if type(version) is not int or not 0 <= version <= len(report["patches"]):
        raise ValueError("Unknown revision")
    graph = initial.copy()
    events = {e["evidence_id"]: e for e in report["events"] if "tool" in e}
    for i, raw in enumerate(report["patches"][:version]):
        p = Approved.model_validate(raw)
        ev = events[p.evidence_id]
        gate = events[p.approval]
        if not (
            p.base_version == i == gate["version"] == ev["version"]
            and gate["tool"] == "verify_patch"
            and ev["tool"] in ("trace_connection", "inspect_attachment")
            and gate["session"] == ev["session"]
            and gate["status"] == ev["status"] == "ok"
            and gate["result"]["supported"] is True
            and gate["parameters"] == p.model_dump(exclude={"approval"})
            and ev["parameters"] == {"u": p.u, "v": p.v}
            and p.u in graph
            and p.v in graph
        ):
            raise ValueError("Evidence mismatch")
        if p.operation == "add":
            if graph.has_edge(p.u, p.v):
                raise ValueError("Duplicate")
            graph.add_edge(p.u, p.v, edge_label=p.edge_label)
        else:
            if (
                graph.number_of_edges(p.u, p.v) != 1
                or next(iter(graph[p.u][p.v].values()))["edge_label"] != p.edge_label
            ):
                raise ValueError("Removal conflict")
            graph.remove_edge(p.u, p.v)
    return graph


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    import networkx as nx

    parser = argparse.ArgumentParser(
        description="Export an earlier graph version without overwriting existing files"
    )
    parser.add_argument("initial", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("version", type=int)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    initial = nx.read_graphml(args.initial, force_multigraph=True)
    report = json.loads(args.report.read_text(encoding="utf8"))
    restored = restore(initial, report, args.version)
    with args.output.open("xb") as stream:
        nx.write_graphml(restored, stream)
