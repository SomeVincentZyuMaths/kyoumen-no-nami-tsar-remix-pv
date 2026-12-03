"""Verify the delivered reel, including its splice and the actual encoded spectrum."""
import subprocess as sp

import numpy as np
from PIL import Image

from shared.score import AUDIO, FPS, ROOT, shot_at
from v32.checks import Paper
from v32.delivery import check_clock, decoded
from v32.scene import picture
from .previews import CLOCK, NAME, SPANS
from .spectrum import dynamics


def nearer(actual, on, off, threshold, minimum):
    mask = np.abs(on.astype('i2') - off).max(2) > threshold
    assert mask.sum() >= minimum, ('spectrum unreadable', on.shape, mask.sum())
    a = actual[mask].astype('f4')
    e_on = np.abs(a - on[mask]).mean()
    e_off = np.abs(a - off[mask]).mean()
    assert e_on + 1 < .65 * e_off, ('encoded sample matches the bare disc', e_on, e_off)
    return int(mask.sum())


PROOF_TIMES = (144., 146., 105.70, 107.633, 107.800, 108.367, 115.233, 120.700, 122.067)


def image_probes(path,*,edition='v3.3',paper_type=Paper,profile=dynamics,inside=1.1,outer_aa=1.1,
                 extra=None,times=PROOF_TIMES,encoded_index=CLOCK.index,film=None):
    from render import Film
    w, h = 1920, 1080
    if film is None:film=Film(w,h,edition)
    paper=paper_type()
    def plate():
        return np.frombuffer(film.scene_f.read(components=3, alignment=1), 'u1').reshape(h,w,3)[::-1]
    def phone(a):
        return np.asarray(Image.fromarray(a).resize((384,216), Image.Resampling.LANCZOS))

    report = {}
    for t0 in times:
        n = round(t0 * FPS); t = n / FPS
        actual = decoded(path, encoded_index(n))
        on = np.asarray(film.image(t)); with_ink = plate()
        depth = np.frombuffer(film.scene_f.read(attachment=-1, components=1, dtype='f4', alignment=1), '<f4').reshape(h,w)[::-1]
        film.show_spectrum = False
        try:
            off = np.asarray(film.image(t)); bare = plate()
        finally:
            film.show_spectrum = True

        # Test the visible strokes before bloom, on the real scene depth, not a guessed gem hull.
        y,x = np.nonzero(np.any(with_ink != bare, axis=2))
        assert len(x) and np.any(depth < .99999) and not np.any(depth[y,x] < .99999), (t, 'empty depth or spectrum on crystal')
        p = picture(t,film.sound.at(t),film.rhythm)
        x = (x+.5-960.)/540.; y = (540.-y-.5)/540.
        dx,dy = x-p.focus[0]*.65, y-(p.horizon+.61)
        radius = (np.hypot(dx,dy) - .495)*540.
        assert np.all(y > p.horizon) and radius.min() >= -inside and radius.max() <= profile(t)[0]+outer_aa, (t,'ink escaped sky rim')
        sx,sy = x*p.zoom, p.horizon+(y-p.horizon)*p.zoom
        for left,bottom,right,top in paper.printed(t,shot_at(t),film.sound.duration):
            assert not np.any((sx>=left)&(sx<=right)&(sy>=bottom)&(sy<=top)), (t,'spectrum in printed text')

        nearer(actual,on,off,16,250)
        visible = nearer(phone(actual),phone(on),phone(off),6,8)
        # Only count encoded pixels close to the enabled reference, in front of clean sky.
        ix=np.rint(sx*540.+959.5).astype(int); iy=np.rint(539.5-sy*540.).astype(int)
        visible_xy=(ix>=0)&(ix<w)&(iy>=0)&(iy<h);ix,iy=ix[visible_xy],iy[visible_xy]
        a=actual[iy,ix].astype('i2'); b=off[iy,ix].astype('i2'); c=on[iy,ix].astype('i2')
        hit=(np.abs(a-b).max(1)>15)&(np.abs(a-c).mean(1)+3 < np.abs(a-b).mean(1))
        radius=radius[visible_xy]*p.zoom;angle=np.degrees(np.arctan2(dy,np.abs(dx)))[visible_xy]
        def reach(mask):
            r=radius[mask & hit]
            return round(float(np.percentile(r,95)),1) if len(r)>20 else 0.
        report[n]={'source_s':round(t,3),'phone_pixels':visible,'upper_px':reach(angle>25),'lower_px':reach(angle<-10)}
        if extra is not None:extra(film,n,actual,on,off,depth,p,report[n])

    early,late = report[round(107.633*FPS)],report[round(107.8*FPS)]
    assert early['upper_px']-late['upper_px']>7 and late['lower_px']>late['upper_px']+6, 'Drop lost the handoff between bands'
    return list(report.values())


def verify_preview(probe, pcm, sync, decode=True,*,edition='v3.3',name=NAME,probes=image_probes):
    path = ROOT/'pv'/edition/'样片'/name
    v,a = probe(path)['streams']; count=len(CLOCK); seconds=count/FPS
    assert seconds==28 and (v['width'],v['height'],v['codec_name'],v['pix_fmt'],v['color_space'],v['avg_frame_rate'],int(v['nb_frames']))==(1920,1080,'h264','yuv420p','bt709','30/1',840)
    assert (a['codec_name'],a['channels'],a['sample_rate'])==('aac',2,'44100')
    assert all(abs(float(s['start_time']))<.001 and abs(float(s['duration'])-seconds)<.001 for s in (v,a))
    check_clock(path,v,count)
    sr=12000; step=sr//FPS; source=pcm(AUDIO,sr); sound=pcm(path,sr)
    ref=np.concatenate([source[s.start*step:s.stop*step] for s in SPANS])
    # 6.5 s deliberately crosses the 7.0 s splice; one second of waveform in each probe.
    align={t:sync(ref,sound,t,sr) for t in (1.,4.,6.5,7.4,10.6,18.2,23.7,26.)}
    assert all(abs(lag)<1.5 and corr>.97 for lag,corr in align.values()), ('edit/audio slip', align)
    if decode:
        sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
    return {'file':name,'seconds':seconds,'frames':count,'full_decode':decode,
            'audio_lag_ms_and_correlation':align,'encoded_spectrum':probes(path)}
