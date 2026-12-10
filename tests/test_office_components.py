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
                 if control.get("onAction") == "LGQuickPreset"]
        self.assertCountEqual(names, PRESETS)
        accepted = re.search(r'"\|([a-z|]+)\|"', procedure("IsMaterial")).group(1)
        self.assertCountEqual(accepted.split("|"), names)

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

    def test_windows_module_layout(self):
        # Imported via VBComponents.Import, including on non-English Windows.
        self.assertTrue(VBA.isascii())
        self.assertLess(max(map(len, VBA.splitlines())), 1024)
        names = re.findall(r"^(?:Public|Private) (?:Sub|Function) (\w+)\(", VBA, re.M)
        self.assertEqual(len(set(n.lower() for n in names)), len(names))
        for name in names:
            procedure(name)


class RendererProcessTest(unittest.TestCase):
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
            motion = ["--frames", "12", "--fps", "12"]
            for script, ext, options in [
                ("materials.py", "png", optical),
                ("glass.py", "png", classic),
                ("animation.py", "gif", optical + motion),
                ("glass.py", "gif", classic + motion),
            ]:
                with self.subTest(script=script, ext=ext):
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
