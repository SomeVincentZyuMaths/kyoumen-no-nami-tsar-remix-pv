"""Verify the continuous V3.3b master, including shots that never appeared in the proof."""
import re
import subprocess as sp

import numpy as np

from shared.score import FPS, ROOT, shot_at
from v31.edit import CUTS, LANDING, cut_at
from v31.feature import continuous_audio
from v32 import checks as physical
from v32.delivery import check_clock, decoded, ink_samples, motion_frames
from v33 import checks as sky
from v33.previews import SPANS
from .checks import ProofPaper, evidence, glyph_metrics
from .wave import NAME, dynamics


def geometry(frames):
    # Test actual foreground poses and water reflections against the larger type.
    return physical.geometry(frames, paper_type=ProofPaper)


def karaoke():
    result = physical.karaoke(paper_type=ProofPaper)
    p = ProofPaper()
    rows = glyph_metrics(p, physical.Paper(), [r['id'] for r in p.timeline.rows])['ink_heights_old_new_px']
    result['enlarged_lyric_lines'] = len(rows)
    result['ink_height_gain_percent_range'] = {}
    for name in ('ja', 'romaji', 'zh'):
        gains = [100 * (v[name][1] / v[name][0] - 1) for v in rows.values()]
        result['ink_height_gain_percent_range'][name] = [round(min(gains),1), round(max(gains),1)]
    return result


def sung_lines(film, path):
    """Probe each track *inside its glyphs*, independent of the Japanese underline."""
    p = ProofPaper()
    covered = 0
    for row in p.timeline.rows:
        unit = max(row['units'], key=lambda u:u['end']-u['start'])
        n = round((unit['start']+unit['end']) * FPS / 2000)
        t = n / FPS
        actual = decoded(path, n)
        on = np.asarray(film.image(t))
        film.letters.show_highlight = False
        try:
            off = np.asarray(film.image(t))
        finally:
            film.letters.show_highlight = True
        masks, _, _, rails = p.setting(row['id'])
        x,y = p.lyric_origin(shot_at(t), rails)
        for ((alpha,w,h),dx,dy) in masks:
            # A two-line mask also contains blank space occupied by the other language. Exclude it.
            box = np.s_[y+dy:y+dy+h, x+dx:x+dx+w]
            ink = np.asarray(alpha) > 80
            a,b,c = (im[box][ink][:,None,:] for im in (actual,on,off))
            sky.nearer(a,b,c,12,8)
            covered += 1
    assert covered==3*35
    return covered


def edition_frames(path, _read_frame):
    from render import Film
    film = Film(1920,1080,'v3.3b')
    ends = [c.frame for c in CUTS[1:]] + [LANDING]
    opening = [(c.frame+end-1)//2 / FPS for c,end in zip(CUTS,ends,strict=True)]
    other = (7.4,17.5,57.1,94.5,173.,184.,198.5,207.2,221.,231.5,241.1,243.8,250.7,253.733,265.)
    times = sorted((*opening,*sky.PROOF_TIMES,*other))
    def check_band_clock(f,n,actual,on,off,depth,p,report):
        sent = np.frombuffer(f.disc[0]['bands'].read(),dtype='f4')
        assert np.array_equal(sent, f.sound.sky_bands[n]), (n,'spectrum used the borrowed pose time')
        evidence(f,n,actual,on,off,depth,p,report)
    probes = sky.image_probes(path,edition='v3.3b',paper_type=ProofPaper,profile=dynamics,inside=7.2,
                              outer_aa=2.6,extra=check_band_clock,times=times,encoded_index=int,film=film)
    assert {cut_at(q['source_s']) for q in probes if q['source_s']<LANDING/FPS} == set(range(len(CUTS)))
    late = [max(q['upper_px'],q['lower_px']) for q in probes if 237.7<=q['source_s']<254.2]
    assert max(late)>45, ('final instrumental never opens its sky wings',late)
    return {'spectrum_probes':probes, 'physical_beats':motion_frames(film,path,0),
            'karaoke':ink_samples(film,path,None,0), 'encoded_sung_track_probes':sung_lines(film,path)}


def compare_previews(master,*,proof=None,spans=SPANS,fps=FPS):
    """SSIM on every native 1080p frame in the two approved spans, in the proof's order."""
    if proof is None:proof = ROOT/'pv'/'v3.3b'/'样片'/NAME
    result = []
    offset = 0
    for span in spans:
        count = len(span)
        graph = (f'[0:v]trim=end_frame={count},setpts=PTS-STARTPTS[m];'
                 f'[1:v]trim=end_frame={count},setpts=PTS-STARTPTS[p];'
                 '[m][p]ssim=stats_file=-:shortest=1[out]')
        output = sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-ss',str(span.start/fps),
                                  '-i',str(master),'-ss',str(offset/fps),'-i',str(proof),'-filter_complex',graph,
                                  '-map','[out]','-an','-f','null','-'],text=True)
        ss = [float(s) for s in re.findall(r'\bAll:([\d.]+)',output)]
        assert len(ss)==count and min(ss)>.97 and np.mean(ss)>.99, (span,'approved image changed',len(ss),min(ss,default=0))
        result.append(dict(master_start_s=span.start/fps, proof_start_s=offset/fps, frames=count,
                           min_ssim=round(min(ss),6), mean_ssim=round(float(np.mean(ss)),6)))
        offset += count
    return result
