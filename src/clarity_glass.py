"""Neutral clear glass reference material; no dependency on a slide host.

A rounded signed-distance field is evaluated against the actual backdrop.
The optical bevel is approximated from its normal and a curved thickness
profile. Reflection is directional and achromatic, not an outer neon glow.
This is an experimental appearance reference, not Apple's renderer.
"""
import numpy as np
from PIL import Image, ImageFilter
from glass import sample

def distance(x,y,w,h,r):
    qx=np.abs(x-w/2)-(w/2-r)
    qy=np.abs(y-h/2)-(h/2-r)
    return np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r

def surface(background,rect,radius=.48,bevel=.19,strength=1.0):
    x,y,w,h=map(int,rect)
    if x<0 or y<0 or w<8 or h<8 or x+w>background.width or y+h>background.height:
        raise ValueError("Invalid surface bounds")
    s=min(w,h)
    yy,xx=np.mgrid[:h,:w].astype(np.float32)+.5
    sd=distance(xx,yy,w,h,radius*s)
    d=np.maximum(-sd,0)
    rim=s*bevel
    t=np.clip(d/rim,0,1)
    gy,gx=np.gradient(sd);norm=np.maximum(np.hypot(gx,gy),1e-6)
    nx,ny=gx/norm,gy/norm
    # Curved bevel: steep incidence at the outside, tangent to the flat center.
    angle=np.arctan(3.8*(1-t)**1.55)
    transmitted=np.arcsin(np.sin(angle)/1.48)
    offset=np.tan(angle-transmitted)*rim*.94*strength
    # Small continuous lens power in the center; the bevel supplies the strong bending.
    px=x+xx-.5-(xx-w/2)*.018-nx*offset
    py=y+yy-.5-(yy-h/2)*.018-ny*offset
    rgb=np.asarray(background.convert("RGB").filter(ImageFilter.GaussianBlur(.65)),dtype=np.float32)/255
    col=sample(rgb,px,py)
    # Chromatic separation is intentionally subpixel / barely visible.
    disp=.9*strength*np.exp(-d/max(2,rim*.29))
    col[...,0]=sample(rgb,px-nx*disp,py-ny*disp)[...,0]
    col[...,2]=sample(rgb,px+nx*disp,py+ny*disp)[...,2]
    # Fresnel-like reflectivity near the curved rim; center remains clear.
    normalLight=np.clip(-.42*nx-.91*ny,-1,1)
    upper=np.maximum(normalLight,0)
    lower=np.maximum(-normalLight,0)
    outer=np.exp(-((d-1.2)/1.55)**2)
    shoulder=np.exp(-((t-.21)/.26)**2)
    inner=np.exp(-((t-.79)/.095)**2)
    # Tiny soft ambient reflection plus narrow, directional edge streaks.
    shine=.027+.14*upper*shoulder+.72*upper**1.5*outer+.23*lower**2*outer+.15*inner*(.3+.7*lower)
    shade=.17*lower*shoulder+.085*lower*outer+.018*(1-t)
    # Achromatic highlights preserve the hue borrowed from the scene.
    col=col*(1-shade[...,None])
    col=col+(1-col)*np.clip(shine[...,None],0,.94)
    alpha=np.clip(.5-sd,0,1)
    rgba=np.concatenate([np.clip(col,0,1),alpha[...,None]],axis=2)
    return Image.fromarray(np.uint8(np.clip(rgba*255+.5,0,255)),"RGBA")

def shadow(canvas,rect,radius=.48):
    x,y,w,h=map(int,rect)
    s=min(w,h); margin=int(s*.22)+4
    yy,xx=np.mgrid[-margin:h+margin,-margin:w+margin].astype(np.float32)+.5
    # Soft offset shadows, distinct from the optical fill.
    mask=np.clip(.5-distance(xx,yy-s*.042,w,h,radius*s),0,1)
    mask=Image.fromarray(np.uint8(mask*255)).filter(ImageFilter.GaussianBlur(s*.045))
    # Exclude the lens interior: otherwise an opaque drop shadow under a
    # translucent material incorrectly makes its entire center smoky.
    inside=np.clip(.5-distance(xx,yy,w,h,radius*s),0,1)
    mask=Image.fromarray(np.uint8(np.asarray(mask,dtype=np.float32)*.14*(1-inside)))
    layer=Image.new("RGBA",mask.size,(48,44,39,0));layer.putalpha(mask)
    canvas.alpha_composite(layer,(x-margin,y-margin))
