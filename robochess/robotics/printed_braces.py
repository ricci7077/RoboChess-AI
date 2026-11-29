"""Geometry shared by the modular external braces and collision bounds."""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil, dist


BRACE_WIDTH = 28.
BRACE_THICKNESS = 16.
LAP_HALF = 9.
BRACE_OFFSET = 12.
PIN_DIAMETER = 6.
PIN_HOLE = 6.5


def add(point, direction, distance):
    return tuple(a + b*distance for a,b in zip(point,direction))


@dataclass(frozen=True)
class Brace:
    start: tuple
    end: tuple
    normal: tuple
    stride: float
    count: int

    @property
    def direction(self):
        length = dist(self.start,self.end)
        return tuple((b-a)/length for a,b in zip(self.start,self.end))

    def station(self, index):
        return add(self.start,self.direction,index*self.stride)

    @property
    def transverse(self):
        x,y,z = self.direction
        a,b,c = self.normal
        return (b*z-c*y,c*x-a*z,a*y-b*x)

    def bounds(self):
        """Short boxes contain diagonal stock, pins and anchor blocks."""
        length = self.stride*self.count
        slices = ceil((length+2*LAP_HALF)/48)
        size = (length+2*LAP_HALF)/slices
        boxes = []
        pin_center = add(self.start,self.normal,-.5)
        radius = [abs(t)*BRACE_WIDTH/2 + abs(n)*(BRACE_OFFSET-.5) for t,n in zip(self.transverse,self.normal)]
        for i in range(slices):
            ends = (add(pin_center,self.direction,i*size-LAP_HALF),
                    add(pin_center,self.direction,(i+1)*size-LAP_HALF))
            boxes.append((tuple(min(a,b)-r for a,b,r in zip(*ends,radius)),
                          tuple(max(a,b)+r for a,b,r in zip(*ends,radius))))
        for end in (self.start,self.end):
            corners = [add(add(add(end,self.direction,u),self.transverse,v),self.normal,n)
                       for u in (-LAP_HALF,LAP_HALF) for v in (-BRACE_WIDTH/2,BRACE_WIDTH/2)
                       for n in (-BRACE_OFFSET-.05,0.)]
            coordinates = tuple(zip(*corners))
            boxes.append((tuple(map(min,coordinates)),tuple(map(max,coordinates))))
        return boxes


def brace_layout(frame):
    from .printed_frame import axes, modules, runs

    x,y,_ = axes(frame)
    post = runs(frame)[0]
    sections = list(modules(frame,post))
    if len(sections) == 1:
        low,high = (post.start[2]+post.length*f for f in (.25,.75))
    else:
        low,high = sections[0][0][2],sections[-1][0][2]
    offset = frame.section/2+BRACE_OFFSET
    faces = [((x[0],b,low),(x[1],b,high),(0.,sign,0.)) for b,sign in zip(y,(-1.,1.))]
    faces += [((a,y[0],low),(a,y[1],high),(sign,0.,0.)) for a,sign in zip(x,(-1.,1.))]
    braces = []
    for start,end,normal in faces:
        length = dist(start,end)
        count = ceil(length/(frame.segment-2*LAP_HALF))
        braces.append(Brace(add(start,normal,offset),add(end,normal,offset),normal,length/count,count))
    return tuple(braces)
