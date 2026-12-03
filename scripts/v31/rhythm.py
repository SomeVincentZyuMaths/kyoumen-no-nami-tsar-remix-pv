"""Onset, size and recoil come from different measurements; no synthetic metronome or frame noise."""
from dataclasses import dataclass
import numpy as np
from shared.score import FPS
from v2.timeline import Timeline
from .edit import FAN, IRIS, SCENES

@dataclass(frozen=True)
class Beat:
    time:float
    weight:float
    salience:float

def relative(x,lo,hi):
    a,b=np.percentile(x,[lo,hi]);return np.maximum(0.,(x-a)/max(1.e-9,b-a))

class Rhythm:
    hz=120
    def __init__(self,sound):
        rms,bottom,flux=sound.rhythm_source
        low=np.log1p(bottom);loud=np.sqrt(rms)
        def rise(x):return np.maximum(0.,np.diff(x,prepend=x[0]))
        # Remove the local floor: a loud sustained vowel is not a succession of kicks.
        floor=np.median(np.lib.stride_tricks.sliding_window_view(np.pad(flux,(6,6),'edge'),13),axis=1)
        novelty=.50*relative(np.maximum(0.,flux-.70*floor),25,97)+.36*relative(rise(low),35,96)+.14*relative(rise(loud),35,96)
        candidates=np.flatnonzero((novelty[1:-1]>=novelty[:-2])&(novelty[1:-1]>novelty[2:])&(novelty[1:-1]>.24))+1
        busy=np.zeros(len(rms),bool);events=[];energy=np.minimum(1.,relative(loud,7,93));bass=np.minimum(1.,relative(low,10,93))
        for i in sorted(candidates,key=lambda j:-novelty[j]):
            if busy[i]:continue
            busy[max(0,i-4):i+5]=True;strength=min(1.,float(novelty[i])/2.)
            weight=min(1.,(.33+.35*bass[i:i+3].max()+.32*energy[i:i+3].max())*(.58+.42*strength))
            events.append(Beat(float(i/FPS),float(weight),float(novelty[i]*(.38+.62*weight))))
        self.beats=tuple(sorted(events,key=lambda b:b.time));self.length=len(rms)*4+2
        self.scale,self.stroke=self.envelope(self.beats)
        rows=Timeline().rows
        self.vocal_end={};self.accents={};self.reference={}
        for k,clock in [('bloom',FAN),('corona',IRIS)]:
            start=SCENES[k].t;end=next(r['end']/1000 for r in rows if r['start']/1000<=start<r['end']/1000)
            self.vocal_end[k]=end;chosen=[]
            # Preserve dynamics inside the much quieter first drop, rather than giving it
            # the final drop's gain. Absolute mix energy still sets the sung motion.
            weights=[b.weight for b in self.beats if end<b.time<clock.stop/FPS]
            self.reference[k]=max(.48,float(np.percentile(weights,90)))
            pool=(b for b in self.beats if end+.30<b.time<clock.stop/FPS-.55)
            for b in sorted(pool,key=lambda b:-b.salience):
                if all(abs(b.time-c.time)>1.65 for c in chosen):chosen.append(b)
                if len(chosen)==3:break
            if len(chosen)!=3:raise ValueError(('not enough separated mix accents',k))
            self.accents[k]=tuple(sorted(chosen,key=lambda b:b.time))
        self.lens=self.envelope([Beat(b.time,1.,b.salience) for group in self.accents.values() for b in group],camera=True)[0]

    def envelope(self,beats,camera=False):
        a=np.zeros(self.length);tail=np.zeros_like(a);rise=.075 if camera else .044;decay=.155 if camera else .085
        age=np.arange(round((.78 if camera else .51)*self.hz))/self.hz
        u=np.clip(age/rise,0.,1.);front=u*u*(3-2*u)*np.exp(-np.maximum(0.,age-rise)/decay)
        recoil=.24*np.exp(-((age-.206)/.060)**2)*u
        for b in beats:
            i=round(b.time*self.hz);n=min(len(age),len(a)-i)
            if n<=0:continue
            a[i:i+n]=np.maximum(a[i:i+n],b.weight*front[:n]);tail[i:i+n]=np.maximum(tail[i:i+n],b.weight*recoil[:n])
        return a,a-tail

    def sample(self,arr,t):
        f=max(0.,min(t*self.hz,len(arr)-1.000001));i=int(f)
        return float(arr[i]+(arr[i+1]-arr[i])*(f-i))

    def pulse(self,t):return self.sample(self.scale,t),self.sample(self.stroke,t)
