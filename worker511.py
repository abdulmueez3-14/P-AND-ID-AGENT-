"""Run the original and adapted PyTorch networks locally via binary pipes."""

import sys

import numpy as np
import torch

from train56 import model


def main():
    models = []
    for path in ["data/detector56/weights.pt", "data/detector511/step300.pt"]:
        net = model()
        net.load_state_dict(torch.load(path, weights_only=True, map_location="cpu"))
        models.append(net.cuda().eval())
    with torch.inference_mode():
        while True:
            header = sys.stdin.buffer.read(2)
            if not header:
                break
            index, n = header
            raw = sys.stdin.buffer.read(n * 512 * 512 * 4)
            batch = np.frombuffer(raw, dtype=np.float32).copy().reshape(n, 1, 512, 512)
            out = models[index](torch.from_numpy(batch).cuda()).cpu().numpy()
            sys.stdout.buffer.write(out.tobytes())
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
