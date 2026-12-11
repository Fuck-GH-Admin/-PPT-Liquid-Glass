"""Exercise both clients of the same editor, with real PNGs, GIFs and loopback HTTP."""
import base64
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
import numpy as np
from PIL import Image, ImageDraw, ImageSequence

SRC=Path(__file__).resolve().parents[1]/"src"
sys.path.insert(0,str(SRC))
from animation import Fusion, timeline, bake_layer, at
from bridge import render_request, RenderState
from materials import Surface, material
import studio


def picture(w=360,h=220):
    y,x=np.mgrid[:h,:w]
    return Image.fromarray(np.stack([x,y,x^y],axis=2).astype('uint8'))


def ring(w,h):
    im=Image.new("L",(w,h))
    draw=ImageDraw.Draw(im)
    draw.ellipse((0,0,w-1,h-1),fill=255)
    draw.ellipse((w*.32,h*.32,w*.68,h*.68),fill=0)
    im.putpixel((w//2,0),140)
    return im


def decode(data):
    with Image.open(io.BytesIO(base64.b64decode(data))) as im:return im.copy()


def post(url,op,data=None):
    req=Request(url+op,json.dumps(data or {}).encode(),headers={
        'Content-Type':'application/json','Origin':'http://'+urlsplit(url).netloc})
    with urlopen(req, timeout=10) as ans:return json.load(ans)


class FusionTests(unittest.TestCase):
    def test_joined_is_the_exact_static_object_before_and_after_split(self):
        bg=picture()
        for w,h in [(150,64),(50,176),(64,64)]:
            rect=(15,13,w,h)
            m=material('aurora',{'profile':.55,'light':92,'readable':2})
            for mask in [None,ring(w,h)]:
                with self.subTest(width=w,height=h,custom=bool(mask)):
                    orig=Surface(bg,rect,m,mask).frame()
                    scene=Fusion(bg,rect,m,mask)
                    self.assertEqual(scene.frame(1,0).tobytes(),orig.tobytes())
                    split=np.asarray(scene.frame(0,.12))[:,:,3]
                    cross=split[:,w//2] if w>=h else split[h//2,:]
                    self.assertFalse(cross.any())
                    sides=np.array_split(split,2,axis=1 if w>=h else 0)
                    for side in sides:self.assertGreater((side>128).sum(),w*h*.045)
                    if mask is not None:
                        for offset in [.23,.77]:
                            px,py=(int(w*offset),h//2) if w>=h else (w//2,int(h*offset))
                            self.assertEqual(split[py,px],0)
                    scene.frame(.5,.3)
                    self.assertEqual(scene.frame(1,0).tobytes(),orig.tobytes())

    def test_timeline_and_limits(self):
        keys=timeline([[0,0,0],[.5,1,.12],[1,0,0]])
        self.assertEqual(at(keys,.25),(.5,.06))
        self.assertEqual(at(keys,0),at(keys,1))
        for bad in [[],[[0,1,0],[1,0,0]],[[0,0,0],[0,0,.9],[1,0,0]],
                    [[0,0,0],[.5,.5,float('nan')],[1,0,0]],'x']:
            with self.assertRaises(ValueError):timeline(bad)
        for frames,fps in [(4,10),(16,0),(61,12),(10.,12)]:
            with self.assertRaises(ValueError):
                list(bake_layer(picture(),(10,20,70,40),material(),frames=frames,fps=fps))
        with self.assertRaises(ValueError):
            list(bake_layer(None,(0,0,1300,1000),material(),frames=24))

    def test_actual_decoded_gif_loop_timing_alpha_and_keyframes(self):
        args=dict(mode="fusion",background=studio.encode(picture()),rect=[10,10,160,64],preset="crystal")
        for custom in [None,[[0,0,0],[.5,1,.2],[1,0,0]]]:
            r=render_request(dict(args,keys=custom))
            self.assertEqual(r['suffix'],'.gif')
            with Image.open(io.BytesIO(base64.b64decode(r['asset']))) as im:
                self.assertEqual(im.info['loop'],0)
                elapsed=0
                frames=[]
                for f in ImageSequence.Iterator(im):
                    self.assertEqual(f.mode=='RGB',False)
                    fr=f.convert('RGBA')
                    self.assertEqual(fr.getpixel((0,0))[3],0)
                    if elapsed<=1000<elapsed+f.info['duration']:mid=fr
                    elapsed+=f.info['duration']
                    frames.append(fr)
                self.assertEqual(elapsed,2000)
                self.assertEqual(frames[0].getpixel((80,32))[3],0 if custom else 255)
                self.assertEqual(mid.getpixel((80,32))[3],255 if custom else 0)
                self.assertGreater(len(frames),10)
                if not custom:self.assertEqual(frames[0].tobytes(),frames[-1].tobytes())


class RendererSessionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        lib=patch.object(studio,'LIBRARY',self.dir/'玻璃样式.json')
        lib.start()
        self.addCleanup(lib.stop)
        self.state=RenderState(launch=False)
        self.addCleanup(self.state.close)
        self.bg=picture()
        self.style={'preset':'jade','options':{'color':'#bb66ff','readable':2,'rimpx':5,'ior':1.57}}
        self.request=dict(background=studio.encode(self.bg),rect=[107,65,140,82],preset="crystal")

    def run_mode(self,mode,**changes):
        return render_request(dict(self.request,mode=mode,**changes),self.state)

    def test_region_hits_and_real_changes_and_eviction(self):
        first=self.run_mode("static")
        self.assertFalse(first["cached"])
        self.assertGreater(first['bounds'][0],0)
        self.bg.putpixel((0,0),(255,0,0))
        self.request.update(background=studio.encode(self.bg))
        hit=self.run_mode('static')
        self.assertTrue(hit['cached'])
        self.assertEqual(first['asset'],hit['asset'])
        self.bg.paste('white',(145,90,205,120))
        self.request.update(background=studio.encode(self.bg))
        changed=self.run_mode('static')
        self.assertFalse(changed['cached'])
        self.assertNotEqual(first['asset'],changed['asset'])
        for k in range(9):
            self.assertFalse(self.run_mode('static',options={'light':k})['cached'])
        self.assertEqual(len(self.state.cache),8)
        self.assertFalse(self.run_mode('static')['cached'])
        mask=Image.new('L',self.bg.size)
        mask.paste(ring(140,82),(107,65))
        self.assertFalse(self.run_mode('static',mask=studio.encode(mask))['cached'])

    def test_real_workbench_roundtrip(self):
        mask=Image.new('L',self.bg.size)
        mask.paste(ring(140,82),(107,65))
        self.request.update(mask=studio.encode(mask))
        e=self.run_mode("editor")
        url=e['url']
        with urlopen(url,timeout=5) as f:self.assertIn('材质工作台',f.read().decode())
        meta=post(url,'init')
        self.assertEqual(len(meta['thumbs']),13)
        self.assertEqual(next(iter(meta['presets'])),'liquid')
        self.assertEqual(meta['initial']['preset'],'crystal')
        self.assertEqual(set(meta['thumbs']),set(meta['presets']))
        self.assertTrue(meta['masked'])
        before=post(url,'preview',self.style)
        self.assertNotEqual(before['asset'],before['before'])
        self.assertEqual(self.run_mode('poll',editor=e['editor']),{'status':'waiting'})
        self.assertEqual(post(url,'apply',self.style),{'status':'applied'})
        applied=self.run_mode('poll',editor=e['editor'])
        self.assertEqual(applied['status'],'applied')
        self.assertEqual(applied['options'],self.style['options'])
        self.assertEqual(applied['asset'],self.run_mode('static',**self.style)['asset'])
        self.assertEqual(decode(applied['asset']).getpixel((70,41))[3],0)
        self.assertEqual(self.run_mode('poll',editor=e['editor']),{'status':'cancelled'})

    def test_liquid_comparison_preserves_pose_mask_and_custom_settings(self):
        mask=Image.new('L',self.bg.size)
        mask.paste(ring(140,82),(107,65))
        style=dict(preset='liquid',options={'ior':1.56,'color':'#f0f7ff','readable':1})
        self.request.update(rotation=17,mask=studio.encode(mask))
        e=self.run_mode('editor',**style)
        url=e['url']
        library=dict(version=1,styles=[dict(name='水色',**style),dict(name='翡翠',**self.style)])
        self.assertEqual(post(url,'save',library),library)
        pair=post(url,'compare')
        self.assertEqual(set(pair),{'liquid','crystal'})
        self.assertNotEqual(pair['liquid'],pair['crystal'])
        custom=post(url,'preview',style)
        self.assertNotEqual(pair['liquid'],custom['asset'])
        for name,asset in pair.items():
            preview=post(url,'preview',dict(preset=name))
            self.assertEqual(preview['before'],custom['before'])
            self.assertEqual(asset,preview['asset'])
        meta=post(url,'init')
        self.assertEqual(meta['initial'],dict(style,mode='static'))
        self.assertEqual(meta['library'],library)
        self.assertEqual(self.run_mode('poll',editor=e['editor']),{'status':'waiting'})
        post(url,'apply',style)
        applied=self.run_mode('poll',editor=e['editor'])
        self.assertEqual(applied['options'],style['options'])
        self.assertEqual(applied['asset'],self.run_mode('static',**style)['asset'])

    def test_cancel_expiry_and_replacement_are_isolated(self):
        e=self.run_mode('editor')
        stale=self.state.editor
        other=self.run_mode('editor')
        self.assertTrue(stale.done.wait(.5))
        self.assertEqual(self.run_mode('cancel',editor=e['editor'])['status'],'cancelled')
        self.assertEqual(self.run_mode('poll',editor=other['editor'])['status'],'waiting')
        self.assertEqual(post(other['url'],'cancel')['status'],'cancelled')
        self.assertEqual(self.run_mode('poll',editor=other['editor']),{'status':'cancelled'})
        e=self.run_mode('editor')
        self.state.editor.created-=studio.LIFETIME+1
        self.assertEqual(self.run_mode('poll',editor=e['editor']),{'status':'cancelled'})
        self.assertIsNone(self.state.editor)

    def test_style_storage_tag_limits_and_validation(self):
        ed=studio.Editor(self.bg,self.request['rect'],'crystal',{})
        obj={'version':1,'styles':[dict(name='翡翠 · 深底',**self.style)]}
        self.assertEqual(ed.action('save',obj),obj)
        self.assertEqual(ed.metadata()['library'],obj)
        for bad in [dict(obj,version=2),dict(obj,styles=obj['styles']*2),
                    dict(obj,styles=[dict(name="错误",preset="no")])]:
            with self.assertRaises(ValueError):ed.action('save',bad)
        self.assertEqual(studio.saved_library(),obj)
        self.assertEqual(studio.tag({}),'preset')
        self.assertEqual(studio.tag({'light':100.,'rimpx':.00000001}),'light=100;rimpx=0.00000001')
        for wrong in [{'readable':1.3},{'ior':0},{'light':None},{'color':'blue'}]:
            with self.assertRaises(ValueError):ed.action('apply',dict(self.style,options=wrong))
        self.assertFalse(ed.done.is_set())
        ed.action('cancel',{})
        with self.assertRaises(ValueError):ed.action('apply',self.style)
        self.assertIsNone(ed.result)

    def test_preview_downsamples_only_preview(self):
        bg=picture(1024,512)
        ed=studio.Editor(bg,[58,87,966,425],'crystal',{})
        self.assertLess(ed.image(self.style,True)['scale'],1)
        self.assertEqual(ed.image(self.style).size,(966,425))

    def test_host_period_between_frames(self):
        response=self.run_mode("fusion",options=dict(period=1.37,frames=16,fps=12))
        with Image.open(io.BytesIO(base64.b64decode(response["asset"]))) as image:
            self.assertEqual(sum(f.info["duration"] for f in ImageSequence.Iterator(image)),1370)
        ed=studio.Editor(self.bg,self.request['rect'],'jade',{},initial_mode='fusion',loop=1.37)
        preview=ed.action("preview",ed.initial)
        self.assertEqual(preview['period'],1.37)
        self.assertEqual(len(preview['frames']),16)

    def test_animation_handshake_matches_host_rebake(self):
        src=self.dir/'预览.png'
        out=self.dir/'output.png'
        self.bg.save(src)
        cmd=[sys.executable,str(SRC/'studio.py'),str(src),str(out),'30','10','100','70',
             '--preset','jade','--initial-mode','fusion','--loop','1.5','--no-browser']
        choice=dict(self.style,mode='fusion')
        with subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True) as proc:
            try:
                url=proc.stdout.readline().strip()
                meta=post(url,'init')
                self.assertEqual(meta['initial']['mode'],'fusion')
                self.assertEqual(meta['loop'],1.5)
                preview=post(url,'preview',choice)
                self.assertEqual(len(preview['frames']),18)
                self.assertNotEqual(preview['frames'][0],preview['frames'][9])
                self.assertEqual(preview['frames'][0],preview['frames'][-1])
                post(url,'apply',choice)
                self.assertEqual(proc.wait(timeout=10),0)
            finally:
                if proc.poll() is None:proc.kill()
        self.assertFalse(out.exists())
        preset,options,kind=Path(str(out)+'.txt').read_text().splitlines()
        self.assertEqual((preset,kind),('jade','fusion'))
        self.assertIn('period=1.5',options)
        gif=self.dir/'layer.gif'
        args=[v for opt in options.split(';') for v in ('--'+opt.split('=')[0],opt.split('=')[1])]
        subprocess.run([sys.executable,str(SRC/'animation.py'),str(src),str(gif),'30','10','100','70',
                        '--preset',preset,*args,'--fps','12','--frames','18'],check=True,timeout=20)
        with Image.open(gif) as im:
            self.assertEqual(sum(i.info['duration'] for i in ImageSequence.Iterator(im)),1500)

    def test_motion_style_roundtrip_and_corruption(self):
        chosen=dict(self.style,name="动效",mode="fusion")
        lib={'version':1,'styles':[chosen]}
        self.assertEqual(studio.store_library(lib),lib)
        with self.assertRaises(ValueError):
            studio.store_library(dict(lib,styles=[dict(chosen,mode='extra')]))
        self.assertEqual(studio.saved_library(),lib)

    def test_powerpoint_subprocess_handshake(self):
        src=self.dir/'预览.png'
        out=self.dir/'glass.png'
        self.bg.save(src)
        for apply in [False,True]:
            cmd=[sys.executable,str(SRC/'studio.py'),str(src),str(out),'30','10','100','70','--ior','1.57','--no-browser']
            if apply:cmd+=['--preset','jade']
            with subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True) as proc:
                try:
                    url=proc.stdout.readline().strip()
                    initial=post(url,'init')['initial']
                    self.assertEqual(initial['options'],{'ior':1.57})
                    self.assertEqual(initial['preset'],'jade' if apply else 'liquid')
                    post(url,'apply' if apply else 'cancel',self.style)
                    self.assertEqual(proc.wait(timeout=10),0)
                finally:
                    if proc.poll() is None:proc.kill()
            meta=Path(str(out)+'.txt')
            self.assertEqual(out.exists(),apply)
            self.assertEqual(meta.exists(),apply)
            if apply:
                with Image.open(out) as im:self.assertEqual(im.size,(100,70))
                self.assertEqual(meta.read_text().splitlines(),['jade',studio.tag(self.style['options'])])


if __name__=="__main__":unittest.main()
