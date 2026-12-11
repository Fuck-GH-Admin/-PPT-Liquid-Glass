"""Optical regressions use source coordinates and linear colours, not snapshots."""
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw, ImageSequence

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
from materials import (PRESETS, Surface, linear, mask_field, material, measured_shift,
                       render_material, sample)


class SurfaceTests(unittest.TestCase):
    def setUp(self):
        self.bg = Image.new("RGB", (512, 288), "black")
        self.rect = (96, 72, 320, 144)

    def surface(self, mask=None, **options):
        return Surface(self.bg, self.rect, material(overrides=options), mask)

    def test_mixed_stroke_and_slab(self):
        # Reproduce the six-pixel shaft in the baseline experiment.
        mask = Image.new("L", self.rect[2:])
        mask.paste(255, (8,8,136,136))
        mask.paste(255, (136,69,310,75))
        adaptive = self.surface(mask)
        uniform = self.surface(mask, localbevel=0)
        blended = self.surface(mask, localbevel=.5)
        mask.paste(0, (8,8,136,136))
        shaft = self.surface(mask)
        self.assertAlmostEqual(uniform.t[72,200], .07891, places=5)
        self.assertAlmostEqual(adaptive.rim_map[72,8], 31.68, places=4)
        self.assertAlmostEqual(adaptive.rim_map[72,200], 2.25)
        self.assertEqual(adaptive.t[72,200], 1)
        self.assertEqual(adaptive.theta[72,200], 0)
        self.assertGreater(adaptive.theta[69,200], 0)
        np.testing.assert_allclose(adaptive.theta[69:75,200], shaft.theta[69:75,200])
        np.testing.assert_allclose(blended.rim_map,
                                   .5*(uniform.rim_map + adaptive.rim_map), atol=2e-6)

    def test_diagonal_ring_filter_preserves_antialiasing(self):
        mask = Image.new("L", (1280,576))
        draw = ImageDraw.Draw(mask)
        draw.ellipse((12,12,562,562), outline=255, width=22)
        draw.line([(520,330),(1208,470)], fill=255, width=32)
        draw.rectangle((900,30,1200,460), fill=255)
        mask = mask.resize(self.rect[2:], Image.Resampling.LANCZOS)
        raw = self.surface(mask, smooth=0)
        filtered = self.surface(mask, smooth=1, profile=.5, readable=1)
        self.assertGreater(np.count_nonzero((raw.alpha>0) & (raw.alpha<1)), 500)
        self.assertGreater(np.count_nonzero(abs(raw.theta-filtered.theta)>.01), 100)
        self.assertLess(filtered.rim_map[71,4], 4)
        self.assertTrue(np.isfinite(filtered.theta).all())
        self.assertEqual(filtered.alpha[71,71], 0)
        expected = np.asarray(filtered.frame())
        np.testing.assert_array_equal(expected[...,3], np.asarray(mask))
        sdf, coverage = mask_field(mask,*mask.size)
        filtered.set_sdf(None)
        filtered.set_sdf(sdf,alpha=coverage)
        np.testing.assert_array_equal(np.asarray(filtered.frame()),expected)
        for bad in [coverage.T, coverage*2, np.full_like(coverage,np.nan)]:
            with self.assertRaises(ValueError):
                filtered.set_sdf(sdf,alpha=bad)

    def test_filtered_circle_normals_track_the_analytic_radius(self):
        mask = Image.new("L", self.rect[2:])
        ImageDraw.Draw(mask).ellipse((96,8,223,135),fill=255)
        def error(smooth):
            g = self.surface(mask,smooth=smooth)
            x, y = g.xx-160, g.yy-72
            cosine = (g.nx*x+g.ny*y) / np.maximum(np.hypot(x,y), 1)
            angles = np.degrees(np.arccos(np.clip(cosine,-1,1)))
            return np.percentile(angles[(g.d>0)&(g.d<8)], 95)
        self.assertLess(error(.5), error(0)*.5)
        self.assertLess(error(1), 2)

    def test_restore_geometry_and_reuse_background(self):
        g = self.surface()
        original = np.asarray(g.frame())
        backdrop = g.bg
        field = np.hypot(g.xx-100,g.yy-40)-25
        g.set_sdf(field)
        self.assertIs(g.bg, backdrop)
        self.assertEqual(g.alpha[40,100], 1)
        self.assertEqual(g.alpha[40,140], 0)
        direct = Surface(self.bg, self.rect, material(), sdf=field)
        np.testing.assert_array_equal(np.asarray(g.frame()), np.asarray(direct.frame()))
        g.set_sdf(np.ones_like(field))
        self.assertFalse(g.alpha.any())
        g.set_sdf(None)
        np.testing.assert_array_equal(np.asarray(g.frame()), original)
        with self.assertRaises(ValueError):
            Surface(self.bg, self.rect, material(), Image.new("L", self.rect[2:]), sdf=field)
        for invalid in [field.T, field[...,None], np.full_like(field,np.nan),
                        np.full_like(field,np.inf)]:
            with self.assertRaises(ValueError):
                g.set_sdf(invalid)
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            g.set_sdf(np.where(field<0, -3e38, 3e38))
            g.frame()

    def test_resampling_halos_are_not_edges(self):
        mask = Image.new("L", self.rect[2:])
        mask.paste(255,(50,10,230,120))
        mask.paste(254,(52,10,53,120))
        mask.paste(1,(47,10,48,120))
        mask.paste(191,(50,10,51,120))
        field, _ = mask_field(mask,*mask.size)
        self.assertEqual(field[60,52], -2.5)
        self.assertEqual(field[60,47], 2.5)
        self.assertAlmostEqual(field[60,50], .5-191/255)
        np.testing.assert_array_equal(np.asarray(self.surface(mask).frame())[...,3],
                                      np.asarray(mask))

    def test_fold_reference_offsets_and_join(self):
        z = np.array([0,.5,1.5,19,31.5,36,43.2])
        np.testing.assert_allclose(measured_shift(z, 43.2),
                                   [0,15.685185,51.6,8.767,.696,0,0], atol=5e-6)
        self.assertAlmostEqual(float(measured_shift(38,86.4)), 17.534, places=4)
        self.assertLess(float(measured_shift(35.99,43.2)), .00001)
        g = self.surface(profile=1, rimpx=43.2)
        _, ys = g._coords(g.m.ior, 1.)
        self.assertAlmostEqual(ys[1,160] - self.rect[1] - 1, 51.6, places=4)
        # The source reverses first, then turns toward the undistorted centre.
        self.assertGreater(ys[10,160], ys[19,160])
        self.assertLess(ys[19,160], ys[27,160])
        _, base = self.surface(rimpx=43.2)._coords(g.m.ior, 1.)
        _, mix = self.surface(profile=.5, rimpx=43.2)._coords(g.m.ior, 1.)
        np.testing.assert_allclose(mix, (base+ys)/2, atol=4e-5)
        np.testing.assert_allclose(g._coords(1.,1.)[1], g.yy+g.y-.5, atol=1e-5)

    def test_fixed_width_and_direction(self):
        fixed = material(overrides={"rimpx":12})
        for width, height in [(280,64),(320,144),(120,200)]:
            g = Surface(self.bg,(0,0,width,height),fixed)
            self.assertEqual(g.rim, 12)
        limited = self.surface(rimpx=500)
        self.assertLess(limited.rim, 72)
        right = np.asarray(self.surface(light=0).frame())
        left = np.asarray(self.surface(light=180).frame())
        self.assertGreater(right[72,-2,0], right[72,1,0])
        self.assertGreater(left[72,1,0], left[72,-2,0])
        np.testing.assert_array_equal(left[...,3],right[...,3])

    def test_opt_in_backing(self):
        self.bg.paste("white", (256,0,512,288))
        original = np.asarray(self.surface().frame())
        np.testing.assert_array_equal(original, np.asarray(self.surface(readable=0).frame()))
        weights = np.array([.2126,.7152,.0722])
        for mode in [1,2]:
            g = self.surface(readable=mode)
            image = np.asarray(g.frame())
            np.testing.assert_array_equal(original[...,3],image[...,3])
            y = linear(image[g.d>=6,:3] / 255.) @ weights
            if mode == 1:
                self.assertGreater(y.min(), .41)
            else:
                self.assertLess(y.max(), .14)
        for mode, colour in [(1,"white"),(2,"black")]:
            self.bg.paste(colour,(0,0,*self.bg.size))
            safe = self.surface(ior=1, readable=mode).frame()
            np.testing.assert_array_equal(np.asarray(safe),
                                          np.asarray(self.surface(ior=1).frame()))

    def test_sample_bounds_exclude_unrelated_changes(self):
        # Exercise actual Pillow blur + RGB bilinear reads, even on masked pixels.
        thumb = Image.new("L", (128,80))
        ImageDraw.Draw(thumb).polygon([(0,12),(100,0),(127,76),(35,79)], fill=255)
        for rect, mask, opts in [
            ((158,90,128,80),None,{"roughness":1, "ior":1}),
            ((158,90,128,80),thumb,{"roughness":1, "profile":.9, "dispersion":.04,
                                      "thickness":2, "ior":2.1, "rimpx":30}),
            ((0,208,128,80),None,{"roughness":.6, "dispersion":.04, "profile":1})]:
            m = material(overrides=opts)
            g = Surface(self.bg,rect,m,mask)
            for animated in [False,True]:
                bounds = g.sample_bounds(animated)
                self.assertTrue(all(type(i) is int for i in bounds))
                l,t,r,b = bounds
                self.assertTrue(0 <= l < r <= 512 and 0 <= t < b <= 288)
                self.assertLess((r-l)*(b-t),512*288)
                altered = Image.new("RGB", self.bg.size, "white")
                altered.paste("black", bounds)
                alt = Surface(altered,rect,m,mask)
                for phase in ([0,1.8,3.3,5.1] if animated else [0]):
                    np.testing.assert_array_equal(np.asarray(g.frame(phase,animated)),
                                                  np.asarray(alt.frame(phase,animated)))

    def test_blur_depends_on_pixels_outside_rectangle(self):
        opts = {"roughness":1, "ior":1}
        g = self.surface(**opts)
        self.bg.paste("white",(84,0,88,288))
        changed = self.surface(**opts)
        self.assertLessEqual(g.sample_bounds()[0], 84)
        self.assertNotEqual(g.frame().getpixel((1,72)),changed.frame().getpixel((1,72)))

    def test_bilinear_read_at_large_coordinate(self):
        texels = np.arange(66000*2, dtype=np.float32).reshape(2,66000)
        values = sample(texels,np.array([66000],np.float32),np.zeros(1,np.float32))
        self.assertEqual(values[0], texels[0,-1])

    def test_options_and_presets(self):
        self.assertEqual(len(PRESETS), 13)
        for preset in PRESETS:
            m = material(preset)
            if preset=="liquid":
                self.assertEqual((m.localbevel,m.smooth,m.profile,m.rimpx,m.readable),(1,.5,.82,0,0))
                self.assertEqual(m.light,231)
                continue
            self.assertEqual((m.localbevel,m.smooth,m.profile,m.rimpx,m.readable),
                             (1,.5,0,0,0))
            self.assertAlmostEqual(math.radians(m.light)-2*math.pi, -2)
        for key, bad in [("localbevel",-.1),("smooth",1.2),("profile",np.nan),
                         ("light",361),("light",float("inf")),("rimpx",513),
                         ("readable",.5),("readable",True),("readable","1")]:
            with self.assertRaises(ValueError):
                material(overrides={key:bad})

    def test_cli_and_rendered_bounds_and_timing(self):
        with tempfile.TemporaryDirectory() as folder:
            bg = Path(folder)/"bg.png"
            png, gif = Path(folder)/"demo.png", Path(folder)/"demo.gif"
            self.bg.save(bg)
            rect = (45,33,106,48)
            opts = dict(readable=1,smooth=.7,profile=.9,localbevel=.8,light=90,rimpx=7)
            command = [sys.executable,str(SRC/"materials.py"),str(bg),str(png),*map(str,rect)]
            for key, value in opts.items():
                command.extend(["--"+key,str(value)])
            subprocess.run(command,check=True)
            g = Surface(self.bg,rect,material(overrides=opts))
            with Image.open(png) as output:
                np.testing.assert_array_equal(np.asarray(output),np.asarray(g.frame()))
            self.assertEqual(render_material(bg,png,rect,overrides=opts),g.sample_bounds())
            result = render_material(bg,gif,rect,overrides=opts,frames=12,fps=12)
            self.assertEqual(result,g.sample_bounds(True))
            with Image.open(gif) as output:
                self.assertEqual(sum(i.info["duration"] for i in ImageSequence.Iterator(output)),1000)


if __name__ == "__main__":
    unittest.main()
