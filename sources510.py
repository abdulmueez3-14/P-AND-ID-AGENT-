"""Validate the raw-only Zenodo ranges. Never run third-party notebooks or weights."""

import hashlib
import io
import struct
import zipfile
import zlib
from pathlib import Path

from PIL import Image

ROOT = Path("data/industrial")
URL = "https://zenodo.org/records/8028570/files/PID_Dataset.zip?download=1"
SOURCES = {
    "Pahala": "https://www.epa.gov/system/files/documents/2021-08/pahala-wwtp-design-build-drawings-2021-07-23.pdf",
    "Virden": "https://www.gov.mb.ca/sd/eal/registries/5697virden/2019-04-26_5697_00_phase_2_p_and_i_drwngs.pdf",
    "Ruttan": "https://gov.mb.ca/sd/eal/registries/294.30/20250618_letter.pdf",
    "Haile": "https://des.sc.gov/sites/des/files/media/document/BOW_HGM_ContactWWTreatmentUpgrade.pdf",
    "Salina": "https://www.salina-ks.gov/media/utilities/Document%20Library/Salina_WWTP_Improvement_Project_BDR_Report_Final_051121%20%281%29.pdf",
}


def verify_raw():
    raw = (ROOT / "raw").read_bytes()
    assert len(raw) == 14756196
    images = set()
    labels = set()
    contents = set()
    with zipfile.ZipFile(ROOT / "tail5") as z:
        for f in z.infolist():
            if f.is_dir() or not f.filename.startswith("PID_Dataset/0__raw_data/"):
                continue
            off = f.header_offset + 6680294325
            assert raw[off : off + 4] == b"PK\x03\x04"
            a, b = struct.unpack_from("<HH", raw, off + 26)
            start = off + 30 + a + b
            data = raw[start : start + f.compress_size]
            if f.compress_type == zipfile.ZIP_DEFLATED:
                data = zlib.decompress(data, -15)
            assert zlib.crc32(data) == f.CRC and len(data) == f.file_size
            path = ROOT / f.filename
            assert path.resolve().is_relative_to(ROOT.resolve())
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
            key = (path.parent.name, path.stem)
            if path.suffix == ".jpg":
                Image.open(io.BytesIO(data)).load()
                images.add(key)
                contents.add(hashlib.sha256(data).hexdigest())
            elif path.name == "classes.txt":
                assert data.strip() == b"Symbol"
            else:
                labels.add(key)
    assert images == labels
    print(len(images), "pairs", len(contents), "unique image files")


if __name__ == "__main__":
    verify_raw()
