"""Map a native group's local texture to the slide's pixel centres.

Geometry in Office is clockwise, origin top left. The host rotates the
picture fill on screen. Never rotate that output texture a second time.
"""
import math
from PIL import Image


def angle(value):
    if type(value) not in (int,float) or not -360 <= value <= 360:
        raise ValueError("Expected a finite rotation in degrees")
    return value % 360


class Pose:
    def __init__(self, rect, size, rotation, *, tolerance=1.01):
        self.degrees=angle(rotation)
        self.radians=math.radians(self.degrees)
        self.c=round(math.cos(self.radians),14)
        self.s=round(math.sin(self.radians),14)
        x,y,self.w,self.h=rect
        self.cx=x+self.w/2
        self.cy=y+self.h/2
        dx=(abs(self.c)*self.w+abs(self.s)*self.h)/2
        dy=(abs(self.s)*self.w+abs(self.c)*self.h)/2
        # Rounding of independent edges at export can cost a single pixel.
        if (self.cx-dx < -tolerance or self.cx+dx > size[0]+tolerance or
                self.cy-dy < -tolerance or self.cy+dy > size[1]+tolerance):
            raise ValueError("The rotated group extends beyond the slide")
        self.box=(math.floor(self.cx-dx),math.floor(self.cy-dy),
                  math.ceil(self.cx+dx),math.ceil(self.cy+dy))

    def samples(self,x,y):
        """Already displaced indices in local axes -> slide sample indices."""
        if not self.degrees:
            return x,y
        cx,cy=self.cx-.5,self.cy-.5
        dx,dy=x-cx,y-cy
        return cx+self.c*dx-self.s*dy,cy+self.s*dx+self.c*dy

    def composite(self,bg,layer):
        """Return clean and composited preview crops in the actual slide axes."""
        x,y,r,b=self.box
        pad=max(8,round(.16*min(self.w,self.h)))
        x,y=max(0,x-pad),max(0,y-pad)
        crop=bg.crop((x,y,min(bg.width,r+pad),min(bg.height,b+pad)))
        dx,dy=x-self.cx,y-self.cy
        # PIL's affine input is expressed in edge coordinates, unlike samples().
        matrix=(self.c,self.s,self.w/2+self.c*dx+self.s*dy,
                -self.s,self.c,self.h/2-self.s*dx+self.c*dy)
        overlay=layer.convert("RGBa").transform(crop.size,Image.Transform.AFFINE,
                    matrix,resample=Image.Resampling.BICUBIC).convert("RGBA")
        final=crop.copy()
        final.paste(overlay,(0,0),overlay)
        return crop,final
