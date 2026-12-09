import sys,unittest
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from morph_bake import field,MorphGlass,smooth_union,rounded_rect
class MorphTests(unittest.TestCase):
    def test_join(self):
        h,w=180,380
        y,x=np.mgrid[:h,:w].astype(np.float32)+.5
        a=field(x,y,w,h,0);b=field(x,y,w,h,1)
        self.assertGreater(a[h//2,w//2],0)
        self.assertLess(b[h//2,w//2],0)
        self.assertTrue(np.array_equal(b,rounded_rect(x,y,w*.5,h*.5,150,71,35.5)))
    def test_frames(self):
        h,w=180,380
        y,x=np.mgrid[:h,:w]
        im=Image.fromarray(np.stack([(x%60)*4,(y%60)*4,((x+y)%60)*4],axis=-1).astype("uint8"))
        g=MorphGlass(im,(0,0,w,h),"clear")
        a=np.asarray(g.morph(0,0));b=np.asarray(g.morph(1,1))
        self.assertEqual(a.shape,(h,w,4))
        self.assertEqual(a[h//2,w//2,3],0)
        self.assertEqual(b[h//2,w//2,3],255)
        self.assertFalse(np.array_equal(a,b))
if __name__=="__main__":unittest.main()
