"""Read complete validation pairs from the published ZIP without fetching test images."""

import io
import struct
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from prepare import ROOT, Sample, download, split

SOURCES = ("Dataset PID", "PID2Graph Synthetic")


def cohort(limit=16):
    with zipfile.ZipFile(ROOT / "tail") as archive:
        for source in SOURCES:
            names = sorted(
                n
                for n in archive.namelist()
                if n.startswith(f"PID2Graph/Complete/{source}/")
                and n.endswith((".jpg", ".png"))
                and split(source + "/" + Path(n).stem) == "validation"
                and not (source == "Dataset PID" and Path(n).stem == "100")
            )
            yield from names[:limit]


def fetch(pair):
    graph, image = pair
    start = graph.header_offset
    length = image.header_offset + image.compress_size + 512 - start
    if length <= 0 or length > 12000000:
        raise ValueError(image.filename)
    content = download(f"range-{start}", start, length)
    for member in pair:
        stream = io.BytesIO(content)
        stream.seek(member.header_offset - start)
        header = stream.read(30)
        if header[:4] != b"PK\x03\x04":
            raise ValueError("Bad range")
        n, extra = struct.unpack_from("<HH", header, 26)
        if stream.read(n).decode() != member.filename:
            raise ValueError("Wrong ZIP member")
        stream.read(extra)
        raw = stream.read(member.compress_size)
        data = zlib.decompress(raw, -15) if member.compress_type == 8 else raw
        if len(data) != member.file_size or zlib.crc32(data) != member.CRC:
            raise ValueError("Bad CRC")
        path = ROOT / member.filename
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
    print(image.filename, flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, choices=(16, 24, 26), default=16)
    args = parser.parse_args()
    with zipfile.ZipFile(Sample()) as archive:
        pairs = [
            (
                archive.getinfo(str(Path(n).with_suffix(".graphml").as_posix())),
                archive.getinfo(n),
            )
            for n in cohort(args.limit)
        ]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(fetch, pairs))
