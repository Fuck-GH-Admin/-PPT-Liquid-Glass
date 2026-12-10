"""Native animation fixtures and read-only inspection of saved PresentationML.

The add-ins invoke the host's AddEffect. File preset IDs belong to a different
namespace from the object model. Keep this conversion out of runtime code.
"""
from itertools import count
from xml.etree import ElementTree as ET

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
# (file preset class, file preset ID) -> (Ribbon caption, MsoAnimEffect)
EFFECTS = {
    ("entr", "10"): ("淡入", 10),
    ("entr", "53"): ("柔焦缩放", 48),
    ("emph", "6"): ("轻呼吸", 59),
    ("entr", "42"): ("水滴浮入", 39),
    ("entr", "22"): ("横向流展", 22),
    ("entr", "55"): ("凝结展开", 50),
}


def cascade_timing(ids, duration=650):
    """Native Ascend, one click for the entire row. Return a standalone XML part.

    IDs are the already ordered cNvPr IDs of the outer groups. Supply an empty
    timeline only. This fixture builder never rewrites user slides.
    """
    return _timeline(ids, duration, [42]*len(ids), True)


def compare_timing(ids, page, duration=650):
    """Two separate click effects for the last three pages of motion.pptx."""
    pairs = {4:[10,53], 5:[22,55], 6:[42,6]}
    if page not in pairs or len(ids)!=2:
        raise ValueError("Expected a comparison page and two groups")
    return _timeline(ids, duration, pairs[page], False)


def _timeline(ids, duration, presets, stagger):
    if (len(ids) < 2 or any(type(i) != int or not 0 < i <= 4294967295 for i in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("Expected at least two distinct group IDs")
    if type(duration) != int or not 100 <= duration <= 10000:
        raise ValueError("Expected 100–10000 milliseconds")
    counter = count(1)
    root = ET.Element("p:timing", {"xmlns:p": P})

    def node(parent, name, **attrib):
        return ET.SubElement(parent, "p:" + name, {k: str(v) for k,v in attrib.items()})

    def container(parent, delay=None, kind="par", **attrs):
        obj = node(parent, kind)
        t = node(obj, "cTn", id=next(counter), **attrs)
        if delay is not None:
            node(node(t, "stCondLst"), "cond", delay=delay)
        return obj, node(t, "childTnLst")

    _, tm = container(node(root, "tnLst"), nodeType="tmRoot", dur="indefinite", restart="never")
    seq, main = container(tm, kind="seq", nodeType="mainSeq", dur="indefinite")
    seq.attrib.update(concurrent="1", nextAc="seek")

    def behavior(parent, target, attr=None, show=False):
        bh = node(parent, "cBhvr")
        if not show and not parent.tag.endswith("animScale"):
            bh.set("additive","base")
        tn = node(bh, "cTn", id=next(counter), dur=1 if show else duration)
        if attr:
            tn.set("fill","hold")
        if show:
            node(node(tn, "stCondLst"), "cond", delay=0)
        node(node(bh, "tgtEl"), "spTgt", spid=target)
        if attr:
            node(node(bh, "attrNameLst"), "attrName").text = attr

        return tn

    for i, (target, preset) in enumerate(zip(ids,presets)):
        together = stagger and i != 0
        if not together:
            _, click = container(main, "indefinite", fill="hold")
            _, layer = container(click, 0, fill="hold")
        _, effects = container(layer, min(120*i,1200) if together else 0,
                               presetClass="emph" if preset==6 else "entr", presetID=preset,
                               presetSubtype=2 if preset==22 else 0, fill="hold",
                               nodeType="withEffect" if together else "clickEffect")
        if preset==6:
            scale = node(effects,"animScale")
            tn = behavior(scale,target)
            tn.attrib.update(autoRev="1",fill="hold")
            node(scale,"by",x=104000,y=104000)
            continue
        visible = node(effects,"set")
        behavior(visible,target,"style.visibility",show=True)
        node(node(visible,"to"),"strVal",val="visible")
        behavior(node(effects,"animEffect",transition="in",filter="wipe(right)" if preset==22 else "fade"),target)
        tracks = {42: (("ppt_x","#ppt_x"),("ppt_y","#ppt_y+0.1")),
                  53: (("ppt_w","0"),("ppt_h","0")),
                  55: (("ppt_w","#ppt_w*0.70"),("ppt_h","#ppt_h"))}
        for attr, start in tracks.get(preset,()):
            track = node(effects,"anim",calcmode="lin",valueType="num")
            behavior(track,target,attr)
            values = node(track,"tavLst")
            for tm, value in ((0,start),(100000,"#"+attr)):
                node(node(node(values,"tav",tm=tm),"val"),"strVal",val=value)

    for key, event in (("prevCondLst","onPrev"),("nextCondLst","onNext")):
        cond = node(node(seq,key),"cond",evt=event,delay=0)
        node(node(cond,"tgtEl"),"sldTgt")
    return ET.tostring(root,encoding="utf-8")


def describe(timing):
    """Report each preset once despite multiple position and opacity tracks.

    Report only explicit local delays, never infer wall-clock start times
    for a host's nested timelines, click conditions or repeated sequences.
    """
    if timing is None:
        return []
    effects = []
    for tn in timing.findall(".//{*}cTn"):
        if tn.get("presetID") is None:
            continue
        klass, pid = tn.get("presetClass"), tn.get("presetID")
        label, enum = EFFECTS.get((klass,pid), (None,None))
        tracks = tn.findall(".//{*}cBhvr")
        targets = sorted({el.get("spid") for track in tracks
                          for el in track.findall("./{*}tgtEl/{*}spTgt") if el.get("spid")})
        if not targets:
            continue
        duration = [int(t.get("dur")) for track in tracks for t in track.findall("./{*}cTn")
                    if t.get("dur","").isdigit()]
        condition = tn.find("./{*}stCondLst/{*}cond")
        d = condition.get("delay") if condition is not None else None
        effects.append(dict(targets=targets, preset_class=klass, preset_id=pid,
                            name=label, mso_effect=enum, trigger=tn.get("nodeType"),
                            delay_ms=int(d) if d and d.isdigit() else None,
                            longest_track_ms=max(duration,default=None)))
    return effects
