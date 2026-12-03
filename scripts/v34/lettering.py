'''A pair of optically centred credit columns and a quiet, recording-time footer.'''
from functools import lru_cache
from PIL import Image, ImageDraw
from shared.optics import rgb, BRIGHT
from shared.score import SHOTS, ease, shot_at
from shared.type_atlas import tracked, font
from v31.edit import CUTS, SCENES, LANDING, FPS, cut_at
from v33b.lettering import LettersV33b

def visual_cuts():
    # Opening frames quote later arrangements; their pose times are NOT edit times.
    times=sorted({s.t for s in SHOTS}|{c.frame/FPS for c in CUTS}|{LANDING/FPS})
    events=[]; prev=None
    for t in times:
        i=cut_at(t); s=shot_at(t) if i is None else SCENES[CUTS[i].scene]
        state=(s.palette,s.scene)
        if prev is not None and state!=prev:events.append((t,s.palette!=prev[0]))
        prev=state
    return tuple(events)

VISUAL_CUTS=visual_cuts()
RAIL=(99,1819,938)


class LettersV34(LettersV33b):
    @lru_cache(maxsize=24)
    def credit_plate(self,s,face,points,weight):
        mask=tracked(s,face,self.point_size(face,points),1.1,weight)
        # Align visible strokes, not the font's ascent or the padded texture origin.
        left,top,_,bottom=mask.point(lambda a:255 if a>=64 else 0).getbbox()
        return self.texture(mask),left,(top+bottom)/2

    def credit_row(self,i,key,val,x,sub,fg,op):
        centre=536+i*52
        for s,face,points,weight,start,c in ((key,'cn',27,530,x,sub),(val,'jp',33,550,x+self.credit_column,fg)):
            plate,left,cy=self.credit_plate(s,face,points,weight)
            self.place(plate,start-left,round(centre-cy),c,op)

    @lru_cache(maxsize=12)
    def digit(self,ch):
        mask=Image.new('L',(15,26)); draw=ImageDraw.Draw(mask)
        draw.text((7.5,20),ch,font=font('mono',20,530),fill=255,anchor='ms')
        return self.texture(mask)

    def footer(self,t,shot,total,sub,ink,a):
        left,right,y=RAIL
        light=BRIGHT[shot.palette]; accent=rgb('29666a' if light else 'e2c987')
        self.rule(left,971,42,1.5,ink,a);self.text('T S A R    /    Y U R i K A','caps',17,154,961,sub,1.3,a=a)
        a*=ease(LANDING/FPS,LANDING/FPS+.55,t)
        if a<=0:return
        span=right-left; played=span*max(0.,min(t/total,1.))
        self.rule(left,y,span,2,sub,a*.26)
        if played>0:self.rule(left,y,played,2,accent,a*.70)
        # Stems grow upwards only; leave the rail and its moving tip unobstructed.
        # A slim keyline survives light sea reflections. Keep the rapid opening cuts distinct.
        tick=rgb('244c51' if light else 'dce9e7'); edge=rgb('e0ece7' if light else '182238')
        for st,recolour in VISUAL_CUTS:
            x=round(left+span*st/total); h=19 if recolour else 12
            w=1 if st<LANDING/FPS else 3
            if w>1:self.rule(x-2,y-h-2,5,h+1,edge,a*.36)
            self.rule(x-w//2,y-h-1,w,h,tick,a*(.90 if recolour else .77))
        def clock(s):return f'{s//60:02d}:{s%60:02d}'
        stamp=clock(int(t))+' / '+clock(round(total))
        for i,ch in enumerate(stamp):
            if ch!=' ':self.place(self.digit(ch),right-(len(stamp)-i)*15,958,sub,a*.85)
