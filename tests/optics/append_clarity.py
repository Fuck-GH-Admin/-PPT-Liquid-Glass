"""Preserve the native optics deck and append a controlled visual comparison."""
from pathlib import Path
import sys,math,zipfile
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.dml.color import RGBColor
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"src"))
from clarity_glass import surface,shadow,distance
D=ROOT/"demo"/"clarity";D.mkdir(parents=True,exist_ok=True)
BASE=Path(__file__).with_name("native-optics-probe.pptx")
OUT=Path(__file__).with_name("native-optics-and-clarity.pptx")
W,H=1600,900
# Original studio backdrop: soft neutral environment and a folded ribbon of
# light with crisp edges. Not a borrowed Apple screenshot or wallpaper.
def backdrop():
    y,x=np.mgrid[:H,:W].astype(np.float32);X=x/W;Y=y/H
    ar=np.zeros((H,W,3),dtype=np.float32);ar[:]=[234,234,228]
    for cx,cy,sx,sy,col in [
        (.10,.11,.65,.5,[15,15,17]),(.88,.94,.47,.55,[-7,-3,4]),
        (.74,.06,.55,.39,[6,9,11]),(.08,.88,.49,.46,[11,6,0])]:
        g=np.exp(-((X-cx)/sx)**2-((Y-cy)/sy)**2)
        ar+=g[...,None]*np.array(col,dtype=np.float32)
    # broad sweeping translucent ribbon, behind the glass, with curved
    # cross-section and restrained color progression.
    # Rotated ellipse gives an elegant, recognizable source to refract.
    def ribbon(ar,cx,cy,rx,ry,angle,width,stops,opacity=1):
        c,s=np.cos(angle),np.sin(angle)
        u=(x-cx)*c+(y-cy)*s;v=-(x-cx)*s+(y-cy)*c
        z=np.sqrt((u/rx)**2+(v/ry)**2)
        # local distance approximation for consistent cross-section
        ang=np.arctan2(v/ry,u/rx)
        inv=np.sqrt((np.cos(ang)/rx)**2+(np.sin(ang)/ry)**2)
        sd=(z-1)/np.maximum(inv,1e-6)
        inside=np.clip((width*.5-np.abs(sd))+.7,0,1)*opacity
        rel=np.clip(sd/(width*.5),-1,1)
        t=np.clip((x-120)/1450,0,1)
        cols=np.stack([np.interp(t,[a[0] for a in stops],[a[1][k] for a in stops]) for k in range(3)],axis=2)
        # Broad, smooth lighting across the curved material; bright outer face.
        shine=.32*np.exp(-((rel+.43)/.49)**2)+.09*np.exp(-((rel-.91)/.09)**2)
        shade=.17*np.maximum(rel,0)**1.35
        cols=cols*(1-shade[...,None])+(255-cols)*shine[...,None]
        return ar*(1-inside[...,None])+cols*inside[...,None]
    # Two broad sculptural bands, offset and interleaved; top stays quiet.
    ar=ribbon(ar,880,855,696,371,-.39,146,[(0,[180,192,194]),(.38,[132,158,162]),(.72,[181,173,199]),(1,[223,180,154])],.87)
    ar=ribbon(ar,936,835,637,326,-.39,49,[(0,[225,224,210]),(.45,[203,212,206]),(.72,[233,224,218]),(1,[242,215,185])],.80)
    # Deliberate small high contrast line in the scene, not a glass stroke.
    ar=ribbon(ar,920,855,730,392,-.39,4,[(0,[148,166,168]),(.55,[152,164,181]),(1,[186,157,147])],.74)
    return Image.fromarray(np.clip(ar,0,255).astype(np.uint8),"RGB")
bg=backdrop();bg.save(D/"backdrop.png")
# The two pages share the same background and object sizes.
# Keep the hero lens in the central region where the ribbon actually bends.
HERO=(260,355,820,210)
ORB=(1120,355,210,210)
OBJECTS=[HERO,ORB]
base=bg.convert("RGBA")
for rect in OBJECTS:shadow(base,rect,.5)
for i,rect in enumerate(OBJECTS):
    # Render against the actual background below the lens including its shadow.
    im=surface(base,rect,radius=.5,bevel=.22,strength=1.18)
    im.save(D/("capsule.png" if i==0 else "circle.png"))
    base.alpha_composite(im,rect[:2])
# Build shadow layers separately for the PPTX so the slide itself stays editable.
for i,rect in enumerate(OBJECTS):
    sh=Image.new("RGBA",(W,H));shadow(sh,rect,.5);bb=sh.getbbox();sh=sh.crop(bb)
    sh.save(D/("shadow-capsule.png" if i==0 else "shadow-circle.png"))
    if i==0:shadowbox1=bb
    else:shadowbox2=bb
def E(name,**attrs):
    e=OxmlElement(name)
    for k,v in attrs.items():e.set(k,str(v))
    return e
def C(v,alpha=None):
    e=E("a:srgbClr",val=v)
    if alpha is not None:e.append(E("a:alpha",val=alpha))
    return e
P=Presentation(BASE)
assert len(P.slides)==3
def X(x):return round(P.slide_width*x/W)
def Y(y):return round(P.slide_height*y/H)
FONT="DejaVu Sans"
REG="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
# design-pixel text geometry, converted to true PowerPoint font sizes.
def addtext(s,txt,x,y,w,h,size,bold=False,col=(29,35,38),align="left"):
    q=s.shapes.add_textbox(X(x),Y(y),X(w),Y(h));f=q.text_frame;f.clear()
    f.margin_left=f.margin_right=f.margin_top=f.margin_bottom=0;f.word_wrap=False;f.vertical_anchor=MSO_ANCHOR.MIDDLE
    p=f.paragraphs[0];p.alignment=PP_ALIGN.CENTER if align=="center" else PP_ALIGN.RIGHT if align=="right" else PP_ALIGN.LEFT
    r=p.add_run();r.text=txt;r.font.name=FONT;r.font.size=Pt(size*.6);r.font.bold=bold;r.font.color.rgb=RGBColor(*col)
    return q
def pic(s,filename,rect):
    return s.shapes.add_picture(str(D/filename),X(rect[0]),Y(rect[1]),X(rect[2]),Y(rect[3]))
def fill_gradient(q):
    sp=q._element.spPr
    tags=("a:noFill","a:solidFill","a:gradFill","a:blipFill","a:pattFill","a:grpFill")
    for el in list(sp):
        if el.tag in [qn(k) for k in tags]:sp.remove(el)
    gr=E("a:gradFill",rotWithShape="1");stops=E("a:gsLst")
    for pos,c,a in [(0,"FFFFFF",56000),(15000,"FFFFFF",20000),(45000,"FFFFFF",5500),(78000,"E7E9E7",9000),(100000,"FFFFFF",27000)]:
        gs=E("a:gs",pos=pos);gs.append(C(c,a));stops.append(gs)
    gr.append(stops);gr.append(E("a:lin",ang="5400000",scaled="1"))
    at=next((i for i,v in enumerate(sp) if v.tag in [qn("a:ln"),qn("a:effectLst"),qn("a:effectDag"),qn("a:scene3d"),qn("a:sp3d")]),len(sp))
    sp.insert(at,gr)
    ln=sp.find(qn("a:ln"))
    if ln is not None:sp.remove(ln)
    ln=E("a:ln",w="15240");f=E("a:solidFill");f.append(C("FFFFFF",70000));ln.append(f)
    idx=next((i for i,v in enumerate(sp) if v.tag in [qn("a:effectLst"),qn("a:effectDag"),qn("a:scene3d"),qn("a:sp3d")]),len(sp));sp.insert(idx,ln)
    for el in list(sp):
        if el.tag in (qn("a:effectLst"),qn("a:effectDag")):sp.remove(el)
    ef=E("a:effectLst");drop=E("a:outerShdw",blurRad="101600",dist="63500",dir="5400000",algn="ctr",rotWithShape="0")
    drop.append(C("302C27",15000));ef.append(drop);sp.append(ef)
def native(s,rect,name):
    q=s.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,X(rect[0]),Y(rect[1]),X(rect[2]),Y(rect[3]))
    q.name=name;q.adjustments[0]=.5;fill_gradient(q)
    return q
common=[
    ("MATERIAL STUDY",90,54,600,30,19,True,(82,89,88),"left"),
    ("Liquid Glass",85,112,1300,100,76,True,(27,32,34),"left"),
    ("Light, held in a shape.",91,220,1250,43,29,False,(73,80,82),"left"),
    ("Clarity",HERO[0]+30,HERO[1]+43,HERO[2]-60,84,57,True,(25,31,33),"center"),
    ("A clear, rounded surface",HERO[0]+30,HERO[1]+130,HERO[2]-60,36,25,False,(41,47,48),"center"),
    ("+",ORB[0],ORB[1]+26,ORB[2],ORB[3]-52,84,False,(32,37,39),"center"),
    ("FORM / DEPTH / REFRACTION",90,801,1100,32,18,True,(80,87,88),"left"),
]
def annotate(s,mode,number):
    for t in common:addtext(s,*t)
    addtext(s,mode,1020,55,490,30,18,True,(82,89,88),"right")
    addtext(s,number,1390,800,120,35,20,True,(82,89,88),"right")
for use_native,mode,num in [(True,"A / NATIVE SHAPES","04"),(False,"B / OPTICAL REFERENCE","05")]:
    s=P.slides.add_slide(P.slide_layouts[6])
    pic(s,"backdrop.png",(0,0,W,H))
    if use_native:
        native(s,HERO,"Clarity - editable shape")
        native(s,ORB,"Clarity - editable button")
    else:
        for file,bb in [("shadow-capsule.png",shadowbox1),("shadow-circle.png",shadowbox2)]:
            pic(s,file,(bb[0],bb[1],bb[2]-bb[0],bb[3]-bb[1]))
        pic(s,"capsule.png",HERO)
        pic(s,"circle.png",ORB)
    annotate(s,mode,num)
P.save(OUT)
# Preview the actual optical renderer's composite using matching text positions.
draw=ImageDraw.Draw(base)
def preview_text(txt,x,y,w,h,size,bold,col,align):
    f=ImageFont.truetype(BOLD if bold else REG,size)
    bb=draw.textbbox((0,0),txt,font=f)
    tw=bb[2]-bb[0];th=bb[3]-bb[1]
    px=x if align=="left" else x+(w-tw)/2 if align=="center" else x+w-tw
    draw.text((px-bb[0],y+(h-th)/2-bb[1]),txt,font=f,fill=col)
for t in common:preview_text(*t)
preview_text("B / OPTICAL REFERENCE",1020,55,490,30,18,True,(82,89,88),"right")
preview_text("05",1390,800,120,35,20,True,(82,89,88),"right")
base.convert("RGB").save(D/"optical-reference.jpg",quality=94,subsampling=0)
# Structural verification: original slide parts remain semantically identical;
# new native card has gradient + shadow, and rendered card uses local images.
with zipfile.ZipFile(BASE) as b,zipfile.ZipFile(OUT) as a:
    assert a.testzip() is None
    from lxml import etree
    for i in (1,2,3):
        name=f"ppt/slides/slide{i}.xml"
        assert etree.tostring(etree.fromstring(a.read(name)),method="c14n")==etree.tostring(etree.fromstring(b.read(name)),method="c14n"),name
    native_xml=a.read("ppt/slides/slide4.xml"); ref_xml=a.read("ppt/slides/slide5.xml")
    assert b"a:gradFill" in native_xml and b"a:outerShdw" in native_xml
    assert b"Clarity" in native_xml and b"Clarity" in ref_xml
assert len(Presentation(OUT).slides)==5
print("5-slide comparison deck saved; original 3 slide XML parts preserved.",OUT)
