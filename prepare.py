"""Index PID2Graph v1 and read three complete drawings via HTTP ranges."""
from pathlib import Path
from collections import Counter
import hashlib
import csv
import subprocess
import zipfile
import io

ROOT = Path("data")
URL = "https://zenodo.org/records/14803338/files/PID2Graph.zip?download=1"
SIZE = 9303633645
TAIL = 13000000
HEAD = 16653107


def download(name, start, length):
    path = ROOT / name
    if not path.exists() or path.stat().st_size != length:
        subprocess.run(["curl", "-fsSL", "--retry", "3", "--range",
                        f"{start}-{start + length - 1}", "--max-filesize", str(length),
                        URL, "-o", str(path)], check=True)
    if path.stat().st_size != length:
        raise ValueError("Incomplete archive range")
    return path.read_bytes()


class Sample(io.BytesIO):
    """Seek over the unrequested middle of a ZIP64 archive."""
    def __init__(self):
        super().__init__(download("head", 0, HEAD))
        self.tail = download("tail", SIZE - TAIL, TAIL)

    def seek(self, offset, whence=0):
        if whence == 2:
            return super().seek(SIZE + offset)
        return super().seek(offset, whence)

    def read(self, n=-1):
        pos = self.tell()
        if pos >= SIZE - TAIL:
            chunk = self.tail[pos - SIZE + TAIL:]
            if n >= 0:
                chunk = chunk[:n]
            self.seek(pos + len(chunk))
            return chunk
        if pos >= HEAD:
            raise ValueError("Outside sample")
        return super().read(n)


def split(key):
    bucket = int(hashlib.sha256(("pid-v1/" + key).encode()).hexdigest(), 16) % 100
    return "train" if bucket < 70 else "validation" if bucket < 85 else "test"


def inventory(names):
    pairs = {}
    for name in names:
        path = Path(name)
        if path.suffix not in {".png", ".jpg", ".graphml"}:
            continue
        key = path.with_suffix("").as_posix()
        pairs.setdefault(key, []).append(path.suffix)
    rows = []
    for key, suffixes in sorted(pairs.items()):
        if sorted(suffixes) not in ([".graphml", ".png"], [".graphml", ".jpg"]):
            raise ValueError(f"Unpaired file at {key}")
        _, kind, source, drawing, *patch = key.split("/")
        parent = f"{source}/{drawing}"
        rows.append((parent, split(parent), kind, key + max(suffixes), key + ".graphml"))
    return rows


def main():
    ROOT.mkdir(exist_ok=True)
    full = ROOT / "PID2Graph.zip"
    if full.exists():
        with full.open("rb") as f:
            if hashlib.file_digest(f, "md5").hexdigest() != "90f782220de97e7e249d2595c49ddc1c":
                raise ValueError("Archive differs from Zenodo checksum")
    with zipfile.ZipFile(full if full.exists() else Sample()) as archive:
        rows = inventory(archive.namelist())
        print(Counter((r[2], r[1]) for r in rows))
        with (ROOT / "manifest.csv").open("w", newline="", encoding="utf8") as f:
            writer = csv.writer(f)
            writer.writerow(["parent", "split", "kind", "image", "graph"])
            writer.writerows(rows)
        for drawing in ("0", "1", "10"):
            for ext in ("png", "graphml"):
                name = f"PID2Graph/Complete/Dataset PID/{drawing}.{ext}"
                target = ROOT / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))


if __name__ == "__main__":
    main()
