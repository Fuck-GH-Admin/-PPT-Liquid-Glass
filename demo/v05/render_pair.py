"""Rebuild pair.gif with python demo/v05/render_pair.py.

The renderer writes only the transparent layer. For this standalone preview
we composite the decoded layer over the original slide and add stationary text,
as the host would do with the two editable text boxes.
"""
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw, ImageSequence

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "v04"), str(HERE.parents[1] / "src")]
from render_examples import caption, composite, ribbons
from pair import render_pair


def preview():
    bg = ribbons((528, 216))
    boxes = (36, 46, 192, 124), (296, 54, 196, 108)
    options = dict(profile=.38, bevel=.33, thickness=1.17, reflection=1.35,
                   color="#2859DD", color2="#1A43EE", density=1.15)
    frames, timing = [], []
    with tempfile.TemporaryDirectory() as tmp:
        slide, layer = Path(tmp) / "slide.png", Path(tmp) / "glass.gif"
        bg.save(slide)
        bounds = render_pair(slide, layer, *boxes, overrides=options)
        with Image.open(layer) as gif:
            for page in ImageSequence.Iterator(gif):
                frame = composite(bg, bounds, page.convert("RGBA"))
                draw = ImageDraw.Draw(frame)
                for (x, y, w, h), zh, en in zip(boxes, ("液态", "玻璃"), ("Liquid", "Glass")):
                    caption(draw, (x+w//2, y+h//2-1), zh, en, 30, "white", True, "mm")
                frames.append(frame)
                timing.append(page.info["duration"])

    # Use a shared palette so the fixed slide and text never change colour.
    strip = Image.new("RGB", (bg.width, 5*bg.height))
    for i in range(5):
        strip.paste(frames[round(i*(len(frames)-1)/8)], (0, i*bg.height))
    palette = strip.quantize(colors=256)
    frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    frames[0].save(HERE / "pair.gif", save_all=True, append_images=frames[1:],
                   loop=0, duration=timing, disposal=1, optimize=True)


if __name__ == "__main__":
    preview()
