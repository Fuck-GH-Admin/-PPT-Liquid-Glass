"""Bake one transparent optical layer between two stationary rounded text boxes.

Both rectangles are slide-relative (left, top, width, height) in exported pixels.
The GIF covers the smallest rectangle enclosing both. The host composites it
beneath two independent native text objects, never rasterizing their content.
"""
from dataclasses import replace
import math

import numpy as np
from PIL import Image

from animation import host_options, host_parser, motion_frames
from materials import Surface, gif_timing, material, rounded_field
from morph_bake import ease, smooth_union


def _transpose(rect):
    x, y, w, h = rect
    return y, x, h, w


def layout(rect, second, slide_size):
    """Validate first, then normalize both horizontal and vertical arrangements."""
    width, height = slide_size
    if width * height > 4_000_000:
        raise ValueError("Slide exceeds the four-megapixel export limit")
    for box in (rect, second):
        if (not isinstance(box, (tuple, list)) or len(box) != 4
                or any(type(v) is not int for v in box)):
            raise ValueError("Each rectangle needs four integer pixel coordinates")
        x, y, w, h = box
        if min(w, h) < 8 or x < 0 or y < 0 or x+w > width or y+h > height:
            raise ValueError("Keep both boxes on the slide, each at least 8 by 8 pixels")

    x, y = min(rect[0], second[0]), min(rect[1], second[1])
    w = max(rect[0]+rect[2], second[0]+second[2])-x
    h = max(rect[1]+rect[3], second[1]+second[3])-y
    if w*h > 1_600_000:
        raise ValueError("Combined rectangle exceeds the 1.6-megapixel limit")
    for vertical in (False, True):
        a, b = sorted((v-x, u-y, dx, dy) for v, u, dx, dy in (rect, second))
        if vertical:
            a, b = sorted((_transpose(a), _transpose(b)))
        gap = b[0] - a[0] - a[2]
        if gap < 1:
            continue
        span = min(a[1]+a[3], b[1]+b[3]) - max(a[1], b[1])
        if 2*span < min(a[3], b[3]):
            raise ValueError("Align the facing edges with at least 50% overlap of the shorter edge")
        if 2*gap > 3*min(a[2], a[3], b[2], b[3]):
            raise ValueError("Move the boxes closer. Gap must be at most 1.5 times the shortest side")
        return (x, y, w, h), a, b, vertical
    raise ValueError("Leave at least one pixel of space between the two boxes")


def _anchor(box, radius, inset, middle, direction):
    """A point on the facing edge of the rounded rectangle eroded by inset.

    A disc of radius inset centred here fits inside the source even if the
    two boxes have very different sizes or are not perfectly aligned.
    """
    x, y, w, h = box
    v = min(max(middle, y+inset), y+h-inset)
    inner = max(0., radius-inset)
    dy = max(0., abs(v-y-h*.5) - (h*.5 - inset - inner))
    correction = inner - math.sqrt(max(0., inner**2 - dy**2))
    return x+w*.5 + direction*(w*.5-inset-correction), v


class Pair:
    """Variable-width neck between two fixed outlines, sampled as one surface."""
    def __init__(self, bg, rect, second, m):
        self.box, a, b, self.vertical = layout(rect, second, bg.size)
        self.size = min(a[2], a[3], b[2], b[3])
        # The gap and offsets may make the enclosing box much taller than
        # either card. Use a card-sized nominal bevel instead of that height.
        if not m.rimpx:
            m = replace(m, rimpx=max(2., m.bevel * self.size))
        self.surface = g = Surface(bg, self.box, m)
        u, v = (g.yy, g.xx) if self.vertical else (g.xx, g.yy)
        ra, rb = [max(.1, min(box[2:])*m.radius) for box in (a,b)]
        self.base = np.minimum(
            rounded_field(u-a[0],v-a[1],a[2],a[3],ra),
            rounded_field(u-b[0],v-b[1],b[2],b[3],rb))
        self.inset = .44*self.size
        mid = .5*(max(a[1], b[1]) + min(a[1]+a[3], b[1]+b[3]))
        p, q = _anchor(a, ra, self.inset, mid, 1)
        r, s = _anchor(b, rb, self.inset, mid, -1)
        self.distance = math.hypot(r-p, s-q)
        dx, dy = (r-p)/self.distance, (s-q)/self.distance
        self.along = (u-p)*dx + (v-q)*dy
        self.across = (v-q)*dx - (u-p)*dy
        # Restrict the join to the facing sides. A wide smoothing kernel
        # otherwise inflates even the outer edges of nearly square cards.
        window = np.clip(np.minimum(u-p, r-u) / (.35*self.size), 0, 1)
        self.weight = window**2 * (3-2*window)

    def field(self, joined):
        """At zero the original outlines are exact. At one a single neck spans both."""
        if not 0 <= joined <= 1:
            raise ValueError("Expected a joining fraction between 0 and 1")
        if joined == 0:
            return self.base
        m = self.surface.m
        u, v, length = self.along, self.across, self.distance
        radius = (.21 + .17*joined) * self.size
        # Approach for the first half of the motion. After contact, grow a
        # concave neck into one uninterrupted segment without an interior rim.
        front = self.inset + min(1, joined*2)*(length*.5 - self.inset)
        extent = front - radius*(1 - max(0, 2*joined-1))
        left = np.hypot(u-np.clip(u,0,extent), v) - radius
        right = np.hypot(u-np.clip(u,length-extent,length), v) - radius
        blend = m.bridge*self.size
        neck = smooth_union(left, right, 4*joined*(1-joined)*blend)
        shoulders = (.25*self.size + blend*.5)*min(1,joined*2)
        merged = smooth_union(self.base, neck, shoulders)
        return self.base + self.weight*(merged-self.base)

    def frame(self, joined):
        self.surface.set_sdf(self.field(joined))
        return self.surface.frame()


def phase(m, t):
    """Rest at the selected geometry, meet, hold, return along the same path."""
    distance = min(t, 1-t)
    return ease((distance-m.rest)/(.5*(1-m.apart)-m.rest))


def _palette(frames):
    # Share a palette across frames so a moving highlight in the gap cannot
    # make stationary pixels flicker. Train it only on opaque, visible samples.
    samples = []
    for frame in frames:
        pixels = np.asarray(frame).reshape(-1,4)
        visible = pixels[pixels[:,3]>=128,:3]
        samples.append(visible[::max(1,len(visible)//8192)])
    strip = Image.fromarray(np.concatenate(samples).reshape(-1,1,3))
    palette = strip.quantize(colors=255,method=Image.Quantize.MEDIANCUT)
    colors = palette.getpalette()[:765]
    # Pillow can return a short palette for scenes with few distinct colors.
    colors.extend(colors[:3] * (256-len(colors)//3))
    palette.putpalette(colors)
    return palette


def _indexed(frame, palette):
    rgb = frame.convert("RGB").quantize(palette=palette,dither=Image.Dither.NONE)
    codes = np.array(rgb)
    codes[codes==255] = 0  # entry 255 duplicates color zero until masked below
    codes[np.asarray(frame.getchannel("A"))<128] = 255
    im = Image.fromarray(codes)
    im.putpalette(palette.getpalette())
    im.info["transparency"] = 255
    return im


def render_pair(background, output, rect, second, preset="crystal", overrides=None):
    """Write an embedded GIF, return its slide-relative bounds (x,y,w,h)."""
    m = material(preset, overrides)
    with Image.open(background) as src:
        bounds = layout(rect,second,src.size)[0]
        count = motion_frames(m,12,bounds)
        scene = Pair(src,rect,second,m)
    # Evaluate each optical state once, including repeated holds. The geometric
    # separation comes entirely from the actual selection, never from m.gap.
    states = [phase(m, min(i,count-i)/count) for i in range(count)]
    unique = {k:scene.frame(k) for k in dict.fromkeys(states)}
    palette = _palette(unique.values())
    indexed = {k:_indexed(image, palette) for k,image in unique.items()}
    frames = [indexed[k] for k in states]
    frames[0].save(output,format="GIF",save_all=True,append_images=frames[1:],loop=0,
                   disposal=2,background=255,transparency=255,optimize=False,
                   duration=gif_timing(count,count/m.period))
    return bounds


if __name__=="__main__":
    parser = host_parser(__doc__)
    parser.add_argument("--second",type=int,nargs=4,required=True,metavar=("X","Y","W","H"))
    args = parser.parse_args()
    if args.mask or getattr(args,"rotation",0):
        parser.error("Select two unrotated text boxes without custom masks")
    render_pair(args.background,args.output,args.rect,args.second,args.preset,host_options(args))
