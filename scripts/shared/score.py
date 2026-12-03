"""Audio features and the picture edit, in recording time (seconds)."""
from __future__ import annotations
from bisect import bisect_right
from dataclasses import dataclass
import math, subprocess as sp
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
AUDIO=ROOT/'music'/'518090801 - 鏡面の波 (TSAR Remix).mp3'
TITLE='鏡面の波 (TSAR Remix) - 折光体'
FPS=30
BRIGHT=[0,1,0,0,0,1,0]  # Pure data; also used by the offline, dependency-free ASS builder.

def sat(x): return min(1.,max(0.,x))
def ease(a,b,x):
    u=sat((x-a)/(b-a)); return u*u*(3.-2.*u)

class Sound:
    subframes=False  # Only high-frame-rate deliveries interpolate the measured feature envelopes.
    def __init__(self,with_rhythm=False,*,spectrum_analysis=None):
        import numpy as np
        self.duration=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration',
                            '-of','default=nw=1:nk=1',str(AUDIO)],text=True))
        rate=22050; frames=math.ceil(self.duration*FPS); fft=2048
        data=np.frombuffer(sp.check_output(['ffmpeg','-nostdin','-v','error','-i',str(AUDIO),'-vn','-ac','1',
                           '-ar',str(rate),'-f','f32le','pipe:1']),dtype='<f4')
        samples=np.pad(data,(fft//2,fft)); window=np.hanning(fft).astype('f4')
        spec=[]; levels=[]; freqs=np.fft.rfftfreq(fft,1/rate)
        for i in range(0,frames,200):
            starts=np.rint(np.arange(i,min(frames,i+200))*rate/FPS).astype(int)
            block=samples[starts[:,None]+np.arange(fft)]*window
            if with_rhythm:levels.append(np.sqrt((block*block).mean(axis=1)))
            spec.append(np.abs(np.fft.rfft(block)).astype('f4'))
        spec=np.concatenate(spec)
        # Optional projection before discarding the full STFT. Older edits do no extra work.
        if spectrum_analysis is not None:self.sky_bands=spectrum_analysis(freqs,spec)
        def band(low,high):
            v=spec[:,(freqs>=low)&(freqs<high)]; return np.sqrt(np.mean(v*v,axis=1))
        def norm(x,lo=12,hi=95):
            a,b=np.percentile(x,[lo,hi]); return np.clip((x-a)/max(b-a,1.e-5),0,1)
        bass=norm(band(32,160)**.69); body=norm(band(160,2600)**.64); air=norm(band(3300,10000)**.55)
        logspec=np.log1p(spec[:,2:250]); delta=np.maximum(0,np.diff(logspec,axis=0,prepend=logspec[:1])).mean(1)
        attack=norm(delta,40,97); pulse=np.zeros(frames,'f4')
        for i in range(1,frames): pulse[i]=max(attack[i],pulse[i-1]*.826)
        def smooth(x,n):
            k=np.hanning(n); k/=k.sum(); return np.convolve(np.pad(x,(n//2,n//2),'edge'),k,'valid')
        self.values=np.stack([smooth(bass,5),smooth(body,9),smooth(air,5),pulse],axis=1).astype('f4')
        self.raw_attack=attack
        # Expose unclipped mix measurements only to edits that need to rank real drum attacks.
        if with_rhythm:self.rhythm_source=(np.concatenate(levels),band(32,160),delta)
    def sample_rows(self,rows,t):
        if not self.subframes:return rows[min(len(rows)-1,max(0,round(t*FPS)))]
        pos=min(len(rows)-1,max(0.,round(t*FPS,8))); i=int(pos); f=pos-i
        return rows[i] if not f else rows[i]+(rows[i+1]-rows[i])*f

    def at(self,t): return self.sample_rows(self.values,t)

# [start, end) hard cuts are intentional. Each shot has a different lens / silhouette.
# palette: abyss, dawn paper, cobalt, carmine, dusk, pearl, afterglow; text placement is paired with the lens.
@dataclass(frozen=True)
class Shot:
    t:float; scene:str; palette:int; words:str; chapter:int

SHOTS=[Shot(*s) for s in [
    (0,'relic',0,'left',0),(12.43,'relic_close',0,'left',0),(27.07,'shoal',0,'right',0),
    (42.25,'blade',2,'left',0),(55.28,'daybreak',1,'right',1),(66.14,'crown',1,'left',1),
    (78.12,'twin',3,'right',1),(89.13,'bloom',3,'none',2),(99.65,'tunnel',2,'none',2),
    (110.32,'cutaway',1,'none',2),(118.40,'bloom_wide',3,'none',2),
    (124.19,'nocturne',4,'right',3),(145.38,'pendulum',4,'left',3),(161.45,'blade_dusk',4,'left',3),
    (168.68,'stillwater',1,'none',3),(179.18,'droplet',4,'none',3),
    (189.64,'ascent',2,'left',4),(206.95,'twin_light',5,'right',4),(216.75,'crown_light',5,'left',4),
    (237.01,'corona',5,'none',4),(248.65,'tide',6,'none',5),(254.91,'echo',6,'left',5),
    (262.07,'coda',6,'left',5)]]
CHAPTERS=[('I','IMMERSION','潜入'),('II','FIRST LIGHT','初光'),('III','CLEAVAGE','劈開'),
          ('IV','SUSPENSION','懸垂'),('V','DISPERSION','分光'),('VI','AFTERIMAGE','残像')]
POINTS=[s.t for s in SHOTS]
def shot_at(t): return SHOTS[max(0,bisect_right(POINTS,t)-1)]
