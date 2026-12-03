"""Projected gallery staging, in half-frame-height units. Each mark is one moving solid.

The inverse camera lets the composition be scored in the picture plane without faking
depth, rotation, water contact or reflection. Cuts are the only discontinuities.
"""
from dataclasses import dataclass
from functools import lru_cache
from math import atan2, cos, pi, sin, tau
import numpy as np
from shared.optics import cut_mesh
from shared.score import ease
from v2.camera import CAM_Y, CAM_Z, FOCAL, project, separate_silhouettes
from v2.physics import Stone, impact, layout2, rot

COUNTS=dict(relic=4,relic_close=6,shoal=2,blade=6,daybreak=5,crown=7,twin=7,
            bloom=16,tunnel=6,cutaway=5,bloom_wide=3,nocturne=5,pendulum=6,
            blade_dusk=7,stillwater=2,droplet=5,ascent=8,twin_light=7,crown_light=8,
            corona=18,tide=8,echo=3,coda=1)

@lru_cache(None)
def facets(kind):
    mesh,_=cut_mesh(kind)
    pairs=np.unique(mesh[:,[0,1,2,6,7,8]],axis=0).astype(float)
    return pairs[:,:3],pairs[:,3:]

@dataclass
class Crystal(Stone):
    opening:float=0.

    @classmethod
    def dress(cls,s,opening=0.):return cls(s.k,s.p,s.s,s.a,s.seed,opening)

    def verts(self):
        if not self.opening:return super().verts()
        # Each face has one translation (never tear the triangles of a single facet apart).
        # Identical to v2/stone.vert: rotations multiply the scaled, displaced local point.
        points,centres=facets(self.k)
        return ((points+centres*self.opening)*self.s)@rot(self.a).T+self.p

    def instance(self):return [*self.p,self.seed,*self.a,self.opening,*self.s,0.]

    def core_instance(self):return [*self.p,-1.-self.seed,*self.a,0.,*(.87*self.s),0.]

def on_stage(kind,x,y,z,shape,angles,seed,hz,opening=0.):
    """x, y and shape are composed in screen units; z is a genuine camera-space depth layer."""
    q=(CAM_Z-z)/FOCAL
    return Crystal(kind,np.array([x*q,CAM_Y+(y-hz)*q,z]),np.asarray(shape)*q,
                   np.asarray(angles),float(seed),float(opening))

# Entries are distinct paths around a lead, not points regenerated when the beat hits.
# (projected x, y, length, depth); x is mirrored when the lyric changes sides.
STAVES={
    'drift':[(.28,.43,.115,-.78),(.47,.69,.065,-1.42),(1.55,-.12,.104,-.58),
             (.14,-.20,.080,-1.00),(1.47,.51,.071,-1.32),(.13,.70,.048,-1.66),(1.61,.15,.049,-1.53)],
    'rise':[(.21,-.18,.13,-.45),(.20,.19,.088,-.81),(.32,.50,.105,-1.05),
            (.53,.70,.056,-1.51),(1.51,-.15,.128,-.53),(1.54,.24,.075,-1.12),(1.37,.58,.060,-1.51)],
    'counter':[(1.50,.18,.14,-.32),(.24,.39,.12,-.68),(.12,-.14,.089,-1.12),
               (1.41,.61,.074,-1.35),(.48,.68,.071,-1.49),(1.55,-.26,.061,-.88),(.04,.66,.046,-1.62)],
}
FAMILY={'blade':'rise','pendulum':'counter','blade_dusk':'rise','ascent':'rise','daybreak':'counter',
        'twin':'rise','twin_light':'counter','crown_light':'rise','nocturne':'counter','crown':'counter'}

def attendants(stones,slots,sign,hz,t,rel,seed):
    hero=stones[0];center=project(hero.p[None],hz)[0]
    for i,(x,y,length,depth) in enumerate(slots):
        phase=.81*i+.31*seed
        x=sign*(x+.037*sin(rel*.26+phase));y+=.038*sin(rel*.23-phase)
        z=depth+.10*cos(rel*.17+phase);kind=('shard','lance','brilliant','shard','emerald')[i%5]
        width=length*(.51 if kind in ('shard','lance') else .80)
        roll=sign*(-.64+.47*sin(phase+rel*.19))
        s=on_stage(kind,x,y,z,(width,length,width*.83),(.28+.12*cos(phase),t*(.17+.012*i)+phase,roll),seed+i,hz)
        separate_silhouettes(hero,s,np.array([x,y])-center,.067)
        stones.append(s)

def first_chorus(t,rel,audio,hz):
    # Wait for the last sung phrase to clear the left column before expanding into it.
    k=ease(1.26,5.65,rel);cx=.83-.61*k;cy=.18+.028*sin(rel*.53)
    opened=ease(.22,3.55,rel)*(.32+.045*sin(rel*.88)+.012*audio[0])
    lead=on_stage('brilliant',cx,cy,.27,(.336,.45,.31),(.44+.11*sin(rel*.37),.61+rel*.30,-.24+.08*sin(rel*.55)),24,hz,opened)
    stones=[lead]
    # Two unequal, counter-sweeping fans. The open ends never meet under the keystone.
    for upper,sizes in [(True,(.130,.084,.124,.082,.139,.098,.068,.107)),(False,(.082,.113,.071,.119,.080,.136,.088))]:
        rx=(.71+.64*k) if upper else (.80+.43*k);ry=(.39+.16*k) if upper else (.52+.10*k)
        for i,size in enumerate(sizes):
            u=i/(len(sizes)-1);a=((10+158*u) if upper else (198+145*u))*pi/180
            a+=(1 if upper else -1)*(.033*sin(rel*.50+.7*u)+.035*k)
            x=cx+rx*cos(a);y=cy+ry*sin(a)+(.028 if upper else -.022)*cos(2*a)
            # The lower fan passes in front of the lead so even its lowest tip stays above the sea.
            z=(-.53 if upper else .78)+.36*cos(a+.8)+.09*sin(rel*.26+a)
            # The long axis leans into the fan, not into neighbouring stones.
            roll=atan2(-cos(a)*.70,sin(a))+.19*sin(2*a+.20*rel)
            kind=('shard','emerald','lance','shard','brilliant')[i%5]
            width=size*(.49 if kind in ('shard','lance') else .70)
            small=on_stage(kind,x,y,z,(width,size,width*.84),(.30+.16*sin(a),a+rel*.28,roll),40+i+(0 if upper else 10),hz)
            separate_silhouettes(lead,small,(x-cx,y-cy),.046)
            stones.append(small)
    return stones,(cx,hz)

# A little more arc length on either side of each large radial crystal.
RING_WEIGHTS=(1.,1.,1.48,1.,.86,.95,1.05,.93,.90,1.,1.,1.48,1.,.86,.95,1.05,.93,.90)
RING_ANGLES=tuple(tau*(sum(RING_WEIGHTS[:i])+w/2)/sum(RING_WEIGHTS) for i,w in enumerate(RING_WEIGHTS))

def iris(t,rel,audio,hz):
    k=ease(.35,5.80,rel);cx=.84-.53*k;cy=.155+.02*sin(rel*.42)
    rx=.74+.42*k;ry=.425+.098*k;tilt=.075+.045*k;stones=[]
    for i,base in enumerate(RING_ANGLES):
        a=base+.084*rel;u,v=rx*cos(a),ry*sin(a)
        x=cx+u*cos(tilt)-v*sin(tilt);y=cy+v*cos(tilt)+u*sin(tilt)
        big=i in (2,11);length=(.183 if i==2 else .164) if big else (.069,.103,.078,.12,.081,.10)[i%6]
        kind=('lance' if i==2 else 'emerald') if big else ('shard','emerald','lance','shard')[i%4]
        width=length*(.54 if kind in ('shard','lance') else .74)
        opening=(.25 if i==2 else .21)*ease(.48+(i==11)*.80,3.55+(i==11)*.9,rel)*(.92+.08*cos(.7*rel)) if big else 0.
        # Radial spokes leave the inside transparent; a soft tilt and parallax keep it from reading as a clock.
        roll=atan2(-cos(a),sin(a))+tilt+.16*sin(2*a+.28*rel)
        stones.append(on_stage(kind,x,y,.35*cos(a-.65)-.11,(width,length,width*.82),
                       (.38+.21*sin(a),a+rel*.23,roll),70+i,hz,opening))
    return stones,(cx,hz)

def layout3(shot,t,audio):
    k=shot.scene;rel=t-shot.t;hz=-.18;wakes=[]
    if k=='bloom_wide':
        hz=-.23;stones=[Crystal.dress(s) for s in impact(t)];focus=(float(stones[0].p[0]),hz)
    elif k=='bloom':stones,focus=first_chorus(t,rel,audio,hz)
    elif k=='corona':stones,focus=iris(t,rel,audio,hz)
    elif k=='tide':
        q=ease(0.,6.26,rel);cx=.31+.37*q;focus=(cx,hz);stones=[]
        for i in range(8):
            a=tau*i/8+.14*rel+.12;rx=1.10-.48*q;ry=.47-.21*q
            x=cx+rx*cos(a);y=.14+ry*sin(a)+.083*cos(a);size=(.082,.134,.06,.093)[i%4]
            stones.append(on_stage('lance' if i%3==0 else 'shard',x,y,.20*cos(a),(size*.52,size,size*.43),
                          (.33,a+t*.14,a-.83),95+i,hz))
    else:
        old,wakes,focus,hz=layout2(shot,t,audio);opening=0.
        if k=='crown':opening=.14*ease(.3,3.4,rel)*(.89+.11*sin(rel*.83))
        stones=[Crystal.dress(old[0],opening)];sign=-1 if shot.words=='right' else 1
        if k=='tunnel':slots=[(.12,.20,.103,-.9),(.28,.67,.09,-1.4),(1.39,.59,.083,-1.1),(1.53,.04,.14,-.5),(1.28,-.25,.083,-.36)]
        elif k=='cutaway':slots=[(.05,.53,.09,-1.2),(.17,-.13,.093,-.73),(1.50,.43,.081,-1.12),(1.48,-.21,.115,-.51)]
        elif k=='relic':slots=[(.34,.37,.093,-1.05),(.20,.55,.052,-1.58),(1.49,.19,.069,-1.26)]
        elif k=='shoal':slots=[(1.46,.34,.095,-1.16)]
        elif k=='stillwater':slots=[(.76,.19,.070,-1.05)]
        elif k=='droplet':slots=[(.84,.22,.144,-.47),(1.20,.46,.093,-1.09),(.02,.48,.091,-1.20),(1.47,.57,.053,-1.49)]
        elif k=='echo':slots=[(.31,.39,.088,-1.00),(1.45,.18,.058,-1.47)]
        else:slots=STAVES[FAMILY.get(k,'drift')][:COUNTS[k]-1]
        attendants(stones,slots,sign,hz,t,rel,10+shot.chapter*9)
    return stones,wakes,focus,hz
