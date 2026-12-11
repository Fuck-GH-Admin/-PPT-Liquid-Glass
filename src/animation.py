"""Bake an editable component's silhouette into a split / join optical layer.

Coordinates live in the fixed source rectangle. Background and native text are
never part of the GIF. The host keeps the original shape and its text above it.
"""
import argparse
from pathlib import Path
import json
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from glass import gif_frame
from materials import PRESETS, RANGES, Surface, shared_gif_frames, gif_timing, material, mask_field, rounded_field, slide_mask
from morph_bake import ease, smooth_union


def motion_keys(m):
    """Construct a symmetric cycle, omitting coincident keys for zero holds."""
    start, end = .5 - .5*m.apart, .5 + .5*m.apart
    keys = [[0,1,0]]
    if m.rest > 0:
        keys.append([m.rest,1,0])
    keys.append([start,0,m.bridge])
    if end > start:
        keys.append([end,0,m.bridge])
    if 1-m.rest < 1:
        keys.append([1-m.rest,1,0])
    keys.append([1,1,0])
    return keys


def timeline(keys):
    """A sequence of [time fraction, joined fraction, bridge width / short side]."""
    if keys is None:
        keys = motion_keys(material())
    if not isinstance(keys, list) or not 2 <= len(keys) <= 64:
        raise ValueError("Expected 2 to 64 keyframes")
    prev = -1
    for row in keys:
        if (not isinstance(row, list) or len(row) != 3 or
                any(type(v) not in (int,float) or not np.isfinite(v) for v in row) or
                not prev < row[0] <= 1 or not 0 <= row[1] <= 1 or not 0 <= row[2] <= .5):
            raise ValueError("Invalid keyframe or order")
        prev = row[0]
    if keys[0][0] != 0 or keys[-1][0] != 1 or keys[0][1:] != keys[-1][1:]:
        raise ValueError("A looping timeline needs matching states at 0 and 1")
    return keys


def at(keys, time):
    for a,b in zip(keys,keys[1:]):
        if time <= b[0]:
            t = ease((time-a[0])/(b[0]-a[0]))
            return a[1]+t*(b[1]-a[1]), a[2]+t*(b[2]-a[2])
    return tuple(keys[-1][1:])


class Fusion:
    def __init__(self, bg, rect, m, mask=None):
        self.surface = Surface(bg,rect,m,mask)
        g = self.surface
        self.original = g.alpha.copy()
        self.horizontal = g.w >= g.h
        self.span = max(g.w,g.h)
        self.short = min(g.w,g.h)
        self.master = mask_field(mask,g.w,g.h)[0] if mask is not None else None
        self.radius = max(.1, m.radius * self.short)

    def field(self, joined, width):
        """Evaluate two moving contours, preserving source holes at the joined key."""
        g = self.surface
        if joined == 1:
            if self.master is not None:
                return self.master
            return rounded_field(g.xx,g.yy,g.w,g.h,self.radius)
        # Preserve the small axis as much as possible. Flatten the two branches
        # on the long axis, then form one contour before evaluating refraction.
        # Keep the outer contour fixed as the requested gap changes. Each
        # branch moves by a quarter of the gap change and loses twice that
        # much width. The default 11% gap preserves the original trajectory.
        shift = .25 * (g.m.gap - .11) * (1-joined)
        scale = .43 + .57 * joined - 2 * shift
        other = .78 + .22 * joined
        delta = (.27 * (1-joined) + shift) * self.span
        sx, sy = (scale,other) if self.horizontal else (other,scale)
        def branch(sign):
            x = g.xx-g.w*.5 - (sign*delta if self.horizontal else 0)
            y = g.yy-g.h*.5 - (0 if self.horizontal else sign*delta)
            if self.master is None:
                w,h = g.w*sx,g.h*sy
                return rounded_field(x+w*.5,y+h*.5,w,h,min(self.radius,w*.5,h*.5))
            # Extrapolate a positive exterior distance outside the image, instead
            # of repeating a white silhouette up to the crop edge.
            u,v = x/sx+g.w*.5-.5,y/sy+g.h*.5-.5
            d = map_coordinates(self.master,[v,u],order=1,mode="nearest")
            limit = np.maximum(np.abs(x)-g.w*.5*sx,np.abs(y)-g.h*.5*sy)
            return np.maximum(d*min(sx,sy),limit)
        k = width*self.short*min(1,4*joined,4*(1-joined))
        return smooth_union(branch(-1),branch(1),k)

    def frame(self, joined, width):
        g = self.surface
        if joined == 1:
            g.set_sdf(self.master, alpha=self.original if self.master is not None else None)
        else:
            g.set_sdf(self.field(joined,width))
        return g.frame()


def motion_frames(m, fps, rect):
    """Sample the requested period within the GIF frame and pixel budgets."""
    if type(fps) is not int or not 4 <= fps <= 30:
        raise ValueError("Fusion fps must be an integer in 4..30")
    pixels = rect[2] * rect[3]
    if min(rect[2:]) < 8:
        raise ValueError("Fusion rectangle must be at least 8 pixels on each side")
    # Use the same half-up convention as the timeline preview and the hosts.
    count = min(int(m.period * fps + .5), 60, 25_000_000 // pixels)
    if count < 8:
        raise ValueError("Fusion needs at least 8 frames. Increase fps or reduce the rectangle.")
    if count < m.period * 4 - .5:
        raise ValueError("Fusion exceeds the pixel budget at 4 fps. Reduce the rectangle or period.")
    return count


def bake_layer(bg,rect,m,mask=None,frames=None,fps=12,keys=None):
    if frames is None:
        frames = motion_frames(m,fps,rect)
    if (type(frames) is not int or not 8<=frames<=60 or type(fps) is not int or
            not 4<=fps<=30 or rect[2]*rect[3]*frames>25_000_000):
        raise ValueError("Invalid fusion size or timing")
    keys = timeline(motion_keys(m) if keys is None else keys)
    anim = Fusion(bg,rect,m,mask)
    if anim.surface.liquid:
        states = [at(keys,i/frames) for i in range(frames)]
        yield from shared_gif_frames(anim.surface,states,lambda k: anim.frame(*k))
        return
    previous = None
    for i in range(frames):
        state = at(keys,i/frames)
        if state != previous:
            frame = gif_frame(anim.frame(*state))
            previous = state
        yield frame.copy()


def render_fusion(background,output,rect,preset="crystal",overrides=None,mask=None,
                  frames=None,fps=12,*,wps_export=False,keys=None,fit_period=False):
    m = material(preset,overrides)
    # Explicit frame counts retain the original frames/fps contract. A
    # period selects automatic sampling only when no count was supplied.
    auto = frames is None and overrides is not None and "period" in overrides
    if frames is None:
        frames = motion_frames(m,fps,rect) if auto else 24
    with Image.open(background) as src:
        bg = src.convert("RGB")
    alpha = None
    if mask:
        with Image.open(mask) as img:
            alpha = slide_mask(img,rect,bg.size,wps_export=wps_export)
    seq = list(bake_layer(bg,rect,m,alpha,frames,fps,keys))
    # Preserve the period even if sampling was capped or rounded.
    timed = auto or (fit_period and overrides and "period" in overrides)
    timing = gif_timing(frames,frames/m.period if timed else fps)
    seq[0].save(output,format="GIF",save_all=True,append_images=seq[1:],loop=0,
                disposal=2,duration=timing,transparency=255,optimize=False)


def host_parser(description):
    p=argparse.ArgumentParser(description=description)
    p.add_argument("background",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("rect",nargs=4,type=int)
    p.add_argument("--preset",choices=PRESETS,default="crystal")
    p.add_argument("--mask",type=Path)
    p.add_argument("--options-json",default="{}")
    for k in RANGES:
        p.add_argument("--"+k,type=float)
    p.add_argument("--color")
    p.add_argument("--color2")
    return p


def host_options(args):
    opts=json.loads(args.options_json)
    if not isinstance(opts,dict):
        raise ValueError("Options must be a JSON object")
    for k in [*RANGES,"color","color2"]:
        v=getattr(args,k)
        if v is not None:
            opts[k]=v
    material(args.preset,opts)
    return opts


if __name__=="__main__":
    parser=host_parser(__doc__)
    parser.add_argument("--frames",type=int,help="Override period (default 24 frames without a period)")
    parser.add_argument("--fps",type=int,default=12)
    parser.add_argument("--fit-period",action="store_true",help="Distribute the requested frames over the chosen period")
    parser.add_argument("--keys",type=Path,help="JSON list of [time,joined,bridge] rows")
    args=parser.parse_args()
    keys=json.loads(args.keys.read_text(encoding="utf-8")) if args.keys else None
    render_fusion(args.background,args.output,args.rect,args.preset,host_options(args),
                  args.mask,args.frames,args.fps,keys=keys,fit_period=args.fit_period)
