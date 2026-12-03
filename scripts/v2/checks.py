"""Delivery tests specific to this edit: convex separation, mirror contact and semantic karaoke."""
from itertools import combinations
import math
import subprocess as sp
import numpy as np
from shared.score import FPS, shot_at
from .camera import CAM_Y,CAM_Z,FOCAL,project
from .physics import FIRST, SECOND, HZ, collision_track, layout2, sat
from .timeline import Timeline, active, MASTER

def require(ok, message):
    if not ok:raise ValueError(message)

def silhouette_gap(a,b):
    """A positive value is a separating axis for the projected convex polygons."""
    cheap=max(np.max(a.min(0)-b.max(0)),np.max(b.min(0)-a.max(0)))
    if cheap>.02:return cheap
    def boundary(p):
        pts=sorted(map(tuple,p));half=[]
        for ordered in (pts,reversed(pts)):
            chain=[]
            for x,y in ordered:
                while len(chain)>=2:
                    (ax,ay),(bx,by)=chain[-2:]
                    if (bx-ax)*(y-ay)>(by-ay)*(x-ax):break
                    chain.pop()
                chain.append((x,y))
            half.extend(chain[:-1])
        return np.array(half)
    v1,v2=boundary(a),boundary(b);e=np.concatenate([np.roll(v,-1,axis=0)-v for v in (v1,v2)])
    e=e[np.linalg.norm(e,axis=1)>1e-9];axis=np.stack((-e[:,1],e[:,0]),axis=1);axis/=np.linalg.norm(axis,axis=1)[:,None]
    av,bv=a@axis.T,b@axis.T
    return max(np.max(av.min(0)-bv.max(0)),np.max(bv.min(0)-av.max(0)))

def geometry(frames):
    _,_,hits=collision_track()
    require(len(hits)==2 and [(i,j) for _,i,j in hits]==[(0,1),(1,2)] and
            all(abs(t-x)<=1/HZ for (t,_,_),x in zip(hits,[FIRST,SECOND])),f'Unexpected impulses: {hits}')
    peak=wet=0;gap=2.;audio=(0.,)*4
    for n in range(frames):
        t=n/FPS;shot=shot_at(t);stones,rims,_,hz=layout2(shot,t,audio);peak=max(peak,len(stones))
        require(1<=len(stones)<=6 and len(rims)<=1,(t,'density/contact budget'))
        verts=[s.verts() for s in stones]; screen=[project(v,hz) for v in verts]
        for i,j in combinations(range(len(stones)),2):
            v,w=verts[i],verts[j]
            if np.all(v.max(0)>=w.min(0)) and np.all(w.max(0)>=v.min(0)):
                overlap=sat(stones[i],stones[j]);require(not overlap or overlap[0]<.0002,(t,'interpenetration',i,j,overlap))
            if shot.scene!='bloom_wide':
                g=silhouette_gap(screen[i],screen[j]);gap=min(gap,g);require(g>.012,(t,'glued silhouettes',i,j,g))
        crossing=[s for s,v in zip(stones,verts) if v[:,1].min()<0<v[:,1].max()];require(len(crossing)==len(rims),(t,'phantom/missing water contact'))
        for stone,rim in zip(crossing,rims):
            wet+=1;w=np.c_[rim.rim[:,0],np.zeros(len(rim.rim)),rim.rim[:,1]]
            # Each rim vertex must lie on a real hull edge (two supporting planes), not merely on y=0.
            vertices,normals,_=stone.geometry();normals=normals/np.linalg.norm(normals,axis=1)[:,None]
            signed=w@normals.T-(vertices@normals.T).max(0)
            require(signed.max()<3e-5 and np.partition(abs(signed),1,axis=1)[:,1].max()<3e-5,(t,'waterline not on hull edge'))
            # Independently reconstruct the water sample along the sea shader's camera ray.
            xy=project(w,hz);depth=CAM_Y*FOCAL/(hz-xy[:,1]);xz=np.c_[xy[:,0]*depth/FOCAL,CAM_Z-depth]
            require(np.allclose(xz,rim.rim,atol=1e-6) and rim.radius>0,(t,'water shader samples off the stone'))
    return dict(physics_frames=frames,max_stones=peak,contact_frames=wet,min_nonimpact_screen_gap=round(float(gap),4),impacts_s=[round(h[0],4) for h in hits])

def ass_frame(t,name='518090801.trilingual.ass',scale=1):
    w,h=640*scale,360*scale
    cmd=['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',f'color=black:s={w}x{h}:r=100',
         '-vf',f'setpts=PTS+{t:.3f}/TB,ass={name}','-frames:v','1','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    raw=sp.check_output(cmd,cwd=MASTER.parent);return np.frombuffer(raw,'u1').reshape(h,w,3).astype(int)

def karaoke(ass_name='518090801.trilingual.ass',scale=1):
    tl=Timeline();us=[u for r in tl.rows for u in r['units']]
    require(len(us)==263,'Unexpected performance partition')
    for row in tl.rows:
        for i,u in enumerate(row['units']):
            n=math.ceil(FPS*u['start']/1000);r,j=tl.at(n/FPS)
            require(r is row and j==i and active(row,u['end'])!=i,('Missing display frame or sticky highlight',row['id'],i))
    require(tl.at(104.5)==tl.at(114.5)==(None,None),'Credits cover a sung phrase')
    row=tl.rows[2];centers=[]
    for u in (row['units'][0],row['units'][-1]):
        t=(u['start']+u['end'])/2000;im=ass_frame(t,ass_name,scale);r,g,b=im.transpose(2,0,1);gold=(r>110)&(g>105)&(g-b>38)
        # Roma, Japanese, translation occupy three distinct baselines. The thinner V3
        # serif gets a full-resolution proof rather than relying on a downsampled underline.
        for top,bot in [(265,291),(291,320),(320,349)]:require(gold[top*scale:bot*scale].sum()>5,(t,'ASS track not lit',top))
        centers.append(float(np.where(gold[320*scale:349*scale])[1].mean())/scale)
    require(centers[0]>centers[1]+4,'Translation no longer jumps back to its first word')
    require(not ass_frame(104.5,ass_name).any(),'ASS unexpectedly prints lyrics in the credit interval')
    return dict(trilingual_cues=len(tl.rows),voiced_units=len(us),libass_reverse_x=[round(x,1) for x in centers])

def edition_frames(path,read_frame,edition='v2',samples=None):
    """Compare the actual H.264 burn-in to this edit and (for sung shots) to an unlit counterexample."""
    from PIL import Image
    from render import Film
    film=Film(1920,1080,edition);tested={}
    for n in samples or [376,882,3138,3441,3621,3663,4029,4381,6216,7664]:
        t=n/FPS;actual=read_frame(path,(n-.12)/FPS,640,360)
        def reference():return np.asarray(film.image(t).resize((640,360),Image.Resampling.LANCZOS),'f4')
        ref=reference();delta=np.abs(ref-actual);err=delta.mean();require(err<5.5,(t,'picture differs from '+edition,err))
        row,j=film.letters.timeline.at(t)
        if row and j is not None:
            film.letters.show_highlight=False
            try:off=reference()
            finally:film.letters.show_highlight=True
            mask=np.abs(ref-off).max(axis=2)>32
            require(mask.sum()>12 and delta[mask].mean()<np.abs(actual-off)[mask].mean(),(t,'burned-in ink not on current syllable'))
        if edition=='v3' and n in (2830,7278):
            film.show_cores=False
            try:bare=reference()
            finally:film.show_cores=True
            mask=np.abs(ref-bare).max(axis=2)>32
            require(mask.sum()>12 and delta[mask].mean()<np.abs(actual-bare)[mask].mean(),(t,'opened shell has no visible core'))
        tested[f'{t:.3f}']=round(float(err),2)
    return tested
