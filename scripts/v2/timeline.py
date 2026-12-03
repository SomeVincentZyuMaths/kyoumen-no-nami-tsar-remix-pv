"""Strict, offline karaoke contract used by both the renderer and the ASS exporter."""
from bisect import bisect_right
from pathlib import Path
import json, re, unicodedata

ROOT=Path(__file__).resolve().parents[2]
MASTER=ROOT/'lyric'/'逐字bygpt'/'518090801.karaoke.v2.json'
def validate(doc):
    if doc.get('version')!=2 or doc.get('unit')!='ms' or doc.get('source_md5')!='da49c23a864e15e28eac648250f2f698':raise ValueError('Wrong edition, clock or master recording')
    rows=doc['lines'];prev=0
    if len(rows)!=35: raise ValueError('Expected 35 performed cues, including the reprise')
    for i,row in enumerate(rows,1):
        us=row['units'];zs=row['zh'];refs=set()
        if i!=row['id'] or not us or not isinstance(zs,list) or not zs or not all(isinstance(z,str) and z for z in zs) or row['start']!=us[0]['start'] or row['end']!=us[-1]['end']:raise ValueError(f'Invalid line {i}')
        for u in us:
            a,b=u['start'],u['end'];ids=u['zh']
            if type(a)!=int or type(b)!=int or not prev<=a<b<=268886 or b-a<34:raise ValueError((i,'invisible or overlapping unit',u))
            if not u['ja'] or not re.fullmatch('[a-z]+',u['roma']) or type(u['space'])!=bool or not isinstance(ids,list) or not ids or any(type(j)!=int or not 0<=j<len(zs) for j in ids) or len(set(ids))!=len(ids):raise ValueError((i,'incomplete three-track mapping',u))
            refs.update(ids);prev=b
        if any(j not in refs and any(not unicodedata.category(c).startswith('P') for c in z) for j,z in enumerate(zs)):raise ValueError((i,'Chinese text never lit'))
    return rows

def active(row,ms):
    return next((i for i,u in enumerate(row['units']) if u['start']<=ms<u['end']),None)

class Timeline:
    def __init__(self,path=MASTER):
        self.rows=validate(json.loads(path.read_text(encoding='utf-8'))); self.starts=[r['start'] for r in self.rows]
    def at(self,t):
        ms=round(t*1000);i=bisect_right(self.starts,ms)-1
        if i<0 or ms>=self.rows[i]['end']:return None,None
        r=self.rows[i];return r,active(r,ms)
