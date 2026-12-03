"""Art direction for a joined spectrum, based on the *local* reference's wide, moving crests."""
from functools import lru_cache

import numpy as np

from shared.score import FPS, ease
from v31.edit import cut_at
from v33.spectrum import envelopes as source_envelopes

NAME = '01_天空圆盘连波与大字幕_28s.mp4'
CELLS, LIMIT = 42, 65.
EMPTY = (-1000.,-1000.,-990.,-990.)


def envelopes(freq, magnitude):
    # Read the same real, smoothed frequency measurements as V3.3 (no second FFT).
    # Do not tile one bass envelope. Energy and centre of mass differ in each region.
    bands = source_envelopes(freq, magnitude)
    deg = LIMIT - (np.arange(CELLS)+.5) * (2*LIMIT/CELLS)
    regions = ((0,10,50.,24.), (9,22,20.,-12.), (21,32,-20.,-50.))
    powers, centres = [], []
    for a,b,start,end in regions:
        seg=bands[:,a:b]; weight=seg**2.5
        powers.append(.52*seg.max(1)+.48*np.sqrt((seg*seg).mean(1)))
        centres.append((weight @ np.linspace(start,end,b-a) + .01*(start+end)/2.) / (weight.sum(1)+.01))
    powers=np.stack(powers,axis=1)
    # A weak region may recede entirely. This is contrast subtraction, not frame-wise gain:
    # silence stays silent, and a genuinely broad, loud chord can fill more than one crest.
    strength=np.clip((powers - .53*powers.max(1,keepdims=True) - .035)/.435,0.,1.)
    crests=[]
    for j,centre in enumerate(centres):
        a=strength[:,j,None]; spread=8.4+7.8*a
        crests.append(a*np.exp(-.5*((deg[None,:]-centre[:,None])/spread)**2))
    # Rounded shoulders are shared by neighbouring blocks, but the spectral detail remains audible in shape.
    wave=1.-np.prod(1.-np.stack(crests),axis=0)
    at=np.clip((59.-deg)/118.*31.,0.,31.); lo=at.astype(int); v=at-lo
    fine=bands[:,lo]*(1-v)+bands[:,np.minimum(lo+1,31)]*v
    taper=np.clip((LIMIT-np.abs(deg))/12.,0.,1.); taper=taper*taper*(3.-2.*taper)
    return np.ascontiguousarray(np.clip((wave*(.84+.16*fine)+.043*fine**2)*taper,0.,1.),'f4')


def dynamics(t):
    # These first-drop parameters are the signed-off proof; the new phrases do not overlap it.
    drop=ease(106.82,107.04,t)*(1.-ease(123.,124.491,t))
    build=ease(90.31,106.70,t)*(1.-ease(106.82,107.04,t))
    bridge=ease(171.736,172.50,t)*(1.-ease(188.70,189.561,t))
    finale=ease(237.230,237.68,t)*(1.-ease(254.20,254.90,t))
    return 27.+23.*build+67.*drop+18.*bridge+61.*finale, .64+.08*build+.19*drop+.05*bridge+.17*finale


@lru_cache(maxsize=64)
def lyric_extents(letters, num):
    bases,_,_,rails=letters.setting(num)
    right=max(bx+w for (_,w,_),bx,_ in bases); bottom=max(by+h for (_,_,h),_,by in bases)
    return rails,right,bottom


def text_box(letters,t,shot):
    row,_=letters.timeline.at(t)
    if row:
        rails,right,bottom=lyric_extents(letters,row['id']); x,y=letters.lyric_origin(shot,rails)
        return (x-8,y-42,x+max(140,right)+10,y+bottom+10)
    if cut_at(t) is not None:return EMPTY  # the opening montage has no title, credit, or HUD
    if t<12.17 or t>=262.07:return (127.,357.,803. if t<12.17 else 711.,576.)
    if 99.65<=t<109.90 or 110.32<=t<118.0:return (134.,300.,641.,500.)
    if 90.5<=t<95.85 or 172.1<=t<176.45 or 238.<=t<243.4:return (133.,401.,369.,605.)
    return EMPTY


def paint(program,sound,letters,t,shot,pic,palette,bright,size):
    n=max(0,min(len(sound.sky_bands)-1,round(t*FPS)))
    program['bands'].write(sound.sky_bands[n].tobytes());program['res'].value=size
    program['centre'].value=(pic.focus[0]*.65,pic.horizon+.61);program['horizon'].value=pic.horizon
    program['zoom'].value=pic.zoom;program['motion'].value=dynamics(t)
    program['textBox'].value=text_box(letters,t,shot)
    montage=cut_at(t) is not None
    program['extraBox'].value=((134.,501.,910.,751.) if 110.32<=t<118. else
                               (134.,501.,747.,687.) if 99.65<=t<109.90 else
                               (138.,582.,558.,709.) if not montage and (t<12.17 or t>=262.07) else EMPTY)
    left,right=(EMPTY,EMPTY) if montage else letters.headers(shot.chapter,letters.chapter_edge(shot))
    program['hudLeft'].value=left;program['hudRight'].value=right
    program['day'].value=bright;program['mineral'].value=palette[4];program['keyLight'].value=palette[3]
