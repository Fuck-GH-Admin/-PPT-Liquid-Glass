"""Parameterized, snapshot-based optical materials and arbitrary shape masks.

Thickness is relative to the short side, not a real world length. This is an
approximate refractive surface renderer, not a ray-traced optical simulation.
"""
from dataclasses import dataclass, replace, fields
from pathlib import Path
import argparse, json, math, re
import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import distance_transform_edt, gaussian_filter

@dataclass(frozen=True)
class Material:
    thickness: float = 1.0
    ior: float = 1.48
    bevel: float = .22
    roughness: float = .025
    color: str = "#FFFFFF"
    color2: str = "#FFFFFF"
    density: float = .65
    dispersion: float = .008
    reflection: float = .85
    radius: float = .5

PRESETS={
 "crystal":Material(),
 "thin":Material(thickness=.32,bevel=.11,reflection=.72),
 "thick":Material(thickness=1.65,bevel=.32,ior=1.52),
 "diamond":Material(thickness=1.2,ior=2.1,bevel=.25,dispersion=.018),
 "amber":Material(color="#ECA248",color2="#FFDDA2",density=.88,thickness=1.15,ior=1.51),
 "jade":Material(color="#48BFA1",color2="#B4EBC9",density=.88,thickness=1.16,ior=1.52,roughness=.06),
 "amethyst":Material(color="#9877CB",color2="#DCC5FF",density=.84,thickness=1.18,ior=1.54),
 "aquamarine":Material(color="#56BBD5",color2="#BAF5E9",density=.85,thickness=1.14,ior=1.5),
 "rose":Material(color="#DB8299",color2="#FFD1C5",density=.82,thickness=1.1,ior=1.5),
 "aurora":Material(color="#66C9B1",color2="#CE91E7",density=.88,thickness=1.25,ior=1.55,dispersion=.014),
 "smoke":Material(color="#778C99",color2="#C2C9CE",density=.8,thickness=1.15,ior=1.52),
 "satin":Material(roughness=.48,thickness=1.05,bevel=.23,reflection=.65),
}
RANGES={"thickness":(.05,3),"ior":(1,2.4),"bevel":(.035,.5),"roughness":(0,1),
        "density":(0,2),"dispersion":(0,.04),"reflection":(0,1.5),"radius":(0,.5)}
def material(preset="crystal", overrides=None):
    if preset not in PRESETS: raise ValueError("Unknown material preset")
    if overrides is None:overrides={}
    if not isinstance(overrides,dict):raise ValueError("Expected material options object")
    for k,v in overrides.items():
        if k in ("color","color2"):
            if not isinstance(v,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",v):raise ValueError("Invalid color")
        elif k in RANGES:
            lo,hi=RANGES[k]
            if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError("Invalid "+k)
        else:raise ValueError("Unknown material property "+k)
    # A single user-selected color is uniform unless a second color is provided.
    if "color" in overrides and "color2" not in overrides:overrides={**overrides,"color2":overrides["color"]}
    return replace(PRESETS[preset],**overrides)
def rgb(hexcode):
    return np.array([int(hexcode[i:i+2],16)/255 for i in (1,3,5)],np.float32)
def linear(a):
    return np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
def srgb(a):
    a=np.clip(a,0,1)
    return np.where(a<=.0031308,a*12.92,1.055*a**(1/2.4)-.055)
def sample(img,x,y):
    h,w=img.shape[:2]
    x=np.clip(x,0,w-1.001).astype(np.float32);y=np.clip(y,0,h-1.001).astype(np.float32)
    ix=x.astype(np.int32);iy=y.astype(np.int32)
    a=(x-ix.astype(np.float32))[...,None];b=(y-iy.astype(np.float32))[...,None]
    return (img[iy,ix]*(1-a)+img[iy,ix+1]*a)*(1-b)+(img[iy+1,ix]*(1-a)+img[iy+1,ix+1]*a)*b
def rounded_field(xx,yy,w,h,r):
    qx=np.abs(xx-w/2)-(w/2-r)
    qy=np.abs(yy-h/2)-(h/2-r)
    return np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r
def mask_field(mask,w,h):
    if mask.size!=(w,h):raise ValueError("Mask dimensions do not match glass rectangle")
    alpha=np.asarray(mask.convert("L"),np.float32)/255
    inside=alpha>=.5
    if inside.sum()<16:raise ValueError("Mask contains no usable closed shape")
    padded=np.pad(inside,2,constant_values=False)
    d=distance_transform_edt(~padded)-distance_transform_edt(padded)
    d=d[2:-2,2:-2].astype(np.float32)
    d-=np.sign(d)*.5
    # Retain antialiased coverage; smooth only normals and interior distance.
    partial=(alpha>0)&(alpha<1)
    d[partial]=.5-alpha[partial]
    return d,alpha
def slide_mask(mask,rect,slide_size,*,wps_export=False):
    """Validate isolated white-on-black full-slide export, then crop."""
    if mask.size!=slide_size:raise ValueError("Mask slide dimensions differ from backdrop")
    a=np.array(mask.convert("RGB"))
    if np.max(np.ptp(a,axis=2))>5:raise ValueError("Mask export must be monochrome")
    x,y,w,h=rect
    width,height=slide_size
    if wps_export and (x+w<width or y>0 or y+h<height):
        # WPS can pad the export with up to two solid-white columns. The shape
        # cannot account for a full-height white border outside its bounds.
        border=0
        for column in range(1,min(3,width)):
            if not np.all(a[:,-column]==255):break
            border=column
        if border and not np.all(a[:,-border-1]==255):
            a[:,-border:]=a[:,-border-1:-border]
    outside=a[:,:,0].copy();outside[y:y+h,x:x+w]=0
    if np.count_nonzero(outside>16)>max(20,w+h):raise ValueError("Mask export includes objects outside selected shape")
    return Image.fromarray(a).convert("L").crop((x,y,x+w,y+h))
class Surface:
    def __init__(self,background,rect,m,mask=None):
        self.m=m
        self.x,self.y,self.w,self.h=map(int,rect)
        x,y,w,h=self.x,self.y,self.w,self.h
        W,H=background.size
        if W<2 or H<2 or x<0 or y<0 or min(w,h)<8 or x+w>W or y+h>H or W*H>4_000_000 or w*h>1_600_000:
            raise ValueError("Material rectangle or background too large / outside slide")
        self.s=min(w,h)
        yy,xx=np.mgrid[:h,:w].astype(np.float32)+.5
        self.xx=xx;self.yy=yy
        if mask is None:
            sd=rounded_field(xx,yy,w,h,max(.1,m.radius*self.s))
            self.alpha=np.clip(.5-sd,0,1)
        else:sd,self.alpha=mask_field(mask,w,h)
        self.d=np.maximum(-sd,0)
        # Thin features of custom outlines (e.g. a ring) receive a smaller local bevel.
        cap=max(2,float(np.max(self.d)))
        self.rim=min(max(2,self.s*m.bevel),cap*.9)
        self.t=np.clip(self.d/self.rim,0,1)
        gy,gx=np.gradient(gaussian_filter(sd,.65) if mask is not None else sd)
        n=np.maximum(np.hypot(gx,gy),1e-5)
        self.nx=gx/n;self.ny=gy/n
        radius=.55+m.roughness**1.4*self.s*.075
        self.bg=linear(np.asarray(background.convert("RGB").filter(ImageFilter.GaussianBlur(radius)),np.float32)/255)
    def frame(self,phase=0,animate=False):
        m=self.m;t=self.t;d=self.d
        theta=np.arctan(3.7*(1-t)**1.5)
        sini=np.sin(theta)
        refr=np.arcsin(np.clip(sini/m.ior,-1,1))
        # Thickness scales lateral displacement independently of edge width.
        depth=m.thickness*self.rim*.86
        angle=-2.0+(.3*math.sin(phase) if animate else 0)
        wave=1+.12*np.sin(self.xx/self.w*2*math.pi+self.yy/self.h*2-phase) if animate else 1
        def coords(ior):
            r=np.arcsin(np.clip(sini/ior,-1,1))
            off=np.tan(theta-r)*depth*wave
            lens=.036*(ior-1)*m.thickness
            return self.x+self.xx-.5-self.nx*off-(self.xx-self.w/2)*lens,self.y+self.yy-.5-self.ny*off-(self.yy-self.h/2)*lens
        bx,by=coords(m.ior);col=sample(self.bg,bx,by)
        if m.dispersion>0 and m.ior>1:
            for c,n in [(0,max(1,m.ior-m.dispersion)),(2,min(2.5,m.ior+m.dispersion))]:
                a,b=coords(n);col[...,c]=sample(self.bg,a,b)[...,c]
        # Beer–Lambert-style colored transmission in linear light. color describes
        # per-channel transmission at unit absorption depth, not an overlay fill.
        mix=np.clip(.72*self.xx/self.w+.28*self.yy/self.h,0,1)
        trans=np.clip(rgb(m.color)[None,None,:]*(1-mix[...,None])+rgb(m.color2)[None,None,:]*mix[...,None],.025,1)
        path=m.density*m.thickness*(.72+.28*np.sin(t*np.pi/2))/np.maximum(np.cos(refr),.5)
        col*=np.power(trans,path[...,None])
        # Directional Fresnel-inspired edge highlights; transparent center.
        contrast=min(1.6,((m.ior-1)/.48)**.75) if m.ior>1 else 0
        facing=self.nx*math.cos(angle)+self.ny*math.sin(angle)
        top=np.maximum(facing,0);bottom=np.maximum(-facing,0)
        fresnel=((m.ior-1)/(m.ior+1))**2
        outer=np.exp(-((d-1.1)/max(1.1,self.s*.007))**2)
        shoulder=np.exp(-((t-.22)/.29)**2)
        inner=np.exp(-((t-.8)/.12)**2)
        shine=contrast*m.reflection*(fresnel*.10+.10*top*shoulder+.65*top**1.6*outer+.18*bottom**2*outer+.11*bottom*inner)
        shade=contrast*(.115*bottom*shoulder+.052*bottom*outer)
        col=col*(1-shade[...,None])
        col=col+(1-col)*np.clip(shine[...,None],0,.9)
        result=np.concatenate([srgb(col),self.alpha[...,None]],axis=2)
        return Image.fromarray(np.uint8(np.clip(result*255+.5,0,255)),"RGBA")

def render_material(background,output,rect,preset="crystal",overrides=None,mask=None,frames=24,fps=12,*,wps_export=False):
    with Image.open(background) as im:
        im=im.convert("RGB")
        maskimg=None
        if mask is not None:
            with Image.open(mask) as mi:maskimg=slide_mask(mi,rect,im.size,wps_export=wps_export)
        g=Surface(im,rect,material(preset,overrides),maskimg)
    out=Path(output)
    if out.suffix.lower()==".gif":
        if type(frames)!=int or type(fps)!=int or not 8<=frames<=60 or not 4<=fps<=30 or g.w*g.h*frames>25_000_000:raise ValueError("Animation limit exceeded")
        from glass import gif_frame
        imgs=[gif_frame(g.frame(i*2*math.pi/frames,True)) for i in range(frames)]
        imgs[0].save(out,save_all=True,append_images=imgs[1:],duration=round(1000/fps/10)*10,loop=0,disposal=2,transparency=255,optimize=False)
    elif out.suffix.lower()==".png":g.frame().save(out)
    else:raise ValueError("Expected PNG or GIF output")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("background");p.add_argument("output");p.add_argument("rect",nargs=4,type=int)
    p.add_argument("--preset",choices=PRESETS,default="crystal");p.add_argument("--mask")
    p.add_argument("--options-json",default="{}");p.add_argument("--frames",type=int,default=24);p.add_argument("--fps",type=int,default=12)
    for k,(lo,hi) in RANGES.items():p.add_argument("--"+k,type=float)
    p.add_argument("--color");p.add_argument("--color2")
    a=p.parse_args();opts=json.loads(a.options_json)
    for k in (*RANGES,"color","color2"):
        v=getattr(a,k)
        if v is not None:opts[k]=v
    render_material(a.background,a.output,a.rect,a.preset,opts,a.mask,a.frames,a.fps)
