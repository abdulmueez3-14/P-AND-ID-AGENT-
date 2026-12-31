import sys
from pathlib import Path

from PIL import Image, ImageDraw

from collect515 import ROOT, pdf


def grid(args, w=225, cols=5):
    pages = []
    h = int(w * 0.71)
    for arg in args:
        key, _, spec = arg.partition(":")
        path = ROOT / (key + ".pdf")
        if not path.exists():
            path = Path("data/industrial") / path.name
        with pdf.open(path) as d:
            for i in range(1, len(d) + 1):
                p = d[i - 1]
                if spec == "w" and p.rect.width / p.rect.height < 1.14:
                    continue
                if (
                    spec
                    and spec != "w"
                    and not any(
                        int(t.split("-")[0]) <= i <= int(t.split("-")[-1])
                        for t in spec.split(",")
                    )
                ):
                    continue
                pages.append((path, i))
    print(len(pages))
    for n in range(0, len(pages), cols * 6):
        group = pages[n : n + cols * 6]
        img = Image.new(
            "L", (w * cols, (h + 16) * ((len(group) + cols - 1) // cols)), 255
        )
        draw = ImageDraw.Draw(img)
        for j, (path, i) in enumerate(group):
            with pdf.open(path) as d:
                p = d[i - 1]
                z = min(w / p.rect.width, h / p.rect.height)
                pix = p.get_pixmap(matrix=pdf.Matrix(z, z), colorspace=pdf.csGRAY)
                im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
                x = j % cols * w
                y = j // cols * (h + 16)
                img.paste(im.point(lambda v: max(0, 255 - 3 * (255 - v))), (x, y + 16))
                draw.text((x, y), path.stem + " " + str(i), fill=0)
        img.save(ROOT / (args[0].split(":")[0] + "_" + str(n) + ".png"))


if __name__ == "__main__":
    grid(sys.argv[1:])
