"""Loopback-only annotation workbench. A decision records a review, never gold."""

import csv
import json
import re
import sqlite3
import sys
import uuid
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from propose516 import REPORT, WORK, digest


def validate(item, w, h):
    if item.get("state") not in ("accepted", "rejected", "uncertain", "pending"):
        raise ValueError("Invalid state")
    if item.get("kind") not in ("solid", "non-solid", "unknown"):
        raise ValueError("Invalid line type")
    points = item["points"]
    if not isinstance(points, list) or not 2 <= len(points) <= 100:
        raise ValueError("Need 2 to 100 points")
    for xy in points:
        if (
            not isinstance(xy, list)
            or len(xy) != 2
            or any(
                type(c) != int or not 0 <= c < dim
                for c, dim in zip(xy, (w, h), strict=True)
            )
        ):
            raise ValueError("Point outside drawing")
    if len(set(map(tuple, points))) != len(points):
        raise ValueError("Repeated point")
    if not isinstance(item.get("note", ""), str) or len(item.get("note", "")) > 500:
        raise ValueError("Invalid note")
    return {k: item[k] for k in ("points", "state", "kind", "note") if k in item}


class Store:
    def __init__(self, root=WORK, queue=REPORT / "queue.csv", database=None):
        self.root = root
        with queue.open() as f:
            self.queue = {r["sheet"]: r for r in csv.DictReader(f)}
        self.db = database or root / "review.sqlite"
        with closing(sqlite3.connect(self.db)) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS history (seq INTEGER PRIMARY KEY, sheet TEXT, batch TEXT, reviewer TEXT, edge TEXT, data TEXT, stamp TEXT DEFAULT CURRENT_TIMESTAMP)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS lookup ON history(sheet,reviewer,seq)"
            )

    def read(self, sheet):
        row = self.queue[sheet]
        folder = self.root / sheet
        meta = json.loads((folder / "meta.json").read_text())
        raw = (folder / "proposals.json").read_bytes()
        if digest(raw) != row["batch"] or row["raster"] != meta["raster"]:
            raise ValueError("Input hash mismatch")
        return meta, json.loads(raw)

    def view(self, sheet, user, db=None):
        if not re.fullmatch("[a-zA-Z0-9_-]{1,40}", user):
            raise ValueError("Use a short reviewer ID")
        if db is None:
            with closing(sqlite3.connect(self.db)) as conn:
                return self.view(sheet, user, conn)
        meta, edges = self.read(sheet)
        blind = user.startswith("blind-")
        items = (
            {}
            if blind
            else {
                e["id"]: dict(e, state="pending", note="", origin="machine")
                for e in edges
            }
        )
        rev = 0
        for seq, batch, k, data in db.execute(
            "SELECT seq,batch,edge,data FROM history WHERE sheet=? AND reviewer=? ORDER BY seq",
            (sheet, user),
        ):
            if batch != self.queue[sheet]["batch"] + meta["raster"]:
                raise ValueError("Review requires original image and proposals")
            items[k] = dict(
                json.loads(data),
                id=k,
                origin="manual" if k.startswith("m-") else "machine",
            )
            rev = seq
        return dict(
            meta, edges=list(items.values()), rev=rev, sheet=sheet, reviewer=user
        )

    def save(self, d):
        key, user = d["sheet"], d["reviewer"]
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            snap = self.view(key, user, db)
            if d["rev"] != snap["rev"]:
                raise ValueError("Stale review. Reload the sheet.")
            e = d["edge"]
            item = validate(e, snap["width"], snap["height"])
            k = e.get("id")
            if k is None:
                k = "m-" + uuid.uuid4().hex
            elif k not in {a["id"] for a in snap["edges"]}:
                raise ValueError("Unknown edge")
            if item["state"] == "accepted" and any(
                a["id"] != k
                and a["state"] == "accepted"
                and item["points"] in (a["points"], a["points"][::-1])
                for a in snap["edges"]
            ):
                raise ValueError("Duplicate connection")
            db.execute(
                "INSERT INTO history(sheet,batch,reviewer,edge,data) VALUES(?,?,?,?,?)",
                (
                    key,
                    self.queue[key]["batch"] + snap["raster"],
                    user,
                    k,
                    json.dumps(item),
                ),
            )
            return self.view(key, user, db)

    def progress(self, user):
        if not re.fullmatch("[a-zA-Z0-9_-]{1,40}", user):
            raise ValueError("Invalid reviewer")
        with closing(sqlite3.connect(self.db)) as db:
            latest = {}
            for sheet, k, raw in db.execute(
                "SELECT sheet,edge,data FROM history WHERE reviewer=? ORDER BY seq",
                (user,),
            ):
                if sheet in self.queue:
                    latest[sheet, k] = json.loads(raw)["state"]
        states = list(latest.values())
        return {
            "accepted": states.count("accepted"),
            "rejected": states.count("rejected"),
            "uncertain": states.count("uncertain"),
            "touched": len({s for s, k in latest}),
        }

    def export(self, user):
        sheets = []
        for k, r in self.queue.items():
            snap = self.view(k, user)
            snap["edges"] = [e for e in snap["edges"] if e["state"] == "accepted"]
            if snap["edges"]:
                sheets.append(dict(snap, project=r["project"], batch=r["batch"]))
        return {
            "status": "single-reader",
            "coordinates": "display pixels from top left",
            "direction": "unknown",
            "sheets": sheets,
        }


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, mime="application/json", code=200):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self, post):
        s = self.server.store
        route = urlsplit(self.path).path
        host = "127.0.0.1:" + str(self.server.server_port)
        if (
            self.headers.get("Host") != host
            or self.headers.get("Origin", "http://" + host) != "http://" + host
        ):
            return self.send_error(403)
        try:
            if post:
                n = int(self.headers["Content-Length"])
                if (
                    route != "/save"
                    or not 0 < n < 16000
                    or self.headers.get_content_type() != "application/json"
                ):
                    raise ValueError("Invalid request")
                return self.reply(s.save(json.loads(self.rfile.read(n))))
            if route == "/":
                return self.reply(
                    Path(__file__).with_name("review516.html").read_bytes(),
                    "text/html; charset=utf-8",
                )
            if route == "/queue":
                return self.reply(list(s.queue.values()))
            if route.startswith("/image/"):
                k = route.split("/")[-1]
                row = s.queue[k]
                image = (s.root / k / "image.png").read_bytes()
                if digest(image) != row["raster"]:
                    raise ValueError("Wrong image")
                return self.reply(image, "image/png")
            if route.startswith("/progress/"):
                return self.reply(s.progress(route.split("/")[-1]))
            if route.startswith("/export/"):
                return self.reply(s.export(route.split("/")[-1]))
            if route.startswith("/view/"):
                _, _, sheet, user = route.split("/")
                return self.reply(s.view(sheet, user))
            self.send_error(404)
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            self.reply({"error": str(e)}, code=400)

    def do_GET(self):
        self.handle_request(False)

    def do_POST(self):
        self.handle_request(True)


def serve(store=None, port=8516):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.store = store or Store()
    url = f"http://127.0.0.1:{port}/"
    print(url, flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    server.serve_forever()


if __name__ == "__main__":
    serve()
