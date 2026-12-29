"""Pinned visual weights and complete training drawings only."""

import hashlib
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from cohort import SOURCES, fetch
from prepare import ROOT, Sample, split

REVISION = "6b7c523703ae26e39be4b03774966f8571c7f523"
SHA = "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"
MODEL = ROOT / "clip.onnx"


def check_model():
    if hashlib.sha256(MODEL.read_bytes()).hexdigest() != SHA:
        raise ValueError("Unexpected CLIP weights")


def training():
    with zipfile.ZipFile(ROOT / "tail") as archive:
        for source in SOURCES:
            names = sorted(
                n
                for n in archive.namelist()
                if n.startswith("PID2Graph/Complete/" + source + "/")
                and n.endswith((".png", ".jpg"))
                and split(source + "/" + Path(n).stem) == "train"
            )
            yield from names[:8]


if __name__ == "__main__":
    if not MODEL.exists():
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "3",
                f"https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/{REVISION}/onnx/vision_model_quantized.onnx",
                "-o",
                str(MODEL),
            ],
            check=True,
        )
    check_model()
    with zipfile.ZipFile(Sample()) as archive:
        pairs = [
            (
                archive.getinfo(Path(n).with_suffix(".graphml").as_posix()),
                archive.getinfo(n),
            )
            for n in training()
        ]
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(fetch, pairs))
