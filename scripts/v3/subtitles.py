"""Standalone ASS companion to the V3 burn-in. The two editions share timestamps, not styles."""
from shared.score import BRIGHT, SHOTS, shot_at
from v2.timeline import active

def bgr(rgb):return rgb[4:6]+rgb[2:4]+rgb[:2]

def preview(rows,ass_time):
    styles=[('Roma','Bahnschrift',40,215,2.2),('JA','Noto Serif SC',66,127,3),('ZH','Noto Serif SC',44,56,2.4)]
    out=['[Script Info]','Title: 鏡面の波 (TSAR Remix) · 折光体 v3 / colour-only karaoke',
         'ScriptType: v4.00+','PlayResX: 1920','PlayResY: 1080','WrapStyle: 2','ScaledBorderAndShadow: yes','',
         '[V4+ Styles]','Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding']
    for day in (False,True):
        suffix='Day' if day else '';edge='FAF3DC' if day else '0A1321'
        for name,face,size,margin,outline in styles:
            rgb=(('142D39' if day else 'EFF3EC') if name=='JA' else ('435B63' if day else 'B5C6C8'))
            out.append(f'Style: {name}{suffix},{face},{size},&H00{bgr(rgb)},&H00{bgr(rgb)},&H00{bgr(edge)},&H80000000,0,0,0,0,100,100,1,0,1,{outline},0,2,36,36,{margin},1')
    out+=['','[Events]','Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    cuts={round(s.t*1000) for s in SHOTS}
    for row in rows:
        us=row['units'];edges=sorted({v for u in us for v in (u['start'],u['end'])}|{v for v in cuts if row['start']<v<row['end']})
        for a,b in zip(edges,edges[1:]):
            if ass_time(a)==ass_time(b):continue
            k=active(row,a);idx=us[k]['zh'] if k is not None else ();day=BRIGHT[shot_at(a/1000).palette]
            colour=bgr('005760' if day else 'FFE99A');suffix='Day' if day else ''
            def shade(s,on):return '{\\1c&H'+colour+'&}'+s+'{\\r}' if on else s
            tracks=[('Roma',''.join((' ' if u['space'] else '')+shade(u['roma'],i==k) for i,u in enumerate(us))),
                    ('JA',''.join(shade(u['ja'],i==k) for i,u in enumerate(us))+row['suffix']),
                    ('ZH',''.join(shade(z,i in idx) for i,z in enumerate(row['zh']))+row['suffix'])]
            for sty,text in tracks:out.append(f'Dialogue: 0,{ass_time(a)},{ass_time(b)},{sty}{suffix},,0,0,0,,{text}')
    return '\n'.join(out)+'\n'
