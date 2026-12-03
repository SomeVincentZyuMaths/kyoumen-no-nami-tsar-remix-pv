"""Check the wide, joined roots in the H.264 and the new type at its actual print sizes."""
import numpy as np

from shared.score import FPS, ROOT, Sound, shot_at
from v31.checks import clearance
from v32.checks import Paper
from v32.delivery import decoded
from v32.scene import Performance, picture
from v33 import checks as common
from v33.previews import CLOCK, NAME as PREVIOUS
from .lettering import LargerType
from .wave import NAME, dynamics


class ProofPaper(LargerType, Paper):
    def printed(self,t,shot,total):
        boxes=super().printed(t,shot,total)
        assert (np.abs(boxes[:,(0,2)])<=16/9).all() and (np.abs(boxes[:,(1,3)])<=1.).all(), (t,'type outside frame')
        return boxes


def ink_rows(mask):
    used=(np.asarray(mask)>28).any(1)
    lines=[]
    for a,b in np.flatnonzero(np.diff(np.r_[False,used,False].astype(int))).reshape(-1,2):
        # A detached dot or macron belongs to its Latin line, not to a third ruby rail.
        if lines and a-lines[-1][1]<=7:lines[-1]=(lines[-1][0],int(b))
        else:lines.append((int(a),int(b)))
    return [(a,b) for a,b in lines if b-a>3]


def typeset():
    sound=Sound(True);beat=Performance(sound);b=ProofPaper();old=Paper();seen=set()
    for n in CLOCK:
        t=n/FPS;shot=shot_at(t);box=b.printed(t,shot,sound.duration)
        clearance(picture(t,sound.at(t),beat),box,t)  # margins, actual solids and water reflections
        row,_=b.timeline.at(t)
        if row:seen.add(row['id'])
    return {'frames_with_geometry_and_type_checked':len(CLOCK),**glyph_metrics(b,old,seen)}


def glyph_metrics(b,old,seen):
    metrics={}
    for num in sorted(seen):
        old_masks=old.setting(num)[0];new,_,_,rails=b.setting(num);heights={};positions=[]
        for name,left,right in zip(('ja','romaji','zh'),old_masks,new,strict=True):
            (im,w,h),bx,by=right
            assert bx>0 and by>0 and bx+w< b.lyric_sheet[0] and by+h<b.lyric_sheet[1],(num,name,'clipped plate')
            rows=ink_rows(im);prev=ink_rows(left[0][0]);positions.append([(i+by,j+by) for i,j in rows])
            a=max(j-i for i,j in prev);v=max(j-i for i,j in rows)
            assert v>=a*1.12,(num,name,'did not actually enlarge glyphs',a,v)
            heights[name]=(a,v)
        jp,rom,zh=positions; assert len(jp)==len(rom)==rails and len(zh)==1
        for j in range(rails):
            assert rom[j][1]+4<=jp[j][0],(num,'ruby touches Japanese')
            if j+1<rails:assert jp[j][1]+10<=rom[j+1][0],(num,'pen crosses next ruby')
        assert jp[-1][1]+10<=zh[0][0],(num,'Japanese pen touches translation')
        metrics[num]=heights
    def english(face,size):return max(j-i for i,j in ink_rows(face.mask('01   /   MUSIC','caps',size,3.2,530)[0]))
    e=(english(old,23),english(b,b.point_size('caps',23)));assert e[1]>=e[0]*1.15
    return {'ink_heights_old_new_px':metrics,'english_credit_old_new_px':e}


def evidence(film,n,actual,on,off,depth,p,report):
    t=n/FPS
    if n in (round(108.367*FPS),round(115.233*FPS)):
        # The unoccluded upper-left crest. Inspect the exact same 25-degree sector in both proofs;
        # do not count the quiet base ring, video lettering, gem pixels or unrelated background.
        theta=np.radians(np.linspace(26.,51.,801));r=.495*540.+6.
        x=np.rint(959.5+540*p.focus[0]*.65-r*np.cos(theta)).astype(int)
        y=np.rint(539.5-540*(p.horizon+.61)-r*np.sin(theta)).astype(int)
        keep=depth[y,x]>=.99999;assert keep.mean()>.70
        def occupied(image):
            return round(float((np.abs(image[y[keep],x[keep]].astype('i2')-off[y[keep],x[keep]]).max(1)>20).mean()),3)
        fill=occupied(actual);assert fill>.92,(t,'gaps still visible through the roots',fill)
        report['joined_root_fill']=fill
        old=ROOT/'pv'/'v3.3'/'样片'/PREVIOUS
        if old.exists():
            before=occupied(decoded(old,CLOCK.index(n))); assert .10<before<.55 and fill-before>.48,(t,before,fill)
            report['same_sector_previous_fill']=before

    if n in (144*FPS,146*FPS,round(108.367*FPS),round(115.233*FPS)):
        # Remove only the printer; its measured clearance on the sky plate stays unchanged.
        film.letters.draw=lambda *_:None
        try:blank=np.asarray(film.image(t))
        finally:del film.letters.draw
        row,_=film.letters.timeline.at(t);regions={}
        if row:
            masks,_,_,rails=film.letters.setting(row['id']);x,y=film.letters.lyric_origin(shot_at(t),rails)
            for name,((_,w,h),bx,by) in zip(('ja','romaji','zh'),masks,strict=True):
                # Restrict the two-rail JP/ruby regions to the first rail, not the entire shared sheet.
                if rails==2 and name!='zh':h=min(h,80 if name=='ja' else 37)
                regions[name]=(x+bx,y+by,x+bx+w,y+by+h)
        else:regions={'english':(215,303,530,363),'credit_key':(143,516,445,553),'credit_name':(506,510,760,559)}
        for name,(x,y,X,Y) in regions.items():
            b=np.s_[y:Y,x:X];common.nearer(actual[b],on[b],blank[b],18,35)


def verify(probe,pcm,sync,decode=True):
    def frames(path):
        return common.image_probes(path,edition='v3.3b',paper_type=ProofPaper,profile=dynamics,inside=7.2,outer_aa=2.6,extra=evidence)
    report=common.verify_preview(probe,pcm,sync,decode,edition='v3.3b',name=NAME,probes=frames)
    return {**report,**typeset()}
