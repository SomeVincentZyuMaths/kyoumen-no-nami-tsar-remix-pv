"""Fixed typesetting: change ink, never reflow the lyric when its active span changes."""
from functools import lru_cache
from PIL import Image,ImageDraw,ImageChops
import moderngl as gl
from shared.type_atlas import TypeAtlas,font
from shared.optics import rgb,BRIGHT
from shared.score import ease,CHAPTERS
from .timeline import Timeline

SHEET=(822,410)
def plate():return Image.new('L',SHEET)
def phrase_groups(us):
    groups=[]
    for i,u in enumerate(us):
        if i==0 or u['space']:groups.append([])
        groups[-1].append(i)
    return groups

class LettersV2(TypeAtlas):
    translation_face,translation_weight='cn',520
    underlines=True
    imprint,afterimage='02','II'
    # Edition defaults; masks, highlights and pen coordinates share the same typesetting.
    lyric_faces=(79,68,31,29,42)  # short/long Japanese, large/small romaji, Chinese
    lyric_width,lyric_sheet=758,SHEET
    wrapped_slack=0  # optional spare margin on two-line captions, never used to avoid a line break
    lyric_grid=(179,110,127,10,275,333)  # single/double baseline, leading, ruby gap, translation baselines
    credit_column=312
    header_shift=(0,0)
    def lyric_origin(self,shot,rails):return (1017 if shot.words=='right' else 140,348 if rails==1 else 305)
    def __init__(self,ctx):
        super().__init__(ctx); self.timeline=Timeline();self.show_highlight=True
    def crop(self,im):
        b=im.getbbox()
        if b is None:return None
        return self.texture(im.crop(b)),b[0],b[1]
    def stamp(self,m,x,y,color,a=1.):
        if m:self.place(m[0],x+m[1],y+m[2],color,a)

    def setting(self,num):
        return self.measured_setting(num)[:4]

    @lru_cache(None)
    def measured_setting(self,num):
        row=self.timeline.rows[num-1];us=row['units'];groups=phrase_groups(us);suffix=row['suffix']
        short,long,ruby,ruby_small,translation=self.lyric_faces;size=short if len(us)<=7 else long
        limit=self.lyric_width; zh=font(self.translation_face,translation,self.translation_weight)
        first,second,leading,ruby_gap,zh1,zh2=self.lyric_grid
        def sheet():return Image.new('L',self.lyric_sheet)
        while True:
            jp=font('jp',size,590);ro=font('caps',ruby if size>60 else ruby_small,530)
            def w(g):return max(sum(jp.getlength(us[i]['ja'])+1.4 for i in g),sum(ro.getlength(us[i]['roma']) for i in g)+4)
            def extent(gs):return sum(w(g) for g in gs)+6*max(0,len(gs)-1)
            usable=limit-(jp.getlength(suffix) if suffix else 0)
            if extent(groups)<=usable:rails=[groups];break
            if len(groups)>1:
                j=min(range(1,len(groups)),key=lambda j:max(extent(groups[:j]),extent(groups[j:])+limit-usable))
                if extent(groups[:j])<=limit+self.wrapped_slack and extent(groups[j:])<=usable+self.wrapped_slack:rails=[groups[:j],groups[j:]];break
            size-=2
            if size<38:raise ValueError(('Cannot fit',num))
        bases=[sheet() for _ in range(3)]; db=[ImageDraw.Draw(s) for s in bases];active=[None]*len(us);allzh=[];positions=[]
        for rail,gs in enumerate(rails):
            y=(first if len(rails)==1 else second+rail*leading);ry=y-size-ruby_gap;x=5
            for g in gs:
                width=w(g);jw=sum(jp.getlength(us[i]['ja'])+1.4 for i in g);rw=sum(ro.getlength(us[i]['roma']) for i in g)
                jx=x+(width-jw)*.5;rx=x+(width-rw)*.5
                for i in g:
                    u=us[i];act=sheet();d=ImageDraw.Draw(act)
                    for dest in (db[0],d):dest.text((jx,y),u['ja'],font=jp,fill=255,anchor='ls')
                    for dest in (db[1],d):dest.text((rx,ry),u['roma'],font=ro,fill=255,anchor='ls')
                    length=jp.getlength(u['ja'])
                    positions.append((rail,jx,jx+length,y))
                    if self.underlines:d.rounded_rectangle((jx+3,y+11,jx+max(5,length-3),y+14),radius=1,fill=214)
                    active[i]=self.crop(act);jx+=length+1.4;rx+=ro.getlength(u['roma'])
                x+=width+6
            if rail==len(rails)-1 and suffix:db[0].text((x-3,y),suffix,font=jp,anchor='ls',fill=255)
        zy=zh1 if len(rails)==1 else zh2
        while zh.getlength(''.join(row['zh'])+suffix)>limit:zh=font(self.translation_face,zh.size-1,self.translation_weight)
        x=5
        for s in row['zh']:
            m=sheet();d=ImageDraw.Draw(m);db[2].text((x,zy),s,font=zh,anchor='ls',fill=255);d.text((x,zy),s,font=zh,anchor='ls',fill=255)
            wid=zh.getlength(s)
            if self.underlines:d.line((x+2,zy+8,x+max(3,wid-3),zy+8),fill=195,width=2)
            allzh.append(m);x+=wid
        if suffix:db[2].text((x,zy),suffix,font=zh,anchor='ls',fill=255)
        zhi={}
        for u in us:
            ids=tuple(u['zh'])
            if ids not in zhi:
                canvas=sheet()
                for i in ids:canvas=ImageChops.lighter(canvas,allzh[i])
                zhi[ids]=self.crop(canvas)
        return [self.crop(s) for s in bases],active,zhi,len(rails),tuple(positions)

    def lyric_mark(self,t,shot,row,x,y,current):
        pass  # Only V3.2 draws outside the glyph masks.

    def line_number(self,num,x,y,sub,ink):
        self.text(f'{num:02d}   /   35','mono',19,x+4,y-24,sub,1.1);self.rule(x+111,y-11,45,1.5,ink,.9)

    def chapter_edge(self,shot):return 1819

    def opening_alpha(self,t):return ease(.3,1.65,t)*(1-ease(10.75,12.14,t))

    def lyric_ink(self,bases,voiced,translated,x,y,day,fg,sub,current):
        for m,c,op in zip(bases,(fg,sub,sub),(.87,.92,.99)):
            self.stamp(m,x+1,y+2,rgb('faf3dc' if day else '0a1321'),.34);self.stamp(m,x,y,c,op)
        if voiced:
            self.stamp(voiced,x,y,current);self.stamp(translated,x,y,current)

    def footer(self,t,shot,total,sub,ink,a):
        self.rule(99,971,42,1.5,ink,a);self.text('T S A R    /    Y U R i K A','caps',17,154,961,sub,1.3,a=a)
        for i in range(6):self.rule(1744+i*14,968-(4 if i==shot.chapter else 0),2,12,sub,a*(1 if i==shot.chapter else .5))

    def credit_row(self,i,key,val,x,sub,fg,op):
        self.text(key,'cn',27,x,520+i*52,sub,1.1,a=op);self.text(val,'jp',33,x+self.credit_column,514+i*52,fg,1.1,550,a=op)

    def draw(self,t,shot,total):
        day=BRIGHT[shot.palette];fg=rgb('142d39' if day else 'eff3ec');sub=rgb('435b63' if day else 'b5c6c8');ink=rgb('086369' if day else 'ffdf88');current=rgb('005760' if day else 'ffe99a')
        self.ctx.enable(gl.BLEND);self.ctx.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
        hx,hy=self.header_shift
        a=ease(.18,1.4,t)*(1-ease(total-1.65,total-.15,t));self.place(self.mark,97+hx,68+hy,fg,.83*a,width=43,height=37)
        self.text('REFRACTION STUDIES  /  '+self.imprint,'caps',19,158+hx,75+hy,sub,3.0,a=a);self.text('   /   '.join(CHAPTERS[shot.chapter][:2]),'caps',18,self.chapter_edge(shot),76+hy,sub,2.3,a=a,align='right')
        self.footer(t,shot,total,sub,ink,a)
        row,j=self.timeline.at(t)
        if row:
            # A line may start a few frames *before* a hard cut. Use this shot's negative space,
            # not the previous shot's side for the entire remainder of the line.
            bases,over,zh,rails=self.setting(row['id']);x,y=self.lyric_origin(shot,rails)
            self.line_number(row['id'],x,y,sub,ink)
            on=j is not None and self.show_highlight
            self.lyric_ink(bases,over[j] if on else None,zh[tuple(row['units'][j]['zh'])] if on else None,x,y,day,fg,sub,current)
            if self.show_highlight:self.lyric_mark(t,shot,row,x,y,current)
        elif t<12.17 or t>=262.07:
            opening=t<12.17;op=self.opening_alpha(t) if opening else ease(262.07,263.3,t)*(1-ease(total-1.9,total-.45,t))
            self.rule(145,385,60,2,ink,op);self.text('宝石の国   /   OP REMIX','jp',26,225,366,sub,2.0,a=op)
            self.text('鏡面の波','jp',138 if opening else 118,136,414,fg,6,600,a=op);self.text('Kyōmen no Nami','italic',39,148,591,fg,1.2,a=op)
            self.text('折 光 体    /    AFTERIMAGE '+self.afterimage,'cn',21,149,668,ink,2.0,a=op)
        elif 99.65<=t<109.90 or 110.32<=t<118.0:
            music=t<110;start,end=(99.65,109.90) if music else (110.32,118.0);op=ease(start,start+.65,t)*(1-ease(end-.72,end,t));x=146
            self.rule(x,332,56,2,ink,op);self.text('01   /   MUSIC' if music else '02   /   ANIMATION','caps',23,x+75,316,ink,3.2,a=op)
            self.text('鏡面の波' if music else '宝石の国','jp',94,x-4,373,fg,5,590,a=op)
            lines=[('原曲演唱','YURiKA'),('原曲作词・作曲・编曲','照井順政'),('本版 Remix／混音','TSAR')] if music else [('TV 动画','宝石之国'),('漫画原作','市川春子'),('动画制作','オレンジ（Orange）')]
            for i,(key,val) in enumerate(lines):self.credit_row(i,key,val,x,sub,fg,op)
            if not music:self.text('© 2017 市川春子・講談社／「宝石の国」製作委員会','jp',22,x,704,sub,.6,a=op)
        else:
            for st,en,label,latin in ((90.5,95.85,'劈開','CLEAVAGE'),(172.1,176.45,'静水','STILL WATER'),(238.,243.4,'分光','DISPERSION')):
                if st<=t<en:
                    op=ease(st,st+.65,t)*(1-ease(en-.8,en,t));self.text('INTERLUDE','caps',19,146,410,ink,3.,a=op);self.text(label,'jp',90,142,454,fg,7,550,a=op);self.text(latin,'caps',22,146,572,sub,3.,a=op)
        fade=1-ease(0,.65,t) if t<1 else ease(total-1.10,total-.04,t)
        if fade:self.rule(0,0,1920,1080,rgb('07131b'),fade)
        self.ctx.disable(gl.BLEND)
