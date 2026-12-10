"""Read-only inspection of Liquid Glass groups in saved PPTX files. Stdlib only."""
import argparse
import json
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from urllib.parse import unquote, urlsplit
from zipfile import BadZipFile, ZipFile

if __package__:
    from .motion_probe import describe
else:
    from motion_probe import describe

SHAPES = {"sp", "pic", "grpSp", "graphicFrame", "cxnSp", "contentPart"}
GROUP_NAME = re.compile(r"^(?:Liquid Glass \d+|琉璃\s*·\s*[0-9a-f]{8})", re.I)
MATERIAL_NAME = re.compile(r"^(?:Glass Material \d+|琉璃\s*·\s*材质\s*[0-9a-f]{8})", re.I)
PAIR_NAME = re.compile(r"^LIULI Pair(?: [0-9]+)?$", re.I)
IDENT = {"LG_ROLE", "LG_INSTANCE", "LG_VERSION"}


def local(name):
    return name.rsplit("}", 1)[-1]


def attr(node, key):
    return next((v for k, v in node.attrib.items() if local(k) == key and "}" in k), "")


def relations(archive, part):
    directory, base = posixpath.split(part)
    path = posixpath.join(directory, "_rels", base + ".rels")
    if path not in archive.NameToInfo:
        return {}
    result = {}
    for rel in ET.fromstring(archive.read(path)):
        key = rel.get("Id", "")
        if key in result:
            raise ValueError(f"{path} 中关系 ID 重复 {key}")
        result[key] = rel
    return result


def internal(archive, part, rels, rid, kind):
    """Resolve an existing package member. Never follow external targets."""
    rel = rels.get(rid)
    if not rid or rel is None or not rel.get("Type", "").endswith("/" + kind):
        raise ValueError(f"{kind} 关系无效 {rid!r}")
    target = rel.get("Target", "")
    parsed = urlsplit(target)
    if rel.get("TargetMode", "Internal").lower() != "internal" or parsed.scheme or parsed.netloc:
        raise ValueError(f"{kind} 关系使用外部链接 {rid}")
    path = posixpath.normpath(posixpath.join(posixpath.dirname(part), unquote(parsed.path))).lstrip("/")
    if path not in archive.NameToInfo:
        raise ValueError(f"{kind} 目标部件缺失 {path}")
    return path


def slides(archive):
    """Prefer actual presentation order. Also support extracted slide fixtures."""
    part = "ppt/presentation.xml"
    if part in archive.NameToInfo:
        rels = relations(archive, part)
        root = ET.fromstring(archive.read(part))
        return [internal(archive, part, rels, attr(el, "id"), "slide")
                for el in root.findall("./{*}sldIdLst/{*}sldId")]
    numbered = [(int(m[1]), name) for name in archive.namelist()
                if (m := re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name))]
    return [name for _, name in sorted(numbered)]


def tags_for(archive, part, rels, nv):
    data = {}
    # Search the current shape's own non-visual properties, never its children.
    for ref in nv.findall(".//{*}tags"):
        path = internal(archive, part, rels, attr(ref, "id"), "tags")
        tags = ET.fromstring(archive.read(path))
        if local(tags.tag) != "tagLst":
            raise ValueError(f"标签部件根节点错误 {path}")
        for tag in tags.findall("./{*}tag"):
            name = tag.get("name", "").upper()
            if name.startswith("LG_"):
                if name in data:
                    raise ValueError(f"标签重复 {name}")
                data[name] = tag.get("val", "")
    return data


def check_image(archive, part, rels, node, source_tags):
    # Ignore unrelated linked images elsewhere on the slide.
    path = "./{*}blipFill/{*}blip" if local(node.tag) == "pic" else "./{*}spPr/{*}blipFill/{*}blip"
    blips = node.findall(path)
    if len(blips) != 1 or local(node.tag) not in {"pic", "sp"}:
        raise ValueError("材质层缺少唯一的图片填充或内嵌图片")
    if attr(blips[0], "link"):
        raise ValueError("材质层含外部图片链接")
    member = internal(archive, part, rels, attr(blips[0], "embed"), "image")
    with archive.open(member) as stream:
        header = stream.read(8)
        while stream.read(65536):  # Force ZIP CRC verification without decoding the image.
            pass
    mode = source_tags.get("LG_MODE", "").lower()
    if header == b"\x89PNG\r\n\x1a\n":
        if mode in {"flow", "fusion", "pair"}:
            raise ValueError("动图材质被保存成静态 PNG")
    elif header[:6] in {b"GIF87a", b"GIF89a"}:
        if local(node.tag) != "pic" or mode == "static":
            raise ValueError("GIF 应嵌入为动图图片层")
    else:
        raise ValueError(f"材质资源不是预期的 PNG 或 GIF {member}")
    return member


def check_tags(items, fail, warn, require_tags):
    if not any(IDENT.intersection(item["tags"]) for item in items):
        (fail if require_tags else warn)("未发现组件身份标签，WPS 另存可能丢失标签。仅可检查结构，无法确认可编辑性")
        return "missing"
    if any(not IDENT.issubset(item["tags"]) for item in items):
        fail("组件身份标签不完整")
        return "partial"
    versions = {item["tags"]["LG_VERSION"] for item in items}
    if versions != {"1"}:
        fail("未知或混合的组件版本 " + ", ".join(sorted(versions)))
        return "unknown"
    roles = [item["tags"]["LG_ROLE"].upper() for item in items]
    if roles != ["GROUP", "MATERIAL", "SOURCE"]:
        fail("组成员顺序或角色错误，应为底层 MATERIAL、上层 SOURCE")
        return "invalid"
    ids = {item["tags"]["LG_INSTANCE"] for item in items}
    if len(ids) != 1 or not re.fullmatch("[0-9A-F]{32}", next(iter(ids))):
        fail("组件标识格式错误或组成员标识不一致")
        return "invalid"
    source = items[2]["tags"]
    if source.get("LG_STYLE_ID") and not re.fullmatch("[0-9A-Fa-f]{32}",source["LG_STYLE_ID"]):
        fail("样式关联标识无效")
    if any(i["tags"].get("LG_STYLE_ID") for i in items[:2]):
        fail("样式关联标识应保存在源对象")
    if (source.get("LG_MODE", "").lower() not in {"static", "flow", "fusion"}
            or not source.get("LG_PRESET")
            or any(source.get(key) not in {"0", "-1"}
                   for key in ("LG_ORIGINAL_FILL_VISIBLE", "LG_ORIGINAL_LINE_VISIBLE"))):
        fail("源形状的材质模式、预设或恢复信息缺失或无效")
        return "invalid"
    return "verified"


def inspect_slide(archive, part, index, report, require_tags):
    root = ET.fromstring(archive.read(part))
    rels = relations(archive, part)
    tree = root.find("./{*}cSld/{*}spTree")
    if tree is None:
        raise ValueError(f"{part} 缺少形状树")
    objects = {}
    ids = set()

    def error(message):
        report["errors"].append(f"第 {index} 页 {message}")

    for node in tree.iter():
        if local(node.tag) not in SHAPES:
            continue
        nv = next((e for e in node if local(e.tag).startswith("nv")), None)
        geometry = nv.find("./{*}cNvPr") if nv is not None else None
        if geometry is None:
            continue
        sid = geometry.get("id", "")
        if not sid or sid in ids:
            error(f"形状 ID 为空或重复 {sid}")
        ids.add(sid)
        try:
            tags = tags_for(archive, part, rels, nv)
        except (ValueError, ET.ParseError) as exc:
            error(f"形状 {sid} 标签读取失败，{exc}")
            tags = {}
        objects[node] = {"id": sid, "name": geometry.get("name", ""), "tags": tags}

    targets = set()
    timing = root.find("./{*}timing")
    if timing is not None:
        triggers = set(timing.findall(".//{*}cond//{*}spTgt"))
        for target in timing.iter():
            if local(target.tag) == "spTgt" and target not in triggers:
                targets.add(target.get("spid", ""))
            if "spid" in target.attrib and target.get("spid") not in ids:
                error(f"动画或触发器引用不存在的形状 {target.get('spid')}")

    effects = describe(timing)
    report["effects"].extend(dict(e,slide=index) for e in effects)
    assigned = set()
    for group, frame in objects.items():
        if local(group.tag) != "grpSp":
            continue
        children = [item for item in group if local(item.tag) in SHAPES]
        members = [objects[item] for item in children if item in objects]
        if PAIR_NAME.fullmatch(frame["name"]) and not IDENT.intersection(frame["tags"]):
            assigned.add(group)
            assigned.update(children)
            pair = dict(frame, slide=index, part=part, members=members,
                        animated=frame["id"] in targets, media=None)
            report["pairs"].append(pair)
            label = f"双卡组 {frame['id']} "
            if [local(x.tag) for x in children] != ["pic","sp","sp"] or len(members) != 3:
                error(label + "需要底部 GIF 和上方两个文本框")
                continue
            if any(i["tags"] for i in [frame, *members]):
                error(label + "仍有原组件标签")
            if any(i["id"] in targets for i in members):
                error(label + "动画不应单独绑定文字或图片")
            for obj in children[1:]:
                meta = obj.find("./{*}nvSpPr/{*}cNvSpPr")
                if (meta is None or meta.get("txBox") not in {"1","true"}
                        or obj.find("./{*}txBody") is None):
                    error(label + "文字层没有保留为原生文本框")
            try:
                pair["media"] = check_image(archive,part,rels,children[0],{"LG_MODE":"PAIR"})
            except ValueError as exc:
                error(label + str(exc))
            continue
        # Do not mistake an enclosing design group or an arbitrary photo caption
        # for a glass group. A host name is a fallback when tags are lost.
        if not (IDENT.intersection(frame["tags"]) or GROUP_NAME.match(frame["name"])
                or any(item["tags"].get("LG_ROLE", "").upper() in {"MATERIAL", "SOURCE"}
                       or MATERIAL_NAME.match(item["name"]) for item in members)):
            continue
        assigned.add(group)
        assigned.update(children)
        prefix = f"第 {index} 页，组 {frame['id']} "
        def fail(message):
            report["errors"].append(prefix + message)

        def warn(message):
            report["warnings"].append(prefix + message)

        record = dict(frame, slide=index, part=part, members=members, animated=frame["id"] in targets,
                      media=None, metadata="invalid")
        report["groups"].append(record)
        if group not in tree:
            warn("位于外层设计组内，插件可能拒绝刷新")
        if any(item["id"] in targets for item in members):
            fail("动画直接作用于组内成员，请确认整组动画")
        if len(children) != 2 or len(members) != 2:
            fail("需要两个具备形状 ID 的成员")
            continue
        record["metadata"] = check_tags([frame, *members], fail, warn, require_tags)
        if local(children[1].tag) != "sp":
            fail("最上层不是原生形状或文本框")
        try:
            record["media"] = check_image(archive, part, rels, children[0], members[1]["tags"])
        except ValueError as exc:
            fail(str(exc))

    for node, item in objects.items():
        if node not in assigned:
            if IDENT.intersection(item["tags"]) or MATERIAL_NAME.match(item["name"]):
                error(f"形状 {item['id']} 是脱离组合的玻璃层")
            elif item["tags"].get("LG_MODE"):
                report["warnings"].append(f"第 {index} 页，形状 {item['id']} 可能是未迁移的旧版组件")


def audit(path, *, expect=None, expect_animated=None, require_tags=False, expect_pairs=None, expect_linked=None):
    report = {"slides": 0, "groups": [], "pairs": [], "effects": [], "errors": [], "warnings": []}
    with ZipFile(path) as archive:
        parts = slides(archive)
        report["slides"] = len(parts)
        if not parts:
            report["errors"].append("没有可检查的幻灯片")
        for number, part in enumerate(parts, 1):
            inspect_slide(archive, part, number, report, require_tags)
    groups = report["groups"]
    count = report["count"] = len(groups)
    animated = report["animated"] = sum(item["animated"] for item in groups)
    instances = Counter(item["tags"].get("LG_INSTANCE") for item in groups)
    for uid, n in instances.items():
        if uid and n > 1:
            report["warnings"].append(f"{n} 个组共用标识 {uid}，复制后请刷新副本")
    if expect is not None and count != expect:
        report["errors"].append(f"预期 {expect} 个玻璃组，找到 {count} 个")
    links = Counter(group["members"][1]["tags"].get("LG_STYLE_ID","").upper()
                    for group in groups if len(group["members"]) == 2)
    links.pop("",None)
    report["styles"] = dict(links)
    report["linked"] = sum(links.values())
    report["pair_count"] = len(report["pairs"])
    if expect_linked is not None and report["linked"] != expect_linked:
        report["errors"].append(f"预期 {expect_linked} 个已关联组件，找到 {report['linked']} 个")
    if expect_pairs is not None and report["pair_count"] != expect_pairs:
        report["errors"].append(f"预期 {expect_pairs} 个双卡组合，找到 {report['pair_count']} 个")
    if expect is None and not count and not report["pairs"]:
        report["errors"].append("未识别到玻璃组。若 WPS 丢失标签且组与材质均改名，无法可靠识别")
    if expect_animated is not None and animated != expect_animated:
        report["errors"].append(f"预期 {expect_animated} 个有动画的组，找到 {animated} 个")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="只读检查 PPTX 中的玻璃组合、标签、图片嵌入与动画引用。不会验证放映效果。")
    parser.add_argument("pptx")
    parser.add_argument("--expect", type=int, help="要求玻璃组总数恰好等于此值")
    parser.add_argument("--expect-animated", type=int, help="要求带原生动画的玻璃组总数恰好等于此值")
    parser.add_argument("--expect-pairs", type=int, help="要求独立三层双卡组合的总数")
    parser.add_argument("--expect-linked", type=int, help="要求保有样式关联标签的组件总数")
    parser.add_argument("--require-tags", action="store_true", help="完全丢失标签也视为错误")
    parser.add_argument("--json", action="store_true", help="打印 JSON，包括各层的 LG 标签")
    args = parser.parse_args(argv)
    try:
        report = audit(args.pptx, expect=args.expect, expect_animated=args.expect_animated,
                       require_tags=args.require_tags, expect_pairs=args.expect_pairs,
                       expect_linked=args.expect_linked)
    except (OSError, BadZipFile, ValueError, KeyError, ET.ParseError, RuntimeError) as exc:
        message = f"无法读取文稿，{exc}"
        if args.json:
            print(json.dumps({"errors": [message]}, ensure_ascii=False))
        else:
            print(message, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"{report['slides']} 页，玻璃组 {report['count']} 个，带原生动画 {report['animated']} 个")
        for item in report["groups"]:
            print(f"第 {item['slide']} 页，组 {item['id']}，标签 {item['metadata']}，材质 {item['media'] or '缺失'}")
        print(f"已关联 {report['linked']} 个，双卡组合 {report['pair_count']} 个")
        for pair in report["pairs"]:
            print(f"第 {pair['slide']} 页，双卡组 {pair['id']}，材质 {pair['media'] or '缺失'}")
        for fx in report["effects"]:
            print(f"第 {fx['slide']} 页，目标 {','.join(fx['targets'])}，"
                  f"{fx['name'] or fx['preset_id']}，{fx['trigger']}，"
                  f"节点延迟 {fx['delay_ms']} ms，最长轨道 {fx['longest_track_ms']} ms")
        for warning in report["warnings"]:
            print("提示", warning)
        for error in report["errors"]:
            print("错误", error)
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
