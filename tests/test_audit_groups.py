"""Minimal, synthetic OOXML parts. These tests do not run PowerPoint or WPS."""
import base64
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_groups import audit, main

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = f'xmlns:p="{P}" xmlns:r="{R}" xmlns:a="{A}"'
UID = "0123456789ABCDEF" * 2
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")


def fixture(file, *, mode="static", version="1", tags="full", identity=UID,
            names="office", reverse=False, detached=False, extra=False,
            target="7", trigger="9", media="ok", rename=False):
    """Create an OOXML-shaped ZIP, deliberately leaving out irrelevant theme/layout parts."""
    with ZipFile(file, "w") as z:
        z.writestr("ppt/presentation.xml",
                   f'<p:presentation {NS}><p:sldIdLst><p:sldId id="258" r:id="first"/>'
                   '</p:sldIdLst></p:presentation>')
        z.writestr("ppt/_rels/presentation.xml.rels",
                   f'<Relationships xmlns="{RELS}"><Relationship Id="first" Type="{R}/slide" '
                   'Target="slides/slide3.xml"/></Relationships>')
        relations = []

        def nv(kind, sid, name, role=""):
            props = ""
            if role and tags != "none" and not (tags == "partial" and role == "SOURCE"):
                rid = f"tag{sid}"
                props = f'<p:custDataLst><p:tags r:id="{rid}"/></p:custDataLst>'
                entries = {"LG_ROLE": role, "LG_INSTANCE": identity if role == "SOURCE" else UID,
                           "LG_VERSION": version}
                if role == "SOURCE":
                    entries.update(LG_MODE=mode.upper(), LG_PRESET="CRYSTAL",
                                   LG_ORIGINAL_FILL_VISIBLE="-1", LG_ORIGINAL_LINE_VISIBLE="0")
                xml = "".join(f'<p:tag name="{k}" val="{v}"/>' for k, v in entries.items())
                if tags != "broken" or sid != 9:
                    z.writestr(f"ppt/tags/{rid}.xml", f'<p:tagLst {NS}>{xml}</p:tagLst>')
                relations.append(f'<Relationship Id="{rid}" Type="{R}/tags" Target="../tags/{rid}.xml"/>')
            return (f'<p:nv{kind}Pr><p:cNvPr id="{sid}" name="{name}"/>'
                    f'<p:cNv{kind}Pr/><p:nvPr>{props}</p:nvPr></p:nv{kind}Pr>')

        group_name, mat_name = (("Liquid Glass 7", "Glass Material 8") if names == "office"
                                else ("琉璃 · 01234567", "琉璃 · 材质 01234567"))
        if rename:
            group_name, mat_name = "Design", "Picture"
        moving = mode != "static"
        image = "glass.gif" if moving else "glass.png"
        if media != "missing":
            z.writestr("ppt/media/" + image, GIF if moving and media != "flattened" else PNG)
        ext = ' TargetMode="External"' if media == "external" else ""
        ref = ' r:link="linked"' if media == "linked" else ""
        relations.append(f'<Relationship Id="img" Type="{R}/image" Target="../media/{image}"{ext}/>')
        blip = f'<a:blip r:embed="img"{ref}/>'
        if moving:
            mat = f'<p:pic>{nv("Pic", 8, mat_name, "MATERIAL")}<p:blipFill>{blip}</p:blipFill></p:pic>'
        else:
            mat = (f'<p:sp>{nv("Sp", 8, mat_name, "MATERIAL")}<p:spPr>'
                   f'<a:blipFill>{blip}</a:blipFill></p:spPr></p:sp>')
        source = f'<p:sp>{nv("Sp", 9, "Original", "SOURCE")}<p:txBody/></p:sp>'
        children = source + mat if reverse else mat + source
        if extra:
            children += f'<p:sp>{nv("Sp", 10, "Added")}</p:sp>'
        glass = children if detached else (
            f'<p:grpSp>{nv("GrpSp", 7, group_name, "GROUP")}<p:grpSpPr/>{children}</p:grpSp>')
        design = (f'<p:grpSp>{nv("GrpSp", 30, "Design group")}'
                  f'<p:sp>{nv("Sp", 31, "Caption")}</p:sp></p:grpSp>')
        behavior = (f'<p:cBhvr><p:tgtEl><p:spTgt spid="{target}"/></p:tgtEl></p:cBhvr>'
                    if target else "")
        condition = f'<p:cond><p:tgtEl><p:spTgt spid="{trigger}"/></p:tgtEl></p:cond>'
        slide = (f'<p:sld {NS}><p:cSld><p:spTree>{glass}{design}</p:spTree></p:cSld>'
                 f'<p:timing>{behavior}{condition}</p:timing></p:sld>')
        z.writestr("ppt/slides/slide3.xml", slide)
        z.writestr("ppt/slides/_rels/slide3.xml.rels",
                   f'<Relationships xmlns="{RELS}">{"".join(relations)}</Relationships>')


class AuditTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "组合 验收.pptx"

    def test_still_and_gif_read_only(self):
        for mode in ("static", "fusion", "flow"):
            with self.subTest(mode=mode):
                fixture(self.path, mode=mode, rename=True)
                original = self.path.read_bytes()
                report = audit(self.path, expect=1, expect_animated=1, require_tags=True)
                self.assertFalse(report["errors"], report)
                self.assertFalse(report["warnings"])
                group = report["groups"][0]
                self.assertEqual(group["metadata"], "verified")
                self.assertEqual(group["members"][1]["tags"]["LG_MODE"], mode.upper())
                self.assertEqual(group["slide"], 1)
                self.assertEqual(group["part"], "ppt/slides/slide3.xml")
                self.assertTrue(group["media"].startswith("ppt/media/"))
                self.assertEqual(original, self.path.read_bytes())

    def test_tags_lost_both_hosts(self):
        for host in ("wps", "office"):
            fixture(self.path, names=host, tags="none")
            report = audit(self.path)
            self.assertFalse(report["errors"])
            self.assertIn("WPS", report["warnings"][0])
            self.assertEqual(report["groups"][0]["metadata"], "missing")
            self.assertTrue(audit(self.path, require_tags=True)["errors"])

    def test_roles_metadata_and_structure(self):
        for kwargs, fragment in (
            ({"reverse": True}, "顺序"), ({"extra": True}, "两个"),
            ({"version": "2"}, "未知"), ({"tags": "partial"}, "不完整"),
            ({"tags": "broken"}, "部件缺失"), ({"identity": "A"*32}, "标识"),
            ({"detached": True, "target": ""}, "脱离组合"),
        ):
            with self.subTest(kwargs=kwargs):
                fixture(self.path, **kwargs)
                self.assertIn(fragment, str(audit(self.path)["errors"]))

    def test_external_deleted_and_flattened(self):
        for media in ("linked", "external", "missing", "flattened"):
            with self.subTest(media=media):
                fixture(self.path, media=media, mode="fusion")
                self.assertTrue(audit(self.path)["errors"])

    def test_animation_and_counts(self):
        fixture(self.path, target="8")
        self.assertIn("组内成员", str(audit(self.path)["errors"]))
        fixture(self.path, trigger="57")
        self.assertIn("不存在", str(audit(self.path)["errors"]))
        fixture(self.path, target="", trigger="7")
        report = audit(self.path, expect=3, expect_animated=1)
        self.assertEqual(report["animated"], 0)  # trigger is not an animation target
        self.assertEqual(len(report["errors"]), 2)

    def test_cli_exit_and_json(self):
        fixture(self.path)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            self.assertEqual(main([str(self.path), "--json"]), 0)
        self.assertEqual(json.loads(log.getvalue())["count"], 1)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.path), "--expect", "2"]), 1)
            self.path.write_bytes(b"broken")
            self.assertEqual(main([str(self.path), "--json"]), 2)


if __name__ == "__main__":
    unittest.main()
