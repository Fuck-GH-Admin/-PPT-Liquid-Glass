"""Native DrawingML optics + Morph probe, not a native host rendering test."""
import math
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.dml.color import RGBColor
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
from lxml import etree
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent/"native-optics-probe.pptx"
BG=ROOT/"demo/one-slide-assets/background.png"
P=Presentation();P.slide_width=Inches(13.333333);P.slide_height=Inches(7.5)
W,H=1600,900
def X(x):return round(P.slide_width*x/W)
def Y(y):return round(P.slide_height*y/H)
def add(s,txt,x,y,w,h,size=20,c=(240,248,255),bold=False):
    q=s.shapes.add_textbox(X(x),Y(y),X(w),Y(h));t=q.text_frame;t.clear()
    t.word_wrap=False;t.margin_left=t.margin_right=t.margin_top=t.margin_bottom=0
    r=t.paragraphs[0].add_run();r.text=txt;r.font.name="DejaVu Sans";r.font.size=Pt(size*.6);r.font.bold=bold;r.font.color.rgb=RGBColor(*c)
    return q
def element(name,**attrs):
    e=OxmlElement(name)
    for k,v in attrs.items():e.set(k,str(v))
    return e
def color(hexv,alpha=None):
    c=element("a:srgbClr",val=hexv)
    if alpha is not None:c.append(element("a:alpha",val=alpha))
    return c
def remove(sp,tag):
    for e in list(sp):
        if e.tag==qn(tag):sp.remove(e)
def insert_fill(sp,fill):
    for t in ("a:noFill","a:solidFill","a:gradFill","a:blipFill","a:pattFill","a:grpFill"):remove(sp,t)
    idx=next((i for i,e in enumerate(sp) if e.tag in [qn("a:ln"),qn("a:effectLst"),qn("a:effectDag"),qn("a:scene3d"),qn("a:sp3d"),qn("a:extLst")]),len(sp))
    sp.insert(idx,fill)
def solid(sh,hexv="E0F5FF",alpha=30000):
    f=element("a:solidFill");f.append(color(hexv,alpha));insert_fill(sh._element.spPr,f)
def gradient(sh):
    g=element("a:gradFill",rotWithShape="1")
    stops=element("a:gsLst")
    for pos,c,a in [(0,"FFFFFF",75000),(22000,"D9F2FF",21000),(76000,"88C6F5",10000),(100000,"FFFFFF",42000)]:
        gs=element("a:gs",pos=pos);gs.append(color(c,a));stops.append(gs)
    g.append(stops);g.append(element("a:lin",ang=5400000,scaled="1"));insert_fill(sh._element.spPr,g)
def effect(sh,*effects):
    sp=sh._element.spPr;remove(sp,"a:effectLst");remove(sp,"a:effectDag")
    e=element("a:effectLst")
    for ef in effects:e.append(ef)
    idx=next((i for i,c in enumerate(sp) if c.tag in (qn("a:scene3d"),qn("a:sp3d"),qn("a:extLst"))),len(sp))
    sp.insert(idx,e)
def rounded(s,x,y,w,h):
    q=s.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,X(x),Y(y),X(w),Y(h))
    q.adjustments[0]=.22
    q.line.color.rgb=RGBColor(207,235,255);q.line.width=Pt(1.1)
    return q
def backdrop(s,title,subtitle):
    s.shapes.add_picture(str(BG),0,0,P.slide_width,P.slide_height).name="!!Backdrop"
    add(s,"LIQUID GLASS  /  NATIVE OPTICS PROBE",75,40,1460,35,20,(164,219,242),True)
    add(s,title,75,88,1450,70,48,bold=True)
    add(s,subtitle,78,160,1460,40,23,(194,219,239))
def image(s,x,y,w,h,src=BG):
    return s.shapes.add_picture(str(src),X(x),Y(y),X(w),Y(h))
def sample_pic(s,x,y,w,h):
    p=image(s,x,y,w,h);p.crop_left=.26;p.crop_right=.24;p.crop_top=.25;p.crop_bottom=.25
    return p
s=P.slides.add_slide(P.slide_layouts[6]);backdrop(s,"01 / Static optics","Native objects only, except the explicitly labeled refractive reference.")
for x,y,label,sub,kind in [
 (80,260,"A  Solid alpha","Behind lines stay sharp","alpha"),
 (600,260,"B  Gradient alpha","Independent stop opacity","gradient"),
 (1120,260,"C  Glow + soft edge","Object edge, not backdrop","glow"),
 (80,565,"D  Native picture blur","Blur acts on this image","blur"),
 (600,565,"E  Cropped picture","Rounded clipping; no refraction","crop"),
 (1120,565,"F  Baked reference","Actual background refraction","ref")]:
    # High contrast native bars deliberately behind each translucent object.
    for i in range(5):
        bar=s.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE,X(x+22+i*83),Y(y+38),X(24),Y(142))
        bar.fill.solid();bar.fill.fore_color.rgb=RGBColor(125,205,233) if i%2==0 else RGBColor(24,53,94);bar.line.fill.background()
    if kind=="blur":
        q=sample_pic(s,x,y+25,400,165);effect(q,element("a:blur",rad=114300,grow="0"))
    elif kind=="crop":
        q=sample_pic(s,x,y+25,400,165);q._element.spPr.find(qn("a:prstGeom")).set("prst","roundRect")
    elif kind=="ref":
        q=image(s,x,y+25,400,165,ROOT/"demo/one-slide-assets/clear.png")
    else:
        q=rounded(s,x,y+25,400,165)
        if kind=="gradient":gradient(q)
        else:solid(q,alpha=27000)
        if kind=="glow":
            glow=element("a:glow",rad=101600);glow.append(color("D0EFFF",65000))
            effect(q,glow,element("a:softEdge",rad=38100))
    add(s,label,x,y-15,480,40,25,bold=True)
    add(s,sub,x,y+200,490,42,19,(186,218,238))
# Morph pair: same vertex count and clockwise orientation. Narrow waist vs broad pill.
def path_shape(s,x,y,w,h,narrow):
    # normalized radial path with identical sample order, no topology switch
    builder=s.shapes.build_freeform(0,0,scale=(X(w)/1000,Y(h)/1000))
    pts=[]
    for i in range(72):
        a=2*math.pi*i/72
        xx=500+470*math.cos(a)
        yy=500+440*math.sin(a)*(1-(.70 if narrow else .07)*math.exp(-((xx-500)/210)**2))
        pts.append((round(xx),round(yy)))
    builder=s.shapes.build_freeform(*pts[0],scale=(X(w)/1000,Y(h)/1000))
    builder.add_line_segments(pts[1:],close=True)
    q=builder.convert_to_shape(origin_x=X(x),origin_y=Y(y));q.name="!!LiquidCurve"
    gradient(q);q.line.color.rgb=RGBColor(222,246,255);q.line.width=Pt(1.2)
    return q
def morph(s):
    xml='''<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"><mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159"><p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" spd="slow" p14:dur="2000"><p159:morph option="byObject"/></p:transition></mc:Choice><mc:Fallback><p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="slow"><p:fade/></p:transition></mc:Fallback></mc:AlternateContent>'''
    s._element.append(etree.fromstring(xml.encode()))
for end in (False,True):
    s=P.slides.add_slide(P.slide_layouts[6]);backdrop(s,"02 / Morph optics","Advance once: watch shape, gradient, picture crop and rim independently.")
    path_shape(s,110 if not end else 205,310 if not end else 260,650 if not end else 825,260 if not end else 345,not end)
    q=rounded(s,1040 if not end else 1140,290,380 if not end else 300,175 if not end else 220);q.name="!!NativeGlass";gradient(q)
    p=sample_pic(s,1030 if not end else 1090,540,430 if not end else 355,170 if not end else 210);p.name="!!NativePicture"
    p.crop_left=.13 if end else .40;p.crop_right=.30 if end else .08
    p._element.spPr.find(qn("a:prstGeom")).set("prst","roundRect")
    if end:effect(p,element("a:blur",rad=100000,grow="0"))
    add(s,"Matched editable freeform / 72 points",110,720,880,45,23,(200,230,245))
    add(s,"Matched gradient shape + cropped picture",1030,765,510,50,20,(200,230,245))
    if end:morph(s)
P.save(OUT)
# verify parse, matching names and effect tags, independently of host behavior
import zipfile
with zipfile.ZipFile(OUT) as z:
    assert z.testzip() is None
    a=z.read("ppt/slides/slide1.xml");b=z.read("ppt/slides/slide2.xml");c=z.read("ppt/slides/slide3.xml")
    assert all(k in a for k in (b"a:alpha",b"a:gradFill",b"a:glow",b"a:softEdge",b"a:blur",b"roundRect",b"a:srcRect"))
    assert all(k in b and k in c for k in (b"!!LiquidCurve",b"!!NativeGlass",b"!!NativePicture"))
    assert b"p159:morph" in c and b"mc:Fallback" in c
assert len(Presentation(OUT).slides)==3
print("Verified PPTX structure:",OUT)
