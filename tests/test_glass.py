import sys, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from glass import Glass, render
class Tests(unittest.TestCase):
    def setUp(self):
        y,x=np.mgrid[:240,:420]
        self.img=Image.fromarray(np.stack([(x%50)*5,(y%50)*5,((x+y)%50)*5],axis=2).astype("uint8"))
    def test_geometry_alpha(self):
        for rect in [(40,50,250,100),(10,10,80,180),(0,0,420,240)]:
            g=Glass(self.img,rect); a=np.asarray(g.frame())
            self.assertEqual(a.shape,(rect[3],rect[2],4)); self.assertEqual(a[0,0,3],0);self.assertEqual(a[rect[3]//2,rect[2]//2,3],255)
    def test_motion(self):
        g=Glass(self.img,(20,30,220,120))
        a=np.asarray(g.frame(0,True));b=np.asarray(g.frame(1.8,True))
        self.assertGreater(np.abs(a.astype(float)-b.astype(float)).mean(),.2)
        self.assertTrue(np.array_equal(a[:,:,3],b[:,:,3]))
        self.assertTrue(np.array_equal(a,np.asarray(g.frame(2*np.pi,True))))
    def test_gif(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp); self.img.save(p/"bg.png")
            render(p/"bg.png",p/"a.gif",(20,20,180,90),frames=12)
            with Image.open(p/"a.gif") as im:
                self.assertEqual(im.n_frames,12);self.assertEqual(im.info["loop"],0)
                for i in range(im.n_frames):
                    im.seek(i); a=np.asarray(im.convert("RGBA"))
                    self.assertEqual(a[0,0,3],0);self.assertEqual(a[45,90,3],255)
    def test_invalid(self):
        with self.assertRaises(ValueError): Glass(self.img,(-1,0,30,30))
        with self.assertRaises(ValueError): Glass(self.img,(0,0,50,50),radius=.9)
    def test_no_displacement_with_zero_strength(self):
        a=np.asarray(Glass(self.img,(10,20,200,100),strength=0).frame())
        self.assertEqual(a.shape,(100,200,4))
if __name__=="__main__": unittest.main()
