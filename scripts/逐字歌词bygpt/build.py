"""Build the offline PV timeline, enhanced LRC and independent tri-track ASS preview."""
import argparse, json, sys
from editorial import ROOT,OUT,PREFIX,MASTER,FROZEN,read,score
sys.path.insert(0,str(ROOT/'scripts'))
from v2.timeline import validate,active
from v3.subtitles import preview as preview_v3

def lrc(ms):return f'{ms//60000:02d}:{ms%60000//1000:02d}.{ms%1000:03d}'
def ass_time(ms):
    cs=(ms+5)//10;return f'{cs//360000}:{cs//6000%60:02d}:{cs//100%60:02d}.{cs%100:02d}'

def materialize():
    aud=read(FROZEN);rows=score()
    for r,ev in zip(rows,aud['lines'],strict=True):
        for u,e in zip(r['units'],ev,strict=True):
            if u['ja']!=e['ja']:raise ValueError(('Different audio score; rebuild evidence',r['id'],u))
            del u['k'],u['g'];u.update(start=e['start'],end=e['end'],source=e['source'])
        r.update(start=r['units'][0]['start'],end=r['units'][-1]['end'])
    d={'version':2,'title':'鏡面の波 (TSAR Remix) · 折光体','unit':'ms','source_md5':aud['source_md5'],'lines':rows};validate(d);return d

def preview(rows):
    head='''[Script Info]
Title: 鏡面の波 (TSAR Remix) · 折光体 v2 / semantic karaoke proof
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Roma,Bahnschrift,40,&H00CCC6B8,&H00000000,&H00221B10,&H800E110E,0,0,0,0,100,100,1,0,1,2.2,0,2,36,36,215,1
Style: JA,Noto Serif SC,66,&H00E7E3DC,&H00000000,&H00221B10,&H800E110E,0,0,0,0,100,100,2,0,1,3,0,2,36,36,127,1
Style: ZH,Noto Sans SC,44,&H00D2D1C9,&H00000000,&H00221B10,&H800E110E,0,0,0,0,100,100,1,0,1,2.4,0,2,36,36,56,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text'''.splitlines()
    for r in rows:
        us=r['units'];edges=sorted({v for u in us for v in (u['start'],u['end'])})
        for a,b in zip(edges,edges[1:]):
            if ass_time(a)==ass_time(b):continue
            k=active(r,a);idx=us[k]['zh'] if k is not None else []
            def shade(s,on):return '{\\1c&H7BF6FF&\\u1}'+s+'{\\r}' if on else s
            tracks={'Roma':''.join((' ' if u['space'] else '')+shade(u['roma'],j==k) for j,u in enumerate(us)),
                'JA':''.join(shade(u['ja'],j==k) for j,u in enumerate(us))+r['suffix'],
                'ZH':''.join(shade(z,j in idx) for j,z in enumerate(r['zh']))+r['suffix']}
            for sty,tx in tracks.items():head.append(f'Dialogue: 0,{ass_time(a)},{ass_time(b)},{sty},,0,0,0,,{tx}')
    return '\n'.join(head)+'\n'

def build(check=False):
    d=materialize();rows=d['lines'];l=['[ti:鏡面の波 (TSAR Remix)]','[by:折光体 v2 / calibrated karaoke]']
    for row in rows:
        tx='['+lrc(row['start'])+']';us=row['units']
        for i,u in enumerate(us):
            tx+=f'<{lrc(u["start"])}>{u["ja"]}'
            if i+1<len(us) and u['end']<us[i+1]['start']:tx+=f'<{lrc(u["end"])}>'
        l.append(tx+row['suffix']+'<'+lrc(row['end'])+'>')
    # One line per cue keeps the master both compact and easy to review in Git.
    text=json.dumps({k:v for k,v in d.items() if k!='lines'},ensure_ascii=False)[:-1]+',"lines":[\n'+',\n'.join(json.dumps(r,ensure_ascii=False,separators=(',',':')) for r in rows)+'\n]}\n'
    products={MASTER:text,OUT/(PREFIX+'ja.enhanced.lrc'):'\n'.join(l)+'\n',OUT/(PREFIX+'trilingual.ass'):preview(rows),
              OUT/(PREFIX+'trilingual.v3.ass'):preview_v3(rows,ass_time)}
    for p,content in products.items():
        data=content.encode('utf-8')
        if p.is_file() and p.read_bytes()==data:continue
        if check:raise ValueError('Missing/stale output: '+str(p))
        p.write_bytes(data)
    print('OK: 35 cues /',sum(len(r['units']) for r in rows),'voiced units / 3 tracks;', 'byte-reproducible' if check else OUT)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');build(p.parse_args().check)
