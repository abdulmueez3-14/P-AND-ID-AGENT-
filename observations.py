"""Phase 2 tool contracts and pixel measurements. Coordinates are original pixels."""

from typing import Literal

import cv2
import numpy as np
from pydantic import BaseModel, ConfigDict, Field

Box = tuple[int, int, int, int]
Point = tuple[int, int]
Label = Literal["solid", "non-solid"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Crop(Model):
    region: Box
    padding: int = Field(default=0, ge=0, le=256)


class Evidence(Model):
    evidence_id: str = Field(min_length=1)


class Query(Model):
    node: str
    depth: int = Field(default=1, ge=0, le=4)
    target: str | None = None


class Pair(Model):
    u: str
    v: str


class Trace(Pair):
    bend: Point | None = None


class Patch(Pair, Evidence):
    operation: Literal["add", "remove"]
    edge_label: Label
    base_version: int = Field(ge=0)


class File(Model):
    region: Box
    artifact: str
    sha256: str
    scale: int = 1


class Inspection(Model):
    region: Box
    ink_fraction: float
    contrast: int
    components: int
    quality: Literal["blank", "low-contrast", "usable"]


class Node(Model):
    id: str
    label: str
    degree: int
    box: tuple[float, float, float, float]


class Edge(Pair):
    key: int | str
    line_type: str


class Context(Model):
    nodes: list[Node]
    edges: list[Edge]
    path: list[str] | None


class Issue(Model):
    code: str
    targets: list[str]


class Validation(Model):
    errors: list[Issue]
    warnings: list[Issue]


class Segment(Model):
    start: Point
    end: Point
    coverage: float
    gaps: list[tuple[Point, Point]]
    max_gap: int
    pattern: Literal["solid", "non-solid", "uncertain"]


class Connection(File, Pair):
    segments: list[Segment]
    blockers: list[str]
    endpoints_visible: bool


class Verdict(Model):
    supported: bool
    reason: str


def inspect_pixels(pixels, region):
    contrast = int(pixels.max()) - int(pixels.min())
    binary = (pixels < 128).astype("uint8")
    count = cv2.connectedComponents(binary, connectivity=8)[0] - 1
    fraction = float(binary.mean())
    quality = (
        "blank"
        if contrast == 0
        else "low-contrast"
        if contrast < 48 or fraction in (0, 1)
        else "usable"
    )
    return Inspection(
        region=region,
        ink_fraction=fraction,
        contrast=contrast,
        components=count,
        quality=quality,
    )


def measure_segment(pixels, start, end):
    x, y = start
    X, Y = end
    length = max(abs(x - X), abs(y - Y))
    if length < 10 or (x != X and y != Y):
        raise ValueError("Expected an orthogonal segment of at least ten pixels")
    dx, dy = (X - x) // length, (Y - y) // length

    def point(i):
        return x + dx * int(i), y + dy * int(i)

    # Ignore endpoint glyphs, inspect a seven-pixel band without border wrapping.
    i = np.arange(4, length - 3)
    offset = np.arange(-3, 4)[:, None]
    rows = (y + dy * i + dx * offset).clip(0, pixels.shape[0] - 1)
    cols = (x + dx * i + dy * offset).clip(0, pixels.shape[1] - 1)
    track = (pixels[rows, cols] < 128).any(axis=0)
    transitions = np.diff(np.r_[True, track, True].astype(int))
    starts = np.flatnonzero(transitions == -1)
    ends = np.flatnonzero(transitions == 1)
    gaps = [(point(a + 4), point(b + 3)) for a, b in zip(starts, ends, strict=True)]
    longest = int((ends - starts).max(initial=0))
    cover = float(track.mean())
    internal = (starts > 0) & (ends < len(track)) & ((ends - starts) >= 3)
    intervals = np.diff(starts[internal])
    pattern = "uncertain"
    if cover >= 0.97 and longest <= 4:
        pattern = "solid"
    elif 0.28 <= cover <= 0.90 and longest <= 35 and len(intervals) >= 2:
        period = np.median(intervals)
        if np.median(abs(intervals - period)) <= 0.35 * period:
            pattern = "non-solid"
    return Segment(
        start=start,
        end=end,
        coverage=cover,
        gaps=gaps,
        max_gap=longest,
        pattern=pattern,
    )
