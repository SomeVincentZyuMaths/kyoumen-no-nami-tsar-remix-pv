"""Convex stone meshes and the shared palette."""
from itertools import combinations
import math
import numpy as np
from .score import BRIGHT

def rgb(h): return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))
# sky, horizon haze, deep water, key light, body, secondary reflection
PAL=[tuple(map(rgb,s.split())) for s in (
 '081727 285563 0a2432 d6fff2 35c8ae 94abf3',
 'bfceca f5e9d6 80a4a1 fff5d8 229e84 d99587',
 '131936 465487 111a39 daecff 608eff f4a8d0',
 '25162d 85566f 301829 ffe2d5 e85e8f 8ba5f9',
 '111a30 51516e 142737 ebdce0 71a8ba d8939b',
 'becddb f3e8dd 91a6b2 fff5df 657bd1 f2a37c',
 '0b1d28 56716d 0a292f fce4c6 65cbb7 d98a76')]

def cut_mesh(kind):
    # Rings have offset girdles and rotated crowns. Calculate supporting planes from their
    # convex hull so a ray inside the gem can really hit a different rear facet.
    specs={
     'lance':(6,[(-1.04,.035,.15,-.12,.04),(-.44,.73,.26,-.06,.01),(.23,.98,.02,.03,-.05),(.63,.72,.18,.1,-.04),(1.10,.06,.0,.20,-.09)]),
     'emerald':(8,[(-.86,.27,.32,-.04,0),(-.30,.84,.04,.01,-.03),(-.06,1.,.0,0,0),(.11,1.,.01,0,0),(.41,.75,.10,.015,0),(.65,.51,.11,.035,-.01)]),
     'brilliant':(10,[(-1.06,.025,.22,0,0),(-.22,.85,.29,0,0),(0,1.,0,0,0),(.13,.98,.045,0,0),(.52,.58,.27,.03,0)]),
     'shard':(5,[(-1.05,.025,0,-.21,0),(-.31,.62,.12,-.13,.03),(.29,1.,0,.07,-.02),(.71,.53,.22,.18,0),(1.04,.03,0,.27,-.05)])}
    n,rings=specs[kind]; pts=[]
    for y,r,rot,ox,oz in rings:
        for i in range(n):
            a=2*math.pi*i/n+rot
            # Flat cut tables at the tips; individuality from asymmetrical ring centres.
            pts.append((ox+r*math.cos(a),y,oz+r*math.sin(a)))
    v=np.array(pts); triples=np.asarray(list(combinations(range(len(v)),3)),int)
    a,b,c=v[triples].transpose((1,0,2)); ns=np.cross(b-a,c-a); lens=np.linalg.norm(ns,axis=1)
    good=lens>1e-8; ns=ns[good]/lens[good,None]; a=a[good]; off=np.einsum('ij,ij->i',ns,a)
    distance=np.einsum('ij,kj->ik',ns,v)-off[:,None]; outward=distance.max(1)<1e-7; inward=distance.min(1)>-1e-7
    planes={}
    for k in np.flatnonzero(outward|inward):
        sign=1 if outward[k] else -1; normal=ns[k]*sign; h=off[k]*sign
        ids=tuple(np.flatnonzero(abs(distance[k])<1e-7)); planes[ids]=(normal,h)
    vertices=[]; pn=[]
    for face,(inds,(normal,h)) in enumerate(planes.items()):
        pts=v[list(inds)]; mid=pts.mean(0); u=pts[0]-mid; u/=np.linalg.norm(u); vv=np.cross(normal,u)
        order=np.argsort(np.arctan2((pts-mid)@vv,(pts-mid)@u)); pts=pts[order]; pn.append([*normal,h])
        for j in range(1,len(pts)-1):
            triangle=(pts[0],pts[j],pts[j+1]); mask=(1,int(j+1==len(pts)-1),int(j==1))
            for k,p in enumerate(triangle): vertices.append([*p,*normal,*mid,*np.eye(3)[k],*mask,float(face)])
    if len(pn)>112: raise ValueError('plane uniform budget exceeded')
    return np.asarray(vertices,'f4'),np.asarray(pn,'f4')
