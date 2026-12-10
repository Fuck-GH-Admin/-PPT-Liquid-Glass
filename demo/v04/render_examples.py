"""Rebuild optics.jpg and fusion.gif with python demo/v04/render_examples.py.

Uses only the repository's Python dependencies. Chinese labels use Noto Sans
CJK SC or Microsoft YaHei when available, with English captions as fallback.
Nothing is downloaded. Both the background and the mask are generated here.
"""
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageSequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from animation import Fusion, at, timeline
from materials import Surface, gif_timing, material


@lru_cache(None)
def font(size, bold=False, chinese=False):
    weight = "Bold" if bold else "Regular"
    if chinese:
        choices = [
            (f"/usr/share/fonts/opentype/noto/NotoSansCJK-{weight}.ttc", 2),
            ("msyhbd.ttc" if bold else "msyh.ttc", 0),
            (f"NotoSansCJKsc-{weight}.otf", 0),
        ]
    else:
        choices = [
            (f"Manrope_{'700' if bold else '400'}{weight}.ttf", 0),
            ("arialbd.ttf" if bold else "arial.ttf", 0),
            ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", 0),
        ]
    for name, index in choices:
        try:
            return ImageFont.truetype(name, size, index=index)
        except OSError:
            continue
    if not chinese:
        return ImageFont.load_default()


def caption(draw, xy, zh, en, size, color, bold=False, anchor="lm"):
    face = font(size, bold, True)
    draw.text(xy, zh if face else en, font=face or font(size, bold),
              fill=color, anchor=anchor)


def ribbons(size, variant=0):
    """A flowing blue and silver reference pattern with narrow parallel lines."""
    w, h = size
    y, x = np.mgrid[0:h,0:w].astype(np.float32)
    x, y = (x+.5)/w, (y+.5)/h
    if variant == 1:
        x, y = 1-x, 1-y
    u = x + .32*(y-.5) + .12*np.sin(4.3*y + 2.7*x - 2) + .13*(x-.55)**2
    if variant == 2:
        u = .94 - u
    knots = [
        (-.35,"1730a6"), (.05,"0047ff"), (.155,"58c4ff"), (.23,"215cff"),
        (.32,"052bb1"), (.323,"83bcff"), (.41,"f7fbff"), (.5,"bacce9"),
        (.565,"ffffff"), (.57,"1175ff"), (.68,"0643db"), (.775,"042095"),
        (.88,"46b6ff"), (.91,"cee7fc"), (1.15,"e1f3ff"), (1.3,"78c6ff"),
    ]
    stops, colors = zip(*knots)
    rgb = np.array([tuple(bytes.fromhex(code)) for code in colors])
    base = np.stack([np.interp(u,stops,c) for c in rgb.T], -1)
    # Lines serve as registration marks. They are part of the backdrop,
    # so their curvature inside the glass comes from actual resampling.
    for p in [.177,.198,.219,.666,.687,.708,.729]:
        weight = .77*np.clip(1.35-abs(u-p)*w,0,1)
        base += (255-base)*weight[...,None]
    return Image.fromarray(np.uint8(np.clip(base+.5,0,255)))


def silhouette(size):
    """One connected shape, with a broad face, slender neck and open ring."""
    w,h = size
    mask = Image.new("L",(4*w,4*h))
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0,0,4*int(.43*w),4*h-1),int(1.45*h),fill=255)
    draw.rectangle((w,2*h-20,4*w-2*h,2*h+19),fill=255)
    draw.ellipse((4*w-4*h,0,4*w-1,4*h-1),fill=255)
    draw.ellipse((4*w-4*h+80,80,4*w-81,4*h-81),fill=0)
    return mask.resize(size, Image.Resampling.LANCZOS)


def composite(bg, rect, glass):
    result = bg.copy()
    result.paste(glass,rect[:2],glass.getchannel("A"))
    return result


def comparison():
    ink, accent, muted = "#101d3b", "#145af4", "#4c637e"
    w,h = 580,220
    page = Image.new("RGB",(1400,984),"white")
    draw = ImageDraw.Draw(page)
    draw.text((40,50),"LIULI",font=font(46,True),anchor="lm",fill=accent)
    caption(draw,(196,48),"玻璃效果对照","Glass optics",34,ink,True)
    caption(draw,(1358,50),"同一底图  /  水晶材质","Same backdrop  /  Crystal",21,muted,anchor="rm")
    rows = [
        ("折射曲线","Refraction",("物理折射","Snell model"),("实测曲线","Measured profile")),
        ("异形倒角","Bevel",("统一边宽","Uniform width"),("局部倒角与法线平滑","Local width and filtered normals")),
        ("文字衬底","Backing",("关闭","Off"),("开启白字深衬","Dark backing for white text")),
    ]
    for i,(zh,en,left,right) in enumerate(rows):
        top = 96+286*i
        draw.line((40,top,1359,top),fill="#dbe3f1",width=2)
        draw.text((41,top+136),f"0{i+1}",font=font(24,True),anchor="lm",fill=accent)
        caption(draw,(40,top+174),zh,en,26,ink,True)
        bg = ribbons((w,h),i)
        rect = (64,33,452,154)
        mask = silhouette(rect[2:]) if i==1 else None
        for j,(label,description) in enumerate((left,right)):
            x = 182+j*598
            caption(draw,(x,top+26),label,description,21,ink,True)
            opts = dict(bevel=.31,reflection=1.2,thickness=1.15)
            if i == 0:
                opts.update(profile=j)
            elif i == 1:
                opts.update(localbevel=j,smooth=.5*j)
            else:
                opts.update(readable=2*j,radius=.28)
            g = Surface(bg, rect, material("crystal",opts),mask)
            panel = composite(bg,rect,g.frame())
            if i == 2:
                # Deliberately draw the same foreground *after* the effect.
                caption(ImageDraw.Draw(panel),(w//2,h//2-2),"项目进度  86%","Progress  86%",
                        43,"white",True,anchor="mm")
            page.paste(panel,(x,top+50))
    page.save(HERE/"optics.jpg",quality=84,subsampling=2,optimize=True)


def animation():
    """A single two-second split / join, composited on its original backdrop."""
    bg = ribbons((448,208))
    rect = (56,32,336,144)
    lens = Fusion(bg,rect,material("crystal",dict(profile=.38,bevel=.33,
                                                  thickness=1.17,reflection=1.35)))
    # Let the neck widen more quickly on the return than it pinches off.
    keys = timeline([[0,1,0],[.17,.21,.3],[.27,.11,.42],[.39,.04,.27],
                     [.5,0,0],[.60,.045,.34],[.72,.1,.47],[.84,.26,.27],[1,1,0]])
    fps = 15
    frames = [composite(bg,rect,lens.frame(*at(keys,i/(2*fps)))) for i in range(2*fps)]
    # A single palette and no error diffusion keep stationary pixels still.
    sample = Image.new("RGB",(bg.width,bg.height*5))
    for i in range(5):
        sample.paste(frames[i*fps//4],(0,i*bg.height))
    palette = sample.quantize(colors=240)
    frames = [f.quantize(palette=palette,dither=Image.Dither.NONE) for f in frames]
    dst = HERE/"fusion.gif"
    frames[0].save(dst,save_all=True,append_images=frames[1:],loop=0,
                   duration=gif_timing(len(frames),fps),disposal=1,optimize=True)
    with Image.open(dst) as image:
        assert image.info["loop"] == 0
        assert image.n_frames == len(frames)
        elapsed = 0
        for decoded, expected in zip(ImageSequence.Iterator(image), frames):
            elapsed += decoded.info["duration"]
            # Detect stale pixels or unexpected alpha from GIF delta encoding.
            assert decoded.convert("RGBA").tobytes() == expected.convert("RGBA").tobytes()
        assert elapsed == 2000


if __name__ == "__main__":
    comparison()
    animation()
    for name in ("optics.jpg","fusion.gif"):
        print(name,(HERE/name).stat().st_size,"bytes")
