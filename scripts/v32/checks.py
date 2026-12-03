"""Full-edit geometry and timing checks. Never equate a camera push with moving a crystal."""
from collections import defaultdict
from math import ceil

import numpy as np

from shared.score import FPS, SHOTS, Sound, shot_at
from v2.checks import require
from v2.physics import collision_track
from v3.checks import karaoke as check_legacy_ink
from v31.checks import ProofPaper, clearance
from v31.edit import CUTS, LANDING, cut_at
from .lettering import MeasuredPen, stroke_at
from .scene import Performance, picture, score

BUILD=(94.467,98.067,104.233)
DROP={'tunnel':(108.333,109.700),'cutaway':(110.733,115.200),'bloom_wide':(120.667,122.067)}
LAST=(243.767,250.633,253.700)
SIX=range(6621,6627)  # a real handoff on the second printed Japanese row
AXES=np.array([(np.cos(a),np.sin(a)) for a in np.arange(32)*(2*np.pi/32)]).T

class Paper(MeasuredPen,ProofPaper):
    def printed(self,t,shot,total):
        boxes=super().printed(t,shot,total);row,_=self.timeline.at(t)
        if row is None:return boxes
        p=stroke_at(self.runs(row['id']),round(t*1000))
        if p:
            x,y=self.lyric_origin(shot,self.setting(row['id'])[3])
            l,r,line,alpha=p;self.place(self.solid,x+l-1,y+line-3.5,None,alpha,width=r-l+2,height=7.)
        return np.array(self.boxes,dtype=float).reshape(-1,4)

def boundary(a,b):
    """Largest change in directional support of any silhouette, after perspective, in 1080p pixels."""
    return max(float(np.abs((a.screen(x.verts())@AXES).max(0)-(b.screen(y.verts())@AXES).max(0)).max())*540
               for x,y in zip(a.stones,b.stones,strict=True))

def geometry(frames,paper_type=Paper):
    sound=Sound(True);r=Performance(sound);paper=paper_type();gap=10.;wet=0;sung=set();coverage=defaultdict(float);bins=defaultdict(float)
    require(frames==ceil(sound.duration*FPS)==8067,'wrong frame clock')
    peaks={round(b.time*FPS)+1 for b in r.beats if b.weight>.38 and .1<b.time<sound.duration-.6}
    contacts=collision_track()[2];require([(round(t,4),i,j) for t,i,j in contacts]==[(120.7,0,1),(122.0667,1,2)],contacts)
    last=None;step=0.;samples={}
    for n in range(frames):
        t=n/FPS;audio=sound.at(t);shot=shot_at(t);cut=cut_at(t);pic=picture(t,audio,r);k=pic.shot.scene
        boxes=paper.printed(t,shot,sound.duration);g,w=clearance(pic,boxes,t);gap=min(g,gap);wet+=w
        if cut is not None:require(not len(boxes) and pic.shot.scene==CUTS[cut].scene,(n,'changed opening'))
        else:require(pic.clock==t and pic.shot==shot,(n,'wrong source clock'))
        if 94<=t<129:require(pic.zoom==1.,(n,'camera moved in a first-drop comparison'))
        row,j=paper.timeline.at(t)
        if row and j is not None:sung.add((row['id'],j))
        centers=pic.screen(np.array([s.p for s in pic.stones]));tag=(k,cut)
        if last and tag==last[0]:
            v=float(np.linalg.norm(centers-last[1],axis=1).max());step=max(step,v);require(v<.107,(n,k,'trajectory jumped',v))
        last=tag,centers
        if n in peaks or k=='bloom_wide':
            off=picture(t,audio,r,False)
            if k=='bloom_wide':
                offsets=np.array([s.p-b.p for s,b in zip(pic.stones,off.stones)])
                require(np.ptp(offsets,axis=0).max()<1.e-12 and np.abs(offsets[:,1:]).max()==0 and
                        all(np.array_equal(s.s,b.s) and np.array_equal(s.a,b.a) for s,b in zip(pic.stones,off.stones)),(n,'relative rigid-body pose changed'))
            if n in peaks:
                px=boundary(pic,off);coverage[k]=max(coverage[k],px);bins[int(t//2)]=max(bins[int(t//2)],px);samples[n]=px
    require(set(coverage)=={s.scene for s in SHOTS} and min(coverage.values())>1.,('silent shot',coverage))
    require(min(bins.values())>.25,('silent two-second window with recorded attacks',bins))
    require(len(sung)==263 and LANDING==186,('incomplete edit',len(sung)))
    def at(t):return samples[round(t*FPS)+1]
    drop={k:[round(at(t),2) for t in times] for k,times in DROP.items()};warm=[at(t) for t in BUILD]
    require(min(sum(drop.values(),[]))>=16 and np.median(sum(drop.values(),[]))>1.5*np.median(warm),(drop,warm))
    require(all(at(t)>12 for t in LAST) and score(124.491)==score(50.),'lost final chorus, tide or vocal handback')
    return dict(physics_frames=frames,scenes_with_physical_beats=len(coverage),audible_2s_windows=len(bins),
                drop_silhouette_px=drop,build_silhouette_px=[round(v,2) for v in warm],final_ring_and_tide_px=[round(at(t),2) for t in LAST],
                min_screen_gap=round(gap,4),frames_with_actual_waterline=wet,max_projected_step=round(step,4),impacts_s=[round(h[0],4) for h in contacts])

def karaoke(paper_type=Paper):
    out=check_legacy_ink(paper_type);p=paper_type();covered=rests=wraps=0
    for row in p.timeline.rows:
        pos=p.measured_setting(row['id'])[4];runs=p.runs(row['id'])
        for i,(u,(rail,l,r,y)) in enumerate(zip(row['units'],pos,strict=True)):
            times=range(ceil(u['start']*FPS/1000),ceil(u['end']*FPS/1000));marks=[stroke_at(runs,round(n/FPS*1000)) for n in times]
            require(any(m and m[2]==y+12 and m[1]>l and m[0]<r and m[3]>.1 for m in marks),(row['id'],i,'never under the sung Japanese block'))
            covered+=1
            if i and u['start']-row['units'][i-1]['end']>=170:
                require(stroke_at(runs,u['start']-1) is None,(row['id'],i,'bridged a rest'));rests+=1
            if i and pos[i-1][0]!=rail:
                require(not stroke_at(runs,u['start']) and not any(len({note.y for note in run})>1 for run,_ in runs),'pen flew back to the next row');wraps+=1
        require(not stroke_at(runs,row['start']-1) and not stroke_at(runs,row['end']),'leaking pen')
    require(covered==263 and rests and wraps,'incomplete pen coverage')
    return dict(**out,japanese_pen_units=covered,long_rests_checked=rests,wrapped_row_handoffs=wraps)
