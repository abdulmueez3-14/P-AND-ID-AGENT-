"""Training-only visual search with optional masked graph context."""

import json
from pathlib import Path

import faiss
import numpy as np
from PIL import Image

from prepare import split
from references import SHA
from visual_index import DIRECTIONS, INDEX, Encoder, hash_bytes, image_hash, shape


def check_metadata(meta):
    if meta["encoder"] != SHA or any(split(k) != "train" for k in meta["parents"]):
        raise ValueError("Reference manifest rejected")
    for i, row in enumerate(meta["items"]):
        p = Path(row["source"])
        if (
            len(p.parts) != 4
            or p.parts[:2] != ("PID2Graph", "Complete")
            or row["parent"] != p.parent.name + "/" + p.stem
            or row["parent"] not in meta["parents"]
            or row["artifact"] != f"ref{i}.png"
        ):
            raise ValueError("Invalid reference provenance")


def compatibility(query, ref, hidden=None):
    keys = (set(DIRECTIONS) | set(query) | set(ref)) - {hidden}
    return sum(query.get(k) == ref.get(k) for k in keys) / len(keys)


class Library:
    def combine(self, visual, geometry, graph):
        return 0.55 * visual + 0.25 * geometry + 0.20 * graph

    def __init__(self, folder=INDEX):
        self.folder = folder
        self.meta = json.loads((folder / "meta.json").read_text(encoding="utf8"))
        check_metadata(self.meta)
        for name in ("visual.faiss", "shapes.npy"):
            if hash_bytes((folder / name).read_bytes()) != self.meta["files"][name]:
                raise ValueError("Corrupt reference index")
        self.index = faiss.read_index(str(folder / "visual.faiss"))
        self.shapes = np.load(folder / "shapes.npy", allow_pickle=False)
        if len(self.meta["items"]) != self.index.ntotal or self.shapes.shape != (
            self.index.ntotal,
            1024,
        ):
            raise ValueError("Reference count mismatch")
        self.encoder = Encoder()
        self.cache = {}
        faiss.omp_set_num_threads(1)

    def check_target(self, parent, image):
        if (
            parent in self.meta["parents"]
            or image_hash(image) in self.meta["parents"].values()
        ):
            raise ValueError("Reference drawing cannot be an evaluation target")

    def prepare(self, pics):
        unseen = {image_hash(p): p for p in pics if image_hash(p) not in self.cache}
        pairs = list(unseen.items())
        for start in range(0, len(pairs), 16):
            part = pairs[start : start + 16]
            vec = self.encoder.encode([p for _, p in part])
            for (key, _), v in zip(part, vec, strict=True):
                self.cache[key] = v

    def search(self, pic, query, hidden=None, junction=True, rerank=False):
        key = image_hash(pic)
        self.prepare([pic])
        sims, ids = self.index.search(self.cache[key][None, :], self.index.ntotal)
        template = shape(pic)
        hits = []
        for similarity, i in zip(sims[0], ids[0], strict=True):
            row = self.meta["items"][int(i)]
            if row["hash"] == key or (row["label"] == "crossing") != junction:
                continue
            visual = float(np.clip(similarity, 0, 1))
            geometry = float(np.clip(template @ self.shapes[i], 0, 1))
            graph = compatibility(query, row["context"], hidden) if rerank else None
            score = self.combine(visual, geometry, graph) if rerank else visual
            hits.append(
                {
                    **row,
                    "visual": visual,
                    "shape": geometry,
                    "graph": graph,
                    "score": score,
                }
            )
            if len(hits) >= 48 and (junction or len({h["parent"] for h in hits}) >= 5):
                break
        top = []
        for hit in sorted(hits, key=lambda h: -h["score"]):
            if any(h["parent"] == hit["parent"] for h in top):
                continue
            with Image.open(self.folder / hit["artifact"]) as source:
                if image_hash(source) != hit["hash"]:
                    raise ValueError("Reference crop changed")
            top.append(hit)
            if len(top) == 5:
                break
        return top
