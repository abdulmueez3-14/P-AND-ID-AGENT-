import unittest

import numpy as np
from networkx.utils import graphs_equal
from PIL import Image, ImageDraw

from fusion514 import build, masks, rays_at
from geometry512 import refine, trace
from pipes513 import LABELS
from pipes514 import MORE


class FusionTests(unittest.TestCase):
    def setUp(self):
        self.im = Image.new("L", (250, 250), 255)
        ImageDraw.Draw(self.im).line(
            [(210, 100), (100, 100), (100, 210)], fill=0, width=2
        )
        self.lines = np.array(
            [[100, 100, 210, 100, 0], [100, 100, 100, 210, 1]], dtype=np.int32
        )

    def test_training_sources(self):
        self.assertFalse(MORE.keys() & LABELS.keys())
        self.assertEqual(len(MORE) + len(LABELS), 14)
        self.assertEqual({k[0] for k in LABELS | MORE}, set(range(5, 15)))

    def test_axes(self):
        paths = masks(self.lines, (250, 250))
        self.assertEqual(rays_at(paths, 100, 100), [1, 0, 1, 0])

    def test_no_mask_veto(self):
        for prob in (None, np.zeros((250, 250), np.uint8)):
            hits, g = build(self.im, [], self.lines, prob)
            self.assertEqual(len(g), 1)
            self.assertEqual(hits[0][1], "crossing")

    def test_blank_raster(self):
        hits, g = build(
            Image.new("L", (250, 250), 255),
            [],
            self.lines,
            np.full((250, 250), 255, np.uint8),
        )
        self.assertFalse(hits)
        self.assertFalse(g)

    def test_scan_fallback(self):
        hits, g = build(self.im, [], self.lines[:0], None)
        self.assertEqual(hits, refine(self.im, []))
        self.assertTrue(graphs_equal(g, trace(self.im, hits)))
