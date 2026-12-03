"""V3.1 moves the solids, not the subtitles. The only lens accent is a separate B pass."""
from dataclasses import dataclass
from math import sin, pi
import numpy as np
from shared.score import FPS, Shot, ease, shot_at
from v2.camera import CAM_Z, FOCAL, project
from v3.layout import layout3
from .edit import CUTS, LANDING, SCENES, STYLES, cut_at

PROTECTED={'tunnel','cutaway','stillwater','bloom_wide'}  # credits, still water, collision bodies
CHORUS={'bloom','corona'}

@dataclass
class Picture:
    shot:Shot
    clock:float
    stones:list
    wakes:list
    focus:tuple
    horizon:float
    zoom:float

    def screen(self,vertices):
        """Physical projection followed by the same optical crop as the GPU, about the horizon."""
        pivot=np.array([0.,self.horizon]);return pivot+(project(vertices,self.horizon)-pivot)*self.zoom

def centre(points,k):
    if k=='corona':return (points[0]+points[9])*.5
    if k=='tide':return (points[0]+points[4])*.5
    return points[0]

def montage(index,t):
    cut=CUTS[index];age=t-cut.frame/FPS
    until=CUTS[index+1].frame if index+1<len(CUTS) else LANDING
    u=min(1.,max(0.,age*FPS/(until-cut.frame)))
    # Match the location of the dominant facet across cuts. In the final shot the
    # subject glides back to its V3 position and speed before the title lands.
    landing=1.-ease(0.,1.,u) if until==LANDING else 1.
    anchor=cut.anchor+.035*sin(pi*u)*(1 if index%2==0 else -1)
    close=.045 if cut.scene in CHORUS or cut.scene=='tide' else .115
    zoom=1.+landing*close*(.72+.28*u)
    return SCENES[cut.scene],cut.pose+age*cut.speed,anchor,landing,zoom

def shift_cast(stones,wakes,dx):
    offsets=[dx*(CAM_Z-s.p[2])/FOCAL for s in stones]
    for s,off in zip(stones,offsets):s.p[0]+=off
    # The first solid is the wet hero. Translate its actual plane intersection, not
    # a decorative ripple or the image after projection. Its virtual image follows it.
    for rim in wakes:
        rim.center[0]+=offsets[0];rim.rim[:,0]+=offsets[0]

def group_delay(k,i,near):
    if k=='corona':return .265*i/17.  # one wave travelling along the empty ring
    if k=='bloom':
        if i==0:return .035
        fan=(i-1)/7 if i<=8 else (i-9)/6
        return .014+.095*(1.-near)+.062*fan
    return .032*(1.-near)

def move_cast(k,stones,hz,play,rhythm,style,gate):
    if k in PROTECTED or len(stones)<2:return
    group=k in CHORUS;indices=range(0 if group else 1,len(stones))
    points=project(np.array([s.p for s in stones]),hz);origin=centre(points,k)
    zs=np.array([stones[i].p[2] for i in indices]);low=zs.min();span=max(.36,float(zs.max()-low))
    for i in indices:
        s=stones[i];near=min(1.,max(0.,(s.p[2]-low)/span))
        # Same onset for every spoke in C; A and B share exactly the same physical pass.
        delay=0. if style=='unison' and group else group_delay(k,i,near)
        size,stroke=rhythm.pulse(play-delay)
        soft_amp=.017+.016*near;soft_step=.003+.009*near
        boost=gate/rhythm.reference[k] if group else 0.
        loud=min(1.,size*boost);kick=np.clip(stroke*boost,-.30,1.)
        amount=size*soft_amp*(1.-gate)+loud*(.086+.054*near)
        travel=stroke*soft_step*(1.-gate)+kick*(.043+.039*near)
        if k=='bloom' and i==0:  # the keystone opens in place; let the two arcs carry the impulse
            amount*=.66;travel=0.
        radial=points[i]-origin;length=float(np.linalg.norm(radial))
        # Resolve the displacement onto the long and short axes of the frame. The
        # lower arc skims the water instead of punching through it on a bass hit.
        radial=radial/max(length,1.e-8);q=(CAM_Z-s.p[2])/FOCAL
        delta=radial*np.array([1.,.48])*travel*q
        s.s*=1.+amount;s.p[:2]+=delta
        if group and (s.p[1]<.36 or s.opening):
            bottom=s.verts()[:,1].min();s.p[1]+=max(0.,.020-bottom)

def picture(t,sound,rhythm,style='relay'):
    if style not in STYLES:raise ValueError(style)
    index=cut_at(t);shot=shot_at(t);clock=t;zoom=1.
    if index is not None:shot,clock,anchor,landing,zoom=montage(index,t)
    stones,wakes,focus,hz=layout3(shot,clock,sound);k=shot.scene
    if index is not None:
        pts=project(np.array([s.p for s in stones]),hz)
        dx=landing*(anchor-centre(pts,k)[0]);shift_cast(stones,wakes,dx);focus=(focus[0]+dx,hz)
    # Never use the clock of a quoted chorus, a word gap, or an interlude title as
    # evidence of a drop. Only the end of the performed *line* can open this gate.
    gate=0.
    if index is None and k in CHORUS:
        end=rhythm.vocal_end[k];gate=ease(end,end+.42,t)
        if style=='accent':zoom+=.020*rhythm.sample(rhythm.lens,t)*gate
    move_cast(k,stones,hz,t,rhythm,style,gate)
    return Picture(shot,clock,stones,wakes,focus,hz,float(zoom))
