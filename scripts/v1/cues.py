"""The original line-level Japanese/Chinese LRC edit (v1 only)."""
from dataclasses import dataclass
import re
from shared.score import ROOT

JA=ROOT/'lyric'/'518090801.ja.lrc'
ZH=ROOT/'lyric'/'518090801.zh.lrc'

@dataclass(frozen=True)
class Cue:
    start:float
    end:float
    ja:str
    zh:str

def read_lrc(path):
    stamps=re.compile(r'\[(\d+):(\d{1,2})(?:[.:](\d{1,3}))?\]')
    rows=[]
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        marks=list(stamps.finditer(line))
        if not marks: continue
        s=line[marks[-1].end():].strip()
        for m in marks:
            rows.append((int(m[1])*60+int(m[2])+int(m[3] or 0)/10**len(m[3] or ''),s))
    return sorted(rows)

def cues():
    ja,zh=read_lrc(JA),dict(read_lrc(ZH)); result=[]
    for i,(t,s) in enumerate(ja):
        # Credits, separators and title cards are kept intact in the raw download, not sung onscreen.
        if t<10 or t>=262 or not s or set(s)<=set('-— '): continue
        nxt=ja[i+1][0] if i+1<len(ja) else t+6
        end=min(nxt,t+8.1) # release the last phrase before the long instrumental final drop
        if not zh.get(t): raise ValueError(f'Missing matched Chinese timecode at {t}')
        result.append(Cue(t,end,s,zh[t]))
    return result
