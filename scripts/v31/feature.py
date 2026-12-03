"""Acceptance of the continuous V3.1 feature, independent of the optional proof MP4s."""
from math import ceil
import re
import subprocess as sp
import numpy as np
from PIL import Image
from shared.score import FPS, ROOT, SHOTS, Sound, shot_at
from v2.checks import require
from v2.physics import collision_track
from v3.checks import karaoke  # identical three-track type and performance master
from .checks import ProofPaper, clearance
from .delivery import SIZE, closer
from .edit import BREAK, CUTS, FAN, FILES, INTRO, IRIS, LANDING, MASTER_STYLE, cut_at
from .rhythm import Rhythm
from .scene import CHORUS, picture

def geometry(frames):
    sound=Sound(True);rh=Rhythm(sound);paper=ProofPaper();shots=set();sung=set();pushes=[];zoomed=False;gap=10.;wet=0
    require(frames==ceil(sound.duration*FPS)==8067 and MASTER_STYLE=='accent','wrong feature edit')
    for n in range(frames):
        t=n/FPS;shot=shot_at(t);pic=picture(t,sound.at(t),rh,MASTER_STYLE);boxes=paper.printed(t,shot,sound.duration)
        g,w=clearance(pic,boxes,t);gap=min(gap,g);wet+=w;shots.add(shot.scene)
        row,j=paper.timeline.at(t)
        if row and j is not None:sung.add((row['id'],j))
        if cut_at(t) is not None:require(not len(boxes),(n,'borrowed montage type'));continue
        require(pic.clock==t and pic.shot==shot,(n,'cutaway clock leaked into feature'))
        on=pic.zoom>1.0001
        if on:require(shot.scene in CHORUS and row is None and t>rh.vocal_end[shot.scene] and pic.zoom<=1.021,(n,'bad lens accent'))
        if on and not zoomed:pushes.append((shot.scene,n))
        zoomed=on
    beats=[(k,b.time) for k in ('bloom','corona') for b in rh.accents[k]]
    require(len(pushes)==len(beats)==6 and all(k==scene and abs(n/FPS-t)<=1.01/FPS for (k,n),(scene,t) in zip(pushes,beats)),('misplaced camera beats',pushes))
    require(shots=={s.scene for s in SHOTS} and len(sung)==263,'missing shot or sung unit')
    hits=[(round(t,4),i,j) for t,i,j in collision_track()[2]];require(hits==[(120.7,0,1),(122.0667,1,2)],hits)
    return dict(feature_style=MASTER_STYLE,physics_frames=frames,min_nonimpact_screen_gap=round(gap,4),contact_frames=wet,
                camera_onset_s=[round(t,3) for _,t in beats],impacts_s=[t for t,_,_ in hits])

def edition_frames(path,read_frame):
    from render import Film
    film=Film(1920,1080,'v3.1');peaks={round(b.time*FPS)+2 for group in film.rhythm.accents.values() for b in group}
    # Sample a *voiced* frame in every line. A line may be on screen even when
    # nothing should be lit, e.g. the inter-syllable rest at source frame 882.
    ink={371};cores={2830,7278}
    for row in film.letters.timeline.rows:
        u=max(row['units'],key=lambda x:x['end']-x['start'])
        a=(u['start']*FPS+999)//1000;b=(u['end']*FPS-1)//1000;ink.add((a+b)//2)
    ns={c.frame for c in CUTS}|peaks|ink|cores|{LANDING-1,LANDING,INTRO.stop,FAN.stop,3138,3441,3621,3663,5190,IRIS.stop,7950,8066}
    errors={}
    for n in sorted(ns):
        t=n/FPS;actual=read_frame(path,max(0.,(n-.12)/FPS),*SIZE)
        def reference():return np.asarray(film.image(t).resize(SIZE,Image.Resampling.LANCZOS),'f4')
        on=reference();err=float(np.abs(on-actual).mean());require(err<5.5,(n,'mismatched master frame',err));errors[n]=round(err,2)
        if n in peaks:
            film.style='relay'
            try:closer(actual,on,reference(),(n,'B lens accent vs locked A lens'))
            finally:film.style=MASTER_STYLE
        if n in ink:
            require(film.letters.timeline.at(t)[1] is not None,(n,'expected a voiced frame'))
            film.letters.show_highlight=False
            try:closer(actual,on,reference(),(n,'active syllable'))
            finally:film.letters.show_highlight=True
        if n in cores:
            film.show_cores=False
            try:closer(actual,on,reference(),(n,'opened crystal core'))
            finally:film.show_cores=True
    return errors

def continuous_audio(src,dst,sr):
    """Compare the aligned recordings throughout, not only on each side of a splice."""
    require(abs(len(src)-len(dst))<sr*.04,'unexpected amount of AAC padding')
    corrs=[]
    for i in range(0,min(len(src),len(dst)),sr):
        stop=min(i+sr,len(src),len(dst));a=src[i:stop].astype('f8');b=dst[i:stop].astype('f8')
        aa=a@a
        if aa<len(a)*1.e-8:continue
        corrs.append(float((a@b)/max(1.e-12,np.sqrt(aa*(b@b)))))
    require(len(corrs)>260 and min(corrs)>.97,('discontinuity in full audio',len(corrs),min(corrs,default=0.)))
    return dict(waveform_windows=len(corrs),worst_correlation=round(min(corrs),5))

def compare_previews(master):
    """Compare *all* matching decoded frames by index. Never compare or insert the reel spacer."""
    folder=ROOT/'pv'/'v3.1'/'样片';report={}
    for key,take,span,first in [('opening','intro',INTRO,0),('fan',MASTER_STYLE,FAN,0),('iris',MASTER_STYLE,IRIS,len(FAN)+BREAK)]:
        def timeline(inlet,n,label):return f'[{inlet}:v:0]trim=start_frame={n}:end_frame={n+len(span)},setpts=PTS-STARTPTS,scale=640:360:flags=lanczos,format=yuv420p[{label}]'
        graph=';'.join((timeline(0,span.start,'m'),timeline(1,first,'p'),'[m][p]ssim=stats_file=-:shortest=1[out]'))
        text=sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(master),'-i',str(folder/FILES[take]),
            '-filter_complex',graph,'-map','[out]','-an','-frames:v',str(len(span)),'-f','null','-'],text=True)
        scores=[float(s) for s in re.findall(r'\bAll:([\d.]+)',text)]
        require(len(scores)==len(span) and min(scores)>.97 and np.mean(scores)>.99,(key,'different approved take',len(scores),min(scores,default=0.)))
        report[key]=dict(frames=len(scores),min_ssim=round(min(scores),5),mean_ssim=round(float(np.mean(scores)),5))
    return report
