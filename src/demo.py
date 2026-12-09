"""Build original, locally generated visual samples and editable-text PPTX."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from glass import render
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/"demo"; OUT.mkdir(exist_ok=True)
W,H=1600,900
def make_bg():
    y,x=np.mgrid[:H,:W]; X=x/W;Y=y/H
    img=np.zeros((H,W,3),float); img[:]=[13,29,55]
    for cx,cy,sx,sy,color in [(.18,.35,.23,.33,[18,120,184]),(.75,.65,.31,.36,[46,46,130]),(.89,.15,.28,.26,[13,75,110])]:
        a=np.exp(-((X-cx)/sx)**2-((Y-cy)/sy)**2)
        img+=a[...,None]*np.array(color)
    img=Image.fromarray(np.clip(img,0,255).astype("uint8"));d=ImageDraw.Draw(img)
    # Crisp background bands crossing the panels make optical displacement visible.
    for k in range(5):
        pts=[(i, int(590+110*np.sin(i/270+k*.19)-k*43)) for i in range(-10,W+10,4)]
        d.line(pts,fill=[(31,108,153),(59,147,188),(118,203,223),(77,162,207),(47,103,151)][k],width=3 if k!=2 else 7)
    for i in range(0,W,80):
        d.line((i,0,i,H),fill=(29,51,80),width=1)
    for i in range(0,H,80):
        d.line((0,i,W,i),fill=(29,51,80),width=1)
    for xx,yy,rr,col in [(1180,460,225,(82,178,213)),(470,580,160,(43,111,169)),(1290,160,80,(132,178,213))]:
        d.ellipse((xx-rr,yy-rr,xx+rr,yy+rr),outline=col,width=3)
    return img
bg=make_bg();bg.save(OUT/"background.png")
rect=(460,330,680,245)
render(OUT/"background.png",OUT/"clear.png",rect)
render(OUT/"background.png",OUT/"frost.png",rect,"frost")
render(OUT/"background.png",OUT/"blue.png",rect,"blue")
render(OUT/"background.png",OUT/"flow.gif",rect,"clear",frames=30,fps=15)
# Generate actual 16:9 demo deck with embedded static and animated materials, native text.
prs=Presentation();prs.slide_width=Inches(13.333333);prs.slide_height=Inches(7.5)
def px(v):return int(prs.slide_width*v/W)
def py(v):return int(prs.slide_height*v/H)
def text(slide,txt,x,y,w,h,size,color=(241,250,255),bold=False,center=False):
    s=slide.shapes.add_textbox(px(x),py(y),px(w),py(h))
    t=s.text_frame;t.clear();t.word_wrap=False;t.margin_left=t.margin_right=0;t.margin_top=t.margin_bottom=0;t.vertical_anchor=MSO_ANCHOR.MIDDLE
    p=t.paragraphs[0];p.alignment=PP_ALIGN.CENTER if center else PP_ALIGN.LEFT
    r=p.add_run();r.text=txt;r.font.name="Aptos";r.font.size=Pt(size);r.font.bold=bold;r.font.color.rgb=RGBColor(*color);return s
def slide(name,caption,material):
    s=prs.slides.add_slide(prs.slide_layouts[6]);s.shapes.add_picture(str(OUT/"background.png"),0,0,prs.slide_width,prs.slide_height)
    text(s,"LIQUID GLASS / POWERPOINT",100,70,1400,50,19,(158,220,244),True)
    text(s,name,100,140,1400,80,42,bold=True)
    text(s,caption,100,225,1400,42,18,(183,212,234))
    x,y,w,h=rect;s.shapes.add_picture(str(OUT/material),px(x),py(y),px(w),py(h))
    text(s,"Liquid Glass",x+30,y+48,w-60,75,38,bold=True,center=True)
    text(s,"Editable PowerPoint text",x+30,y+135,w-60,42,19,center=True)
    text(s,"REFRACTION  /  BEVEL  /  SPECULAR LIGHT",100,778,1400,48,15,(150,198,223),True)
slide("Clear glass","Snapshot refraction with a directional, polished glass rim.","clear.png")
slide("Frosted glass","A softer optical surface with more diffusion and tint.","frost.png")
slide("Blue glass","A cool blue material, designed for technical presentations.","blue.png")
slide("Flow animation","Embedded looping GIF, with independent native PowerPoint text.","flow.gif")
prs.save(OUT/"LiquidGlass-demo.pptx")
# Render preview image from the same material and original background.
fontpath="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
boldpath="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def font(n,b=False):
    try:return ImageFont.truetype(boldpath if b else fontpath,n)
    except OSError:return ImageFont.load_default()
im=bg.convert("RGBA");im.alpha_composite(Image.open(OUT/"clear.png").convert("RGBA"),rect[:2])
d=ImageDraw.Draw(im)
d.text((100,75),"LIQUID GLASS / POWERPOINT",font=font(25,True),fill=(160,222,244))
d.text((100,140),"Clear glass",font=font(70,True),fill="white")
d.text((100,235),"Refractive rim  /  editable text  /  native presentation",font=font(28),fill=(189,220,240))
d.text((800,418),"Liquid Glass",anchor="mm",font=font(53,True),fill="white")
d.text((800,490),"Editable PowerPoint text",anchor="mm",font=font(27),fill=(223,239,252))
d.text((100,800),"MATERIAL PREVIEW  •  v0.1",font=font(24,True),fill=(160,206,230))
im.convert("RGB").save(OUT/"preview.jpg",quality=91)
print("Generated demo:",OUT)
