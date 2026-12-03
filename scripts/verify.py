# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0,<3", "moderngl>=5.12,<6", "Pillow>=11,<14"]
# ///
"""Verify the delivered film, including waveform alignment against the source MP3."""
from __future__ import annotations
import argparse, hashlib, json, math, subprocess as sp
from pathlib import Path
import numpy as np
from shared.score import ROOT,AUDIO,TITLE,FPS
from v1.cues import cues

def probe(p):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(p)],encoding='utf-8'))

def pcm(path,rate):
    b=sp.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-map','0:a:0','-vn','-ac','1','-ar',str(rate),'-f','f32le','pipe:1'])
    return np.frombuffer(b,dtype='<f4')

def sync(src,dst,t,sr):
    n=sr; margin=round(sr*.120);i=round(t*sr)
    x=src[i:i+n].astype('f8');x-=x.mean();y=dst[i-margin:i+n+margin].astype('f8')
    sums=np.r_[0.,np.cumsum(y)];squares=np.r_[0.,np.cumsum(y*y)]
    var=squares[n:]-squares[:-n]-(sums[n:]-sums[:-n])**2/n
    r=np.correlate(y,x,'valid')/np.sqrt(np.maximum(var*np.dot(x,x),1.e-20));j=int(np.argmax(r))
    return round((j-margin)*1000/sr,3),round(float(r[j]),5)

def frame(path,t,w=192,h=108):
    raw=sp.check_output(['ffmpeg','-nostdin','-v','error','-ss',str(t),'-i',str(path),'-map','0:v:0','-frames:v','1',
                         '-vf',f'scale={w}:{h}:flags=lanczos','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    return np.frombuffer(raw,'u1').reshape((h,w,3)).astype('f4')

def check(p,decode,edition,compare_previews=False):
    source=probe(AUDIO);movie=probe(p);s=source['streams'][0]; v=next(x for x in movie['streams'] if x['codec_type']=='video');a=next(x for x in movie['streams'] if x['codec_type']=='audio')
    length=float(source['format']['duration']);count=math.ceil(length*FPS);details={}
    with AUDIO.open('rb') as f:md5=hashlib.file_digest(f,'md5').hexdigest()
    assert md5==json.loads((ROOT/'music'/'518090801.info.json').read_text(encoding='utf8'))['md5'],'Source MD5 mismatch'
    if edition=='v1':
        cs=cues();assert len(cs)==35 and all(c.zh and c.ja and c.start<c.end for c in cs) and all(i.end<=j.start+1e-5 for i,j in zip(cs,cs[1:])), 'Lyric timeline mismatch'
        details['bilingual_cues']=len(cs)
    else:
        checks=edition_checks(edition)
        assert md5=='da49c23a864e15e28eac648250f2f698' and count==8067,'Wrong TSAR recording'
        details.update(checks.karaoke());details.update(checks.geometry(count));details[edition+('_encoded_evidence' if edition in ('v3.2','v3.3b') else '_frame_errors_8bit')]=checks.edition_frames(p,frame)
    assert (v['width'],v['height'],v['codec_name'],v['pix_fmt'],v['color_space'])==(1920,1080,'h264','yuv420p','bt709'), 'Unexpected picture format'
    assert v['avg_frame_rate']==f'{FPS}/1' and int(v['nb_frames'])==count, 'Incorrect frame clock/count'
    assert a['codec_name']=='aac' and a['channels']==s['channels']==2,'Unexpected soundtrack'
    assert abs(float(v['duration'])-float(a['duration']))<=1.0/FPS and abs(float(a['duration'])-length)<=.05,'A/V duration mismatch'
    sr=8000;src,dst=pcm(AUDIO,sr),pcm(p,sr);points=[14.0,72.7,103.1,158.25,218.4,255.4]
    if edition in ('v3.1','v3.2','v3.3b'):
        assert a['sample_rate']==s['sample_rate']=='44100' and all(abs(float(x['start_time']))<.001 for x in (v,a)),'Wrong rate or timeline origin'
        points=sorted([*points,.6,6.2,18.,90.31,99.6,237.23,248.6,266.]);details.update(checks.continuous_audio(src,dst,sr))
        if edition in ('v3.2','v3.3b'):
            points=sorted([*points,106.9,110.733,120.7,122.067,124.491,253.7]);details['exact_video_pts']=checks.check_clock(p,v,count)
        if compare_previews:details['approved_preview_matches']=checks.compare_previews(p)
    syncs={t:sync(src,dst,t,sr) for t in points}
    assert all(abs(shift)<=25 and corr>=.94 for shift,corr in syncs.values()),f'Audio sync failure: {syncs}'
    change={}
    for t in (16.,93.,113.,184.,242.):
        im=frame(p,t); delta=np.abs(im-frame(p,t+1.25));change[t]=round(float(delta.mean()),2)
        assert im.std()>13 and delta.mean()>1.2,f'Blank/frozen shot near {t}s'
    if decode:
        sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(p),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
    print(json.dumps({'film':p.name,'edition':edition,'video_frames':count,'picture_s':float(v['duration']),'sound_s':float(a['duration']),
        'bytes':p.stat().st_size,**details,'source_md5':md5,'sync_time_s_to_lag_ms_and_correlation':syncs,
        'sampled_motion_mean_abs_pixel_difference':change,'full_decode':decode},ensure_ascii=False,indent=2))

def edition_checks(edition):
    if edition=='v3.3b':from v33b import feature as checks
    elif edition=='v3.2':from v32 import delivery as checks
    elif edition=='v3.1':from v31 import feature as checks
    elif edition=='v3':from v3 import checks
    elif edition=='v2':from v2 import checks
    else:raise ValueError(edition)
    return checks

if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__);arg.add_argument('--file',type=Path)
    arg.add_argument('--edition',choices=('v1','v2','v3','v3.1','v3.2','v3.3','v3.3b','v3.4'),default='v1');arg.add_argument('--design-only',action='store_true',help='check poses and typesetting without encoded media')
    targets=arg.add_mutually_exclusive_group();targets.add_argument('--previews',action='store_true',help='check this edition’s proof reels instead of the feature')
    targets.add_argument('--compare-previews',action='store_true',help='also match the master against the edition’s proofs, frame for frame')
    arg.add_argument('--proof-sheet',type=Path,help='V3.1: optional contact sheet from the decoded proof MP4s')
    arg.add_argument('--quick',action='store_true',help='skip full video decode; still verify sync and five sampled shots')
    arg.add_argument('--fps',type=int,choices=(30,60),default=FPS)
    args=arg.parse_args()
    if args.edition=='v3.4':
        from v34 import MASTER, preview
        if args.fps!=60 or args.design_only or args.proof_sheet:
            arg.error('V3.4 requires --fps 60; add --previews or --compare-previews as needed')
        proof=MASTER.parent/'样片'/preview.NAME
        if args.previews:report=preview.verify(args.file or proof,probe,pcm,sync,not args.quick)
        else:
            from v33b.hfr import verify
            report=verify(args.file or MASTER,probe,pcm,not args.quick,args.edition)
            if args.compare_previews:
                from v33b.feature import compare_previews
                spans=[range(a*preview.RATE,b*preview.RATE) for a,b in preview.SPANS]
                report['approved_spans']=compare_previews(args.file or MASTER,proof=proof,spans=spans,fps=preview.RATE)
        print(json.dumps(report,ensure_ascii=False,indent=2));raise SystemExit(0)
    if args.fps==60:
        if args.edition!='v3.3b' or args.previews or args.compare_previews or args.design_only or args.proof_sheet:
            arg.error('--fps 60 checks the complete V3.3b 1080p60 feature')
        from v33b.hfr import verify
        path=args.file or ROOT/'pv'/'v3.3b'/(TITLE+' - 1080p60.mp4')
        print(json.dumps(verify(path,probe,pcm,not args.quick),ensure_ascii=False,indent=2));raise SystemExit(0)
    if args.edition=='v3.3' or (args.edition=='v3.3b' and args.previews):
        if not args.previews or args.design_only or args.file or args.proof_sheet:arg.error('the sky proof uses its fixed sample file: use --previews alone')
        if args.edition=='v3.3b':from v33b.checks import verify as verify_preview
        else:from v33.checks import verify_preview
        print(json.dumps(verify_preview(probe,pcm,sync,not args.quick),indent=2,ensure_ascii=False));raise SystemExit(0)
    if (args.compare_previews or args.previews) and args.edition not in ('v3.1','v3.2','v3.3b'):arg.error('no proof suite for this feature edition')
    if args.proof_sheet and args.edition!='v3.1':arg.error('--proof-sheet is specific to the V3.1 comparison suite')
    if args.design_only and (args.proof_sheet or args.compare_previews):arg.error('comparison with encoded media is incompatible with --design-only')
    if args.proof_sheet and args.compare_previews:arg.error('--proof-sheet is for the four reels, not the feature')
    if args.previews or args.proof_sheet:
        if args.file:arg.error('the preview suite uses fixed files, not --file')
        if args.edition=='v3.2':
            checks=edition_checks(args.edition)
            report={**checks.geometry(8067),**checks.karaoke()} if args.design_only else checks.verify_reels(probe,pcm,sync,not args.quick)
        else:
            from v31.checks import geometry
            from v31.delivery import verify_reels
            report=geometry()
            if not args.design_only:report.update(verify_reels(probe,pcm,sync,not args.quick,args.proof_sheet))
        print(json.dumps(report,indent=2,ensure_ascii=False))
    elif args.design_only:
        if args.edition=='v1':arg.error('--design-only needs v2 or later')
        checks=edition_checks(args.edition);print(json.dumps({**checks.geometry(8067),**checks.karaoke()},indent=2))
    else:
        folder=ROOT/'pv'/args.edition
        check(args.file or folder/(TITLE+'.mp4'),not args.quick,args.edition,args.compare_previews)
