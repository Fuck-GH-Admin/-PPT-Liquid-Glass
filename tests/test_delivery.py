"""Validate the actual editable reference file and importable styles shipped in the repo."""
import io
import json
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image, ImageSequence

ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/"demo"/"v04"
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"tools")]
from audit_groups import audit
from studio import validate_library, tag
from materials import material


class Delivery(unittest.TestCase):
    def test_native_members_tags_and_embedded_layers(self):
        path=DEMO/"groups.pptx"
        report=audit(path,expect=2,expect_animated=0,require_tags=True)
        self.assertEqual(report["errors"]+report["warnings"],[])
        self.assertEqual(report["slides"],1)
        with ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            tree=ET.fromstring(z.read(report["groups"][0]["part"])).find(".//{*}spTree")
            groups=tree.findall("{*}grpSp")
            self.assertEqual(len(groups),2)
            for obj,group,mode in zip(report["groups"],groups,["static","fusion"]):
                info=obj["members"][1]["tags"]
                self.assertEqual(info["LG_MODE"].lower(),mode)
                props=dict(pair.split('=') for pair in info["LG_MATERIAL_OPTIONS"].lower().split(';'))
                material(info["LG_PRESET"].lower(),{k:v if k.startswith("color") else float(v)
                                                    for k,v in props.items()})
                plate,source=group[-2:]
                self.assertTrue(plate.tag.endswith("}sp" if mode=="static" else "}pic"))
                if mode=="static":
                    self.assertIsNotNone(plate.find("./{*}spPr/{*}blipFill/{*}blip"))
                self.assertTrue(source.find("./{*}nvSpPr/{*}cNvSpPr").get('txBox') in ('1','true'))
                self.assertTrue(''.join(t.text or '' for t in source.findall(".//{*}t")).strip())
                for key in ["off","ext"]:
                    def coords(node):
                        return node.find('./{*}spPr/{*}xfrm/{*}'+key).attrib
                    self.assertEqual(coords(plate),coords(source))
                with Image.open(io.BytesIO(z.read(obj["media"]))) as image:
                    self.assertEqual(image.format,"PNG" if mode=="static" else "GIF")
                    self.assertEqual(image.convert('RGBA').getpixel((0,0))[3],0)
                    if mode=="fusion":
                        self.assertEqual(image.info["loop"],0)
                        elapsed=0
                        mid=[]
                        for f in ImageSequence.Iterator(image):
                            elapsed+=f.info["duration"]
                            mid.append(f.convert("RGBA").getpixel((f.width//2,f.height//2))[3])
                        self.assertEqual(elapsed,2000)
                        self.assertEqual(set(mid),{0,255})

    def test_shared_styles_import(self):
        styles=validate_library(json.loads((DEMO/'styles.json').read_text(encoding='utf-8')))['styles']
        self.assertEqual(len(styles),4)
        self.assertEqual([row.get('mode','static') for row in styles],['static']*3+['fusion'])
        for row in styles:
            self.assertLessEqual(len(tag(row['options'])),240)
            self.assertEqual(row['options'].get('readable',0),2 if row is styles[2] else 0)


if __name__=='__main__':unittest.main()
