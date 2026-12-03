"""Screen-plane rigid-body choreography with real 3-D convex hull contact, sampled at 120 Hz."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
import math
import numpy as np
from shared.optics import cut_mesh
from .camera import separate_silhouettes

HZ=120
KINDS=('lance','emerald','brilliant','shard')
def rot(a):
    x,y,z=a;cx,cy,cz=map(math.cos,a);sx,sy,sz=map(math.sin,a)
    return np.array([[cz*cy,cz*sy*sx-sz*cx,cz*sy*cx+sz*sx],[sz*cy,sz*sy*sx+cz*cx,sz*sy*cx-cz*sx],[-sy,cy*sx,cy*cx]])
def directions(v):
    v=np.asarray(v);n=np.linalg.norm(v,axis=1);v=v[n>1e-8]/n[n>1e-8,None]
    sign=np.sign(v[np.arange(len(v)),np.argmax(abs(v),axis=1)]);return np.unique(np.round(v*sign[:,None],6),axis=0)

@lru_cache(None)
def hull(k):
    mesh,planes=cut_mesh(k);vertices=np.unique(mesh[:,:3],axis=0).astype(float);edges={}
    for tri in mesh.reshape(-1,3,16):
        for i,j in ((0,1),(1,2),(2,0)):
            if tri[0,12+(3-i-j)]<.5:continue
            a,b=tri[i,:3],tri[j,:3];key=tuple(sorted((tuple(a),tuple(b))));edges[key]=[a,b]
    return vertices,planes[:,:3].astype(float),np.array(list(edges.values()),float)

@dataclass
class Stone:
    k:str;p:np.ndarray;s:np.ndarray;a:np.ndarray;seed:float
    def geometry(self):
        v,n,e=hull(self.k);r=rot(self.a);return (v*self.s)@r.T+self.p,(n/self.s)@r.T,((e[:,1]-e[:,0])*self.s)@r.T
    def verts(self):return (hull(self.k)[0]*self.s)@rot(self.a).T+self.p
    def instance(self):return [*self.p,self.seed,*self.a,0.,*self.s,0.]

def stone(k,xyz,scale,a,seed):return Stone(k,np.array(xyz,float),np.array(scale,float),np.array(a,float),float(seed))
def sat(a,b):
    """Separating-axis theorem, including true edge cross-products; return the shallowest overlap."""
    av,an,ae=a.geometry(); bv,bn,be=b.geometry()
    if np.any(av.max(0)<bv.min(0)) or np.any(bv.max(0)<av.min(0)):return None
    best=1e9;normal=None
    for part in (0,1):
        axes=directions(np.vstack((an,bn))) if part==0 else directions(np.cross(directions(ae)[:,None],directions(be)[None,:]).reshape(-1,3))
        ap=np.einsum('ij,kj->ik',av,axes);bp=np.einsum('ij,kj->ik',bv,axes)
        pos=ap.max(0)-bp.min(0);neg=bp.max(0)-ap.min(0);depth=np.minimum(pos,neg);idx=depth.argmin();d=depth[idx]
        if d<0:return None
        if d<best:best=d;normal=axes[idx]*(1 if pos[idx]<=neg[idx] else -1)
    v=av@normal;w=bv@normal;pa=av[v>=v.max()-.012].mean(0);pb=bv[w<=w.min()+.012].mean(0)
    return float(best),normal,(pa+pb)*.5

def place_touch(a,b,direction):
    # Find the disjoint-to-touching configuration along a physically defined ray.
    d=np.array(direction,float);d/=np.linalg.norm(d);base=b.p.copy();lo,hi=0.,2.6
    if sat(a,b) is None:raise ValueError('Contact calibration lacks initial overlap')
    for _ in range(23):
        m=(lo+hi)*.5;b.p=base+d*m
        if sat(a,b) is None:hi=m
        else:lo=m
    b.p=base+d*lo

class Body:
    def __init__(self,geo,velocity=(0.,0.)):
        self.geo=geo;self.v=np.array(velocity,float);self.spin=0.;self.inv=1./float(np.prod(geo.s));self.ii=self.inv/(.48*(geo.s[0]**2+geo.s[1]**2))
    def step(self):self.geo.p[:2]+=self.v/HZ;self.geo.a[2]+=self.spin/HZ
    def state(self):return np.array([*self.geo.p,*self.geo.a])
def tangent(r):return np.array([-r[1],r[0]])
def collide(a,b):
    hit=sat(a.geo,b.geo)
    if hit is None:return False
    dep,n3,pt=hit;n=n3[:2];ln=np.linalg.norm(n)
    if ln<.05:return False
    n=n/ln;ra=pt[:2]-a.geo.p[:2];rb=pt[:2]-b.geo.p[:2];ta=tangent(ra);tb=tangent(rb)
    rel=b.v+b.spin*tb-a.v-a.spin*ta;closing=rel@n
    if closing<0:
        j=-(1+.76)*closing/(a.inv+b.inv+(ta@n)**2*a.ii+(tb@n)**2*b.ii)
        axis=tangent(n);fr=np.clip(-(rel@axis)/(a.inv+b.inv+(ta@axis)**2*a.ii+(tb@axis)**2*b.ii),-.16*j,.16*j)
        imp=j*n+fr*axis;a.v-=imp*a.inv;b.v+=imp*b.inv;a.spin-=float(ta@imp)*a.ii;b.spin+=float(tb@imp)*b.ii
    push=n*(dep/ln+.00003)/(a.inv+b.inv);a.geo.p[:2]-=push*a.inv;b.geo.p[:2]+=push*b.inv
    return closing<-.035

BASE=118.40; FIRST=120.70;SECOND=122.07
def new_pair():
    a=Body(stone('emerald',(-.54,.96,.04),(.53,.53,.42),(.12,.27,-.16),18),(.435,.025));b=Body(stone('brilliant',(-.54,1.055,.065),(.17,.22,.16),(-.11,.18,.24),27))
    place_touch(a.geo,b.geo,(1,0,0));a.geo.p[:2]-=a.v*(FIRST-BASE);return [a,b]

@lru_cache(None)
def collision_track():
    pair=new_pair();count=round((SECOND-BASE)*HZ)
    for _ in range(count):
        for b in pair:b.step()
        collide(*pair)
    b=pair[1];d=np.r_[b.v,0.];d/=np.linalg.norm(d);offset=np.array([-d[1],d[0],0])*.045
    c=Body(stone('shard',b.geo.p+offset+np.array([0,0,.011]),(.18,.315,.17),(.1,-.37,-.44),38));place_touch(b.geo,c.geo,d)
    bodies=new_pair()+[c];states=[[b.state() for b in bodies]];hits=[]
    for step in range(1,math.ceil(6.1*HZ)+1):
        for b in bodies:b.step()
        for i,j in combinations(range(3),2):
            if collide(bodies[i],bodies[j]):hits.append((BASE+step/HZ,i,j))
        states.append([b.state() for b in bodies])
    return [b.geo for b in bodies],np.array(states),hits

def impact(t):
    templates,frames,_=collision_track();f=np.clip((t-BASE)*HZ,0,len(frames)-1);i=int(f);poses=frames[i]+(frames[min(i+1,len(frames)-1)]-frames[i])*(f-i)
    return [stone(q.k,v[:3],q.s,v[3:],q.seed) for q,v in zip(templates,poses)]

@dataclass
class WaterSection:
    center:np.ndarray
    radius:float
    rim:np.ndarray

def water_contact(s):
    vs=s.verts();low=vs[:,1].min()
    if low>1e-5 or vs[:,1].max()<0:return None
    edges=(hull(s.k)[2]*s.s)@rot(s.a).T+s.p;a,b=edges[:,0],edges[:,1];ok=(a[:,1]*b[:,1]<=0)&(np.abs(a[:,1]-b[:,1])>1e-8)
    if not np.any(ok):return None
    a,b=a[ok],b[ok];v=a+(b-a)*(a[:,1]/(a[:,1]-b[:,1]))[:,None]
    xz=np.unique(np.round(v[:,[0,2]],6),axis=0)
    if len(xz)<3:return None
    if len(xz)>32:raise ValueError('Water section exceeds shader vertex budget')
    center=xz.mean(0);offset=xz-center;order=np.argsort(np.arctan2(offset[:,1],offset[:,0]))
    return WaterSection(center,float(np.linalg.norm(offset,axis=1).max()),xz[order])

def layout2(shot,t,audio):
    k,rel=shot.scene,t-shot.t; sn,cs=math.sin,math.cos; hz=-.13;objects=[];wakes=[]
    def add(kind,x,y,z,sz,angles,seed,ground=None):
        q=stone(kind,(x,y,z),sz,angles,seed)
        if ground is not None:q.p[1]+=ground-q.verts()[:,1].min()
        objects.append(q)
        if ground is not None and ground<=0:
            w=water_contact(q)
            if w is not None:wakes.append(w)
        return q
    motion=.09*sn(t*.30);g=-.018+.006*sn(t*.68)
    if k=='bloom_wide':objects=impact(t);hz=-.23
    elif k in ('bloom','tunnel','cutaway'):
        hz=-.20;hero=.80 if k!='bloom' else .55
        main=add('emerald' if k=='cutaway' else 'brilliant',hero,1.03,.10,(.52,.68,.44) if k!='cutaway' else (.71,.86,.63),(.45+.1*sn(rel*.4),t*.24,-.34+.07*sn(rel*.5)),5)
        if k!='cutaway':
            for i,(dx,dy,z) in enumerate([(-.69,.31,-.43),(.65,-.35,-.22)]):
                ex=.98+.10*sn(rel*.42+i);satellite=add('shard',hero+dx*ex,1.04+dy*ex,z,(.074,.17,.067),(.3,t*.29+i,.6*i+rel*.19),i+8)
                separate_silhouettes(main,satellite,(dx,dy),.095)
    elif k in ('corona','tide'):
        hz=-.18;cx=.63 if k=='corona' else .61;n=6 if k=='corona' else 4
        for i in range(n):
            an=2*math.pi*i/n+.10*rel+.22;ax=.72 if k=='corona' else .48;ay=.50 if k=='corona' else .33
            add('lance' if i%2==0 else 'shard',cx+ax*cs(an),.92+ay*sn(an),.16*sn(an+.2),(.105,.27 if k=='corona' else .17,.095),(.27,t*.22+i,an-.35),i+37)
    elif k in ('stillwater','droplet'):
        hz=-.08;add('brilliant',.27,.66,0,(.29,.33,.27),(.32,t*.18,.17),3,ground=g if k=='stillwater' else .28+.10*sn(rel*.45))
        if k=='droplet':add('shard',1.00,.98,-.32,(.10,.19,.095),(.4,t*.22,.65),9)
    else:
        x=-.91 if shot.words=='right' else .91
        kind={'shoal':'emerald','daybreak':'brilliant','crown':'emerald','crown_light':'emerald','blade':'shard','blade_dusk':'shard','nocturne':'emerald'}.get(k,'lance')
        sz={'relic':(.46,.64,.39),'shoal':(.55,.74,.48),'nocturne':(.51,.66,.47),'crown':(.55,.68,.47),'crown_light':(.57,.71,.48),'coda':(.40,.59,.34),'echo':(.44,.65,.36)}.get(k,(.43,.78,.35))
        roll=-.33+motion if kind!='shard' else -.62+motion
        ground=g if k in ('shoal','relic','relic_close','daybreak','blade','echo','coda','crown_light') else .12+.05*sn(t*.45)
        if k in ('twin','twin_light','pendulum','ascent','blade_dusk'):sz=tuple(a*.85 for a in sz)
        hero=add(kind,x,0,.08,sz,(.30+.08*sn(t*.14),t*.205,roll),4,ground)
        if k in ('twin','twin_light','pendulum','ascent','blade_dusk'):
            sign=-1 if x<0 else 1
            satellite=add('shard',x-.60*sign,hero.p[1]+.30,-.33,(.10,.22,.086),(-.26,t*.17,-.60*sign),8)
            separate_silhouettes(hero,satellite,(-sign,.35),.095)
    focus=objects[0].p if objects else [0,1,0]
    return objects,wakes,(float(focus[0]),float(hz)),hz
