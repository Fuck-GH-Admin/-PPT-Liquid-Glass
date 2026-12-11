"""Parameterized, snapshot-based optical materials and arbitrary shape masks.

Thickness is relative to the short side, not a real world length. This is an
approximate refractive surface renderer, not a ray-traced optical simulation.
"""
from dataclasses import dataclass, replace
from pathlib import Path
import argparse, json, math, re
from pose import Pose
import numpy as np
from PIL import Image, ImageFilter
from scipy.special import erfc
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
    localbevel: float = 1.0   # 0 = uniform, 1 = limit to the local stroke width
    smooth: float = .5         # coverage-weighted slope filter
    profile: float = 0.0       # 0 = Snell, 1 = calibrated fold
    light: float = math.degrees(-2.0) % 360  # clockwise from +x
    rimpx: float = 0.0         # positive values override the short-side ratio
    readable: int = 0          # opt in: 1 = dark text, 2 = light text
    rest: float = .09          # hold the joined shape at each end of the loop
    apart: float = .10         # fraction spent fully separated
    bridge: float = .16        # union smoothing width, relative to short side
    gap: float = .11           # open space as a fraction of the long side
    period: float = 2.         # seconds per split / join loop

class Liquid(Material):
    """Thin, environment-lit surface. The preset name selects this renderer.

    No extra data field: the existing Office tag and studio JSON stay portable.
    """


PRESETS={
 "liquid":Liquid(thickness=1.16,ior=1.45,bevel=.19,roughness=.095,
                 density=.26,dispersion=.004,reflection=1.0,radius=.5,
                 profile=.82,light=231),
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
        "density":(0,2),"dispersion":(0,.04),"reflection":(0,1.5),"radius":(0,.5),
        "localbevel":(0,1),"smooth":(0,1),"profile":(0,1),"light":(0,360),
        "rimpx":(0,512),"readable":(0,2),"rest":(0,.25),"apart":(0,.35),
        "bridge":(0,.5),"gap":(.02,.4),"period":(1,4)}
def material(preset="crystal", overrides=None):
    if preset not in PRESETS: raise ValueError("Unknown material preset")
    if overrides is None:overrides={}
    if not isinstance(overrides,dict):raise ValueError("Expected material options object")
    for k,v in overrides.items():
        if k in ("color","color2"):
            if not isinstance(v,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",v):raise ValueError("Invalid color")
        elif k in RANGES:
            lo,hi=RANGES[k]
            if type(v) not in (int,float) or not lo<=v<=hi:raise ValueError("Invalid "+k)
            if k=="readable" and v not in (0,1,2):raise ValueError("Invalid readable mode")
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
    # Very wide slides can round w-1.001 to w-1 in float32.
    ix=np.minimum(x.astype(np.int32),w-2);iy=np.minimum(y.astype(np.int32),h-2)
    a=x-ix.astype(np.float32);b=y-iy.astype(np.float32)
    if img.ndim==3:
        a=a[...,None];b=b[...,None]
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
    # Subpixel coverage refines the actual boundary only. Resampling can
    # leave 1/255 or 254/255 halos several pixels away from it. Treating
    # every halo as a fresh edge generates false ridges and spurious folds.
    partial=(np.abs(d)<=.5)&(alpha>0)&(alpha<1)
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

def _ease(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _covered_blur(values, coverage, sigma):
    """Filter only on the interior; never smear a hole into its own rim."""
    weights = gaussian_filter(coverage, sigma)
    return gaussian_filter(values * coverage, sigma) / np.maximum(weights, 1e-6)


def local_bevel(depth, coverage, limit, amount):
    """Estimate local half-width by following the steepest uphill neighbours.

    Each positive pixel points toward a deeper pixel within the shape. Pointer
    doubling reaches the nearest ridge in logarithmically many passes. Stop at
    a flat ridge or once the requested bevel already fits. Never measure from
    the entire bounding box or pull the radius across an empty gap.
    """
    uniform = np.broadcast_to(np.float32(limit), depth.shape)
    if not amount or not depth.any():
        return uniform
    h, w = depth.shape
    radius = np.minimum(depth, limit / .9)
    padded = np.pad(radius, 1)
    parent = np.arange(depth.size, dtype=np.int32).reshape(h, w)
    step = np.zeros_like(parent)
    # On gently tapering strokes the ridge still rises along its length.
    # Require appreciable ascent to avoid tracing the whole shaft to its base.
    best = np.full_like(radius, .45)
    for dy, dx in ((0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)):
        slope = padded[1+dy:1+dy+h, 1+dx:1+dx+w] - radius
        if dy and dx:
            slope *= .70710678
        better = slope > best
        np.copyto(step, dy * w + dx, where=better)
        np.maximum(best, slope, out=best)
    step[depth <= 0] = 0
    parent += step
    del padded, best, step, slope, better
    parent = parent.ravel()
    while True:
        following = parent[parent]
        if np.array_equal(parent, following):
            break
        parent = following
    width = .9 * radius.ravel()[parent].reshape(h, w)
    # Weight by visible coverage so a nearby transparent hole cannot narrow
    # the outline a second time. Keep fully flat pixels flat at transitions.
    width = _covered_blur(width, coverage, 1.1)
    width = np.clip(np.maximum(width, .9 * depth), .45, limit)
    return limit + amount * (width - limit)


# Rounded measurements in reference pixels (43.2-pixel bevel), from section
# 3 of the LIULI survey native/liquidglass-source-maps.md. Data provenance:
# https://github.com/shayann07/liquidglass/tree/9effb52b (GlassRestMap).
_DISPLAY_Z = (.5,1.5,2.5,3.5,4.5,5.5,6,7,8,9.5,11,13,15,19,23,27,31.5,36)
_SOURCE_Z = (61,53.1,48.2,44.3,41.8,39.4,37.839,35.557,33.88,32.05,
             30.728,29.459,28.586,27.767,28.075,29.458,32.196,36)


def measured_shift(depth, width, *, soften=True):
    """Displacement in local pixels, relative to the unwarped sample.

    Interpolate *source positions*, not offsets. The final segment joins a
    flat centre with unit source derivative, i.e. zero offset derivative.
    """
    z = np.asarray(depth, dtype=np.float32)
    ref = z * 43.2 / width
    source = np.interp(ref, _DISPLAY_Z, _SOURCE_Z).astype(np.float32)
    u = np.clip((ref - 31.5) / 4.5, 0, 1)
    # Cubic Hermite of (source - display) with value and slope zero at u=1.
    end = (1 - u)**2 * ((1 + 2*u) * (32.196 - 31.5)
                        + u * (32.196 - 29.458 - 4.5))
    delta = np.where(ref < 31.5, source - ref, end)
    return np.maximum(delta, 0) * (width / 43.2) * (_ease(z / 1.5) if soften else 1.)


def _reading_backing(col, mode, depth, coverage):
    """Opt-in neutral backing. Keep the source text and the mask untouched."""
    if mode == 0:
        return col
    luminance = col @ np.array([.2126, .7152, .0722], dtype=np.float32)
    if mode == 1:  # dark lettering on a lighter surface
        target = 1.
        needed = (.42 - luminance) / np.maximum(1 - luminance, 1e-6)
    elif mode == 2:  # light lettering on a darker surface
        target = 0.
        needed = (luminance - .135) / np.maximum(luminance, 1e-6)
    else:
        raise ValueError("Invalid readable mode")
    # Estimate a consistent scrim over the central area, then compensate
    # isolated highlights or shadows locally. Fade out at the specular edge.
    band = min(8., max(1., min(depth.shape) * .04))
    interior = depth >= band
    if not interior.any():
        interior = coverage >= .5
    if not interior.any():
        return col
    np.clip(needed, 0, 1, out=needed)
    if not needed.any():
        return col
    base = float(np.percentile(needed[interior], 90))
    local = _covered_blur(needed, coverage, band)
    strength = np.maximum(needed, .6 * base + .4 * local)
    strength *= _ease(depth / band)
    return col + (target - col) * strength[..., None]


class Surface:
    """A reusable backdrop and a signed-distance surface in output pixels."""
    def __init__(self, background, rect, m, mask=None, *, sdf=None, rotation=0, optical_size=None):
        self.m = m
        self.x, self.y, self.w, self.h = map(int, rect)
        x, y, w, h = self.x, self.y, self.w, self.h
        W, H = background.size
        if (W < 2 or H < 2 or x < 0 or y < 0 or min(w,h) < 8 or
                x+w > W or y+h > H or W*H > 4_000_000 or w*h > 1_600_000):
            raise ValueError("Material rectangle or background too large / outside slide")
        self.pose = Pose(rect,background.size,rotation)
        self.liquid = isinstance(m, Liquid)
        self.s = optical_size if self.liquid and optical_size else min(w,h)
        self.masked = mask is not None
        # A host picture must keep the exact dimensions of the source group.
        # Reserve a falloff band inside generated geometry only. Never erode
        # an imported silhouette, its holes or its original antialiasing.
        self.inset = .083*self.s if self.liquid and not self.masked else 0.
        if self.liquid:
            if self.pose.degrees:
                self.slide = background.convert("RGB")
            else:
                self.under = background.crop((x,y,x+w,y+h)).convert("RGB")
        self.xx, self.yy = np.meshgrid(np.arange(w, dtype=np.float32) + .5,
                                      np.arange(h, dtype=np.float32) + .5)
        # Transmission varies with the local optical path, but its colour
        # ramp depends only on output coordinates. Reuse it for all frames.
        self.trans = None
        if m.density and (m.color.upper() != "#FFFFFF" or m.color2.upper() != "#FFFFFF"):
            mix = np.clip(.72 * self.xx / w + .28 * self.yy / h, 0, 1)[..., None]
            self.trans = np.clip(rgb(m.color)*(1-mix) + rgb(m.color2)*mix, .025, 1)
        if mask is not None and sdf is not None:
            raise ValueError("Use a mask or a signed distance field, not both")
        if mask is not None:
            self._set_field(*mask_field(mask,w,h), custom=True)
        else:
            self.set_sdf(sdf)
        self.blur_radius = .55 + m.roughness**1.4 * self.s * .075
        blurred = background.convert("RGB").filter(ImageFilter.GaussianBlur(self.blur_radius))
        self.bg = linear(np.asarray(blurred, np.float32) / 255)

    def set_sdf(self, sdf, *, alpha=None):
        """Replace geometry (negative inside), or restore the rounded rect with None.

        Supply a 0..1 coverage map to retain a raster mask's exact antialiasing.
        """
        if sdf is None:
            if alpha is not None:
                raise ValueError("A coverage map needs a signed distance field")
            sd = rounded_field(self.xx, self.yy, self.w, self.h, max(.1, self.m.radius * self.s))
            self._set_field(sd, np.clip(.5 - sd, 0, 1), custom=False, reserve=True)
            return
        sd = np.asarray(sdf, dtype=np.float32)
        if sd.shape != (self.h, self.w) or not np.isfinite(sd).all():
            raise ValueError("Expected a finite H×W signed distance field in pixels")
        # Distances farther away than the entire crop cannot affect its rim.
        # Limit them before differencing to keep finite float32 fields safe.
        extent = math.hypot(self.w, self.h) + 1
        sd = np.clip(sd, -extent, extent)
        reserve = alpha is None
        if alpha is None:
            alpha = np.clip(.5 - sd, 0, 1)
        else:
            alpha = np.asarray(alpha, dtype=np.float32)
            if alpha.shape != sd.shape or not (alpha.min() >= 0 and alpha.max() <= 1):
                raise ValueError("Expected a matching coverage map in 0..1")
        self._set_field(sd, alpha, custom=True, reserve=reserve)

    def _set_field(self, sd, alpha, custom, reserve=False):
        m = self.m
        self.margin = self.inset if reserve else 0.
        if self.margin:
            sd = sd + self.margin
            alpha = np.clip(.5 - sd, 0, 1)
        self.sd = sd
        self.alpha = alpha
        self.d = np.maximum(-sd, 0)
        requested = max(.5, m.rimpx) if m.rimpx else max(2, self.s * m.bevel)
        self.rim = min(requested, .9 * max(2., float(self.d.max())))
        amount = m.localbevel if custom else 0
        self.rim_map = local_bevel(self.d, alpha, self.rim, amount)
        depth = self.rim_map if amount else self.rim
        self._optical_depth = m.thickness * depth * .86
        self.t = np.clip(self.d / self.rim_map, 0, 1)
        # Pre-filter distance before differentiating raster contours. Keep
        # the original depth for coverage, the local width and fold lookup.
        normal_sigma = .65 + 3.5 * m.smooth
        gy, gx = np.gradient(gaussian_filter(sd, normal_sigma) if custom else sd)
        norm = np.maximum(np.hypot(gx, gy), 1e-5)
        self.nx, self.ny = gx / norm, gy / norm
        # Average the two slope components, weighted by the original AA mask.
        # Never blur alpha itself or give a flat stroke centre a nonzero slope.
        slope = 3.7 * (1 - self.t)**1.5
        if m.smooth:
            sigma = 2. * m.smooth
            weights = np.maximum(gaussian_filter(alpha, sigma), 1e-6)
            weighted = alpha * slope
            sx = gaussian_filter(self.nx * weighted, sigma) / weights
            sy = gaussian_filter(self.ny * weighted, sigma) / weights
            length = np.hypot(sx, sy)
            valid = (length > 1e-5) & (slope > 0)
            np.divide(sx, length, out=self.nx, where=valid)
            np.divide(sy, length, out=self.ny, where=valid)
            slope = np.minimum(length, slope * 2)
        self.theta = np.arctan(slope)
        self.sini = np.sin(self.theta)
        self.fold = measured_shift(self.d, self.rim_map, soften=not self.liquid) if m.profile else None

    def _coords(self, ior, wave):
        m = self.m
        if m.profile == 1:
            offset = 0.
        else:
            refracted = np.arcsin(np.clip(self.sini / ior, -1, 1))
            offset = np.tan(self.theta - refracted) * self._optical_depth
        if self.fold is not None:
            # At default crystal settings the empirical profile is unscaled.
            # Scale continuously toward zero bending as the IOR approaches 1.
            gain = (1 - 1/ior) / (1 - 1/1.48) * m.thickness
            offset = (1 - m.profile) * offset + m.profile * self.fold * gain
        if self.liquid:
            # A shallow meniscus rolls the image into the rim. Bound the
            # excursion even on narrow strokes. The central plane is 1:1.
            cap = 2.3 * self.rim_map
            offset = cap * np.tanh(offset / cap) * _ease((1-self.t)/.52)
        offset *= wave
        x = self.x + self.xx - .5 - self.nx*offset
        y = self.y + self.yy - .5 - self.ny*offset
        lens = .036 * (ior - 1) * m.thickness * (1 - m.profile)
        if lens and not self.liquid:
            x -= (self.xx-self.w/2)*lens
            y -= (self.yy-self.h/2)*lens
        return self.pose.samples(x,y)

    def _iors(self):
        m = self.m
        if m.dispersion > 0 and m.ior > 1:
            return (max(1, m.ior-m.dispersion), m.ior, min(2.5, m.ior+m.dispersion))
        return (m.ior,)

    def sample_bounds(self, animate=False):
        """Conservative half-open source box, including blur and RGB separation.

        Each transmitted coordinate is affine in wave. The two extrema cover all animation
        phases. Include the neighbouring texel of bilinear reads, and expand
        for Pillow's three extended box passes before clipping to the slide.
        """
        H, W = self.bg.shape[:2]
        x0, y0, x1, y1 = W, H, 0, 0
        for ior in self._iors():
            for wave in ((.88, 1.12) if animate else (1.,)):
                x, y = self._coords(ior, wave)
                x0, y0 = min(x0, float(x.min())), min(y0, float(y.min()))
                x1, y1 = max(x1, float(x.max())), max(y1, float(y.max()))
        if self.liquid and self.m.reflection and self.m.ior > 1:
            x, y = self._environment_coords()
            x0, y0 = min(x0, float(x.min())), min(y0, float(y.min()))
            x1, y1 = max(x1, float(x.max())), max(y1, float(y.max()))
        pad = 3 * math.ceil(self.blur_radius + 1) + 1
        return (max(0, math.floor(x0) - pad), max(0, math.floor(y0) - pad),
                min(W, math.ceil(x1) + pad + 1), min(H, math.ceil(y1) + pad + 1))

    def _environment_coords(self):
        # Follow the outward normal into the surrounding slide. Backtrack
        # progressively as the surface becomes tangent to the centre plane.
        reach = self.rim_map * (1.06 - .94 * self.t)
        return self.pose.samples(self.x+self.xx-.5+self.nx*reach,
                                 self.y+self.yy-.5+self.ny*reach)

    def _liquid_frame(self, col, angle):
        m, d, t = self.m, self.d, self.t
        facing = self.nx*math.cos(angle) + self.ny*math.sin(angle)
        key = np.maximum(facing, 0)
        far = np.maximum(-facing, 0)
        contrast = min(1.4, ((m.ior-1)/.43)**.75)
        # Short absorption path below the lip, strongest away from the key.
        # Keep the two flanks open. No second stroke at the inner bevel.
        arch = np.exp(-((t-.20)/.26)**2)
        width = np.maximum(.75, self.rim_map*.044)
        lip = np.exp(-((d-.67*width)/width)**2)
        shade = contrast*(arch*(.07+.15*far+.045*key) + .19*lip*(1-key))
        col *= 1-shade[...,None]
        if contrast and m.reflection:
            # Schlick angular response, with two unequal, directional softboxes.
            # Sample the slide in linear RGB before adding the light sources.
            f0 = ((m.ior-1)/(m.ior+1))**2
            fresnel = f0 + (1-f0)*(1-np.cos(self.theta))**5
            env = sample(self.bg, *self._environment_coords())
            weight = np.minimum(.74, m.reflection*contrast*(fresnel+.22*arch)*(1-t))
            col += (env-col)*weight[...,None]
            # Narrow incident glint and a weaker, slightly inset return.
            glint = np.exp(-((d-1.65*width)/(1.16*width))**2)
            # A finite source tapers along a straight side as well as around
            # a corner. Use each pixel's tangent coordinate in slide light.
            across = ((self.xx/self.w-.5)*math.sin(angle) -
                      (self.yy/self.h-.5)*math.cos(angle))
            aperture = .19+.81*np.exp(-((across+.025)/.37)**2)
            keylight = (.009+(1.24*key**4+.16*far**8)*aperture)*lip
            returnlight = .64*far**5*glint*aperture
            sheen = .048*key**4*arch + .025*far**6*np.exp(-((t-.33)/.19)**2)
            shine = contrast*m.reflection*(keylight+returnlight+sheen+.006)
            col += (1-col)*np.minimum(shine,.98)[...,None]
        col = _reading_backing(col, m.readable, d, self.alpha)
        body = srgb(col)
        alpha = self.alpha
        if self.margin and contrast:
            # Gaussian half-plane approximation for contact and cast shadows.
            # Both die out before the picture boundary, including on rotation.
            u = self.sd/self.margin
            shadow = .10*erfc((u+.07*facing)/.24) + .105*erfc((u+.34*facing)/.55)
            shadow *= _ease((1-u)/.32)*contrast*(1-alpha)
            shadow_rgb = np.array([.024,.068,.148],np.float32)
            # Write straight RGBA for slide hosts. Do not bake the underlying
            # slide into partially transparent PNG pixels.
            total = alpha+shadow
            body = (body*alpha[...,None]+shadow_rgb*shadow[...,None])/np.maximum(total[...,None],1e-7)
            alpha = total
        rgba = np.concatenate([body,alpha[...,None]],axis=2)
        return Image.fromarray(np.uint8(np.clip(rgba*255+.5,0,255)))

    def gif_ready(self, image):
        """Bake fractional coverage only for GIF's one-bit transparency."""
        if not self.liquid:
            return image
        if self.pose.degrees:
            # GIFs made from a rotated shape use local picture coordinates.
            p = self.pose
            a,b = p.c,-p.s
            c,f = p.cx-a*self.w/2-b*self.h/2,p.cy+b*self.w/2-a*self.h/2
            base = self.slide.transform(image.size,Image.Transform.AFFINE,
                        (a,b,c,-b,a,f),Image.Resampling.BILINEAR)
        else:
            base = self.under.copy()
        base.paste(image,(0,0),image)
        base.putalpha(image.getchannel("A").point(lambda a: 255 if a>=4 else 0))
        return base

    def frame(self,phase=0,animate=False):
        m=self.m;t=self.t;d=self.d
        angle=math.radians(m.light)-self.pose.radians+(.3*math.sin(phase) if animate else 0)
        wave=1+.12*np.sin(self.xx/self.w*2*math.pi+self.yy/self.h*2-phase) if animate else 1
        iors = self._iors()
        if len(iors) == 1:
            col = sample(self.bg, *self._coords(m.ior, wave))
        else:
            col = np.empty((self.h,self.w,3), dtype=np.float32)
            for ch, ior in enumerate(iors):
                col[..., ch] = sample(self.bg[..., ch], *self._coords(ior, wave))
        # Beer–Lambert-style colored transmission in linear light. color describes
        # per-channel transmission at unit absorption depth, not an overlay fill.
        if self.trans is not None:
            refr=np.arcsin(np.clip(self.sini/m.ior,-1,1))
            path=m.density*m.thickness*(.72+.28*np.sin(t*np.pi/2))/np.maximum(np.cos(refr),.5)
            col*=np.power(self.trans,path[...,None])
        if self.liquid:
            return self._liquid_frame(col, angle)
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
        col = _reading_backing(col, m.readable, d, self.alpha)
        result=np.concatenate([srgb(col),self.alpha[...,None]],axis=2)
        return Image.fromarray(np.uint8(np.clip(result*255+.5,0,255)),"RGBA")

def _palette(frames):
    # Share a palette across frames so a moving highlight in the gap cannot
    # make stationary pixels flicker. Train it only on opaque, visible samples.
    samples = []
    for frame in frames:
        pixels = np.asarray(frame).reshape(-1,4)
        visible = pixels[pixels[:,3]>=128,:3]
        samples.append(visible[::max(1,len(visible)//8192)])
    pixels = np.concatenate(samples)
    if not len(pixels):
        pixels = np.zeros((1,3),np.uint8)
    strip = Image.fromarray(pixels.reshape(-1,1,3))
    palette = strip.quantize(colors=255,method=Image.Quantize.MEDIANCUT)
    colors = palette.getpalette()[:765]
    # Pillow can return a short palette for scenes with few distinct colors.
    colors.extend(colors[:3] * (256-len(colors)//3))
    palette.putpalette(colors)
    return palette


def _dither_map(size):
    # Interleaved gradient noise in screen coordinates. Do not carry error
    # from moving pixels into the stationary parts of a card or across frames.
    x = np.arange(size[0],dtype=np.float32)[None,:]
    y = np.arange(size[1],dtype=np.float32)[:,None]
    v = np.mod(52.982 * np.mod(.06711056*x+.00583715*y,1.),1.)
    return np.rint((v-.5)*8).astype(np.int16)[...,None]


def _indexed(frame, palette, noise=None):
    rgb = frame.convert("RGB")
    if noise is not None:
        rgb = Image.fromarray(np.uint8(np.clip(np.asarray(rgb)+noise,0,255)))
    rgb = rgb.quantize(palette=palette,dither=Image.Dither.NONE)
    codes = np.array(rgb)
    codes[codes==255] = 0  # entry 255 duplicates color zero until masked below
    codes[np.asarray(frame.getchannel("A"))<128] = 255
    im = Image.fromarray(codes)
    im.putpalette(palette.getpalette())
    im.info["transparency"] = 255
    return im


def shared_gif_frames(surface, states, render):
    """Quantize only unique states with one palette, including partial shadows."""
    unique = {k:surface.gif_ready(render(k)) for k in dict.fromkeys(states)}
    palette = _palette(unique.values())
    noise = _dither_map((surface.w,surface.h)) if surface.liquid else None
    indexed = {k:_indexed(image, palette, noise) for k,image in unique.items()}
    return [indexed[k] for k in states]


def gif_timing(frames, fps):
    """GIF stores centiseconds. Round timestamps to avoid accumulating drift."""
    ticks = [round(i * 100 / fps) for i in range(frames+1)]
    return [10*(b-a) for a,b in zip(ticks,ticks[1:])]


def render_material(background,output,rect,preset="crystal",overrides=None,mask=None,frames=24,fps=12,*,wps_export=False,rotation=0):
    with Image.open(background) as im:
        im=im.convert("RGB")
        maskimg=None
        if mask is not None:
            with Image.open(mask) as mi:maskimg=slide_mask(mi,rect,im.size,wps_export=wps_export)
        g=Surface(im,rect,material(preset,overrides),maskimg,rotation=rotation)
    out=Path(output)
    if out.suffix.lower()==".gif":
        if type(frames)!=int or type(fps)!=int or not 8<=frames<=60 or not 4<=fps<=30 or g.w*g.h*frames>25_000_000:raise ValueError("Animation limit exceeded")
        from glass import gif_frame
        def frame(i):
            return g.frame(i*2*math.pi/frames,True)
        imgs = (shared_gif_frames(g,range(frames),frame) if g.liquid else
                [gif_frame(frame(i)) for i in range(frames)])
        imgs[0].save(out,save_all=True,append_images=imgs[1:],duration=gif_timing(frames,fps),loop=0,disposal=2,transparency=255,optimize=False)
    elif out.suffix.lower()==".png":g.frame().save(out)
    else:raise ValueError("Expected PNG or GIF output")
    return g.sample_bounds(animate=out.suffix.lower()==".gif")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("background");p.add_argument("output");p.add_argument("rect",nargs=4,type=int)
    p.add_argument("--preset",choices=PRESETS,default="crystal");p.add_argument("--mask")
    p.add_argument("--options-json",default="{}");p.add_argument("--frames",type=int,default=24);p.add_argument("--fps",type=int,default=12)
    for k,(lo,hi) in RANGES.items():p.add_argument("--"+k,type=float)
    p.add_argument("--rotation",type=float,default=0)
    p.add_argument("--color");p.add_argument("--color2")
    a=p.parse_args();opts=json.loads(a.options_json)
    for k in (*RANGES,"color","color2"):
        v=getattr(a,k)
        if v is not None:opts[k]=v
    render_material(a.background,a.output,a.rect,a.preset,opts,a.mask,a.frames,a.fps,rotation=a.rotation)
