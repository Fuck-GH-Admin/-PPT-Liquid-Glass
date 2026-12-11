"""PowerPoint adapter contracts plus actual subprocesses for its renderer calls.

No Office emulation here. LGGroupSmoke in LiquidGlass.bas is the Windows test.
"""
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
from materials import PRESETS, RANGES  # noqa: E402

VBA = (ROOT / "office" / "LiquidGlass.bas").read_text(encoding="ascii")


def procedure(name):
    match = re.search(
        rf"^(?:Public|Private) (Function|Sub) {name}\(.*?^End \1$",
        VBA, flags=re.M | re.S,
    )
    if not match:
        raise AssertionError(f"Missing VBA procedure {name}")
    return match.group()


class AdapterContract(unittest.TestCase):
    def test_ribbon_materials_match_python(self):
        ribbon = ET.parse(ROOT / "office" / "customUI.xml")
        names = [control.get("tag") for control in ribbon.iter()
                 if control.get("onAction") in ("LGLiquid", "LGCrystal", "LGQuickPreset")]
        self.assertCountEqual(names, PRESETS)
        accepted = re.search(r'"\|([a-z|]+)\|"', procedure("IsMaterial")).group(1)
        self.assertCountEqual(accepted.split("|"), names)

    def test_liquid_default_and_existing_materials(self):
        self.assertIn('Private Const DEFAULT_OPTICAL As String = "liquid"', VBA)
        self.assertIn('ApplyGlass DEFAULT_OPTICAL, "static"', procedure("LGLiquid"))
        self.assertIn('ApplyGlass "crystal", "static"', procedure("LGCrystal"))
        self.assertIn('ApplyGlass "clear", "flow"', procedure("LGFlow"))
        self.assertIn('If Not IsMaterial(p) Then p = DEFAULT_OPTICAL', procedure("LGMaterial"))
        self.assertRegex(procedure("LGReadable"), r'If IsMaterial\(p\) Then\s+options = [^\n]+\s+Else\s+p = DEFAULT_OPTICAL')
        self.assertRegex(procedure("RenderOne"), r'If studio Or kind = "fusion" Then\s+If Not IsMaterial\(material\) Then\s+material = DEFAULT_OPTICAL')
        self.assertIn('If LCase$(sh.Tags.Item(PRESETKEY)) <> DEFAULT_OPTICAL', procedure("LGGroupProbe"))

    def test_material_ranges_match_python(self):
        validator = procedure("MaterialArgs")
        ranges = {}
        for keys, low, high in re.findall(
                r'Case (["a-z, ]+)(?::|\s+) *lo = ([\d.]+): hi = ([\d.]+)', validator):
            for key in re.findall(r'"([a-z]+)"', keys):
                ranges[key] = float(low), float(high)
        self.assertEqual(ranges, RANGES)
        self.assertIn("If Len(valstr) <> 1", validator)

    def test_group_update_and_animation_contracts(self):
        self.assertIn(".Group", procedure("JoinPair"))
        self.assertIn("plate.Fill.UserPicture", procedure("ReplaceStill"))
        self.assertNotRegex(procedure("ReplaceStill"), r"(?i)\.(?:Ungroup|Delete)\b")
        commit = procedure("CommitGlass")
        self.assertLess(commit.index("CheckRegroup"), commit.index("SplitPair"))
        self.assertLess(commit.index("InspectPair"), commit.index("oldPlate.Delete"))
        animate = procedure("AnimateGroup")
        self.assertEqual(animate.count(".AddEffect("), 1)
        self.assertIn("Shape:=frame", animate)
        self.assertIn("s.TimeLine.InteractiveSequences", procedure("CheckRegroup"))
        self.assertIn("fx.Timing.TriggerShape", procedure("CheckSequence"))
        self.assertIn("frame.Type <> msoGroup", procedure("InspectPair"))
        self.assertIn("GroupItems.Count <> 2", procedure("InspectPair"))
        self.assertIn("For i = 1 To s.Shapes.Count", procedure("PageTargets"))
        self.assertIn("s.Duplicate", procedure("RenderOne"))
        self.assertIn("maskPlate.Visible = msoFalse", procedure("RenderOne"))
        self.assertIn('path & ".txt"', procedure("ReadStudioResult"))

    def test_rotation_only_in_temporary_export(self):
        render = procedure("RenderOne")
        self.assertIn("If flow Then EnsureFlat frame", render)
        self.assertIn("CheckPageBounds frame, sw, shgt", render)
        self.assertNotRegex(render, r"(?:frame|sh)\.Rotation\s*=")
        self.assertLess(render.index("clone.Export bg"), render.index("clone.Shapes(1).Rotation = 0"))
        self.assertLess(render.index("clone.Shapes(1).Rotation = 0"), render.index("clone.Export maskPath"))
        self.assertIn('" --rotation " & Trim$(Str$(Clockwise(frame)))', render)
        self.assertIn("If frame.Type <> msoGroup Then", procedure("CheckGeometry"))
        self.assertIn("EnsureFlat frame", procedure("CheckGeometry"))
        self.assertIn("EnsureFlat frame", procedure("RemoveComponent"))
        self.assertIn("Abs(Sin(angle))", procedure("CheckPageBounds"))

    def test_style_scope_and_recovery(self):
        self.assertIn('STYLEKEY As String = "LG_STYLE_ID"', VBA)
        self.assertIn("STYLEKEY", procedure("Metadata"))
        self.assertIn("WriteTag source, STYLEKEY, linkedID", procedure("MarkSource"))
        self.assertIn("copiedDoc Is ActivePresentation", procedure("LGPasteStyle"))
        self.assertNotIn("copiedStyleID", procedure("RefreshSlides"))
        links, sync = procedure("SetStyleLinks"), procedure("SyncLinked")
        self.assertIn("chosen = NewInstance()", links)
        self.assertLess(links.index("chosen <> id"), links.index("WriteTag members(i)"))
        self.assertIn("For i = affected To 1 Step -1", links)
        self.assertIn("Set deck = ActivePresentation", sync)
        self.assertIn("For Each page In deck.Slides", sync)
        self.assertIn("If IsLinkedStill(frame, id) Then", sync)
        self.assertLess(sync.index("WithLocalBacking"), sync.index("RenderOne("))
        self.assertIn('If Trim$(pair(0)) <> "readable"', procedure("WithLocalBacking"))
        self.assertIn("SyncLinked(s, frame)", procedure("ProbeLinkedPair"))

    def test_pair_uses_two_disposable_slides(self):
        pair, source = procedure("CreatePairPage"), procedure("PairSource")
        self.assertIn("targets.Count <> 2", procedure("LGPair"))
        self.assertIn("CheckRegroup", source)
        self.assertIn("msoTextBox", source)
        self.assertIn("TopIndex(origin, upper) <> z + 1", pair)
        self.assertEqual(pair.count("origin.Duplicate"), 2)
        self.assertIn("For i = tmpSlide.Shapes.Count To z Step -1", pair)
        self.assertLess(pair.index("tmpSlide.Delete"), pair.index("shell.Run"))
        self.assertLess(pair.index("shell.Run"), pair.rindex("origin.Duplicate"))
        self.assertLess(pair.rindex("origin.Duplicate"), pair.index("ExtractText"))
        self.assertNotIn("origin.Shapes(", pair)
        self.assertIn("RestoreTags source, oldTags, True", procedure("ExtractText"))
        self.assertIn('result.Name = "LIULI Pair ', pair)
        self.assertIn("Array(z, z + 1, z + 2)).Group", pair)
        self.assertIn("Set CreatePairPage = tmpSlide", pair)
        self.assertIn("tmpSlide.Delete", pair[pair.index("CleanUp:"):])
        self.assertIn("CreatePairPage(sample, lowCard, highCard)", procedure("ProbeLinkedPair"))

    def test_native_effect_mapping_and_recovery(self):
        # MsoAnimEffect names from the PowerPoint type library. Keep the
        # original three callback IDs even when their visible labels evolve.
        names = {
            "LGFade": ("淡入", "Fade"),
            "LGZoom": ("柔焦缩放", "FadedZoom"),
            "LGShimmer": ("轻呼吸", "GrowShrink"),
            "LGAscend": ("水滴浮入", "Ascend"),
            "LGWipe": ("横向流展", "Wipe"),
            "LGExpand": ("凝结展开", "Expand"),
            "LGCascade": ("错峰浮入", "Ascend"),
        }
        ribbon = ET.parse(ROOT / "office" / "customUI.xml")
        buttons = {e.get("onAction"): e for e in ribbon.iter() if e.get("onAction")}
        for callback, (label, kind) in names.items():
            with self.subTest(callback=callback):
                self.assertEqual(buttons[callback].get("label"), label)
                self.assertIn("AddNativeEffect msoAnimEffect" + kind, procedure(callback))
        self.assertIn("msoAnimEffectAscend, True", procedure("LGCascade"))
        self.assertIn("Resolve s, frame", procedure("OrderedFrames"))
        self.assertIn("targets.Count < 2", procedure("OrderedFrames"))
        sort = procedure("ComesFirst")
        self.assertLess(sort.index("a.Left"), sort.index("a.Top"))
        self.assertLess(sort.index("a.Top"), sort.index("a.ZOrderPosition"))
        animate, verify = procedure("AnimateGroup"), procedure("VerifyEffect")
        self.assertLess(animate.index("OrderedFrames"), animate.index(".AddEffect("))
        self.assertLess(animate.index("added.Add fx"), animate.index("fx.Index <>"))
        self.assertIn("msoAnimTriggerWithPrevious", animate)
        self.assertIn("MinOf(1.2, 0.12 * (i - 1))", animate)
        self.assertIn("For i = added.Count To 1 Step -1", animate)
        self.assertIn("added(i).Delete", animate)
        self.assertNotIn("seq(i).Delete", animate)
        self.assertIn("RemoveUnreturnedEffect seq, existing", animate)
        self.assertIn("prior Is seq(i)", procedure("RemoveUnreturnedEffect"))
        self.assertNotIn("InteractiveSequences", animate)
        for check in ("fx.Shape.Id <> frame.Id", "fx.EffectType <> kind", "fx.Timing.Duration",
                      "fx.Timing.TriggerDelayTime", "fx.Timing.TriggerType", "msoAnimDirectionRight",
                      "AutoReverse <> msoTrue", "Breathe fx, False"):
            self.assertIn(check, verify)
        breathe = procedure("Breathe")
        for check in ("msoAnimTypeScale", "If Not found Then Reject", ".FromX = 100", ".ToX = 104",
                      ".FromY = 100", ".ToY = 104", "Abs(.ToY - 104)"):
            self.assertIn(check, breathe)
        self.assertIn("ProbeNative s, frame, second, bg", procedure("LGGroupProbe"))

    def test_pair_only_identified_for_animation(self):
        pair = procedure("PairAnimationTarget")
        for guard in ('"LIULI Pair"', 'suffix Like "*[!0-9]*"', "frame.Child = msoTrue",
                      "frame.GroupItems.Count <> 3", "HasGlassData(frame)", "HasGlassData(member)",
                      "GroupItems(1).Type <> msoPicture", "GroupItems(2).Type <> msoTextBox",
                      "GroupItems(3).Type <> msoTextBox"):
            self.assertIn(guard, pair)
        self.assertIn("PairAnimationTarget(s, frame)", procedure("OrderedFrames"))
        self.assertNotIn("PairAnimationTarget", procedure("Resolve"))
        self.assertNotIn("PairAnimationTarget", procedure("PageTargets"))
        self.assertIn("AnimateOne derived, pair", procedure("ProbeLinkedPair"))

    def test_native_gallery_has_own_unsaved_deck(self):
        ribbon = ET.parse(ROOT / "office" / "customUI.xml")
        gallery = next(e for e in ribbon.iter() if e.get("onAction") == "LGAnimationGallery")
        labels = gallery.get("tag").split("|")
        self.assertEqual(len(labels), 15)
        self.assertEqual(labels[5:11], ["淡入", "柔焦缩放", "水滴浮入", "横向流展", "凝结展开", "轻呼吸"])
        callback, build = procedure("LGAnimationGallery"), procedure("BuildGallerySlide")
        self.assertEqual(labels[11:14], ["液态玻璃", "翡翠", "琥珀"])
        self.assertIn('presets = Array(DEFAULT_OPTICAL, "jade", "amber")', build)
        self.assertIn("Set doc = Presentations.Add(msoTrue)", callback)
        self.assertIn("For i = 1 To 3", callback)
        self.assertIn("doc.Windows(1).View.GotoSlide 1", callback)
        self.assertNotIn("ActivePresentation", callback)
        self.assertNotIn(".SaveAs", callback)
        self.assertIn("Set card = RenderOne(s, item", build)
        self.assertIn("GalleryMotion s, cards, msoAnimEffectAscend, True", build)
        self.assertIn("AnimateGroup s, cards, kind, cascade", procedure("GalleryMotion"))

    def test_windows_module_layout(self):
        # Imported via VBComponents.Import, including on non-English Windows.
        self.assertTrue(VBA.isascii())
        self.assertLess(max(map(len, VBA.splitlines())), 1024)
        names = re.findall(r"^(?:Public|Private) (?:Sub|Function) (\w+)\(", VBA, re.M)
        self.assertEqual(len(set(n.lower() for n in names)), len(names))
        for name in names:
            procedure(name)


class RendererProcessTest(unittest.TestCase):
    def test_paired_text_box_protocol(self):
        pair = procedure("CreatePairPage")
        self.assertIn(r"\src\pair.py", pair)
        self.assertIn('PairArguments(a) & " --second " & PairArguments(b)', pair)
        with tempfile.TemporaryDirectory(prefix="Pair CLI ") as tmp:
            bg, out = Path(tmp) / "slide.png", Path(tmp) / "pair.gif"
            Image.new("RGB", (240, 144), "#427DA8").save(bg)
            subprocess.run([sys.executable, str(SRC / "pair.py"), str(bg), str(out),
                            "24", "34", "78", "40", "--second", "116", "34", "78", "40",
                            "--preset", "jade", "--profile", "0.2", "--period", "2"],
                           check=True, timeout=30)
            with Image.open(out) as image:
                self.assertEqual(image.size, (170, 40))
                self.assertEqual(image.info["loop"], 0)
                duration, opacity = 0, set()
                for i in range(image.n_frames):
                    image.seek(i)
                    duration += image.info["duration"]
                    rgba = image.convert("RGBA")
                    self.assertEqual(rgba.getpixel((39, 20))[3], 255)
                    self.assertEqual(rgba.getpixel((131, 20))[3], 255)
                    opacity.add(rgba.getpixel((85, 20))[3])
                self.assertEqual(duration, 2000)
                self.assertEqual(opacity, {0, 255})

    def test_windows_cli_protocol(self):
        with tempfile.TemporaryDirectory(prefix="Glass CLI ") as tmp:
            tmp = Path(tmp)
            bg, mask = tmp / "background.png", tmp / "mask.png"
            image = Image.new("RGB", (224, 120), "#427DA8")
            draw = ImageDraw.Draw(image)
            draw.polygon([(0, 0), (180, 120), (206, 52)], fill="#FEC968")
            image.save(bg)
            image = Image.new("RGB", image.size, "black")
            ImageDraw.Draw(image).ellipse((32, 20, 191, 99), fill="white")
            image.save(mask)
            optical = ["--preset", "jade", "--mask", str(mask), "--color", "#aaccdf",
                       "--localbevel", "0.2", "--smooth", "0.5", "--profile", "0.9",
                       "--light", "245", "--rimpx", "12", "--readable", "1"]
            classic = ["--preset", "clear", "--strength", "1"]
            liquid = ["--preset", "liquid", "--mask", str(mask)]
            motion = ["--frames", "12", "--fps", "12"]
            for script, ext, options in [
                ("materials.py", "png", liquid + ["--rotation", "12"]),
                ("animation.py", "gif", liquid + motion),
                ("materials.py", "png", optical),
                ("glass.py", "png", classic),
                ("materials.py", "png", optical + ["--rotation", "12"]),
                ("glass.py", "png", classic + ["--rotation", "348"]),
                ("animation.py", "gif", optical + motion),
                ("glass.py", "gif", classic + motion),
            ]:
                with self.subTest(script=script, ext=ext, preset=options[1]):
                    self.assertIn("\\src\\" + script, procedure("RenderOne"))
                    output = tmp / (script + " output." + ext)
                    subprocess.run(
                        [sys.executable, str(SRC / script), str(bg), str(output),
                         "32", "20", "160", "80", *options],
                        check=True, timeout=30,
                    )
                    with Image.open(output) as render:
                        self.assertEqual(render.size, (160, 80))
                        self.assertEqual(render.format, ext.upper())
                        if ext == "gif":
                            self.assertEqual(render.info["loop"], 0)
                            self.assertGreater(render.n_frames, 1)
                        elif script == "materials.py":
                            self.assertEqual(render.getpixel((0, 0))[3], 0)
                            self.assertEqual(render.getpixel((80, 40))[3], 255)


if __name__ == "__main__":
    unittest.main()
