import io,sys,tempfile,unittest
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from materials import Material,material,Surface,slide_mask,render_material
class MaterialTests(unittest.TestCase):
    def setUp(self):
        y,x=np.mgrid[:240,:480]
        self.bg=Image.fromarray(np.uint8(np.stack([40+(x//10%2)*180,90+(y//9%2)*130,100+(x//15%2)*120],axis=2)))
        self.rect=(40,40,400,160)
    def frame(self,p="crystal",**opt):return np.array(Surface(self.bg,self.rect,material(p,opt)).frame())
    def test_thickness(self):
        a=self.frame(thickness=.2);b=self.frame(thickness=1.8)
        self.assertGreater(np.abs(a.astype(float)-b).mean(),1)
        self.assertTrue(np.array_equal(a[:,:,3],b[:,:,3]))
    def test_ior(self):
        a=self.frame(ior=1);b=self.frame(ior=1.8)
        self.assertGreater(np.abs(a.astype(float)-b).mean(),1)
    def test_tinted_transmission(self):
        im=Image.new("RGB",(480,240),(220,220,220))
        a=np.array(Surface(im,self.rect,material("amber",{"thickness":.3})).frame())[80,200,:3]
        b=np.array(Surface(im,self.rect,material("amber",{"thickness":1.8})).frame())[80,200,:3]
        self.assertGreater(int(b[0]),int(b[2]));self.assertLess(int(b[2]),int(a[2]))
    def test_ring_and_concave_mask(self):
        m=Image.new("L",(400,160));d=ImageDraw.Draw(m);d.ellipse((120,0,279,159),fill=255);d.ellipse((170,50,229,109),fill=0)
        g=np.array(Surface(self.bg,self.rect,material("jade"),m).frame())
        self.assertEqual(g[80,200,3],0);self.assertEqual(g[80,135,3],255);self.assertEqual(g[0,0,3],0)
        self.assertTrue(np.array_equal(g[:,:,3],np.asarray(m)))
    def test_slide_mask(self):
        im=Image.new("RGB",self.bg.size,"black");ImageDraw.Draw(im).ellipse((80,60,180,160),fill="white")
        self.assertEqual(slide_mask(im,self.rect,self.bg.size).size,(400,160))
        ImageDraw.Draw(im).rectangle((0,0,35,220),fill="white")
        with self.assertRaises(ValueError):slide_mask(im,self.rect,self.bg.size)
    def test_wps_mask_export_right_border(self):
        size=(300,160)
        rect=(230,45,70,70)
        clean=Image.new("RGB",size,"black")
        ImageDraw.Draw(clean).ellipse((230,45,299,114),fill="white")
        exported=clean.copy()
        ImageDraw.Draw(exported).rectangle((298,0,299,159),fill="white")
        with self.assertRaisesRegex(ValueError,"outside"):
            slide_mask(exported,rect,size)
        fixed=slide_mask(exported,rect,size,wps_export=True)
        self.assertEqual(fixed.getpixel((69,35)),255)
        self.assertEqual(fixed.getpixel((69,0)),0)
        np.testing.assert_array_equal(np.asarray(fixed)[:,:-2],np.asarray(slide_mask(clean,rect,size))[:,:-2])
        ImageDraw.Draw(exported).rectangle((5,5,30,30),fill="white")
        with self.assertRaisesRegex(ValueError,"outside"):
            slide_mask(exported,rect,size,wps_export=True)
    def test_validate(self):
        for o in ({"ior":float("nan")},{"ior":.8},{"thickness":99},{"color":"x"},{"other":2}):
            with self.assertRaises(ValueError):material("crystal",o)
        self.assertEqual(material("crystal",{"color":"#112233"}).color2,"#112233")
    def test_bridge_mask(self):
        import base64
        from bridge import render_request
        def encode(im):
            stream=io.BytesIO();im.save(stream,format="PNG");return base64.b64encode(stream.getvalue()).decode()
        mask=Image.new("L",self.bg.size);d=ImageDraw.Draw(mask);d.ellipse((160,40,319,199),fill=255);d.ellipse((200,80,279,159),fill=0)
        r=render_request({"mode":"static","preset":"aurora","rect":list(self.rect),"background":encode(self.bg),"mask":encode(mask),"options":{"thickness":1.2,"ior":1.6}})
        im=Image.open(io.BytesIO(base64.b64decode(r["asset"])))
        self.assertEqual(im.getpixel((200,80))[3],0);self.assertEqual(im.getpixel((200,20))[3],255)
    def test_clear_center(self):
        im=Image.new("RGB",(480,240),(230,234,238))
        g=np.array(Surface(im,self.rect,material()).frame())
        self.assertLess(np.abs(g[80,200,:3].astype(float)-[230,234,238]).max(),3)
if __name__=="__main__":unittest.main()
