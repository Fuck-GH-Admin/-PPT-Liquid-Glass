"""Experimental, host-independent keyframe bake: two glass droplets merge.

Uses the existing optical shader on a time-dependent distance field.
A fixed rectangular crop is composited with its original backdrop, so the
opaque delivery formats need no alpha-channel support from the host.
"""
import argparse, math, shutil, subprocess, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from glass import Glass

def ease(v):
    v=float(np.clip(v,0,1))
    return v*v*(3-2*v)

def rounded_rect(x,y,cx,cy,w,h,r):
    r=min(r,w*.5,h*.5)
    qx=np.abs(x-cx)-(w*.5-r)
    qy=np.abs(y-cy)-(h*.5-r)
    return np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r

def smooth_union(a,b,k):
    if k<=0:return np.minimum(a,b)
    h=np.maximum(k-np.abs(a-b),0)/k
    return np.minimum(a,b)-h*h*k*.25

def field(x,y,w,h,t):
    # 0..1: two separate rounded capsules travel inward and merge; final
    # interval settles into one rounded capsule (no seam or internal rim).
    # All dimensions are defined in pixels of a fixed composition area.
    s=min(w/760,h/360)
    cx=w*.5;cy=h*.5
    t=float(np.clip(t,0,1))
    a=ease(t/.75)
    d=(157-94*a)*s
    side=(126+35*a)*s
    height=(126+16*a)*s
    k=48*s
    u=rounded_rect(x,y,cx-d,cy,side,height,height*.49)
    v=rounded_rect(x,y,cx+d,cy,side,height,height*.49)
    joined=smooth_union(u,v,k)
    final=rounded_rect(x,y,cx,cy,300*s,142*s,71*s)
    mix=ease((t-.65)/.35)
    return (1-mix)*joined+mix*final

class MorphGlass(Glass):
    def morph(self,t,phase):
        self.sd=field(self.xx,self.yy,self.w,self.h,t)
        self.depth=np.maximum(-self.sd,0)
        self.rim=max(2, min(self.w/760,self.h/360)*26)
        self.t=np.clip(self.depth/self.rim,0,1)
        gy,gx=np.gradient(self.sd)
        n=np.maximum(np.hypot(gx,gy),1e-5)
        self.nx=gx/n;self.ny=gy/n
        self.alpha=np.clip(.5-self.sd,0,1)
        return self.frame(phase=phase,animate=True)

def bake(background,output,rect,fps=30,seconds=3.2):
    x,y,w,h=rect
    if w%2 or h%2:raise ValueError("Even crop dimensions required for H.264")
    if not 10<=fps<=60 or not 1<=seconds<=10:raise ValueError("Invalid timing")
    if w*h>1_000_000:raise ValueError("Crop too large for prototype")
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    with Image.open(background) as im:
        bg=im.convert("RGB")
        g=MorphGlass(bg,rect,"clear",strength=1.55)
        crop=bg.crop((x,y,x+w,y+h)).convert("RGBA")
    # hold briefly at endpoints and use a time-reversed path for a seamless loop.
    count=round(seconds*fps)
    gif=[]
    ff=shutil.which("ffmpeg")
    video=None
    if ff:
        video=subprocess.Popen([ff,"-hide_banner","-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24","-video_size",f"{w}x{h}","-framerate",str(fps),"-i","-","-an","-c:v","libx264","-preset","fast","-crf","17","-pix_fmt","yuv420p","-movflags","+faststart",str(output/"morph-bake.mp4")],stdin=subprocess.PIPE)
    try:
        for i in range(count):
            u=i/count
            t=ease((1-abs(2*u-1)-.08)/.84)
            frame=crop.copy()
            frame.alpha_composite(g.morph(t,phase=2*math.pi*u))
            rgb=frame.convert("RGB")
            if video:video.stdin.write(rgb.tobytes())
            if i%(max(1,fps//15))==0:
                gif.append(rgb.quantize(colors=256,dither=Image.Dither.FLOYDSTEINBERG))
            if i in (0,count//4,count//2):
                rgb.save(output/f"morph-{i:03d}.png")
        if video:
            video.stdin.close()
            if video.wait()!=0:raise RuntimeError("ffmpeg failed")
        dt=round((1000/fps*max(1,fps//15))/10)*10
        gif[0].save(output/"morph-bake.gif",save_all=True,append_images=gif[1:],duration=dt,loop=0,disposal=2,optimize=False)
    finally:
        if video and video.poll() is None:
            video.kill();video.wait()
    print("Rendered",count,"optical frames; GIF preview",len(gif),"frames; H.264",bool(video))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("background");p.add_argument("output")
    p.add_argument("--rect",nargs=4,type=int,default=(420,300,760,360))
    p.add_argument("--fps",type=int,default=30);p.add_argument("--seconds",type=float,default=3.2)
    a=p.parse_args();bake(a.background,a.output,a.rect,a.fps,a.seconds)
