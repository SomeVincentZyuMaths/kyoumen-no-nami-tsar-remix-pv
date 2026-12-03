"""Causal Japanese-only pen. The two other inks still use the unchanged V3 glyph shader."""
from dataclasses import dataclass
from functools import lru_cache
from math import inf

import moderngl as gl
import numpy as np

from shared.score import SHOTS, ease
from shared.type_atlas import VERT
from v31.lettering import LettersV31

BANKS = tuple(round(b.t*1000) for a,b in zip(SHOTS, SHOTS[1:]) if (a.words=='right') != (b.words=='right'))

@dataclass(frozen=True)
class Note:
    start: float
    end: float
    left: float
    right: float
    y: float

def pen_runs(row, positions):
    """Split a real glyph interval at a side cut, preserving its sung fraction on each bank."""
    groups = []
    for u, (_,left,right,y) in zip(row['units'], positions, strict=True):
        a,b = u['start'],u['end']; splits = [a, *(c for c in BANKS if a<c<b), b]
        for st,en in zip(splits,splits[1:]):
            p = Note(st,en,left+(right-left)*(st-a)/(b-a),left+(right-left)*(en-a)/(b-a),y+12)
            prev = groups[-1][-1] if groups else None
            if not prev or p.y!=prev.y or st-prev.end>=170 or any(prev.end<=c<=st for c in BANKS): groups.append([])
            groups[-1].append(p)
    out=[]
    for i,g in enumerate(groups):
        hard = min(row['end'],groups[i+1][0].start if i+1<len(groups) else inf,
                   next((c for c in BANKS if c>g[0].start),inf))
        out.append((tuple(g),min(hard,g[-1].end+120)))
    return out

def stroke_at(runs, ms):
    for g,stop in runs:
        if not g[0].start<=ms<stop: continue
        first,last=g[0],g[-1]; l=r=first.left
        for p in g:
            if ms<p.start:break
            w=p.right-p.left; d=p.end-p.start; age=ms-p.start
            # The tip changes syllables first; the tail catches up. Both trajectories are
            # continuous at every onset, even for two consecutive 68 ms notes.
            a=p.left+.10*w; b=p.left+.62*w; finish_l=p.left+.31*w; finish_r=p.right-.045*w
            r += (b-r)*ease(0,min(86.,.52*d),age)+(finish_r-b)*ease(0,d,age)
            l += (a-l)*ease(0,min(130.,.88*d),age)+(finish_l-a)*ease(0,d,age)
        exit_len=min(85.,max(18.,(last.end-last.start)*.32),stop-first.start)
        leave=ease(stop-exit_len,stop,ms); l+=(r-l)*.64*leave
        gain=ease(first.start,first.start+min(70.,.44*(first.end-first.start)),ms)*(1-leave)
        if r-l>.15 and gain>.003:return l,r,first.y,gain
    return None

NIB='''#version 330
in vec2 uv;out vec4 frag;uniform vec4 box;uniform vec3 pigment;uniform float gain;
void main(){
    float width=box.z-2.;float x=uv.x*box.z-1.;float u=clamp(x/max(width,0.01),0.,1.);
    float belly=pow(max(0.,sin(3.14159265*u)),.65);
    float d=abs((uv.y-.5)*box.w-(.30*belly-.16*u));float aa=max(.65,fwidth(d)*.74);
    float v=1.-smoothstep(.55+1.03*belly-aa,.55+1.03*belly+aa,d);
    v*=smoothstep(-.8,1.3,x)*(1.-smoothstep(width-1.45,width+.8,x));
    frag=vec4(pigment,v*gain);
}'''

class MeasuredPen:
    @lru_cache(None)
    def runs(self,num):return pen_runs(self.timeline.rows[num-1], self.measured_setting(num)[4])

class LettersV32(MeasuredPen,LettersV31):
    def __init__(self,ctx):
        super().__init__(ctx); self.show_underline=True
        self.nib=ctx.program(vertex_shader=VERT,fragment_shader=NIB)
        quad=ctx.buffer(np.array([[0,0],[1,0],[0,1],[1,1]],'f4').tobytes());self.nib_vao=ctx.simple_vertex_array(self.nib,quad,'p')

    def lyric_mark(self,t,shot,row,x,y,current):
        pen=stroke_at(self.runs(row['id']),round(t*1000)) if self.show_underline else None
        if pen is None:return
        l,r,line,gain=pen
        self.nib['box'].value=(x+l-1,y+line-3.5,r-l+2,7.)
        self.nib['pigment'].value=current;self.nib['gain'].value=.97*gain
        self.nib_vao.render(gl.TRIANGLE_STRIP)
