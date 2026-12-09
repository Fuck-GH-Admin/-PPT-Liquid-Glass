"""C/D presentation samples. Experimental worktree only; no production imports changed."""
from pathlib import Path
import sys, math, json, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
import compare
from materials import Surface, material, rounded_field, sample, linear, srgb, rgb

D=Path(__file__).resolve().parent; ROOT=compare.ROOT
OUT=D/"samples"; OUT.mkdir(exist_ok=True)
W,H=1600,900
OPTIONS={v[0]:v[3] for v in compare.VARIANTS if v[0] in ("C","D")}
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans"
DARK=(29,35,39); MUTED=(73,83,88); WHITE=(248,251,255); LIGHT=(206,224,233)
def font(size,bold=False):return ImageFont.truetype(FONT+("-Bold" if bold else "")+".ttf",size)
def mask_shape(w,h,kind):
    k=4; ww,hh=w*k,h*k
    im=Image.new("L",(ww,hh)); d=ImageDraw.Draw(im);cx,cy=ww/2,hh/2
    if kind=="ring":
        d.ellipse((2,2,ww-3,hh-3),fill=255)
        r=.24*min(ww,hh);d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=0)
    else:
        ts=np.linspace(0,2*np.pi,480,endpoint=False)
        if kind=="heart":
            pts=[(cx+16*math.sin(t)**3*ww/35,cy-(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))*hh/35+.055*hh) for t in ts]
        elif kind=="flower":
            pts=[(cx+ww*(.415+.066*math.cos(5*t))*math.cos(t),cy+hh*(.415+.066*math.cos(5*t))*math.sin(t)) for t in ts]
        elif kind=="drop":
            pts=[(cx+ww*(.35+.12*math.sin(t))*math.cos(t),cy+.49*hh*math.sin(t)) for t in ts]
        elif kind=="star":
            pts=[(cx+min(ww,hh)*(.47 if i%2==0 else .245)*math.cos(-math.pi/2+i*math.pi/5),cy+min(ww,hh)*(.47 if i%2==0 else .245)*math.sin(-math.pi/2+i*math.pi/5)) for i in range(10)]
        elif kind=="blob":
            pts=[(cx+ww*(.42+.06*math.sin(3*t+.5)+.035*math.cos(2*t))*math.cos(t),cy+hh*(.42+.06*math.sin(3*t+.5)+.035*math.cos(2*t))*math.sin(t)) for t in ts]
        else:raise ValueError(kind)
        d.polygon(pts,fill=255)
    return im.resize((w,h),Image.Resampling.LANCZOS)
def optical(g,opt):
    """Same C/D formula as compare.experimental_frame, with colored transmission
    inserted BEFORE reflection. For crystal, use the original routine verbatim."""
    m=g.m
    if m.color=="#FFFFFF" and m.color2=="#FFFFFF":
        return compare.experimental_frame(g,opt)[0]
    t,d,s=g.t,g.d,g.s;p=opt["power"]
    u=np.clip(t,.002,1);q=np.maximum(1-(1-u)**p,1e-6)
    theta=np.arctan((1-u)**(p-1)*q**(1/p-1))
    angle=np.arctan((1-.002)**(p-1)*(1-(1-.002)**p)**(1/p-1))
    peak=s*opt["peak"]*m.thickness
    top_disp=math.tan(angle-math.asin(math.sin(angle)/m.ior))
    def coord(n):
        off=np.tan(theta-np.arcsin(np.sin(theta)/n))/max(top_disp,1e-6)*peak
        center=.036*(n-1)*m.thickness
        return (g.x+g.xx-.5-g.nx*off-(g.xx-g.w/2)*center,g.y+g.yy-.5-g.ny*off-(g.yy-g.h/2)*center)
    bx,by=coord(m.ior);col=sample(g.bg,bx,by)
    for c,n in [(0,max(1,m.ior-m.dispersion)),(2,m.ior+m.dispersion)]:
        xx,yy=coord(n);col[...,c]=sample(g.bg,xx,yy)[...,c]
    if opt["blur"]:
        blur=linear(np.asarray(g.original.filter(ImageFilter.GaussianBlur(s*opt["blur"])),np.float32)/255)
        mix=(.12+.42*np.exp(-((t-.38)/.34)**2))[...,None]
        col=col*(1-mix)+sample(blur,bx,by)*mix
    # Retain existing colored transmission model, rather than overlaying paint.
    mix=np.clip(.72*g.xx/g.w+.28*g.yy/g.h,0,1)
    trans=np.clip(rgb(m.color)[None,None,:]*(1-mix[...,None])+rgb(m.color2)[None,None,:]*mix[...,None],.025,1)
    refr=np.arcsin(np.sin(theta)/m.ior)
    path=m.density*m.thickness*(.72+.28*np.sin(t*np.pi/2))/np.maximum(np.cos(refr),.5)
    col*=np.power(trans,path[...,None])
    normal=g.nx*math.cos(-2.0)+g.ny*math.sin(-2.0);top=np.maximum(normal,0);bottom=np.maximum(-normal,0)
    fresnel=((m.ior-1)/(m.ior+1))**2
    shoulder=np.exp(-((t-.22)/.29)**2)
    contour=np.exp(-((d-.95)/max(.65,.0055*s))**2)
    lip=np.exp(-((d-s*.036)/max(1.5,s*.022))**2)
    env=sample(g.bg,g.x+g.xx-.5+g.nx*(d+s*.14),g.y+g.yy-.5+g.ny*(d+s*.14))
    F=fresnel+(1-fresnel)*(1-np.cos(theta))**5
    weight=opt["mirror"]*np.clip(F*.8+.23*lip,0,.85)*np.exp(-d/(s*.075))
    col=col*(1-weight[...,None])+env*weight[...,None]
    key=top**4;counter=bottom**5
    spec=.64*key*contour+.34*counter*contour+.09*(key+counter)*lip+.04*top*shoulder
    darken=.10*bottom*lip+.028*(1-top)*shoulder
    echo=.035*bottom*np.exp(-((t-.7)/.20)**2)
    col*=1-darken[...,None];col=col+(1-col)*np.clip((spec+echo)[...,None],0,.8)
    return Image.fromarray(np.uint8(np.clip(np.concatenate([srgb(col),g.alpha[...,None]],axis=2)*255+.5,0,255)),"RGBA")
def shadow(rect,mask):
    x,y,w,h=rect;pad=36
    a=Image.new("L",(w+2*pad,h+2*pad));a.paste(mask,(pad,pad+6))
    interior=Image.new("L",a.size);interior.paste(mask,(pad,pad))
    alpha=np.asarray(a.filter(ImageFilter.GaussianBlur(9)),np.float32)*.13*(1-np.asarray(interior,np.float32)/255)
    layer=Image.new("RGBA",a.size,(26,31,35,0));layer.putalpha(Image.fromarray(np.uint8(alpha)))
    return layer,(x-pad,y-pad,w+2*pad,h+2*pad)

# Same original studio artwork and same source pixels for both sample decks.
backgrounds={
 "light":Image.open(ROOT/"demo/clarity/backdrop.png").convert("RGB").resize((W,H),Image.Resampling.LANCZOS),
 "dark":compare.backdrop("dark").resize((W,H),Image.Resampling.LANCZOS).point(lambda x:round(x*.65)),
 "palette":Image.open(ROOT/"demo/liuli/studio.png").convert("RGB").resize((W,H),Image.Resampling.LANCZOS),
 "shapes":Image.open(ROOT/"demo/clarity/backdrop.png").convert("RGB").resize((W,H),Image.Resampling.LANCZOS),
}
class Deck:
    def __init__(self,variant):
        self.variant=variant;self.opt=OPTIONS[variant]
        self.dir=OUT/variant;self.dir.mkdir(exist_ok=True)
        self.p=Presentation();self.p.slide_width=Inches(13.333333);self.p.slide_height=Inches(7.5)
        self.manifest=[];self.count=0
    def xy(self,r):
        x,y,w,h=r;return tuple(round(z*9525*1.0) for z in (x,y,w,h))
    def xp(self,x):return round(self.p.slide_width*x/W)
    def yp(self,y):return round(self.p.slide_height*y/H)
    def pic(self,file,r):
        x,y,w,h=r;return self.slide.shapes.add_picture(str(file),self.xp(x),self.yp(y),self.xp(w),self.yp(h))
    def image(self,im,r,role):
        file=self.dir/f"p{self.page_no}-{self.count:03}-{role}.png";self.count+=1
        im.save(file);self.pic(file,r)
        if im.mode=="RGBA":self.canvas.alpha_composite(im,r[:2])
        else:self.canvas.paste(im,r[:2])
    def page(self,key):
        self.page_no=len(self.p.slides)+1;self.count=0
        self.bg=backgrounds[key];self.canvas=self.bg.convert("RGBA")
        self.slide=self.p.slides.add_slide(self.p.slide_layouts[6])
        self.image(self.bg,(0,0,W,H),"background")
        self.info={"page":self.page_no,"background":key,"glass":[],"text":[]};self.manifest.append(self.info)
    def text(self,value,x,y,w,h,size,b=False,c=DARK,align="left"):
        sh=self.slide.shapes.add_textbox(self.xp(x),self.yp(y),self.xp(w),self.yp(h));f=sh.text_frame;f.clear()
        f.margin_left=f.margin_right=f.margin_top=f.margin_bottom=0;f.word_wrap=False;f.vertical_anchor=MSO_ANCHOR.MIDDLE
        p=f.paragraphs[0];p.alignment={"left":PP_ALIGN.LEFT,"center":PP_ALIGN.CENTER,"right":PP_ALIGN.RIGHT}[align]
        r=p.add_run();r.text=value;r.font.name="DejaVu Sans";r.font.size=Pt(size*.6);r.font.bold=b;r.font.color.rgb=RGBColor(*c)
        d=ImageDraw.Draw(self.canvas);ff=font(size,b);bb=d.textbbox((0,0),value,font=ff);tw=bb[2]-bb[0];th=bb[3]-bb[1]
        if tw>w:raise ValueError(f"Text overflow: {value}, {tw}>{w}")
        tx=x if align=="left" else x+(w-tw)/2 if align=="center" else x+w-tw
        d.text((tx-bb[0],y+(h-th)/2-bb[1]),value,font=ff,fill=c)
        self.info["text"].append([value,x,y,w,h,size,b,list(c),align])
    def glass(self,rect,preset="crystal",shape=None,overrides=None):
        x,y,w,h=rect
        m=material(preset,{**(overrides or {}),"bevel":self.opt["band"]})
        if shape:mask=mask_shape(w,h,shape)
        else:
            yy,xx=np.mgrid[:h,:w].astype(np.float32)+.5
            mask=Image.fromarray(np.uint8(np.clip(.5-rounded_field(xx,yy,w,h,m.radius*min(w,h)),0,1)*255+.5))
        sh,shrect=shadow(rect,mask);self.image(sh,shrect,"shadow")
        g=Surface(self.bg,rect,m,mask if shape else None);g.original=self.bg
        im=optical(g,self.opt);self.image(im,rect,"glass")
        assert np.array_equal(np.asarray(im)[:,:,3],np.asarray(mask))
        self.info["glass"].append({"rect":rect,"preset":preset,"shape":shape,"overrides":overrides or {}})
    def header(self,title,sub,dark=False):
        c=WHITE if dark else DARK;mut=LIGHT if dark else MUTED
        self.text("LIULI / MATERIAL DESIGN STUDY",75,42,1100,28,18,True,mut)
        self.text(title,72,84,1456,88,68,True,c)
        self.text(sub,78,179,1440,44,26,False,mut)
        self.text("OPTICAL STUDIES",78,847,900,24,17,True,mut)
        self.text(f"{self.page_no:02d} / 04",1250,844,275,28,19,True,mut,"right")
    def finish(self):
        self.canvas.convert("RGB").save(self.dir/f"page-{self.page_no}.jpg",quality=95,subsampling=0)
    def build(self):
        self.page("light")
        self.glass((180,355,950,224))
        self.glass((1170,365,204,204))
        self.header("Light, held in form.","Transparent surfaces. Rounded depth. A quiet optical presence.")
        self.text("Clarity",215,402,880,90,78,True,DARK,"center")
        self.text("A clear optical surface",215,505,880,37,28,False,MUTED,"center")
        self.text("+",1170,393,204,145,106,False,DARK,"center")
        self.finish()

        self.page("dark")
        self.glass((90,302,890,350),overrides={"radius":.32})
        self.glass((1030,302,480,154))
        self.glass((1030,498,480,154))
        self.header("A surface that moves with light.","An interface concept: clear hierarchy, restrained color and polished edges.",True)
        self.text("01 / MATERIAL",140,343,790,32,21,True,LIGHT)
        self.text("Liquid Glass",136,407,794,90,75,True,WHITE)
        self.text("Refracted light, not painted transparency.",140,530,785,40,27,False,WHITE)
        self.text("Optical depth",1065,335,410,55,38,True,WHITE,"center")
        self.text("Clear transmission",1065,398,410,27,21,False,LIGHT,"center")
        self.text("Soft reflection",1065,531,410,55,38,True,WHITE,"center")
        self.text("A rounded optical edge",1065,594,410,27,21,False,LIGHT,"center")
        self.finish()

        self.page("palette")
        labels=[("Amber","amber"),("Jade","jade"),("Amethyst","amethyst"),("Aquamarine","aquamarine"),("Rose","rose"),("Aurora","aurora")]
        for i,(label,preset) in enumerate(labels):
            cx=300+(i%3)*500;cy=330+(i//3)*300
            self.glass((cx-182,cy-79,364,158),preset)
        self.header("Color, carried by light.","Six colored transmission materials with the same experimental optical model.")
        for i,(label,preset) in enumerate(labels):
            cx=300+(i%3)*500;cy=330+(i//3)*300
            self.text(label,cx-230,cy+96,460,42,33,True,DARK,"center")
        self.finish()

        self.page("shapes")
        shapes=[("Ring","aquamarine","ring"),("Heart","rose","heart"),("Petal","amethyst","flower"),("Star","amber","star"),("Droplet","jade","drop"),("Freeform","aurora","blob")]
        # Compact group on the shared sculptural background, with clear margin for labels.
        for i,(label,preset,shape) in enumerate(shapes):
            cx=300+(i%3)*500;cy=330+(i//3)*290
            self.glass((cx-100,cy-100,200,200),preset,shape)
        self.header("A material, not a rectangle.","Closed paths, curved silhouettes and transparent cutouts.")
        for i,(label,preset,shape) in enumerate(shapes):
            cx=300+(i%3)*500;cy=330+(i//3)*290
            self.text(label,cx-225,cy+112,450,42,31,True,DARK,"center")
        self.finish()
        # Two independent decks with identical native text and geometry.
        name="C-Polished-Crystal.pptx" if self.variant=="C" else "D-Luminous-Clear.pptx"
        self.p.save(OUT/name)
        with zipfile.ZipFile(OUT/name) as z:assert z.testzip() is None
        verify=Presentation(OUT/name);assert len(verify.slides)==4
        assert sum(1 for s in verify.slides for sh in s.shapes if sh.has_text_frame and sh.text)==sum(len(p["text"]) for p in self.manifest)
        return self.manifest

if __name__=="__main__":
    a=Deck("C").build();b=Deck("D").build()
    assert a==b,"Scene or text geometry differs between variants"
    for i in range(1,5):
        board=Image.new("RGB",(1600,1020),(246,247,248));draw=ImageDraw.Draw(board)
        draw.text((24,15),"LIULI  /  C vs D  /  APPLICATION STUDY",font=font(23,True),fill=MUTED)
        for j,v in enumerate(("C","D")):
            x=16+j*794
            draw.text((x,67),"C / Polished Crystal" if v=="C" else "D / Luminous Clear",font=font(27,True),fill=DARK)
            scene=Image.open(OUT/v/f"page-{i}.jpg").resize((774,435),Image.Resampling.LANCZOS)
            board.paste(scene,(x,113))
            # Show an unscaled close-up of representative geometry on each page.
            rr=a[i-1]["glass"][0]["rect"];xx,yy,w,h=rr
            cx=xx+w//2; crop=Image.open(OUT/v/f"page-{i}.jpg").crop((max(0,cx-340),max(0,yy-25),min(W,cx+340),min(H,yy+h+25)))
            crop.thumbnail((774,390),Image.Resampling.LANCZOS)
            board.paste(crop,(x+(774-crop.width)//2,574+(390-crop.height)//2))
        board.save(OUT/f"compare-{i}.jpg",quality=95,subsampling=0)
    (OUT/"manifest.json").write_text(json.dumps({"base_experiment":"80244df","variants":OPTIONS,"shared_scenes":a,"notes":"Static offline render samples. Color extension applies existing absorption before experimental reflection."},indent=2))
    print("Created 2 decks, 4 pages each, matching scene manifests and editable text; 4 comparison boards.")
