import sys,re,tempfile,unittest,zipfile,xml.etree.ElementTree as E
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"office"))
from build_ribbon import pack,PART,REL,TYPE
class PackageTest(unittest.TestCase):
    def test_callback_bindings(self):
        xml=E.parse(ROOT/"office/customUI.xml")
        source=(ROOT/"office/LiquidGlass.bas").read_text()
        callbacks=[e.get("onAction") for e in xml.iter() if e.get("onAction")]
        expected = {
            "LGClear", "LGFrost", "LGBlue", "LGFlow", "LGLiquid", "LGCrystal", "LGMaterial",
            "LGRefresh", "LGRemove", "LGSettings", "LGFade", "LGZoom", "LGShimmer",
            "LGQuickPreset", "LGStudio", "LGFusion", "LGReadable", "LGCopyStyle",
            "LGPasteStyle", "LGRefreshPage", "LGRefreshAll", "LGStylePage",
            "LGLinkStyle", "LGSyncStyle", "LGUnlinkStyle", "LGPair",
            "LGAscend", "LGWipe", "LGExpand", "LGCascade", "LGAnimationGallery",
        }
        ids = [e.get("id") for e in xml.iter() if e.get("id")]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(set(callbacks), expected)
        for c in callbacks:self.assertRegex(source,rf"Public Sub {c}\(control As IRibbonControl\)")

    def test_material_controls_on_both_hosts(self):
        presets = "crystal thin thick diamond amber jade amethyst aquamarine rose aurora smoke satin".split()
        for path in ("office/customUI.xml", "wps/ribbon.xml"):
            with self.subTest(path=path):
                group = E.parse(ROOT / path).find(".//{*}group[@id='lgMaterials']")
                self.assertEqual([button.get("onAction") for button in group[:2]], ["LGLiquid", "LGStudio"])
                self.assertEqual(group[0].get("label"), "液态玻璃")
                menu = group.find("{*}menu")
                self.assertEqual(menu[0].get("onAction"), "LGCrystal")
                self.assertEqual(menu[0].get("label"), "水晶玻璃")
                if path.startswith("office/"):
                    self.assertEqual([item.get("tag") for item in menu], presets)
                else:
                    self.assertEqual([item.get("onAction") for item in menu[1:]],
                                     ["LGQuick" + preset.capitalize() for preset in presets[1:]])

    def test_ribbon_zip(self):
        with tempfile.TemporaryDirectory() as d:
            a,b,c=[Path(d)/f"{x}.ppam" for x in "abc"]
            with zipfile.ZipFile(a,"w") as z:
                z.writestr("ppt/vbaProject.bin",b"fixture")
                z.writestr("ppt/presentation.xml",b"<dummy/>")
                z.writestr("_rels/.rels",f'<Relationships xmlns="{REL}"/>')
                z.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/ppt/presentation.xml" ContentType="application/vnd.ms-powerpoint.addin.macroEnabled.main+xml"/></Types>')
            pack(a,b,ROOT/"office/customUI.xml");pack(b,c,ROOT/"office/customUI.xml")
            with zipfile.ZipFile(c) as z:
                self.assertIsNone(z.testzip());self.assertEqual(z.read("ppt/vbaProject.bin"),b"fixture")
                self.assertEqual(z.namelist().count(PART),1)
                self.assertEqual(sum(e.get("Type")==TYPE for e in E.fromstring(z.read("_rels/.rels"))),1)
if __name__=="__main__":unittest.main()
