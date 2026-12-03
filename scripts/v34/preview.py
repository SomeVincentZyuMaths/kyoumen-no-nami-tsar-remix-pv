'''Two excerpts using original song positions for the picture, timer and sound.'''
from shared.score import AUDIO

RATE=60
NAME='01_署名对齐与章节时间尺_1080p60_24s.mp4'
SPANS=((99,119),(143,147))
CLOCK=tuple(n for a,b in SPANS for n in range(a*RATE,b*RATE))

def track():
    graph=['[1:a:0]asplit=2[a0][a1]']
    for i,(a,b) in enumerate(SPANS):
        graph.append(f'[a{i}]atrim=start_sample={a*44100}:end_sample={b*44100},asetpts=PTS-STARTPTS,'
                     f'afade=t=in:ss=0:ns=220,afade=t=out:ss={(b-a)*44100-220}:ns=220[p{i}]')
    graph.append('[p0][p1]concat=n=2:v=0:a=1[music]')
    return ['-i',str(AUDIO),'-filter_complex',';'.join(graph),'-map','0:v:0','-map','[music]']


def verify(path,probe,pcm,sync,decode):
    import subprocess as sp
    from v32.delivery import check_clock
    meta=probe(path); v,a=(next(s for s in meta['streams'] if s['codec_type']==k) for k in ('video','audio'))
    assert (v['width'],v['height'],v['avg_frame_rate'],v['codec_name'])==(1920,1080,'60/1','h264')
    assert a['codec_name']=='aac' and a['channels']==2 and a['sample_rate']=='44100'
    assert all(float(s['duration'])==24 and float(s['start_time'])==0 for s in (v,a))
    count=check_clock(path,v,len(CLOCK),RATE)
    sr=8000; song,clip=pcm(AUDIO,sr),pcm(path,sr); offset=0; probes=[]
    for start,end in SPANS:
        n=(end-start)*sr
        for t in (.5,(end-start)/2,end-start-1.5):
            lag,corr=sync(song[start*sr:end*sr],clip[offset:offset+n],t,sr)
            assert abs(lag)<2 and corr>.95, (start,t,lag,corr)
            probes.append((start+t,lag,corr))
        offset+=n
    if decode:
        sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
    return dict(frames=count,source_seconds_lag_ms_correlation=probes,full_decode=decode)
