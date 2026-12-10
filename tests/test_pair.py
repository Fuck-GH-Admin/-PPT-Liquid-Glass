"""Two stationary real slide rectangles, a single optical layer and transparent GIF."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageSequence
from scipy.ndimage import label

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
from materials import material, rounded_field
from pair import Pair, layout, phase, render_pair


class PairTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.slide = Path(tmp.name) / "背景 图.png"
        self.output = Path(tmp.name) / "连接 层.gif"
        y, x = np.mgrid[:142, :184]
        self.bg = Image.fromarray(np.stack([x+19, y+13, (x+y)*.6], axis=-1).astype(np.uint8))
        self.bg.save(self.slide)
        self.a, self.b = (11, 29, 71, 43), (110, 37, 56, 35)
        self.bounds = (11, 29, 155, 43)

    def test_exact_source_outlines_and_order(self):
        m = material("crystal", dict(radius=.31))
        p = Pair(self.bg, self.a, self.b, m)
        q = Pair(self.bg, self.b, self.a, m)
        self.assertEqual(p.box, self.bounds)
        x, y, w, h = self.bounds
        v, u = np.mgrid[y:y+h, x:x+w] + .5
        expected = np.zeros((h, w), bool)
        for left, top, width, height in (self.a, self.b):
            expected |= rounded_field(u-left, v-top, width, height, .31*min(width, height)) <= 0
        np.testing.assert_array_equal(p.field(0) <= 0, expected)
        for t in (0, .3, .6, 1):
            np.testing.assert_array_equal(p.field(t), q.field(t))
            self.assertTrue((p.field(t)[expected] <= 0).all())

    def test_horizontal_and_vertical_join_with_no_detached_drops(self):
        m = material("thick")
        p = Pair(self.bg, self.a, self.b, m)
        q = Pair(self.bg.transpose(Image.Transpose.TRANSPOSE),
                 (37, 110, 35, 56), (29, 11, 43, 71), m)
        self.assertEqual(q.box, (29, 11, 43, 155))
        for t, n in [(0, 2), (.3, 2), (.5, 1), (.7, 1), (1, 1)]:
            mask = p.field(t) <= 0
            self.assertEqual(label(mask)[1], n)
            np.testing.assert_array_equal(mask.T, q.field(t) <= 0)
        thickness = [(p.field(t)[:, 85] <= 0).sum() for t in (.5, .7, 1)]
        self.assertTrue(0 < thickness[0] < thickness[1] < thickness[2])
        # The middle of the seam is deep inside one glass surface.
        self.assertLess(p.field(1)[25, 85], -10)

    def test_extreme_allowed_offsets_and_gaps(self):
        for a, b in [((0, 0, 100, 100), (145, 85, 55, 30)),
                     ((0, 0, 8, 8), (9, 4, 8, 8))]:
            for radius, bridge in [(0, 0), (.5, .5)]:
                m = material("crystal", dict(radius=radius, bridge=bridge))
                p = Pair(Image.new("RGB", (210, 130)), a, b, m)
                counts = [label(p.field(t) <= 0)[1] for t in np.linspace(0, 1, 17)]
                self.assertEqual(set(counts), {1, 2})
                self.assertEqual(counts, sorted(counts, reverse=True))

    def test_no_relative_rescaling_of_slide_or_bridge(self):
        m = material("crystal", dict(ior=1, density=0, reflection=0, roughness=0, dispersion=0))
        p = Pair(self.bg, self.a, self.b, m)
        original = np.asarray(self.bg)[29:72, 11:166]
        for t in (0, .5, 1):
            rgba = np.asarray(p.frame(t))
            inside = rgba[..., 3] >= 128
            np.testing.assert_allclose(rgba[inside, :3], original[inside], atol=1)

    def test_decoded_loop_has_no_trails_or_palette_flicker(self):
        bounds = render_pair(self.slide, self.output, self.a, self.b)
        self.assertEqual(bounds, self.bounds)
        p = Pair(self.bg, self.a, self.b, material())
        with Image.open(self.output) as gif:
            self.assertEqual(gif.size, self.bounds[2:])
            self.assertEqual(gif.info["loop"], 0)
            self.assertEqual(gif.info["background"], gif.info["transparency"])
            time, frames = 0, []
            for page in ImageSequence.Iterator(gif):
                self.assertEqual(page.disposal_method, 2)
                frames.append(np.asarray(page.convert("RGBA")))
                time += page.info["duration"]
        self.assertEqual(time, 2000)
        # Pillow may coalesce equal frames during the rest and hold intervals.
        expected = [p.field(phase(p.surface.m, min(i, 24-i)/24)) <= 0 for i in range(24)]
        masks = [frame[..., 3] == 255 for frame in frames]
        for seq in (expected, masks):
            seq[:] = [v for i, v in enumerate(seq) if i == 0 or not np.array_equal(v, seq[i-1])]
        np.testing.assert_array_equal(masks, expected)
        self.assertTrue(masks[len(masks)//2][:, 85].any())
        self.assertFalse(masks[-1][:, 85].any())
        fixed = [f[15:25, 10:35] for f in frames]
        self.assertTrue(all(np.array_equal(f, fixed[0]) for f in fixed))

    def test_cli_reuses_material_options_and_keeps_period(self):
        self.bg.transpose(Image.Transpose.TRANSPOSE).save(self.slide)
        subprocess.run([sys.executable, str(SRC / "pair.py"), str(self.slide), str(self.output),
                        "29", "11", "43", "71", "--second", "37", "110", "35", "56",
                        "--preset", "jade", "--radius", "0.2", "--color", "#18C981",
                        "--period", "1.37", "--options-json", '{"bridge":0.31}'], check=True)
        with Image.open(self.output) as gif:
            self.assertEqual(gif.size, (43, 155))
            self.assertEqual(sum(f.info["duration"] for f in ImageSequence.Iterator(gif)), 1370)

    def test_reject_bad_selection_before_writing(self):
        for second, message in [
                ((12, 33, 35, 40), "one pixel"), ((82, 32, 32, 40), "one pixel"),
                ((92, 56, 35, 35), "overlap"), ((92, 94, 35, 35), "overlap"),
                ((135, 37, 45, 35), "closer"), ((174, 20, 52, 20), "slide"),
                ((104, 33, 7, 50), "at least 8"), ((103.2, 34, 30, 40), "integer"),
                ((90, 36, True, 56), "integer"), ((91, 0, 33), "integer")]:
            with self.subTest(second=second), self.assertRaisesRegex(ValueError, message):
                render_pair(self.slide, self.output, self.a, second)
            self.assertFalse(self.output.exists())
        with self.assertRaisesRegex(ValueError, "four-megapixel"):
            layout(self.a, self.b, (2500, 2000))
        with self.assertRaisesRegex(ValueError, "1.6-megapixel"):
            layout((0, 0, 800, 1000), (801, 0, 800, 1000), (1800, 1200))


if __name__ == "__main__":
    unittest.main()
