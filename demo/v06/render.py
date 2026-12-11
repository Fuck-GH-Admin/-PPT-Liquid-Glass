"""Generate comparison assets directly with LIULI. No external renderer.

Use the included photo or --photo for the original flower.jpg (see docs/V06.md).
The JPEGs are encoded first, then reopened so the material uses the very
same pixels as the slide. Frame and comparison coordinates are in pixels.
"""
import argparse
from pathlib import Path
import sys
import shutil

import numpy as np
from zipfile import ZipFile
from PIL import Image, ImageDraw, ImageFont, ImageSequence
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"src"))
from materials import Surface,material,_dither_map
from pair import render_pair

# Reuse exactly the LG_MATERIAL_OPTIONS stored in the static v0.5 demo groups.
BLUE=dict(profile=.48,bevel=.325,reflection=1.35,thickness=1.17,
          color="#2752DB",density=1.24)
BOX=(88,117,464,206)
TITLE=(270,238,740,244)
PAIR=((136,270,456,180),(688,270,456,180))


def scene(size,kind):
    w,h=size
    y,x=np.mgrid[:h,:w].astype('f')
    y=(y+.5)/h
    x=(x+.5)/w
    if kind in (1,2):
        u=x+.57*(y-.5)-.083*np.sin(6.1*y+2.3*x-3.1)+.04*np.sin(5*x+3*y)
        knots=[(-.6,'15226B'),(-.12,'042687'),(-.02,'1551F9'),(.064,'0427BD'),
               (.15,'1687FF'),(.19,'3AB4FA'),(.24,'0062E6'),(.276,'1442DC'),
               (.281,'6597F5'),(.34,'ECF8FF'),(.43,'8FBAFF'),(.54,'D6ECFF'),
               (.61,'FFFFFF'),(.68,'A4D6FF'),(.710,'92CEFF'),(.714,'2564EC'),
               (.798,'0642DB'),(.85,'0239AE'),(1.006,'051C6D'),(1.1,'2874ED'),
               (1.19,'2FBAFF'),(1.26,'A5DAFF'),(1.6,'EFF7FF')]
        lines=(.01,.036,.17,.185,.20,.251,.316,.328,.356,.657,.674,.685,.695,.705,.754,.78,.893)
    elif kind==3:
        u=x+.28*(y-.5)+.038*np.sin(8*y+5*x)
        knots=[(-.5,'E5ECF6'),(.4,'FFFFFF'),(.9,'F6F8FE'),(1.5,'FDFDFF')]
        lines=()
    else:
        u=x-.24*(y-.5)-.084*np.sin(y*7+x*4)
        knots=[(-.5,'2844B1'),(.02,'081533'),(.13,'0C245D'),(.239,'263ECF'),
               (.24,'6AABFF'),(.28,'263EE6'),(.41,'0C1D5B'),(.58,'0A1228'),
               (.704,'131944'),(.721,'4A32A5'),(.733,'A77EFF'),(.742,'612AE6'),(.82,'260B7E'),(1.1,'070D19')]
        lines=(.172,.193,.222,.25,.265,.326,.665,.695,.719,.747,.798)
    xs,palette=zip(*knots)
    rgb=np.array([tuple(bytes.fromhex(code)) for code in palette])
    col=np.stack([np.interp(u,xs,v) for v in rgb.T],axis=-1)
    for k in lines:
        strength=np.clip(1.55-abs(u-k)*w,0,1)*(.72 if kind<4 else .43)
        col+=(255-col)*strength[...,None]
    if kind==3:
        for k in (.205,.224,.243,.26,.702,.747,.758,.769,.780,.791):
            amp=.34 if k<.5 else .52
            col+=(np.array([8,88,212])-col)*amp*np.clip(1.7-abs(u-k)*w,0,1)[...,None]
    return Image.fromarray(np.uint8(np.clip(col+.5,0,255)))


def backgrounds(out, photo):
    for page in range(1,5):
        bg=scene((1280,720) if page==1 else (640,440),page)
        bg.save(out/f'p{page}.jpg',quality=93,subsampling=0,optimize=True)
    if photo:
        with Image.open(photo) as original:
            if original.size!=(640,427):raise ValueError("Expected the 640×427 flower sample")
            bg=Image.fromarray(np.pad(np.asarray(original.convert("RGB")),((6,7),(0,0),(0,0)),mode="edge"))
            bg.save(out/"p5.jpg",quality=93,subsampling=0,optimize=True)
    else:
        with ZipFile(HERE/"liquid.pptx") as sample:
            (out/"p5.jpg").write_bytes(sample.read("ppt/media/image8.jpeg"))
    shutil.copyfile(out/'p1.jpg',out/'p6.jpg')


def render(out, motion):
    for page in range(1,6):
        if not (out/f'p{page}.jpg').exists():continue
        with Image.open(out/f'p{page}.jpg') as f: bg=f.convert("RGB")
        box=TITLE if page==1 else BOX
        for label,recipe in (("",material("liquid")), ) if page==1 else (
                ("L",material("crystal",BLUE if page==2 else {})),("R",material("liquid"))):
            layer=Surface(bg,box,recipe).frame()
            layer.save(out/f'p{page}{label}.png',optimize=True)
            bg2=bg.copy()
            bg2.paste(layer,box[:2],layer)
            bg2.save(out/f'view{page}{label}.png')
    if motion:
        render_pair(out/'p6.jpg',out/'p6.gif',*PAIR,preset="liquid")


def proofs(out, font):
    """Compact review sheet and a flattened motion crop for phone previews."""
    def style(size):
        return ImageFont.truetype(str(font),size,index=2 if font.suffix==".ttc" else 0)
    sheet = Image.new("RGB",(1280,1440),"white")
    draw = ImageDraw.Draw(sheet)
    for x, caption, colour in ((320,"v0.5    旧版玻璃","#405675"),(960,"v0.6    液态玻璃","#124DCB")):
        draw.text((x,62),caption,font=style(38),anchor="mm",fill=colour)
    for i, page in enumerate(range(2,6)):
        for x,side in ((0,"L"),(640,"R")):
            with Image.open(out/f"view{page}{side}.png") as v:
                sheet.paste(v.crop((0,66,640,374)),(x,124+314*i))
    draw.text((640,1402),"首行沿用旧版蓝色样式，其余三行使用水晶。右侧均为液态玻璃默认值。",
              font=style(23),anchor="mm",fill="#405675")
    # A source credit remains visible even if the comparison is shared on its own.
    draw.text((1260,1342),"Photo © danielbuechele  ·  CC BY 2.0",font=style(15),
              anchor="rs",fill="white",stroke_width=1,stroke_fill="#143434")
    sheet.save(out/"compare.jpg",quality=95,optimize=True,subsampling=0)
    gif = out/"p6.gif"
    if not gif.exists():
        return
    panels, durations = [],[]
    with Image.open(gif) as src, Image.open(out/"p6.jpg") as bg:
        for frame in ImageSequence.Iterator(src):
            durations.append(frame.info["duration"])
            slide = bg.copy()
            glass = frame.convert("RGBA")
            slide.paste(glass,(136,270),glass)
            canvas = ImageDraw.Draw(slide)
            for x,label,c in ((364,"液态","#FFFFFF"),(916,"玻璃","#092660")):
                canvas.text((x,358),label,font=style(45),anchor="mm",fill=c)
            panels.append(slide.crop((40,160,1240,560)).resize((900,300),Image.Resampling.LANCZOS))
    train = Image.new("RGB",(300,100*len(panels)))
    for i,frame in enumerate(panels):
        train.paste(frame.resize((300,100)),(0,i*100))
    palette = train.quantize(colors=256)
    # Only the moving centre changes. No repeated diffusion into the labels.
    noise = _dither_map(panels[0].size)
    def indexed_frame(frame):
        adjusted = Image.fromarray(np.uint8(np.clip(np.asarray(frame)+noise,0,255)))
        return adjusted.quantize(palette=palette,dither=Image.Dither.NONE)
    indexed = [indexed_frame(frame) for frame in panels]
    indexed[0].save(out/"pair.gif",save_all=True,append_images=indexed[1:],
                    duration=durations,loop=0,optimize=False,disposal=1)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--photo",type=Path)
    parser.add_argument("--motion",action="store_true")
    parser.add_argument("--font",type=Path,help="NotoSansCJK-Bold.ttc or a Chinese TTF for the phone previews")
    args=parser.parse_args()
    args.directory.mkdir(parents=True,exist_ok=True)
    backgrounds(args.directory,args.photo)
    render(args.directory,args.motion)
    if args.font:
        proofs(args.directory,args.font)
