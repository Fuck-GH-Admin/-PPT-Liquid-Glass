"""Rebuild the optical layers from the JPEGs and settings inside the sample."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageSequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
sys.path.insert(0,str(ROOT/"src"))
from audit_groups import audit
from materials import Surface, material

SAMPLE = ROOT/"demo/v06/liquid.pptx"


class LiquidDelivery(unittest.TestCase):
    def test_sources_old_recipe_and_native_editability(self):
        report = audit(SAMPLE,expect=9,expect_pairs=1,expect_animated=0,require_tags=True)
        self.assertEqual(report["warnings"]+report["errors"],[])
        self.assertEqual(report["slides"],6)
        old = audit(ROOT/"demo/v05/motion.pptx")["groups"][0]["members"][1]["tags"]
        groups = report["groups"]
        sources = [g["members"][1]["tags"] for g in groups]
        self.assertEqual([s["LG_PRESET"] for s in sources],["LIQUID"]+["CRYSTAL","LIQUID"]*4)
        self.assertEqual(sources[1]["LG_MATERIAL_OPTIONS"],old["LG_MATERIAL_OPTIONS"])
        self.assertTrue(all(t["LG_MATERIAL_OPTIONS"]=="PRESET" for t in sources[2:]))
        with ZipFile(SAMPLE) as z:
            self.assertIsNone(z.testzip())
            for page in range(1,7):
                slide = ET.fromstring(z.read(f"ppt/slides/slide{page}.xml"))
                texts = [[t.text for t in g.findall("./{*}sp/{*}txBody/{*}p/{*}r/{*}t")]
                         for g in slide.findall("./{*}cSld/{*}spTree/{*}grpSp")]
                self.assertEqual(len(texts),1 if page in (1,6) else 2)
                if page==6:
                    self.assertEqual(texts,[["液态","玻璃"]])
                elif page>1:
                    self.assertEqual(texts[0],texts[1])
                    self.assertTrue(texts[0][0])

    def test_compare_all_nine_embedded_layers_against_the_engine(self):
        with ZipFile(SAMPLE) as z:
            for g in audit(SAMPLE)["groups"]:
                slide = ET.fromstring(z.read(g["part"]))
                pics = slide.findall("./{*}cSld/{*}spTree/{*}pic/{*}blipFill/{*}blip")
                key = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
                rels = ET.fromstring(z.read("ppt/slides/_rels/"+Path(g["part"]).name+".rels"))
                links = {r.get("Id"):r.get("Target").split("/")[-1] for r in rels}
                files = [links[b.get(key)] for b in pics]
                self.assertEqual(len(files),1 if g["slide"]==1 else 2)
                self.assertEqual(len(set(files)),1)
                bg = Image.open(BytesIO(z.read("ppt/media/"+files[0]))).convert("RGB")
                box = (270,238,740,244) if g["slide"]==1 else (88,117,464,206)
                tags = g["members"][1]["tags"]
                opts = {}
                settings = tags["LG_MATERIAL_OPTIONS"]
                if settings!="PRESET":
                    for item in settings.split(";"):
                        k,v = item.split("=")
                        opts[k.lower()] = v if v.startswith("#") else float(v)
                m = material(tags["LG_PRESET"].lower(),opts)
                fresh = np.asarray(Surface(bg,box,m).frame()).astype(int)
                packaged = np.asarray(Image.open(BytesIO(z.read(g["media"]))).convert("RGBA"))
                # Leave room for minor libjpeg and floating-point differences.
                delta = np.abs(packaged-fresh)
                self.assertLess(delta.mean(),.45)
                self.assertLessEqual(delta[...,3].max(),1)

    def test_pair_is_transparent_at_rest_and_has_no_stationary_flicker(self):
        pair, = audit(SAMPLE)["pairs"]
        with ZipFile(SAMPLE) as z, Image.open(BytesIO(z.read(pair["media"]))) as gif:
            self.assertEqual(gif.info["loop"],0)
            self.assertEqual(gif.size,(1008,180))
            self.assertEqual(gif.n_frames,19)
            durations,alpha,static = [],[],[]
            for f in ImageSequence.Iterator(gif):
                durations.append(f.info["duration"])
                pixels = f.convert("RGBA")
                alpha.append(pixels.getpixel((504,90))[3])
                static.append(pixels.crop((60,48,185,133)).tobytes())
            self.assertEqual(sum(durations),2000)
            self.assertEqual((alpha[0],max(alpha),alpha[-1]),(0,255,0))
            self.assertEqual(len(set(static)),1)


if __name__=="__main__":
    unittest.main()
