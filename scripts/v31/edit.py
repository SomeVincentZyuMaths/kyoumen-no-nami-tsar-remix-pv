"""The trailer has two clocks: the source pose being quoted and the unbroken music under it."""
from bisect import bisect_right
from dataclasses import dataclass
from shared.score import FPS, SHOTS

@dataclass(frozen=True)
class Cut:
    frame:int
    scene:str
    pose:float    # time from which to borrow a moving V3 arrangement; never used for audio or text
    speed:float
    anchor:float  # centre of attention, in half-height units relative to picture centre

CUTS=(Cut(0,'relic',5.80,1.15,.07), Cut(20,'blade',47.82,1.30,.07),
      Cut(41,'nocturne',139.20,1.38,.02), Cut(62,'twin',83.35,1.55,.12),
      Cut(72,'bloom',94.18,1.20,.03), Cut(83,'cutaway',114.48,1.18,.10),
      Cut(103,'corona',242.60,1.18,.03), Cut(118,'tide',251.20,1.35,.09),
      Cut(144,'shoal',29.56,1.15,.10), Cut(164,'relic',164/FPS,1.,.10))
CUT_FRAMES=tuple(c.frame for c in CUTS)
LANDING=186
SCENES={s.scene:s for s in SHOTS}
INTRO=range(18*FPS)
FAN=range(2628,2988)   # 87.600–99.600 (end exclusive)
IRIS=range(7068,7458)  # 235.600–248.600
BREAK=12
REEL=(*FAN,*([None]*BREAK),*IRIS)
FILES={'intro':'00_片头与首句.mp4','relay':'A_宝石接力.mp4','accent':'B_镜头重音.mp4','unison':'C_同拍呼吸.mp4'}
STYLES=('relay','accent','unison')
MASTER_STYLE='accent'  # Two choruses, one approved B treatment. The proof suite remains independent.

def cut_at(t):
    n=round(t*FPS,6)
    return bisect_right(CUT_FRAMES,n)-1 if 0<=n<LANDING else None

def track(source,key):
    """Trim decoded PCM by sample number; concatenate before a *single* AAC encode.
    The 320 kb/s TSAR master is 44.1 kHz stereo: every 30 fps frame is exactly 1470 samples.
    Tiny 6 ms edge ramps prevent cut clicks; there is no time stretching or crossfade."""
    sample=44100//FPS;edge=265
    def segment(clock,inlet,outlet,fade_in=False):
        n=len(clock)*sample
        ops=[f'atrim=start_sample={clock.start*sample}:end_sample={clock.stop*sample}','asetpts=N/SR/TB']
        if fade_in:ops.append(f'afade=t=in:ss=0:ns={edge}')
        ops.append(f'afade=t=out:ss={n-edge}:ns={edge}')
        return inlet+','.join(ops)+outlet
    if key=='intro':graph=segment(INTRO,'[1:a:0]','[mix]')
    else:graph=';'.join(('[1:a:0]asplit=2[a][b]',segment(FAN,'[a]','[fan]'),
             f'anullsrc=r=44100:cl=stereo,atrim=end_sample={BREAK*sample},asetpts=N/SR/TB[rest]',
             segment(IRIS,'[b]','[iris]',True),'[fan][rest][iris]concat=n=3:v=0:a=1[mix]'))
    return ['-i',str(source),'-filter_complex',graph,'-map','0:v:0','-map','[mix]']
