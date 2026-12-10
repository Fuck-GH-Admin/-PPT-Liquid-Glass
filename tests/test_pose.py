"""Optical sampling in slide space and editable, unrotated native fills."""
import base64
import io
from pathlib import Path
import math
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from bridge import RenderState,render_request
from glass import Glass
from materials import Surface,material
from pose import Pose
from studio import Editor,encode


class PoseTests(unittest.TestCase):
    def setUp(self):
        y,x=np.mgrid[:200,:240]
        self.bg=Image.fromarray(np.stack((x,y,(x*3+y)%255),axis=2).astype('uint8'))
        self.rect=(60,72,120,56)
        self.m=material('crystal',dict(ior=1,reflection=0,density=0,dispersion=0,roughness=0))
        self.state=RenderState(launch=False)
        self.addCleanup(self.state.close)

    def request(self,rotation,**replace):
        payload={'background':encode(self.bg),'preset':'crystal','mode':'static',
                 'rect':list(self.rect),'rotation':rotation}
        return render_request({**payload,**replace},self.state)

    def test_exact_pixel_centre_mapping(self):
        for degrees in [0,37,90,180,-90,360]:
            g=Surface(self.bg,self.rect,self.m,rotation=degrees)
            frame=np.asarray(g.frame())
            for u,v in [(90,21),(28,35),(60,16)]:
                a=math.radians(degrees)
                dx,dy=u+.5-60,v+.5-28
                want=[119.5+dx*math.cos(a)-dy*math.sin(a),99.5+dx*math.sin(a)+dy*math.cos(a)]
                np.testing.assert_allclose(frame[v,u,:2],want,atol=1.1)
            self.assertEqual(frame.shape,(56,120,4))

    def test_same_lighting_on_slide_after_quarter_turn(self):
        m=material("thin",{"light":24,"smooth":0,"reflection":1.2})
        local=Surface(self.bg,self.rect,m,rotation=90)
        x,y,w,h=self.rect
        ref=Surface(self.bg,(92,40,h,w),m)
        # Streak decoration is object-local, but the main specular source should
        # stay on the illuminated side of the page.
        a,b=np.rot90(np.asarray(local.frame()),-1),np.asarray(ref.frame())
        np.testing.assert_array_equal(a[...,3],b[...,3])
        error=np.abs(a[...,:3].astype(float)-b[...,:3])
        self.assertLess(np.mean(error),4)
        col=Glass(self.bg,self.rect,rotation=35).frame()
        self.assertNotEqual(col.tobytes(),Glass(self.bg,self.rect).frame().tobytes())

    def test_mask_stays_local_and_preview_is_in_slide_axes(self):
        m=Image.new('L',self.bg.size)
        d=ImageDraw.Draw(m)
        d.rectangle((60,72,179,127),fill=255)
        d.rectangle((84,87,105,111),fill=0)
        e=Editor(self.bg,self.rect,'jade',{},m,rotation=90)
        self.assertEqual(e.metadata()['rotation'],90)
        local=e.image(e.initial)
        self.assertEqual(local.size,(120,56))
        self.assertEqual(local.getpixel((35,27))[3],0)
        clean,preview=Pose(self.rect,self.bg.size,90).composite(self.bg,local)
        self.assertGreater(clean.height,clean.width)
        expected=clean.copy()
        upright=local.transpose(Image.Transpose.ROTATE_270)
        expected.paste(upright,((preview.width-56)//2,(preview.height-120)//2),upright)
        self.assertEqual(preview.tobytes(),expected.tobytes())
        self.assertEqual(e.action('preview',e.initial)['asset'],encode(expected))
        with self.assertRaises(ValueError):e.action('apply',dict(e.initial,mode='fusion'))
        self.assertFalse(e.done.is_set())
        e.action('apply',e.initial)
        self.assertEqual(e.result['asset'],encode(local))

    def test_sampling_bounds_and_rotation_in_cache(self):
        plain=self.request(0)
        turned=self.request(90)
        self.assertNotEqual(turned['asset'],plain['asset'])
        self.assertFalse(turned['cached'])
        self.assertLess(turned['bounds'][1],self.rect[1])
        self.assertTrue(self.request(90)['cached'])
        self.bg.putpixel((0,0),(255,255,255))
        self.assertTrue(self.request(90)['cached'])
        self.bg.paste('white',(101,51,132,63))
        changed=self.request(90)
        self.assertFalse(changed['cached'])
        self.assertNotEqual(changed['asset'],turned['asset'])
        self.assertEqual(self.request(360)['rotation'],360)
        self.assertEqual(self.request(23,mode='editor')['rotation'],23)
        self.assertEqual(self.state.editor.rotation,23)
        self.assertEqual(self.request(-90,preset='blue')['rotation'],-90)

    def test_geometry_validation(self):
        for degrees in ['34',True,float('nan'),361,None]:
            with self.assertRaises(ValueError):self.request(degrees)
        for mode in ['fusion','pair','flow']:
            with self.assertRaises(ValueError):self.request(10,mode=mode)
        for mode in ['editor','static']:
            with self.assertRaises(ValueError):self.request(55,mode=mode,rect=[0,0,80,36])

    def test_both_cli_renderers_match_bridge(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"bg.png"
            out=Path(d)/"result.png"
            self.bg.save(src)
            for module,preset in [('materials.py','jade'),('glass.py','blue')]:
                script=Path(__file__).resolve().parents[1]/'src'/module
                subprocess.run([sys.executable,str(script),str(src),str(out),*map(str,self.rect),
                                '--preset',preset,'--rotation','32.5'],check=True)
                with Image.open(out) as disk,Image.open(io.BytesIO(base64.b64decode(
                        self.request(32.5,preset=preset)['asset']))) as network:
                    self.assertEqual(disk.tobytes(),network.tobytes())


if __name__=="__main__":unittest.main()
