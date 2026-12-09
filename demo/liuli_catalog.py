"""Original glass material study, 3-slide editable-text PPTX and actual previews."""
import sys,math,zipfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.dml.color import RGBColor
ROOT=Path(__file__).resolve().parents[1];D=ROOT/"demo"/"liuli";D.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/"src"))
from materials import Surface,material,rounded_field
W,H=1600,900
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans"
def font(s,b=False):return ImageFont.truetype(FONT+("-Bold" if b else "")+".ttf",s)
def make_bg():
    y,x=np.mgrid[:H,:W].astype(np.float32);X=x/W;Y=y/H
    a=np.zeros((H,W,3),np.float32);a[:]=[239,239,235]
    for cx,cy,sx,sy,c in [(.10,.15,.60,.43,[12,11,14]),(.92,.75,.45,.5,[-9,-6,0]),(.02,.85,.56,.5,[7,2,-7]),(.68,.1,.6,.4,[2,6,8])]:
        a+=np.exp(-((X-cx)/sx)**2-((Y-cy)/sy)**2)[...,None]*np.array(c,dtype=np.float32)
    # Thin flowing silk ribbons cross each set of objects; their edges make
    # optical bending directly visible without a busy test grid.
    for j,cy in enumerate((.372,.708)):
        curve=cy+.040*np.sin(2*np.pi*(X*.90+.15+j*.12))+.025*np.cos(X*math.pi)
        z=(Y-curve)/.051
        inside=np.clip((1-abs(z))*45+.5,0,1)
        rgb=np.stack([np.interp(X,[0,.35,.70,1],[177,148,180,218]),np.interp(X,[0,.35,.70,1],[185,173,165,186]),np.interp(X,[0,.35,.70,1],[190,179,191,162])],axis=2).astype(np.float32)
        glint=.22*np.exp(-((z+.40)/.43)**2)
        rgb=rgb+(255-rgb)*glint[...,None]
        a=a*(1-inside[...,None]*.83)+rgb*inside[...,None]*.83
        for off,width,col in [(-.053,.0021,(154,166,169)),(.054,.0016,(184,174,170))]:
            mask=np.exp(-((Y-curve-off)/width)**2)*.55
            a=a*(1-mask[...,None])+np.array(col)*mask[...,None]
    im=Image.fromarray(np.uint8(np.clip(a,0,255)),"RGB");im.save(D/"studio.png");return im
bg=make_bg()
def shape_mask(w,h,shape):
    scale=3;size=(w*scale,h*scale);im=Image.new("L",size);d=ImageDraw.Draw(im)
    ww,hh=size;cx,cy=ww/2,hh/2
    if shape=="ring":
        d.ellipse((2,2,ww-3,hh-3),fill=255);r=.23*min(ww,hh);d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=0)
    elif shape=="star":
        pts=[]
        for i in range(10):
            a=-math.pi/2+i*math.pi/5;r=(.49 if i%2==0 else .25)*min(ww,hh)
            pts.append((cx+r*math.cos(a),cy+r*math.sin(a)))
        d.polygon(pts,fill=255)
    elif shape=="heart":
        pts=[]
        for t in np.linspace(0,2*math.pi,240):
            xx=16*math.sin(t)**3;yy=13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t)
            pts.append((cx+xx*ww/35,cy-yy*hh/35+hh*.055))
        d.polygon(pts,fill=255)
    elif shape=="flower":
        pts=[]
        for t in np.linspace(0,2*math.pi,300):
            r=.415+.065*math.cos(5*t)
            pts.append((cx+r*ww*math.cos(t),cy+r*hh*math.sin(t)))
        d.polygon(pts,fill=255)
    elif shape=="drop":
        pts=[]
        for t in np.linspace(0,2*math.pi,240):
            # Pear-like surface with pointed tip and round base
            r=.36+.12*math.sin(t)
            pts.append((cx+ww*r*math.cos(t),cy+hh*.49*math.sin(t)))
        d.polygon(pts,fill=255)
    elif shape=="blob":
        pts=[]
        for t in np.linspace(0,2*math.pi,300):
            r=.42+.06*math.sin(3*t+.5)+.035*math.cos(2*t)
            pts.append((cx+r*ww*math.cos(t),cy+r*hh*math.sin(t)))
        d.polygon(pts,fill=255)
    else:raise ValueError(shape)
    return im.resize((w,h),Image.Resampling.LANCZOS)
def shadow_layer(rect,mask):
    x,y,w,h=rect;pad=32
    alpha=Image.new("L",(w+2*pad,h+2*pad))
    alpha.paste(mask,(pad,pad+5))
    blurred=alpha.filter(ImageFilter.GaussianBlur(7.5))
    inside=Image.new("L",alpha.size);inside.paste(mask,(pad,pad))
    a=np.uint8(np.asarray(blurred,np.float32)*.135*(1-np.asarray(inside,np.float32)/255))
    layer=Image.new("RGBA",alpha.size,(55,48,43,0));layer.putalpha(Image.fromarray(a))
    return layer,(x-pad,y-pad,w+2*pad,h+2*pad)
P=Presentation();P.slide_width=Inches(13.333333);P.slide_height=Inches(7.5)
def xp(v):return round(P.slide_width*v/W)
def yp(v):return round(P.slide_height*v/H)
def img(s,filename,rect):return s.shapes.add_picture(str(filename),xp(rect[0]),yp(rect[1]),xp(rect[2]),yp(rect[3]))
def text(s,canvas,txt,x,y,w,h,size,col=(30,38,40),bold=False,center=False):
    q=s.shapes.add_textbox(xp(x),yp(y),xp(w),yp(h));f=q.text_frame;f.clear();f.word_wrap=False
    f.margin_left=f.margin_right=f.margin_top=f.margin_bottom=0;f.vertical_anchor=MSO_ANCHOR.MIDDLE
    p=f.paragraphs[0];p.alignment=PP_ALIGN.CENTER if center else PP_ALIGN.LEFT
    r=p.add_run();r.text=txt;r.font.name="DejaVu Sans";r.font.size=Pt(size*.6);r.font.bold=bold;r.font.color.rgb=RGBColor(*col)
    draw=ImageDraw.Draw(canvas);ff=font(size,bold);b=draw.textbbox((0,0),txt,font=ff)
    draw.text((x+(w-(b[2]-b[0]))/2-b[0] if center else x-b[0],y+(h-(b[3]-b[1]))/2-b[1]),txt,font=ff,fill=col)
def page(index,title,sub,cards):
    s=P.slides.add_slide(P.slide_layouts[6]);img(s,D/"studio.png",(0,0,W,H));canvas=bg.convert("RGBA")
    slots=[]
    for i,(label,desc,preset,shape,opts) in enumerate(cards):
        cx=(i%3)*500+300;cy=(i//3)*300+330
        w,h=(350,150) if shape is None else (190,190)
        rect=(cx-w//2,cy-h//2,w,h)
        m=material(preset,opts)
        if shape:
            mask=shape_mask(w,h,shape)
        else:
            y,x=np.mgrid[:h,:w].astype(np.float32)+.5
            mask=Image.fromarray(np.uint8(np.clip(.5-rounded_field(x,y,w,h,m.radius*min(w,h)),0,1)*255+.5))
        sh,shrect=shadow_layer(rect,mask)
        shfile=D/f"{index}-{i+1}-shadow.png";sh.save(shfile);img(s,shfile,shrect);canvas.alpha_composite(sh,shrect[:2])
        rendered=Surface(bg,rect,m,mask if shape else None).frame()
        file=D/f"{index}-{i+1}-glass.png";rendered.save(file);img(s,file,rect);canvas.alpha_composite(rendered,rect[:2])
        slots.append((cx,cy,h,label,desc))
    text(s,canvas,"LIULI  /  MATERIAL COLLECTION",75,42,1150,30,18,(82,90,90),True)
    text(s,canvas,title,73,83,1450,72,54,bold=True)
    text(s,canvas,sub,77,158,1450,38,23,(80,88,89))
    for cx,cy,h,label,desc in slots:
        y=cy+h/2+19
        text(s,canvas,label,cx-225,y,450,38,26,bold=True,center=True)
        text(s,canvas,desc,cx-225,y+38,450,32,18,(84,92,92),center=True)
    text(s,canvas,f"0{index}   /   GLASS STUDIES",75,850,1000,25,17,(90,97,97),True)
    text(s,canvas,"OPTICAL MATERIAL PROTOTYPE",1170,850,390,25,16,(90,97,97))
    canvas.convert("RGB").save(D/f"page-{index}.jpg",quality=94,subsampling=0)
page(1,"Glass, colored by light.","Six luminous materials. Color is transmitted through the glass, not painted on top.",[
 ("Amber","Warm honey  /  amber","amber",None,{}),
 ("Jade","Cool green  /  jade","jade",None,{}),
 ("Amethyst","Lavender crystal","amethyst",None,{}),
 ("Aquamarine","Clear ocean blue","aquamarine",None,{}),
 ("Rose","Soft rose quartz","rose",None,{}),
 ("Aurora","Two-tone colored glass","aurora",None,{})])
page(2,"The shape of light.","The same clear material, with independent optical thickness, IOR and roughness.",[
 ("Thin","Thickness 0.32","thin",None,{}),
 ("Crystal","Thickness 1.00","crystal",None,{}),
 ("Thick","Thickness 1.65","thick",None,{}),
 ("High index","IOR 2.10","diamond",None,{}),
 ("Satin","Soft scattering","satin",None,{}),
 ("Smoke","Neutral absorption","smoke",None,{})])
page(3,"Beyond the rectangle.","Arbitrary closed silhouettes and cutouts, rendered from shape masks.",[
 ("Star","Amber","amber","star",{}),("Heart","Rose","rose","heart",{}),("Ring","Aquamarine","aquamarine","ring",{}),
 ("Petal","Amethyst","amethyst","flower",{}),("Droplet","Jade","jade","drop",{}),("Freeform","Aurora","aurora","blob",{})])
out=D/"Liuli-material-catalog.pptx";P.save(out)
with zipfile.ZipFile(out) as z:assert z.testzip() is None
prs=Presentation(out);assert len(prs.slides)==3
assert all(sum(1 for sh in s.shapes if sh.has_text_frame and sh.text)>=16 for s in prs.slides)
print("Catalog saved: 3 pages / 18 rendered material samples / editable text")
