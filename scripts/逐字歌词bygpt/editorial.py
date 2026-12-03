from pathlib import Path
import json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/'lyric'/'逐字bygpt'
PREFIX='518090801.'
MASTER=OUT/(PREFIX+'karaoke.v2.json')
FROZEN=OUT/'alignment.review.json'
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def put(p,data): p.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8',newline='\n')

def score():
    lines=[]
    for raw in (HERE/'score.txt').read_text(encoding='utf-8').splitlines():
        if not raw or raw.startswith('#'): continue
        zh, rhs=raw.split(' ; '); row={'id':len(lines)+1,'zh':zh.split('|'),'units':[]}
        for gi,group in enumerate(rhs.split(' / ')):
            inds,*parts=group.split(); refs=[int(x)-1 for x in inds.split('+')]
            assert all(0<=x<len(row['zh']) for x in refs)
            for j,part in enumerate(parts):
                jp,r,*counts=part.lstrip('_').split(':')
                row['units'].append(dict(ja=jp,roma=r,zh=refs,space=bool((gi and j==0) or part.startswith('_')),
                                     k=int(counts[0]) if counts else len(jp),g=int(counts[1]) if len(counts)>1 else len(jp)))
        row['suffix']='…' if row['id'] in (14,34,35) else ''
        lines.append(row)
    assert len(lines)==35; return lines

def evidence():
    kfile=read(OUT/'kugou.163817951.json'); k=[x for row in kfile['rows'] for x in row];i=0
    g=read(ROOT/'lyric'/'逐字bygemini'/(PREFIX+'karaoke.json'))['lines']; out=[]
    for row,gr in zip(score(),g,strict=True):
        gs=[x for x in gr['chars'] if x['char'].strip() and x['char'] not in '…、。'];j=0;units=[]
        for u in row['units']:
            ks=k[i:i+u['k']];sl=gs[j:j+u['g']];i+=u['k'];j+=u['g']
            units.append(dict(ja=u['ja'],roma=u['roma'],k=[ks[0][1],ks[-1][2]] if ks else None,
                              g=[round(1000*sl[0]['start']),round(1000*sl[-1]['end'])] if sl else None,
                              kw=''.join(x[0] for x in ks),gw=''.join(x['char'] for x in sl)))
        if j!=len(gs): raise ValueError((row['id'],j,len(gs),gr['ja']))
        out.append(units)
    if i!=len(k):raise ValueError(('KRC blocks used',i,len(k)))
    return out
