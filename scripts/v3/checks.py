"""Check the actual edit, rather than relaxing the V2 six-stone constraint."""
from itertools import combinations
import re
from types import SimpleNamespace
import numpy as np
from PIL import Image, ImageChops
from shared.score import FPS, SHOTS, Sound, shot_at
from v2 import checks as previous
from v2.camera import CAM_Y, CAM_Z, FOCAL, project
from v2.checks import require, silhouette_gap
from v2.physics import collision_track, sat
from v2.timeline import MASTER, Timeline
from .layout import COUNTS, layout3
from .lettering import LettersV3

ASS='518090801.trilingual.v3.ass'
MIRROR=np.array([1.,-1.,1.]); ASPECT=16/9

class Paper(LettersV3):
    """Run the real layout on CPU. Track the rectangles of actually printed, cropped glyphs."""
    def __init__(self):
        self.ctx=SimpleNamespace(enable=lambda *_:None,disable=lambda *_:None)
        self.timeline=Timeline();self.cache={};self.solid=(None,1,1);self.mark=(None,116,100)
        self.show_highlight=False;self.boxes=[]
    def texture(self,im):return im,*im.size
    def place(self,mask,x,y,color,alpha=1.,wipe=1.,width=None,height=None):
        w,h=mask[1] if width is None else width,mask[2] if height is None else height
        if alpha<.003 or w==1920 and h==1080:return
        pad=6
        self.boxes.append(((x-960-pad)/540,(540-y-h-pad)/540,(x+w-960+pad)/540,(540-y+pad)/540))
    def lyric_ink(self,bases,voiced,translated,x,y,day,fg,sub,current):
        for m in bases:self.stamp(m,x,y,fg)
    def printed(self,t,shot,total):
        self.boxes=[];self.draw(t,shot,total)
        return np.array(self.boxes,dtype=float).reshape(-1,4)

def quad(box):
    x,y,X,Y=box
    return np.array([[x,y],[X,y],[X,Y],[x,Y]])

def clear_of_text(skin,lo,hi,boxes,t,idx,layer):
    candidates=(boxes[:,:2]<=hi).all(1)&(boxes[:,2:]>=lo).all(1)
    for box in boxes[candidates]:
        gap=silhouette_gap(skin,quad(box))
        require(gap>0,(round(t,3),layer,idx,'covers type',box.round(3).tolist(),round(float(gap),4)))

def water_rim(s,rim,hz,t):
    w=np.c_[rim.rim[:,0],np.zeros(len(rim.rim)),rim.rim[:,1]]
    vertices,normals,_=s.geometry();normals=normals/np.linalg.norm(normals,axis=1)[:,None]
    signed=w@normals.T-(vertices@normals.T).max(0)
    require(rim.radius>0 and signed.max()<3e-5 and np.partition(abs(signed),1,axis=1)[:,1].max()<3e-5,(t,'rim not on hull'))
    xy=project(w,hz);d=CAM_Y*FOCAL/(hz-xy[:,1]);xz=np.c_[xy[:,0]*d/FOCAL,CAM_Z-d]
    require(np.allclose(xz,rim.rim,atol=1e-6),(t,'water/camera disagree'))

def geometry(frames):
    hits=collision_track()[2];require([(round(t,4),i,j) for t,i,j in hits]==[(120.7,0,1),(122.0667,1,2)],hits)
    paper=Paper();sound=Sound();counts={};open_peak=wet=0;last=None;gap=10.;typed=0;max_step=0.
    for n in range(frames):
        t=n/FPS;shot=shot_at(t);k=shot.scene;stones,rims,_,hz=layout3(shot,t,sound.at(t))
        count=len(stones);opened=[i for i,s in enumerate(stones) if s.opening>0];counts[k]=count
        require(count==COUNTS[k] and len(rims)<=1,(t,k,'budget',count));open_peak=max(open_peak,len(opened))
        require(not opened or (k in ('crown','bloom') and opened==[0]) or (k=='corona' and set(opened)<={2,11}),(t,'open cast',opened))
        vs=[s.verts() for s in stones];screen=[project(v,hz) for v in vs];lo=np.array([p.min(0) for p in screen]);hi=np.array([p.max(0) for p in screen])
        wlo=np.array([v.min(0) for v in vs]);whi=np.array([v.max(0) for v in vs]);centers=project(np.array([s.p for s in stones]),hz)
        require(np.isfinite(centers).all() and np.all(whi[:,2]<CAM_Z),(t,'invalid projection'))
        if k!='bloom_wide':require(lo[:,0].min()>-ASPECT and hi[:,0].max()<ASPECT and hi[:,1].max()<1 and lo[:,1].min()>-1,(t,k,'unexpected cropped crystal'))
        if last and k==last[0]:
            step=float(np.linalg.norm(centers-last[1],axis=1).max());max_step=max(max_step,step)
            require(step<.065,(t,k,'popping trajectory',step))
        last=k,centers
        for i,j in combinations(range(count),2):
            if k!='bloom_wide':
                # A separating plane of the projected convex envelopes also certifies the
                # solids cannot intersect in 3-D, including displaced faces and their cores.
                g=max((lo[i]-hi[j]).max(),(lo[j]-hi[i]).max())
                if g<=.02:g=silhouette_gap(screen[i],screen[j])
                gap=min(gap,g);require(g>.013,(round(t,3),k,'silhouettes',i,j,g))
            if not(stones[i].opening or stones[j].opening) and (whi[i]>=wlo[j]).all() and (whi[j]>=wlo[i]).all():
                hit=sat(stones[i],stones[j]);require(hit is None or hit[0]<.0002,(t,'3-D intersection',i,j,hit))
        if k=='corona':
            x,y=(centers[0]+centers[9])*.5;hole=quad((x-.23,y-.18,x+.23,y+.18))
            require(all(silhouette_gap(hole,p)>.012 for p in screen),(t,'iris centre is not empty'))
        boxes=paper.printed(t,shot,sound.duration);typed+=bool(len(boxes))
        # Reflections may pass behind the decorative footer, never behind lyrics or credits.
        narrative=boxes[(boxes[:,1]>-.67)&(boxes[:,3]<.68)]
        for i,p in enumerate(screen):
            clear_of_text(p,lo[i],hi[i],boxes,t,i,'body')
            m=project(vs[i]*MIRROR,hz);clear_of_text(m,m.min(0),m.max(0),narrative,t,i,'mirror')
        crossing=np.flatnonzero(wlo[:,1]<0);require(len(crossing)==len(rims),(round(t,3),k,'water crossings',crossing.tolist()))
        for i,rim in zip(crossing,rims):
            require(stones[i].opening==0 and whi[i,1]>0,(t,'open or submerged wet stone'));water_rim(stones[i],rim,hz,t);wet+=1
        for i in opened:require(wlo[i,1]>.015,(t,'open facet touches water'))
    if frames==8067:require(set(counts)=={s.scene for s in SHOTS} and open_peak==2,'incomplete edit')
    return dict(physics_frames=frames,cast_by_shot=counts,max_stones=max(counts.values()),max_open=open_peak,
                frames_with_typesetting_checked=typed,contact_frames=wet,min_nonimpact_screen_gap=round(float(gap),4),
                max_projected_step=round(max_step,4),impacts_s=[round(h[0],4) for h in hits])

def karaoke(paper_type=Paper):
    results=previous.karaoke(ASS,scale=3);paper=paper_type();units=0
    def as_sheet(m):
        canvas=Image.new('L',paper.lyric_sheet);(im,_,_),x,y=m;canvas.paste(im,(x,y));return canvas
    for row in paper.timeline.rows:
        base,masks,translations,_=paper.setting(row['id']);jp,ro,zh=map(as_sheet,base);both=ImageChops.lighter(jp,ro)
        for i,u in enumerate(row['units']):
            voiced=as_sheet(masks[i]);z=as_sheet(translations[tuple(u['zh'])]);units+=1
            require(not ImageChops.subtract(voiced,both).getbbox() and not ImageChops.subtract(z,zh).getbbox(),(row['id'],i,'non-glyph ink/underline'))
            require(all(ImageChops.darker(a,b).getbbox() for a,b in ((voiced,ro),(voiced,jp),(z,zh))),(row['id'],i,'empty track'))
    text=(MASTER.parent/ASS).read_text(encoding='utf-8')
    tags=set(re.findall(r'\{([^}]+)\}',text));require(tags=={r'\r',r'\1c&H9AE9FF&',r'\1c&H605700&'},('unexpected ASS override',tags))
    require('Style: ZH,Noto Serif SC,' in text and 'Style: JA,Noto Serif SC,' in text,'ASS serif mismatch')
    r,g,b=previous.ass_frame(57.1,ASS).transpose(2,0,1);teal=(g>55)&(g>r+28)&(b>r+32)
    require(all(teal[a:b].sum()>5 for a,b in ((265,291),(291,320),(320,349))),'light-scene ASS ink missing')
    return dict(**results,colour_only_masks=units)

def edition_frames(path,read_frame):
    ns=[174,376,489,552,882,1713,2166,2685,2830,3138,3441,3621,3663,4381,6216,7113,7278,7664,7950]
    return previous.edition_frames(path,read_frame,'v3',ns)
