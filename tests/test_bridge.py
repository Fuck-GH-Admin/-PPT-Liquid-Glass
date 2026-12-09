import base64, io, sys, unittest
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from bridge import render_request, local_origin
class BridgeTests(unittest.TestCase):
    def test_origin(self):
        for x in ["http://localhost:3893","http://127.0.0.1:3893"]:self.assertTrue(local_origin(x))
        for x in ["null","https://remote.example:443","http://localhost.evil:80","http://localhost:3893/path","http://a@localhost:3893"]:self.assertFalse(local_origin(x))
    def test_render(self):
        bg=io.BytesIO();Image.new("RGB",(120,80),(30,120,210)).save(bg,format="PNG")
        d=dict(background=base64.b64encode(bg.getvalue()).decode(),rect=[10,10,100,60],preset="clear",options={})
        for mode in ["static","flow"]:
            r=render_request(dict(d,mode=mode))
            with Image.open(io.BytesIO(base64.b64decode(r["asset"]))) as im:
                self.assertEqual(im.size,(100,60));self.assertEqual(im.format,"PNG" if mode=="static" else "GIF")
                self.assertEqual(im.convert("RGBA").getpixel((0,0))[3],0)
    def test_invalid(self):
        with self.assertRaises(ValueError):render_request({"mode":"static","rect":[0,0,-1,3],"preset":"unknown"})
if __name__=="__main__":unittest.main()
