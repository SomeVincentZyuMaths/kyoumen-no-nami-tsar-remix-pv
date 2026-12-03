"""Contiguous proof cuts. The close-up tracks the same side as the Japanese layout."""
from math import ceil
from shared.score import AUDIO, FPS, SHOTS, shot_at

REELS={
    'drop':('01_蓄力到Drop_0134-0209.mp4',range(94*FPS,129*FPS)),
    'pen':('02_日文跟读近看_0331-0345.mp4',range(211*FPS,225*FPS)),
}
CROP_W=1152; CROP_H=648; CROP_Y=196

def window(n):return 1920-CROP_W if shot_at(n/FPS).words=='right' else 0

def track(key):
    span=REELS[key][1]; factor=44100//FPS
    # Trim the decoded recording on exact PCM samples. Do not seek into an MP3 reservoir.
    args=['-i',str(AUDIO),'-map','0:v:0','-map','1:a:0','-af',
          f'atrim=start_sample={span.start*factor}:end_sample={span.stop*factor},asetpts=PTS-STARTPTS']
    if key=='pen':
        expr=str(window(span.start));prev=window(span.start)
        for s in SHOTS:
            n=ceil(s.t*FPS-1e-8)
            if n in span and window(n)!=prev:
                prev=window(n);expr=f'if(gte(n,{n-span.start}),{prev},{expr})'
        args+=['-vf',f"crop={CROP_W}:{CROP_H}:x='{expr}':y={CROP_Y},scale=1920:1080:flags=lanczos,setsar=1"]
    return args
