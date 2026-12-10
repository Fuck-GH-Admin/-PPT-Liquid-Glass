"""Regression checks for motion styles and the fusion CLI."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageSequence

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
from animation import Fusion, at, bake_layer, motion_frames, motion_keys, render_fusion, timeline
from materials import material


class MotionTests(unittest.TestCase):
    rect = (0,0,80,40)

    def setUp(self):
        self.bg = Image.new("RGB",self.rect[2:],"#176bab")

    def test_default_timeline_and_limits(self):
        original = [[0,1,0],[.09,1,0],[.45,0,.16],[.55,0,.16],[.91,1,0],[1,1,0]]
        m = material()
        self.assertEqual((m.rest,m.apart,m.bridge,m.gap,m.period),(.09,.1,.16,.11,2))
        self.assertEqual(motion_keys(m),original)
        self.assertEqual(timeline(None),original)
        for key, invalid in [("rest",.26),("apart",-.1),("bridge",.51),("gap",0),
                             ("period",.9),("period",4.1),("rest",True),("apart",np.nan)]:
            with self.assertRaises(ValueError):
                material(overrides={key:invalid})

    def test_zero_and_maximum_holds_are_valid_loops(self):
        for rest in (0,1e-25,.25):
            for apart in (0,1e-25,.35):
                m = material(overrides=dict(rest=rest,apart=apart,bridge=.5))
                keys = timeline(motion_keys(m))
                times = [k[0] for k in keys]
                self.assertEqual(times,sorted(set(times)))
                self.assertEqual(at(keys,0),at(keys,1))
                self.assertEqual(at(keys,.5),(0,.5))
                self.assertEqual(at(keys,rest/2),(1,0))
                self.assertEqual(at(keys,.5+apart/3),(0,.5))
                self.assertAlmostEqual(at(keys,.25)[0],at(keys,.75)[0])
        m = material(overrides=dict(rest=0,apart=0,bridge=0))
        self.assertEqual(motion_keys(m),[[0,1,0],[.5,0,0],[1,1,0]])

    def test_generated_keys_reach_bake_but_explicit_keys_take_priority(self):
        m = material(overrides=dict(rest=.25,apart=.35,bridge=.28,period=1.5))
        custom = [[0,0,0],[.5,1,.2],[1,0,0]]
        generated = list(bake_layer(self.bg,self.rect,m))
        manual = list(bake_layer(self.bg,self.rect,m,keys=custom))
        self.assertEqual(len(generated),18)
        self.assertEqual(generated[0].tobytes(),generated[4].tobytes())
        self.assertEqual(generated[7].tobytes(),generated[9].tobytes())
        self.assertEqual(generated[0].convert('RGBA').getpixel((40,20))[3],255)
        self.assertEqual(manual[0].convert('RGBA').getpixel((40,20))[3],0)
        self.assertEqual(manual[9].convert('RGBA').getpixel((40,20))[3],255)

    def test_gap_preserves_outer_extent_on_both_axes(self):
        for size in [(200,80),(80,200)]:
            for gap in [.02,.11,.2,.4]:
                m = material(overrides={"gap":gap})
                scene = Fusion(Image.new("RGB",size),(0,0,*size),m)
                split = scene.field(0,m.bridge)
                row = split[40,:] if scene.horizontal else split[:,40]
                self.assertEqual(np.count_nonzero(row[3:-3]>0),round(gap*200))
                self.assertEqual(np.flatnonzero(row<0)[[0,-1]].tolist(),[3,196])

    def test_bridge_affects_only_intermediate_geometry(self):
        scene = Fusion(self.bg,self.rect,material())
        for joined in [0,1]:
            np.testing.assert_array_equal(scene.field(joined,0),scene.field(joined,.5))
        sharp = scene.field(.1,0)
        smooth = scene.field(.1,.5)
        self.assertTrue(np.all(smooth <= sharp))
        self.assertLess(smooth[20,40],sharp[20,40]-1)

    def test_sampling_respects_frame_and_pixel_budgets(self):
        self.assertEqual(motion_frames(material(overrides={"period":1.25}),10,self.rect),13)
        m = material(overrides={"period":4})
        self.assertEqual(motion_frames(m,30,self.rect),60)
        self.assertEqual(motion_frames(m,30,(0,0,1000,1000)),25)
        self.assertEqual(motion_frames(m,30,(0,0,1200,1300)),16)
        for rect,fps in [((0,0,1210,1300),30),(self.rect,31),(self.rect,True)]:
            with self.assertRaises(ValueError):
                motion_frames(m,fps,rect)
        with self.assertRaisesRegex(ValueError,"8 frames"):
            motion_frames(material(overrides={"period":1}),4,self.rect)

    def test_decoded_durations_default_period_and_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            bg, out = Path(tmp)/"bg.png", Path(tmp)/"loop.gif"
            self.bg.save(bg)
            def duration():
                with Image.open(out) as gif:
                    return sum(f.info["duration"] for f in ImageSequence.Iterator(gif))
            for kwargs, expected in [
                    ({},2000),
                    ({"fps":8},3000),
                    ({"overrides":{"period":1.37}},1370),
                    ({"overrides":{"period":4},"fps":30},4000),
                    ({"overrides":{"period":4},"fps":10,"frames":12},1200)]:
                render_fusion(bg,out,self.rect,**kwargs)
                self.assertEqual(duration(),expected)
            subprocess.run([sys.executable,str(SRC/"animation.py"),str(bg),str(out),
                            *map(str,self.rect),"--rest","0","--apart",".2","--gap",".3",
                            "--bridge",".4","--period","1.25","--fps","12"], check=True)
            self.assertEqual(duration(),1250)


if __name__ == "__main__":
    unittest.main()
