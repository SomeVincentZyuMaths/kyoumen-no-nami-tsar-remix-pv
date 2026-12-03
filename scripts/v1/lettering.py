"""Original bilingual typography and titles."""
from bisect import bisect_right
import moderngl as gl
from shared.type_atlas import TypeAtlas
from shared.score import CHAPTERS, ease
from shared.optics import BRIGHT, rgb
from .cues import cues

class Lettering(TypeAtlas):
    def __init__(self,ctx):
        super().__init__(ctx)
        self.cues=cues(); self.starts=[c.start for c in self.cues]

    def draw(self,t,shot,total):
        day=BRIGHT[shot.palette]; fg=rgb('162e38' if day else 'f4f2e6');sub=rgb('254853' if day else 'd3e5e4')
        detail=rgb('37525a' if day else 'b9d1d1');ink=rgb('686142' if day else 'dacaac'); ix,chapter,kanji=CHAPTERS[shot.chapter]
        self.ctx.enable(gl.BLEND);self.ctx.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
        opening=t<12.43;ending=t>=262.07
        running=ease(.15,1.8,t)*(1.-ease(total-1.55,total-.14,t))
        # A printer's mark and folio, not a playback bar or a replicated reference-video frame.
        self.place(self.mark,96,66,fg,.83*running,width=45,height=39)
        self.text('REFRACTION STUDIES','caps',19,157,76,fg,3.2,a=.90*running)
        if not (opening or ending):
            if shot.words=='left':
                self.rule(445,78,1.5,15,detail,.65*running)
                self.text(f'{ix}   /   {chapter}','caps',17,466,77,fg,2.4,a=.84*running)
            else: self.text(f'{ix}   /   {chapter}','caps',19,1819,75,fg,2.6,a=.88*running,align='right')
        self.rule(99,970,42,1.6,detail,.82*running)
        self.text('TSAR  ×  YURiKA','caps',17,154,962,sub,2.1,a=.86*running)
        # Six little ticks form a colophon; the active plate has a longer stroke.
        for k in range(6): self.rule(1746+13*k,970-(5 if k==shot.chapter else 0),2,12 if k==shot.chapter else 5,detail,(.90 if k==shot.chapter else .46)*running)
        if opening or ending:
            a=(ease(.28,1.8,t)*(1.-ease(10.5,12.13,t))) if opening else ease(262.12,263.35,t)*(1.-ease(total-2.20,total-.49,t))
            if a>0:
                x=146; y=367 if opening else 400; lift=(1-a)*14
                self.rule(x,y-18+lift,48,2,ink,a)
                self.text('宝石の国','jp',27,x+65,y-33+lift,sub,3,490,a)
                self.text('OP REMIX' if opening else 'END PLATE','caps',19,x+222,y-27+lift,sub,3.2,a=a)
                self.text('鏡面の波','jp',145 if opening else 120,x-8,y+21+lift,fg,7,610,a,ease(.37,1.50,t) if opening else 1.)
                by=y+(206 if opening else 187)+lift
                self.text('Kyōmen no Nami','italic',38,x,by,fg,1.2,a=a)
                self.rule(x,by+66,80,1.5,ink,a*.8)
                self.text('T S A R     R E M I X' if opening else '折 光 体    /    AFTERIMAGE','caps' if opening else 'cn',18,x+97,by+54,sub,1.7,a=a)
        else:
            i=bisect_right(self.starts,t)-1;c=self.cues[i] if i>=0 else None
            if c and c.start<=t<c.end and shot.words!='none': self.lyric(t,c,i,shot,fg,sub,ink)
            for start,end,name,latin in [(89.13,95.85,'劈開','CLEAVAGE'),(168.68,175.25,'静水','STILL WATER'),(237.01,243.40,'分光','DISPERSION')]:
                if start<=t<end:
                    a=ease(start,start+.78,t)*(1-ease(end-1.00,end,t)); x=144; y=409
                    self.text('INTERLUDE   /   '+ix,'caps',18,x+3,y,ink,3.1,a=a)
                    self.text(name,'jp',92,x-4,y+46+(1-a)*12,fg,9,540,a)
                    self.text(latin,'caps',21,x+3,y+163,sub,4.0,a=a)
        fade=1.-ease(0,.68,t) if t<1 else ease(total-1.12,total-.045,t)
        if fade: self.rule(0,0,1920,1080,rgb('07131b'),fade)
        self.ctx.disable(gl.BLEND)

    def lyric(self,t,c,i,shot,fg,sub,ink):
        dt=t-c.start; a=ease(0,.22,dt)*(1.-ease(c.end-.22,c.end,t)); lift=(1.-ease(0,.43,dt))*15
        right=shot.words=='right'; x=1023 if right else 145; maxw=765 if right else 870
        # Sparse solo phrases get an upright Japanese column; the translation stays horizontal.
        vertical=c.start in (23.36,55.28,145.38,211.08)
        if vertical:
            x=1273 if right else 334; h=86*len(c.ja);y=520-h*.5
            self.text(f'{i+1:02d}','mono',19,x-22,y-29,ink,1,a=a);self.rule(x+19,y-19,40,1.5,ink,.8*a)
            for j,ch in enumerate(c.ja):
                op=ease(.035*j,.19+.035*j,dt)*a
                self.text(ch,'jp',82,x,y+j*86+lift,fg,0,550,op,align='center')
            self.text(c.zh,'cn',34,x,y+h+27,sub,3,530,a,align='center');return
        splits={72.48:('指の隙間を','すり抜けて 消えて…'),139.65:('誰かの想いに','気付けないまま'),
                194.73:('風が私の声を','攫った時'),216.75:('名づけられた世界を','剥がした時'),
                228.91:('指の隙間をすり抜けて','消えてしまう…')}
        lines=splits.get(round(c.start,2),(c.ja,)); assert ''.join(''.join(lines).split())==''.join(c.ja.split())
        n=max(len(s) for s in lines);size=(100 if n<=5 else 88 if n<=8 else 75 if n<=11 else 62);gap=4 if n<9 else 2
        while max(self.mask(line,'jp',size,gap,550)[1] for line in lines)>maxw: size-=2
        y=443 if len(lines)==1 else 393
        self.text(f'{i+1:02d}','mono',19,x,y-56+lift,ink,1,a=a);self.rule(x+40,y-45+lift,56,1.8,ink,.78*a)
        for j,line in enumerate(lines):
            self.text(line,'jp',size,x-(2 if j==0 else -16),y+lift+j*(size+13),fg,gap,550,a,ease(.04*j,.34+.04*j,dt))
        zh_y=y+(len(lines)-1)*(size+13)+size+29+lift
        self.text(c.zh,'cn',35,x,zh_y,sub,2,530,a*ease(.035,.31,dt))
