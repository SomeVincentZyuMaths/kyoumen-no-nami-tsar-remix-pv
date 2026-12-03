'''Check the native 60 Hz delivery independently of its container fps label.'''
import subprocess as sp

import numpy as np
from PIL import Image

from shared.score import AUDIO
from v31.feature import continuous_audio
from v32.delivery import check_clock, decoded


def luma(image):
    # Filter codec noise before measuring the geometry of moving edges.
    return np.asarray(image.convert('L').reduce(2),dtype='f4')


def verify(path,probe,pcm,decode,edition='v3.3b'):
    from render import Film
    streams=probe(path)['streams']
    v,a=(next(s for s in streams if s['codec_type']==kind) for kind in ('video','audio'))
    assert (v['width'],v['height'],v['codec_name'],v['pix_fmt'],v['color_space'])==(1920,1080,'h264','yuv420p','bt709')
    assert v['avg_frame_rate']==v['r_frame_rate']=='60/1' and int(v['nb_frames'])==16134
    count=check_clock(path,v,16134,fps=60)
    assert a['codec_name']=='aac' and a['channels']==2 and a['sample_rate']=='44100'
    assert all(float(s['start_time'])==0 for s in (a,v))
    assert abs(float(a['duration'])-float(v['duration']))<1/60
    audio=continuous_audio(pcm(AUDIO,8000),pcm(path,8000),8000)
    film=Film(1920,1080,edition);film.sound.subframes=True
    probes={}
    for base in (15,3230,3326,3621,4320,7314):
        n=base*2+1
        actual=luma(Image.fromarray(decoded(path,n,fps=60)))
        left,mid,right=[luma(film.image(k/60)) for k in (n-1,n,n+1)]
        moving=np.abs(right-left)>12
        assert moving.sum()>100, ('insufficient visibly moving pixels',n)
        errors=[round(float(np.abs((actual-ref)[moving]).mean()),3) for ref in (left,mid,right)]
        assert errors[1]<min(errors[0],errors[2]), ('odd frame looks duplicated',n,errors)
        probes[n]=errors
    if decode:
        sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
    return dict(file=path.name,bytes=path.stat().st_size,fps=60,continuous_frames=count,
                video_seconds=v['duration'],audio_seconds=a['duration'],**audio,
                odd_frame_error_against_left_native_right=probes,full_decode=decode)
