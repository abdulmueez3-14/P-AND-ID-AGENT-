"""Local PID2Graph crop index. Keep embeddings, metadata and reference images together."""

import hashlib
import json

import faiss
import numpy as np
import onnxruntime as ort
from PIL import Image

from attachment import SYMBOLS
from experiment import load
from prepare import ROOT, split
from references import MODEL, SHA, check_model, training
from repair import center

INDEX = ROOT / "visual"
DIRECTIONS = ("N", "E", "S", "W")
CREDIT = "PID2Graph 10.5281/zenodo.14803338 CC BY-SA 4.0"


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def image_hash(image):
    return hash_bytes(str(image.size).encode() + image.tobytes())


def direction(a, b):
    x, y = a
    X, Y = b
    if x == X and y != Y:
        return "N" if Y < y else "S"
    if y == Y and x != X:
        return "W" if X < x else "E"
    return "?"


def context(g, n, exclude=None):
    pt = center(g.nodes[n])
    arms = {}
    for other in g[n]:
        if other == exclude:
            continue
        ray = direction(pt, center(g.nodes[other]))
        arms[ray] = sorted(d["edge_label"] for d in g[n][other].values())
    return arms


def crop(image, node):
    x, y = center(node)
    if node["label"] == "crossing":
        radius = 32
    else:
        radius = min(
            512,
            max(
                12,
                round(0.55 * max(abs(node[a + "max"] - node[a + "min"]) for a in "xy")),
            ),
        )
    region = (
        max(0, x - radius),
        max(0, y - radius),
        min(image.width, x + radius),
        min(image.height, y + radius),
    )
    return image.crop(region), region


def shape(pic):
    a = (
        255
        - np.array(pic.resize((32, 32), Image.Resampling.BILINEAR), dtype=np.float32)
    ).flatten()
    return a / max(float(np.linalg.norm(a)), 1e-6)


class Encoder:
    def __init__(self):
        check_model()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 5
        self.model = ort.InferenceSession(
            str(MODEL), opts, providers=["CPUExecutionProvider"]
        )

    def encode(self, pics):
        mean = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
        std = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
        arrays = []
        for pic in pics:
            a = (
                np.asarray(
                    pic.convert("RGB").resize((224, 224), Image.Resampling.BICUBIC),
                    dtype=np.float32,
                )
                / 255
            )
            arrays.append(((a - mean) / std).transpose(2, 0, 1))
        vectors = self.model.run(
            ["image_embeds"], {"pixel_values": np.ascontiguousarray(arrays)}
        )[0]
        if not np.isfinite(vectors).all():
            raise ValueError("Invalid embeddings")
        faiss.normalize_L2(vectors)
        return vectors


def make_index():
    INDEX.mkdir(exist_ok=True)
    encoder = Encoder()
    data = []
    parents = {}
    descriptors = []
    index = faiss.IndexFlatIP(512)
    for name in sorted(training(), key=lambda n: n.endswith("/103.png")):
        path = ROOT / name
        key = path.parent.name + "/" + path.stem
        if split(key) != "train" or path.parent.parent.name != "Complete":
            raise ValueError("Invalid training parent")
        image = Image.open(path).convert("L")
        parents[key] = image_hash(image)
        g = load(path.with_suffix(".graphml"), image.size)
        batch = []
        for n, d in g.nodes(data=True):
            if d["label"] not in SYMBOLS | {"crossing"}:
                continue
            pic, region = crop(image, d)
            artifact = f"ref{len(data)}.png"
            pic.save(INDEX / artifact)
            data.append(
                {
                    "parent": key,
                    "source": name,
                    "node": n,
                    "label": d["label"],
                    "region": region,
                    "artifact": artifact,
                    "context": context(g, n),
                    "hash": image_hash(pic),
                    "license": CREDIT,
                }
            )
            descriptors.append(shape(pic))
            batch.append(pic)
            if len(batch) == 16:
                index.add(encoder.encode(batch))
                batch = []
        if batch:
            index.add(encoder.encode(batch))
        print(key, index.ntotal, flush=True)
    faiss.write_index(index, str(INDEX / "visual.faiss"))
    np.save(INDEX / "shapes.npy", np.stack(descriptors))
    meta = {
        "encoder": SHA,
        "parents": parents,
        "items": data,
        "files": {
            f: hash_bytes((INDEX / f).read_bytes())
            for f in ("visual.faiss", "shapes.npy")
        },
    }
    (INDEX / "meta.json").write_text(json.dumps(meta, sort_keys=True), encoding="utf8")


if __name__ == "__main__":
    make_index()
