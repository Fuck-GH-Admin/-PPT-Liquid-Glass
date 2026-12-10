"""Use actual packaged samples as regression fixtures. No desktop host required."""
import io
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image, ImageSequence

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "tools"))
from audit_groups import audit
from motion_probe import cascade_timing,compare_timing,describe,EFFECTS

SAMPLE=ROOT/"demo/v05/motion.pptx"


class MotionDelivery(unittest.TestCase):
    def test_ribbon_names_match_on_both_hosts(self):
        def controls(path):
            root=ET.parse(ROOT/path)
            return {b.get('onAction'):b.get('label') for b in root.iter() if b.get('onAction')}
        controls_a=controls("office/customUI.xml")
        controls_b=controls("wps/ribbon.xml")
        captions=[label for label,_ in EFFECTS.values()]+["错峰浮入"]
        for cb in ("LGFade","LGZoom","LGShimmer","LGAscend","LGWipe","LGExpand","LGCascade",
                   "LGStudio","LGReadable","LGPair","LGLinkStyle","LGSyncStyle","LGUnlinkStyle"):
            self.assertEqual(controls_a[cb],controls_b[cb])
        self.assertTrue(set(captions) <= set(controls_a.values()) & set(controls_b.values()))

    def test_clicks_targets_and_explicit_delay_end_to_end(self):
        report=audit(SAMPLE,expect=10,expect_pairs=1,expect_animated=8,expect_linked=2,require_tags=True)
        self.assertEqual(report["warnings"]+report["errors"],[])
        self.assertEqual(report["slides"],6)
        self.assertEqual(list(report["styles"].values()),[2])
        self.assertEqual([g["slide"] for g in report["groups"]
                          if g["members"][1]["tags"].get("LG_STYLE_ID")],[1,1])
        effects=report["effects"]
        self.assertEqual([entry["slide"] for entry in effects],[3,3,4,4,5,5,6,6])
        self.assertEqual([entry['mso_effect'] for entry in effects],[39,39,10,48,22,50,39,59])
        self.assertEqual([entry["trigger"] for entry in effects],["clickEffect","withEffect"]+["clickEffect"]*6)
        self.assertEqual([entry["delay_ms"] for entry in effects],[0,120]+[0]*6)
        self.assertEqual([entry["longest_track_ms"] for entry in effects],[650]*8)
        with ZipFile(SAMPLE) as z:
            self.assertIsNone(z.testzip())
            for page in (3,4,5,6):
                here=next(g for g in report["groups"] if g["slide"]==page)
                root=ET.fromstring(z.read(here["part"]))
                tracks=root.find("./{*}timing")
                ordered=sorted(root.findall("./{*}cSld/{*}spTree/{*}grpSp"),
                    key=lambda g:int(g.find("./{*}grpSpPr/{*}xfrm/{*}off").get("x")))
                ids=[int(g.find("./{*}nvGrpSpPr/{*}cNvPr").get("id")) for g in ordered]
                self.assertEqual(len(ids),2)
                actual=[e["targets"] for e in effects if e["slide"]==page]
                self.assertEqual(actual,[[str(i)] for i in ids])
                timeline=(cascade_timing(ids) if page==3 else compare_timing(ids,page))
                self.assertEqual(describe(tracks),describe(ET.fromstring(timeline)))
                tn=[t.get("id") for t in tracks.findall(".//{*}cTn")]
                self.assertEqual(len(tn),len(set(tn)))
                if page==5:
                    self.assertIsNotNone(tracks.find('.//{*}animEffect[@filter="wipe(right)"]'))
                if page==6:
                    scale=tracks.find('.//{*}animScale')
                    self.assertEqual(scale.find('./{*}by').attrib,dict(x="104000",y="104000"))
                    self.assertEqual(scale.find('./{*}cBhvr/{*}cTn').get("autoRev"),"1")

    def test_paired_gif_and_stationary_native_text(self):
        report=audit(SAMPLE)
        pair,=report["pairs"]
        self.assertEqual(pair["slide"],2)
        with ZipFile(SAMPLE) as z:
            first=ET.fromstring(z.read(report['groups'][0]['part']))
            second=ET.fromstring(z.read(pair["part"]))
            def texts(root):
                for s in root.findall("./{*}cSld/{*}spTree/{*}grpSp/{*}sp"):
                    runs=s.findall(".//{*}t")
                    if runs:
                        pos=s.find("./{*}spPr/{*}xfrm/{*}off")
                        yield "".join(r.text or "" for r in runs),pos.attrib
            original=list(texts(first))
            self.assertEqual([s for s, pos in original],["液态","玻璃"])
            self.assertEqual(list(texts(second)),original)
            with Image.open(io.BytesIO(z.read(pair["media"]))) as gif:
                self.assertEqual(gif.info["loop"],0)
                center=[]
                elapsed=0
                for frame in ImageSequence.Iterator(gif):
                    elapsed+=frame.info["duration"]
                    center.append(frame.convert('RGBA').getpixel((frame.width//2,frame.height//2))[3])
                self.assertEqual(elapsed,2000)
                self.assertEqual((center[0],max(center),center[-1]),(0,255,0))

    def test_audit_rejects_lost_links_and_flattened_gif(self):
        report=audit(SAMPLE)
        pair,=report["pairs"]
        with tempfile.TemporaryDirectory() as temp, ZipFile(SAMPLE) as original:
            sample=Path(temp)/"copy.pptx"
            with ZipFile(sample,'w') as copy:
                for part in original.namelist():
                    data=original.read(part)
                    if part==pair["media"]:
                        data=original.read(report["groups"][0]["media"])
                    if part.startswith("ppt/tags/"):
                        data=data.replace(b"LG_STYLE_ID",b"LOST_STYLE_")
                    copy.writestr(part,data)
            problems=str(audit(sample,expect_linked=2)["errors"])
            self.assertIn("静态 PNG",problems)
            self.assertIn("已关联",problems)

    def test_timeline_uses_distinct_ids_and_bounded_delays(self):
        fixture=ET.fromstring(cascade_timing(list(range(12,28))))
        self.assertEqual([fx['delay_ms'] for fx in describe(fixture)],[120*i for i in range(10)]+[1200]*6)
        for invalid in [[2],[3,3],[False,1],["17",23],[0,1]]:
            with self.assertRaises(ValueError):cascade_timing(invalid)
        with self.assertRaises(ValueError):compare_timing([6,8],1)
        with self.assertRaises(ValueError):cascade_timing([7,9],0)


if __name__=="__main__":unittest.main()
