"""Isolated appearance experiment: unchanged v0.3 baseline vs three optical variants.

All calculations in linear light. Original scenes, same geometry and
background for all variants. No third-party code or Apple image assets copied.
Not imported by either add-in.
"""
from pathlib import Path
import json, math, sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
D=Path(__file__).resolve().parent
ROOT=D.parents[1];sys.path.insert(0,str(ROOT/"src"))
from materials import Surface,material,sample,linear,srgb,rounded_field
OUT=D/"results";OUT.mkdir(exist_ok=True)
W,H=760,400
RECT=(65,126,465,148);ORB=(558,126,148,148)
VARIANTS=[
    ("A","Original v0.3","Unchanged crystal preset",None),
    ("B","Soft curve","Quartic profile; same peak refraction",dict(power=4.,band=.22,peak=None,dual=False,mirror=0.,blur=0.)),
    ("C","Polished crystal","Wide lensing; narrow twin highlights",dict(power=2.6,band=.34,peak=.17,dual=True,mirror=.18,blur=0.)),
    ("D","Luminous clear","Meniscus reflection; graded scattering",dict(power=2.7,band=.31,peak=.155,dual=True,mirror=.26,blur=.016)),
]
F="/usr/share/fonts/truetype/dejavu/DejaVuSans"
def font(s,b=False):return ImageFont.truetype(F+("-Bold" if b else "")+".ttf",s)
def text(d,xy,t,n,b=False,fill=(32,40,43)):d.text(xy,t,font=font(n,b),fill=fill,anchor="lt")
def sm(a,b,v):
    x=np.clip((v-a)/(b-a),0,1)
    return x*x*(3-2*x)
def backdrop(kind):
    y,x=np.mgrid[:H,:W].astype(np.float32); X=x/W;Y=y/H
    if kind=="light":
        # Same original artwork from the accepted clarity benchmark.
        src=Image.open(ROOT/"demo/clarity/backdrop.png").convert("RGB")
        return src.crop((120,184,1480,900)).resize((W,H),Image.Resampling.LANCZOS)
    # Original vivid artwork with broad warm and cool bands and high-contrast edges.
    a=np.zeros((H,W,3),np.float32)
    a[:]=[15,23,39] if kind=="dark" else [29,103,178]
    for cx,cy,sx,sy,col in [
        (.14,.80,.43,.5,[20,107,130] if kind=="dark" else [5,65,60]),
        (.87,.15,.44,.42,[47,13,78] if kind=="dark" else [5,27,53]),
        (.65,.9,.26,.28,[8,47,65])]:
        a+=np.exp(-((X-cx)/sx)**2-((Y-cy)/sy)**2)[...,None]*np.array(col,np.float32)
    for i,(offset,width,col1,col2) in enumerate([
        (0,.16,[37,151,167],[135,113,188]),
        (-.19,.075,[240,114,74],[238,156,94]),
        (.11,.042,[170,221,226],[224,209,246])]):
        curve=.70-.30*X+.13*np.sin(2*np.pi*(X*.75+.07))+offset
        z=(Y-curve)/width
        alpha=np.clip((1-np.abs(z))*45+.5,0,1)
        rgb=np.array(col1,np.float32)[None,None,:]*(1-X[...,None])+np.array(col2,np.float32)[None,None,:]*X[...,None]
        rgb=rgb+(255-rgb)*(.20*np.exp(-((z+.39)/.5)**2))[...,None]
        a=a*(1-alpha[...,None])+rgb*alpha[...,None]
    im=Image.fromarray(np.uint8(np.clip(a,0,255)),"RGB")
    d=ImageDraw.Draw(im)
    for i in range(5):
        d.arc((210-i*8,20-i*8,815+i*8,430+i*8),105,291,fill=(112,170,207) if kind=="dark" else (131,191,229),width=1)
    return im.filter(ImageFilter.GaussianBlur(.5))
def experimental_frame(g,opt):
    m=g.m;t=g.t;d=g.d;s=g.s
    # Generalized quarter-superellipse cross section: h(u)=[1-(1-u)^p]^(1/p).
    # Differentiate the height directly, then use Snell's law. Clamp evaluation
    # at the outer edge to avoid an infinite derivative and normalize peak shift.
    p=opt["power"]
    u=np.clip(t,.002,1);q=np.maximum(1-(1-u)**p,1e-6)
    slope=(1-u)**(p-1)*q**(1/p-1)
    theta=np.arctan(slope)
    oldtheta=np.arctan(3.7)
    baseline_peak=math.tan(oldtheta-math.asin(math.sin(oldtheta)/m.ior))*s*.22*.86*m.thickness
    peak=baseline_peak if opt["peak"] is None else s*opt["peak"]*m.thickness
    def bending(n):
        angle=np.arctan((1-.002)**(p-1)*(1-(1-.002)**p)**(1/p-1))
        top=math.tan(angle-math.asin(math.sin(angle)/m.ior))
        return np.tan(theta-np.arcsin(np.sin(theta)/n))/max(top,1e-6)*peak
    def coord(n):
        off=bending(n)
        # small center lens, same as original for fair B comparison
        center=.036*(n-1)*m.thickness
        return (g.x+g.xx-.5-g.nx*off-(g.xx-g.w/2)*center,
                g.y+g.yy-.5-g.ny*off-(g.yy-g.h/2)*center)
    bx,by=coord(m.ior);col=sample(g.bg,bx,by)
    for c,n in [(0,max(1,m.ior-m.dispersion)),(2,m.ior+m.dispersion)]:
        xx,yy=coord(n);col[...,c]=sample(g.bg,xx,yy)[...,c]
    if opt["blur"]:
        blur=linear(np.asarray(g.original.filter(ImageFilter.GaussianBlur(s*opt["blur"])),np.float32)/255)
        # diffuse only part of the curved shoulder; center and contour remain crisp
        mix=(.12+.42*np.exp(-((t-.38)/.34)**2))[...,None]
        col=col*(1-mix)+sample(blur,bx,by)*mix
    normal=g.nx*math.cos(-2.0)+g.ny*math.sin(-2.0)
    top=np.maximum(normal,0);bottom=np.maximum(-normal,0)
    fresnel=((m.ior-1)/(m.ior+1))**2
    outer=np.exp(-((d-1.1)/max(1.1,s*.007))**2)
    shoulder=np.exp(-((t-.22)/.29)**2)
    inner=np.exp(-((t-.8)/.12)**2)
    if not opt["dual"]:
        # Copy the existing mathematical lighting terms, not a third-party shader.
        shine=m.reflection*(fresnel*.10+.10*top*shoulder+.65*top**1.6*outer+.18*bottom**2*outer+.11*bottom*inner)
        shade=.115*bottom*shoulder+.052*bottom*outer
        col=col*(1-shade[...,None]);col=col+(1-col)*np.clip(shine[...,None],0,.9)
    else:
        # Reflection is a separate band from the displacement profile.
        # Thin contour, two opposed key-light lobes, weak interior echo.
        edge_width=max(.65,.0055*s)
        contour=np.exp(-((d-.95)/edge_width)**2)
        lip=np.exp(-((d-s*.036)/max(1.5,s*.022))**2)
        # Sample the surrounding scene outside the edge to produce
        # colored reflection and avoid a painted, uniformly white stroke.
        reflect_x=g.x+g.xx-.5+g.nx*(d+s*.14)
        reflect_y=g.y+g.yy-.5+g.ny*(d+s*.14)
        env=sample(g.bg,reflect_x,reflect_y)
        F=fresnel+(1-fresnel)*(1-np.cos(theta))**5
        weight=opt["mirror"]*np.clip(F*.8+.23*lip,0,.85)*np.exp(-d/(s*.075))
        col=col*(1-weight[...,None])+env*weight[...,None]
        # Soft studio light concentrated at the rim rather than uniform glow.
        key=top**4;counter=bottom**5
        spec=.64*key*contour+.34*counter*contour+.09*(key+counter)*lip+.04*top*shoulder
        darken=.10*bottom*lip+.028*(1-top)*shoulder
        echo=.035*bottom*np.exp(-((t-.7)/.20)**2)
        col*=1-darken[...,None]
        col=col+(1-col)*np.clip((spec+echo)[...,None],0,.8)
    rgba=np.concatenate([srgb(col),g.alpha[...,None]],axis=2)
    return Image.fromarray(np.uint8(np.clip(rgba*255+.5,0,255)),"RGBA"),float(peak/s)
def shadow(im,r):
    x,y,w,h=r;p=26
    yy,xx=np.mgrid[-p:h+p,-p:w+p].astype(np.float32)+.5
    sd=rounded_field(xx,yy,w,h,h*.5)
    m=np.clip(.5-rounded_field(xx,yy-5,w,h,h*.5),0,1)
    mask=Image.fromarray(np.uint8(m*255)).filter(ImageFilter.GaussianBlur(6.5))
    alpha=np.asarray(mask,np.float32)*.12*(1-np.clip(.5-sd,0,1))
    layer=Image.new("RGBA",mask.size,(28,34,40,0));layer.putalpha(Image.fromarray(np.uint8(alpha)))
    im.alpha_composite(layer,(x-p,y-p))
def render(bg,variant,kind):
    key,_,_,opt=variant
    im=bg.convert("RGBA")
    for r in (RECT,ORB):shadow(im,r)
    peaks=[]
    for r in (RECT,ORB):
        g=Surface(bg,r,material("crystal",{} if opt is None else {"bevel":opt["band"]}))
        if opt is None:
            frame=g.frame();pk=math.tan(math.atan(3.7)-math.asin(math.sin(math.atan(3.7))/g.m.ior))*.22*.86
        else:
            g.original=bg;frame,pk=experimental_frame(g,opt)
        peaks.append(pk)
        im.alpha_composite(frame,r[:2])
    d=ImageDraw.Draw(im)
    color=(32,39,42) if kind=="light" else (248,251,255)
    # Same foreground for every variant; no text included in backdrop.
    d.text((RECT[0]+RECT[2]/2,RECT[1]+RECT[3]/2-2),"Clarity",font=font(36,True),fill=color,anchor="mm")
    d.text((ORB[0]+ORB[2]/2,ORB[1]+ORB[3]/2-3),"+",font=font(51),fill=color,anchor="mm")
    return im.convert("RGB"),peaks[0]
def panel(kind):
    bg=backdrop(kind)
    bg.save(OUT/f"backdrop-{kind}.png")
    board=Image.new("RGB",(1600,1000),(246,247,247));d=ImageDraw.Draw(board)
    text(d,(32,23),"LIULI / OPTICAL QUALITY LAB",21,True,(83,94,98))
    text(d,(32,54),{"light":"Light studio","color":"Vivid environment","dark":"Dark environment"}[kind],39,True)
    records=[]
    for i,var in enumerate(VARIANTS):
        scene,peak=render(bg,var,kind)
        x=28+(i%2)*782;y=124+(i//2)*430
        board.paste(scene,(x,y))
        # Keep labels outside the compared geometry; every source region is identical.
        text(d,(x+5,y+8),var[0]+"  /  "+var[1],23,True,(27,38,43) if kind=="light" else (245,250,255))
        text(d,(x+5,y+37),var[2],15,False,(62,75,80) if kind=="light" else (223,239,252))
        scene.save(OUT/f"{kind}-{var[0]}.png")
        records.append({"variant":var[0],"peak_displacement_over_short_side":round(peak,4)})
    board.save(OUT/f"comparison-{kind}.jpg",quality=95,subsampling=0)
    return records
def zoom():
    out=Image.new("RGB",(1600,840),(246,247,247));d=ImageDraw.Draw(out)
    text(d,(32,25),"RIM DETAIL / SAME BACKDROP AND GEOMETRY",28,True)
    for i,var in enumerate(VARIANTS):
        im=Image.open(OUT/f"color-{var[0]}.png").crop((360,110,540,289)).resize((340,340),Image.Resampling.LANCZOS)
        x=36+i*390
        out.paste(im,(x,90));text(d,(x,445),var[0]+" / "+var[1],22,True)
        im2=Image.open(OUT/f"light-{var[0]}.png").crop((360,110,540,289)).resize((340,340),Image.Resampling.LANCZOS)
        out.paste(im2,(x,486))
    out.save(OUT/"rim-detail.jpg",quality=95,subsampling=0)
if __name__=="__main__":
    stats={k:panel(k) for k in ("light","color","dark")};zoom()
    # Validate fixed geometry and genuine change vs original.
    for kind in stats:
        a=np.asarray(Image.open(OUT/f"{kind}-A.png"),dtype=float)
        for var in VARIANTS[1:]:
            b=np.asarray(Image.open(OUT/f"{kind}-{var[0]}.png"),dtype=float)
            assert a.shape==b.shape
            assert np.mean(abs(a-b))>.1
            assert np.array_equal(a[:80],b[:80]),"Outside region changed"
    (OUT/"parameters.json").write_text(json.dumps({"base_commit":"9049a213dcfa07ca277dd7f056b562856c8b5d6cb76f913bf53f8d8d9b459fad","geometry":[RECT,ORB],"variants":[{"id":v[0],"name":v[1],"parameters":v[3]} for v in VARIANTS],"peak_estimates":stats},indent=2))
    print("12 controlled renderings, 3 comparison boards, 1 edge detail board; original renderer unchanged")
