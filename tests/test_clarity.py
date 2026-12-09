import sys,unittest
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from clarity_glass import surface,shadow
class ClarityTests(unittest.TestCase):
    def test_clear_center(self):
        im=Image.new("RGB",(480,240),(200,212,224))
        glass=surface(im,(40,40,400,160),radius=.5)
        self.assertEqual(glass.getpixel((0,0))[3],0)
        center=np.array(glass.getpixel((200,80)))
        self.assertEqual(center[3],255)
        self.assertLess(np.max(abs(center[:3]-[200,212,224])),8)
    def test_shadow_is_outside(self):
        im=Image.new("RGBA",(480,240))
        shadow(im,(40,40,400,160),.5)
        self.assertEqual(im.getpixel((240,120))[3],0)
        self.assertGreater(im.getpixel((240,202))[3],0)
    def test_refraction_samples_background(self):
        x=np.indices((240,480))[1]
        a=np.uint8((x//12%2)*170+40)
        bg=Image.fromarray(np.stack([a,a,a],axis=-1))
        glass=surface(bg,(40,40,400,160),radius=.5,strength=1.2)
        before=np.asarray(bg)[40:200,40:440]
        after=np.asarray(glass)
        self.assertGreater(np.mean(np.abs(after[5:25,150:250,:3].astype(float)-before[5:25,150:250].astype(float))),12)
if __name__=="__main__":unittest.main()
