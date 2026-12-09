"""One-slide renderer preview. Real material assets, not a WPS screen capture."""
import sys,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR
from pptx.enum.shapes import MSO_CONNECTOR
D=Path(__file__).resolve().parent; A=D/"one-slide-assets"; W,H=1600,900
CARDS=[(90,300,930,348,"flow.gif"),(1065,300,445,154,"clear.png"),(1065,494,445,154,"frost.png")]
# Text uses design pixels converted to actual 16:9 PowerPoint point sizes.
TEXT=[
("MATERIAL LAB  /  V0.2 DEV",90,67,980,34,22,(156,212,241),True),
("Liquid Glass",90,115,1140,88,74,(248,252,255),True),
("A refractive surface for editable presentations.",94,211,1380,42,28,(179,208,229),False),
("WPS + POWERPOINT",1160,72,350,35,20,(176,214,235),True),
("01  /  FLOW",138,339,834,26,19,(174,224,245),True),
("Light in motion",138,408,834,75,64,(250,253,255),True),
("Dynamic refraction  /  30-frame loop",140,493,830,42,28,(221,240,249),False),
("Editable text    /    Animated material",140,579,830,28,20,(177,215,235),False),
("02  /  CLEAR",1095,320,385,24,15,(172,218,243),True),
("Clear glass",1095,349,385,47,36,(250,253,255),True),
("Refractive edges",1095,404,385,28,20,(214,233,244),False),
("03  /  FROST",1095,514,385,24,15,(172,218,243),True),
("Frosted glass",1095,543,385,47,36,(250,253,255),True),
("Soft diffusion",1095,598,385,28,20,(214,233,244),False),
("01",90,781,100,43,31,(173,219,244),True),
("OPTICAL MATERIAL STUDY",167,781,840,43,21,(174,204,224),True),
("STATIC + LOOPING GLASS",1145,781,365,43,19,(174,204,224),True)]
def bg():
    y,x=np.mgrid[:H,:W].astype(np.float32);X=x/W;Y=y/H
    ar=np.zeros((H,W,3),np.float32);ar[:]=[10,24,44]
    for cx,cy,sx,sy,c in [(.13,.62,.33,.5,(12,58,100)),(.85,.26,.46,.45,(23,44,86)),(.58,.68,.42,.25,(9,38,82)),(.97,.90,.27,.4,(8,30,55))]:
        ar+=np.exp(-((X-cx)/sx)**2-((Y-cy)/sy)**2)[...,None]*np.array(c)
    for offset,col,width in [(14,(40,95,132),.023),(0,(59,154,197),.01),(-11,(154,217,237),.005),(-21,(58,133,183),.013)]:
        c=.73-.28*X+.14*np.sin(X*2*np.pi+.65)+offset/900
        a=np.exp(-((Y-c)/width)**2)
        ar=ar*(1-a[...,None]*.78)+np.array(col)*a[...,None]*.78
    im=Image.fromarray(np.clip(ar,0,255).astype(np.uint8));d=ImageDraw.Draw(im)
    d.arc((117,-158,1345,1070),24,150,fill=(81,149,186),width=3)
    d.arc((167,-108,1295,1020),24,150,fill=(44,91,130),width=2)
    d.arc((1040,200,1600,760),102,303,fill=(126,190,221),width=3)
    d.line((0,678,1600,236),fill=(57,107,153),width=2)
    for i in range(120,1600,80):
        for j in range(270,710,80):d.ellipse((i,j,i+2,j+2),fill=(44,70,99))
    im.save(A/"background.png")
def assemble():
    prs=Presentation();prs.slide_width=Inches(13.333333333);prs.slide_height=Inches(7.5);s=prs.slides.add_slide(prs.slide_layouts[6])
    def xp(v):return int(prs.slide_width*v/W)
    def yp(v):return int(prs.slide_height*v/H)
    s.shapes.add_picture(str(A/"background.png"),0,0,prs.slide_width,prs.slide_height)
    for x,y,w,h,f in CARDS:s.shapes.add_picture(str(A/f),xp(x),yp(y),xp(w),yp(h))
    for txt,x,y,w,h,size,col,b in TEXT:
        sh=s.shapes.add_textbox(xp(x),yp(y),xp(w),yp(h));f=sh.text_frame;f.clear();f.word_wrap=False
        f.margin_left=f.margin_right=f.margin_top=f.margin_bottom=0;f.vertical_anchor=MSO_ANCHOR.MIDDLE
        r=f.paragraphs[0].add_run();r.text=txt;r.font.name="DejaVu Sans";r.font.size=Pt(size*.6);r.font.bold=b;r.font.color.rgb=RGBColor(*col)
    div=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,xp(90),yp(757),xp(1510),yp(757));div.line.color.rgb=RGBColor(82,113,138);div.line.width=Pt(.6)
    prs.save(D/"LiquidGlass-one-slide.pptx")
    b=Image.open(A/"background.png").convert("RGBA");assets=[Image.open(A/c[-1]) for c in CARDS]
    def frame(i):
        im=b.copy()
        for (x,y,w,h,_),a in zip(CARDS,assets):
            if getattr(a,"is_animated",False):a.seek(i%a.n_frames)
            im.alpha_composite(a.convert("RGBA").resize((w,h),Image.Resampling.LANCZOS),(x,y))
        dr=ImageDraw.Draw(im)
        for txt,x,y,w,h,size,col,bold in TEXT:
            f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",size)
            box=dr.textbbox((0,0),txt,font=f)
            dr.text((x,y+(h-(box[3]-box[1]))/2-box[1]),txt,font=f,fill=col)
        dr.line((90,757,1510,757),fill=(82,113,138),width=1)
        return im.convert("RGB")
    frame(0).save(D/"LiquidGlass-one-slide.png")
    frames=[frame(i).resize((960,540),Image.Resampling.LANCZOS).quantize(colors=256) for i in range(assets[0].n_frames)]
    frames[0].save(D/"LiquidGlass-one-slide.gif",save_all=True,append_images=frames[1:],duration=80,loop=0,disposal=2,optimize=False)
    for a in assets:a.close()
    print("Single-slide PPTX, PNG and looping GIF created.")
if sys.argv[1]=="bg":bg()
elif sys.argv[1]=="assemble":assemble()
elif sys.argv[1]=="snapshot":
    Image.open(A/"background.png").resize((int(sys.argv[3]),int(sys.argv[4])),Image.Resampling.LANCZOS).save(sys.argv[2])
elif sys.argv[1]=="request":
    sys.path.insert(0,str(D.parent/"src"))
    from bridge import render_request
    print(json.dumps(render_request(json.load(sys.stdin))))
