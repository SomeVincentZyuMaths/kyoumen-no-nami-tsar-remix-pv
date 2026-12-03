"""Geometry and motion tests on every frame of the actual four-deliverable edit."""
from itertools import combinations
from math import ceil
import numpy as np
from shared.score import FPS, Sound, shot_at
from v2.checks import require, silhouette_gap
from v2.physics import collision_track, sat
from v3.checks import ASPECT, MIRROR, Paper, clear_of_text, quad, water_rim
from v3.layout import COUNTS, layout3
from .edit import BREAK, CUTS, FAN, INTRO, IRIS, LANDING, REEL, STYLES, cut_at
from .lettering import Opening
from .rhythm import Rhythm
from .scene import CHORUS, picture

class ProofPaper(Opening,Paper):pass

def clearance(pic,boxes,t):
    k=pic.shot.scene;stones=pic.stones
    vs=[s.verts() for s in stones];screen=[pic.screen(v) for v in vs]
    lo=np.array([p.min(0) for p in screen]);hi=np.array([p.max(0) for p in screen])
    require(len(stones)==COUNTS[k] and np.isfinite(lo).all() and np.isfinite(hi).all(),(t,k,'invalid cast'))
    # The physical impact scene deliberately sends the third crystal out of frame.
    if k!='bloom_wide':
        require(lo[:,0].min()>-ASPECT and hi[:,0].max()<ASPECT and lo[:,1].min()>-1 and hi[:,1].max()<1,
                (t,k,'cropped body',lo.min(0),hi.max(0)))
    minimum=10.
    for i,j in combinations(range(len(stones)),2):
        if k=='bloom_wide':
            hit=sat(stones[i],stones[j]);require(hit is None or hit[0]<.0002,(t,k,'interpenetration',i,j));continue
        # A strict separating axis in projection also excludes actual 3-D intersections.
        gap=max((lo[i]-hi[j]).max(),(lo[j]-hi[i]).max())
        if gap<=.02:gap=silhouette_gap(screen[i],screen[j])
        require(gap>.013,(round(t,3),k,'glued silhouettes',i,j,round(float(gap),5)));minimum=min(minimum,gap)
    if k=='corona':
        centers=pic.screen(np.array([s.p for s in stones]));x,y=(centers[0]+centers[9])*.5
        hole=quad((x-.23,y-.18,x+.23,y+.18));require(all(silhouette_gap(hole,p)>.012 for p in screen),(t,'closed iris'))
    narrative=boxes[(boxes[:,1]>-.67)&(boxes[:,3]<.68)]
    wet=[i for i,v in enumerate(vs) if v[:,1].min()<0]
    require(len(wet)==len(pic.wakes),(round(t,3),k,'unmatched contact',wet))
    for i,w in zip(wet,pic.wakes):
        require(not stones[i].opening and vs[i][:,1].max()>0,(t,k,'non-solid contact'));water_rim(stones[i],w,pic.horizon,t)
    for i,p in enumerate(screen):
        clear_of_text(p,lo[i],hi[i],boxes,t,i,'body')
        m=pic.screen(vs[i]*MIRROR);clear_of_text(m,m.min(0),m.max(0),narrative,t,i,'reflection')
        if stones[i].opening:require(vs[i][:,1].min()>.015,(t,k,'open shell in water',i))
    return float(minimum),len(wet)

def identity(pic):return np.array([s.instance() for s in pic.stones])

def geometry():
    snd=Sound(with_rhythm=True);rh=Rhythm(snd);paper=ProofPaper();first=paper.timeline.rows[0]['start']/1000
    require(first==12.351 and rh.vocal_end=={'bloom':90.310,'corona':237.230},'different vocal edit')
    require(len(CUTS)==10 and LANDING==186 and len(INTRO)==540 and len(REEL)==762 and REEL.count(None)==BREAK==12,'different reel')
    require(paper.timeline.at((ceil(first*FPS)-1)/FPS)==(None,None) and paper.timeline.at(ceil(first*FPS)/FPS)[1]==0,'first sung frame')
    require(paper.opening_alpha(LANDING/FPS)==1.,'title did not land at full strength')
    palettes=set();kinds=set();opened=set();intro_scenes=set();wet=frames=0;gap=10.;last={};step=0.
    sung_peak=0.;drops={k:0. for k in CHORUS};motion={};lens={}
    for n in (*INTRO,*FAN,*IRIS):
        t=n/FPS;shot=shot_at(t);audio=snd.at(t);index=cut_at(t)
        boxes=paper.printed(t,shot,snd.duration);row,_=paper.timeline.at(t)
        require(bool(len(boxes))==(index is None),(n,'HUD/credit/lyric leaked into montage or missing type'))
        base=layout3(shot,t,audio)[0] if index is None else None
        versions=('relay',) if n in INTRO else STYLES
        for style in versions:
            pic=picture(t,audio,rh,style);k=pic.shot.scene;frames+=1
            g,w=clearance(pic,boxes,t);gap=min(gap,g);wet+=w
            if index is not None:
                palettes.add(pic.shot.palette);kinds.update(s.k for s in pic.stones);opened.update(s.opening>0 for s in pic.stones);intro_scenes.add(k)
            if style=='relay':physical=identity(pic)
            if style=='accent':
                require(np.array_equal(physical,identity(pic)),(t,'B changed the physical take'));lens[n]=pic.zoom
            if index is None and (style!='accent' or row or k not in CHORUS):require(pic.zoom==1.,(t,style,'unexpected camera move'))
            centers=pic.screen(np.array([s.p for s in pic.stones]));tag=(k,index if index!=len(CUTS)-1 else None)
            if style in last and last[style][:2]==(n-1,tag):
                d=float(np.linalg.norm(centers-last[style][2],axis=1).max());step=max(step,d)
                require(d<.105,(t,k,style,'jump within a shot',d))
            last[style]=(n,tag,centers)
            if base is not None:
                scale=np.array([s.s[0]/b.s[0]-1 for s,b in zip(pic.stones,base)])
                if row:sung_peak=max(sung_peak,float(scale.max()));require(scale.max()<.034,(t,'lyric pulse too large'))
                if k in CHORUS and style!='accent':
                    motion[style,n]=scale;drops[k]=max(drops[k],float(scale.max()))
        if n==LANDING:
            require(pic.clock==t and k=='relic' and pic.zoom==1. and len(boxes)>10,'title landing did not restore original shot')
    require(palettes==set(range(7)) and len(kinds)==4 and opened=={True,False} and {'corona','bloom','shoal'}<=intro_scenes,'missing intro material')
    require(.017<sung_peak<=.034 and all(.08<=v<=.141 for v in drops.values()),('wrong dynamic range',sung_peak,drops))
    spread={};lens_peaks={}
    for k,clock in [('bloom',FAN),('corona',IRIS)]:
        accents=rh.accents[k];active=np.array([lens[n]>1.0001 for n in clock]);rises=np.diff(active.astype(int),prepend=0)
        require((rises==1).sum()==3,(k,'wrong number of B accents'))
        lens_peaks[k]=[round(max(lens[n] for n in range(round(b.time*FPS),round(b.time*FPS)+16))-1.,4) for b in accents]
        require(all(.018<v<=.0201 for v in lens_peaks[k]),(k,lens_peaks[k]))
        peak=round(accents[1].time*FPS);cast=slice(1,None) if k=='bloom' else slice(None)
        for style in ('relay','unison'):
            curves=np.array([motion[style,n][cast] for n in range(peak,peak+12)])
            spread[k,style]=int(np.ptp(curves.argmax(axis=0)))
        require(spread[k,'unison']<=1 and spread[k,'relay']>=(2 if k=='bloom' else 5),(k,'group phase did not change',spread))
    for t in (103.2,112.5,120.7,122.0667,172.5):
        sh=shot_at(t);audio=snd.at(t);expected=np.array([s.instance() for s in layout3(sh,t,audio)[0]])
        for style in STYLES:
            pic=picture(t,audio,rh,style);require(np.array_equal(identity(pic),expected) and pic.zoom==1.,(t,'disturbed protected shot'))
    require([(round(t,4),i,j) for t,i,j in collision_track()[2]]==[(120.7,0,1),(122.0667,1,2)],'changed physical contacts')
    return dict(picture_frames=frames,spacer_frames=3*BREAK,opening_cuts=len(CUTS),opening_palettes=len(palettes),cuts_of_stone=sorted(kinds),
                sung_end_s=rh.vocal_end,sung_peak_pct=round(sung_peak*100,2),drop_peak_pct={k:round(v*100,2) for k,v in drops.items()},
                min_screen_gap=round(gap,4),max_step=round(step,4),water_contact_checks=wet,
                group_peak_spread_frames={k:{s:spread[k,s] for s in ('relay','unison')} for k in sorted(CHORUS)},
                lens_accent_s={k:[round(b.time,3) for b in v] for k,v in rh.accents.items()},lens_peak_fraction=lens_peaks)
