"""Snapshot-based refractive liquid glass renderer, no proprietary assets."""
import argparse, math
from pose import Pose
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageDraw, ImageFont

PRESETS = {
    "clear": dict(radius=.26, bezel=.22, refraction=.38, blur=.7, tint=.075, light=.93, dispersion=1.15),
    "frost": dict(radius=.20, bezel=.18, refraction=.27, blur=4.0, tint=.22, light=.65, dispersion=.55),
    "blue": dict(radius=.22, bezel=.24, refraction=.43, blur=1.1, tint=.14, light=.85, dispersion=1.25),
}
def sample(img, x, y):
    h,w = img.shape[:2]
    x=np.clip(x,0,w-1.001); y=np.clip(y,0,h-1.001)
    ix=x.astype(np.int32); iy=y.astype(np.int32)
    fx=(x-ix)[...,None]; fy=(y-iy)[...,None]
    return (img[iy,ix]*(1-fx)+img[iy,ix+1]*fx)*(1-fy)+(img[iy+1,ix]*(1-fx)+img[iy+1,ix+1]*fx)*fy

class Glass:
    def __init__(self, background, rect, preset="clear", strength=1.0, radius=None, blur=None, tint=None, *, rotation=0):
        self.img=background.convert("RGB")
        self.x,self.y,self.w,self.h=map(int,rect)
        W,H=self.img.size
        if W<2 or H<2 or min(self.w,self.h)<8 or self.x<0 or self.y<0 or self.x+self.w>W or self.y+self.h>H:
            raise ValueError("Glass rectangle must lie inside the backdrop and be at least 8 pixels.")
        if self.w*self.h>4_000_000: raise ValueError("Glass rectangle too large.")
        if not 0<=strength<=2: raise ValueError("Strength must be 0..2.")
        self.pose=Pose(rect,(W,H),rotation)
        self.p=PRESETS[preset].copy()
        for k,v,lo,hi in (("radius",radius,0,.5),("blur",blur,0,24),("tint",tint,0,.65)):
            if v is not None:
                if not lo<=v<=hi: raise ValueError(f"{k} must be {lo}..{hi}")
                self.p[k]=v
        self.strength=strength; self.preset=preset
        s=min(self.w,self.h); self.s=s
        self.bg=np.asarray(self.img.filter(ImageFilter.GaussianBlur(self.p["blur"]*max(.65,s/180))),dtype=np.float32)/255
        yy,xx=np.mgrid[0:self.h,0:self.w].astype(np.float32)+.5
        self.xx=xx; self.yy=yy
        r=max(.5,s*self.p["radius"])
        qx=np.abs(xx-self.w/2)-(self.w/2-r)
        qy=np.abs(yy-self.h/2)-(self.h/2-r)
        self.sd=np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r
        depth=np.maximum(-self.sd,0)
        rim=max(2,s*self.p["bezel"])
        self.rim=rim
        self.t=np.clip(depth/rim,0,1)
        gy,gx=np.gradient(self.sd)
        norm=np.maximum(np.hypot(gx,gy),1e-5)
        self.nx=gx/norm; self.ny=gy/norm
        self.alpha=np.clip(.5-self.sd,0,1)
        self.depth=depth
    def frame(self, phase=0.0, animate=False):
        p=self.p; t=self.t; d=self.depth
        # Curved bezel: projected Snell refraction approximation through a glass slab.
        # theta falls to zero at the inner edge; avoid singular grazing rays.
        theta=np.arctan(2.8*(1-t)**1.45)
        refracted=np.arcsin(np.sin(theta)/1.48)
        offset=(np.tan(theta-refracted))*self.rim*p["refraction"]*self.strength
        angle=-2.23-self.pose.radians
        if animate:
            angle+=.55*math.sin(phase)
            wave=np.sin((self.xx/self.w*2.1+self.yy/self.h*.9)*2*math.pi-phase)
            offset*=1+.22*wave
        dx=-self.nx*offset; dy=-self.ny*offset
        bx=self.x+self.xx-.5+dx; by=self.y+self.yy-.5+dy
        col=sample(self.bg,*self.pose.samples(bx,by))
        disp=p["dispersion"]*self.strength*np.exp(-d/max(2,self.rim*.28))
        for c,sign in ((0,-1),(2,1)):
            col[...,c]=sample(self.bg,*self.pose.samples(bx+sign*self.nx*disp,by+sign*self.ny*disp))[...,c]
        tint=np.array([.84,.94,1] if self.preset=="blue" else [.97,.985,1],dtype=np.float32)
        col=col*(1-p["tint"])+tint*p["tint"]
        facing=self.nx*math.cos(angle)+self.ny*math.sin(angle)
        white=np.maximum(facing,0)**1.65
        dark=np.maximum(-facing,0)
        # Broad bevel, thin outer glint and inner reflected caustic.
        bevel=np.exp(-((t-.24)/.30)**2)
        edge=np.exp(-((d-1.35)/1.4)**2)
        caustic=np.exp(-((t-.83)/.12)**2)
        streak=.70+.30*np.cos(self.xx/self.w*math.pi-self.yy/self.h*1.5+phase)
        shine=p["light"]*(.23*white*bevel+.64*white*edge+.12*dark*caustic)*streak
        shade=.15*dark*bevel+.10*dark*edge
        col=col*(1-shade[...,None])
        col=col+(1-col)*np.clip(shine[...,None],0,.92)
        arr=np.concatenate([np.clip(col*255+.5,0,255),self.alpha[...,None]*255],axis=2).astype(np.uint8)
        return Image.fromarray(arr,"RGBA")

def gif_frame(im):
    # Reserve palette entry 255 exclusively for fully transparent pixels.
    a=np.array(im.getchannel("A"))
    q=im.convert("RGB").quantize(colors=255,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    pal=q.getpalette(); pal=(pal+[0]*768)[:768]; pal[765:768]=[0,0,0]
    idx=np.array(q); idx[a<128]=255
    out=Image.fromarray(idx,"P"); out.putpalette(pal); out.info["transparency"]=255
    return out

def render(background, output, rect, preset="clear", strength=1, radius=None, blur=None, tint=None, frames=24, fps=12, *, rotation=0):
    with Image.open(background) as bg:
        g=Glass(bg,rect,preset,strength,radius,blur,tint,rotation=rotation)
    out=Path(output)
    if out.suffix.lower()==".gif":
        if not 8<=frames<=60 or not 4<=fps<=30: raise ValueError("Invalid animation size/rate")
        if g.w*g.h*frames>25_000_000: raise ValueError("GIF render too large; lower resolution or frames")
        images=[gif_frame(g.frame(2*math.pi*i/frames,True)) for i in range(frames)]
        images[0].save(out,save_all=True,append_images=images[1:],duration=[10*(round((i+1)*100/fps)-round(i*100/fps)) for i in range(frames)],loop=0,disposal=2,transparency=255,optimize=False)
    else:
        g.frame().save(out,format="PNG")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("background");p.add_argument("output")
    p.add_argument("x",type=int);p.add_argument("y",type=int);p.add_argument("width",type=int);p.add_argument("height",type=int)
    p.add_argument("--preset",choices=PRESETS,default="clear")
    p.add_argument("--strength",type=float,default=1);p.add_argument("--radius",type=float)
    p.add_argument("--blur",type=float);p.add_argument("--tint",type=float)
    p.add_argument("--frames",type=int,default=24);p.add_argument("--fps",type=int,default=12)
    p.add_argument('--rotation',type=float,default=0)
    a=p.parse_args()
    render(a.background,a.output,(a.x,a.y,a.width,a.height),a.preset,a.strength,a.radius,a.blur,a.tint,a.frames,a.fps,rotation=a.rotation)
if __name__=="__main__": main()
