"""Optical invariants tested on render output, before presentation packaging."""
from dataclasses import asdict
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw, ImageSequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from animation import Fusion, bake_layer
from bridge import RenderState, render_request
from materials import Surface, material, render_material
from pair import Pair, render_pair
from studio import encode


class LiquidTests(unittest.TestCase):
    def setUp(self):
        self.bg = Image.new("RGB",(480,320),"#152345")
        self.rect = (120,100,240,120)
        self.m = material("liquid")

    def liquid(self, **kwargs):
        return Surface(self.bg,self.rect,material("liquid",kwargs))

    def test_selection_is_by_name_and_does_not_change_schema(self):
        self.assertEqual(set(asdict(self.m)),set(asdict(material("crystal"))))
        self.assertEqual(material(),material("crystal"))
        crystal = Surface(self.bg,self.rect,material("crystal",asdict(self.m)))
        fresh = self.liquid()
        self.assertNotEqual(crystal.frame().tobytes(),fresh.frame().tobytes())
        self.assertEqual(crystal.alpha[1,120],1)
        self.assertEqual(fresh.alpha[1,120],0)
        self.assertEqual(fresh.frame().size,crystal.frame().size)

    def test_bent_rim_flat_centre_even_on_long_or_moving_cards(self):
        for opts in ({},dict(thickness=3,ior=2.4,profile=0),dict(profile=1)):
            g = self.liquid(**opts)
            for wave in (.88,1,1.12):
                x,y = g._coords(g.m.ior,wave)
                dx,dy = x-(g.xx+g.x-.5),y-(g.yy+g.y-.5)
                dist = np.hypot(dx,dy)
                self.assertEqual(dist[g.t==1].max(),0)
                self.assertGreater(dist[(g.t>0)&(g.t<.25)].max(),g.rim*.4)
                self.assertLessEqual(float(dist.max()),2.3*g.rim*wave+.001)
                self.assertGreater(dy[12,120],0)
                self.assertLess(dy[-13,120],0)
        neutral = self.liquid(ior=1)
        a = np.asarray(neutral.frame())
        self.assertLessEqual(np.ptp(a[neutral.alpha==1,:3].astype(int),axis=0).max(),1)
        np.testing.assert_array_equal(a[...,3],np.uint8(neutral.alpha*255+.5))

    def test_light_rotates_glints_and_shadow_without_covering_the_box_border(self):
        top = self.liquid(light=270)
        bottom = self.liquid(light=90)
        a,b = [np.asarray(s.frame()) for s in (top,bottom)]
        self.assertFalse(np.any(np.concatenate([a[[0,-1],:,3].ravel(),a[:,[0,-1],3].ravel()])))
        self.assertGreater(a[-10:,120,3].sum(),a[:10,120,3].sum())
        self.assertGreater(b[:10,120,3].sum(),b[-10:,120,3].sum())
        # The incident peak is brighter and closer to the edge. The
        # reflected return is deliberately one or two pixels further in.
        direct, kick = a[10:18,120,0], b[10:18,120,0]
        self.assertGreater(direct.max(),kick.max())
        self.assertLess(direct.argmax(),kick.argmax())
        self.assertGreater(b[-18:-10,120,0].max(),a[-18:-10,120,0].max())
        fringe = a[...,3][(top.alpha==0)&(a[...,3]>0)]
        self.assertGreater(len(np.unique(fringe)),16)
        self.assertLess(fringe.max(),128)
        rotated = Surface(self.bg,self.rect,material("liquid",dict(light=270)),rotation=180)
        np.testing.assert_array_equal(np.asarray(rotated.frame()),b)

    def test_outside_reflection_invalidates_cache_but_distant_changes_do_not(self):
        cache = RenderState(launch=False)
        self.addCleanup(cache.close)
        def draw():
            request = dict(mode="static",preset="liquid",rect=list(self.rect),background=encode(self.bg))
            return render_request(request,cache)
        first = draw()
        self.assertFalse(first["cached"])
        self.assertTrue(draw()["cached"])
        self.bg.paste("red",(0,0,12,12))
        self.assertTrue(draw()["cached"])
        quiet = self.liquid(reflection=0).frame()
        self.bg.paste("white",(196,82,282,93))
        second = draw()
        self.assertFalse(second["cached"])
        self.assertNotEqual(second["asset"],first["asset"])
        self.assertEqual(quiet.tobytes(),self.liquid(reflection=0).frame().tobytes())
        for degrees in (0,23,90):
            g = Surface(self.bg,self.rect,self.m,rotation=degrees)
            x,y = g._environment_coords()
            x0,y0,x1,y1 = g.sample_bounds()
            self.assertTrue(x0<=x.min()<=x.max()<x1 and y0<=y.min()<=y.max()<y1)

    def test_foreground_readability_is_opt_in_and_native_mask_alpha_is_exact(self):
        mask = Image.new("L",self.rect[2:])
        d = ImageDraw.Draw(mask)
        d.rounded_rectangle((0,0,238,118),radius=14,fill=255,outline=128)
        d.ellipse((40,30,84,84),fill=0)
        for alpha in (mask,None):
            g = Surface(self.bg,self.rect,self.m,alpha)
            full = np.asarray(g.frame())
            f = Fusion(self.bg,self.rect,self.m,alpha)
            f.frame(.2,.15)
            np.testing.assert_array_equal(full,np.asarray(f.frame(1,.15)))
            self.assertEqual(self.m.readable,0)
            readable = Surface(self.bg,self.rect,material("liquid",dict(readable=1)),alpha)
            raised = np.asarray(readable.frame())
            self.assertGreater(raised[60,130,0],full[60,130,0]+100)
            np.testing.assert_array_equal(raised[...,3],full[...,3])
            if alpha is not None:
                np.testing.assert_array_equal(full[...,3],np.asarray(mask))

    def test_gif_fractional_pixels_are_matted_once_and_holes_stay_clear(self):
        g = self.liquid()
        frame = g.frame()
        rgba = np.asarray(frame)
        matted = np.asarray(g.gif_ready(frame))
        composite = self.bg.crop((120,100,360,220))
        composite.paste(frame,(0,0),frame)
        np.testing.assert_array_equal(matted[...,:3],np.asarray(composite))
        self.assertTrue((matted[...,3][rgba[...,3]<4]==0).all())
        self.assertTrue((matted[...,3][rgba[...,3]>=4]==255).all())
        self.assertTrue(np.any((rgba[...,3]>4)&(rgba[...,3]<128)))
        seq = list(bake_layer(self.bg,self.rect,self.m,frames=12))
        self.assertEqual(len(seq),12)
        self.assertEqual(seq[0].getpalette(),seq[6].getpalette())
        self.assertEqual(seq[0].tobytes(),seq[-1].tobytes())
        self.assertEqual([im.convert("RGBA").getpixel((120,60))[3] for im in seq[::6]],[255,0])

    def test_export_time_and_stationary_outer_pixels(self):
        a,b = (62,68,132,66),(222,82,140,70)
        p = Pair(self.bg,a,b,self.m)
        self.assertEqual(p.surface.s,66)
        with tempfile.TemporaryDirectory() as tmp:
            src,out = Path(tmp)/"scene.png",Path(tmp)/"loop.gif"
            self.bg.save(src)
            for mode in ("pair","flow"):
                if mode=="pair":
                    self.assertEqual(render_pair(src,out,a,b,"liquid"),p.box)
                else:
                    render_material(src,out,a,"liquid",frames=12,fps=6)
                with Image.open(out) as gif:
                    self.assertEqual(gif.info["loop"],0)
                    times,rows = [],[]
                    for frame in ImageSequence.Iterator(gif):
                        times.append(frame.info["duration"])
                        rows.append(np.array(frame.convert("RGBA")))
                    self.assertEqual(sum(times),2000)
                    self.assertGreater(len(rows),6)
                    if mode=="pair":
                        mid = [int(arr[40,146,3]) for arr in rows]
                        self.assertEqual((mid[0],max(mid),mid[-1]),(0,255,0))
                        for arr in rows[1:]:
                            np.testing.assert_array_equal(arr[:,:60],rows[0][:,:60])
                    else:
                        self.assertTrue(any(np.any(r!=rows[0]) for r in rows[1:]))


if __name__=="__main__":
    unittest.main()
