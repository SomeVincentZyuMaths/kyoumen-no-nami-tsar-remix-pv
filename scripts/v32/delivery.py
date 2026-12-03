"""Measure the H.264, not just the poses: visible mineral outside the no-beat silhouette,
and the tip/tail handoff in a Japanese baseline strip of the actual encoded picture."""
import json
import re
import subprocess as sp
from fractions import Fraction

import numpy as np
from PIL import Image, ImageDraw

from shared.score import AUDIO, FPS, ROOT, shot_at
from v2.checks import require
from v31.delivery import closer
from v31.feature import continuous_audio
from .checks import AXES, BUILD, DROP, LAST, SIX, geometry, karaoke
from .lettering import stroke_at
from .previews import CROP_H, CROP_W, CROP_Y, REELS, track, window
from .scene import picture

SIZE=(1920,1080)

def check_clock(path,stream,count,fps=FPS):
    ticks=Fraction(1,fps)/Fraction(stream['time_base']);require(ticks.denominator==1,'non-integral edit clock')
    packets=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_packets','-show_entries','packet=pts,duration','-of','json',str(path)]))['packets']
    require(sorted(int(p['pts']) for p in packets)==list(range(0,count*int(ticks),int(ticks))) and all(int(p['duration'])==ticks for p in packets),'gapped, duplicated or retimed picture')
    return count

def decoded(path,n,fps=FPS):
    raw=sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-ss',f'{max(0,(n-.12)/fps):.8f}',
                         '-i',str(path),'-map','0:v:0','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    return np.frombuffer(raw,'u1').reshape(1080,1920,3)

def view(film,n,key=None):
    im=film.image(n/FPS)
    if key=='pen':
        x=window(n);im=im.crop((x,CROP_Y,x+CROP_W,CROP_Y+CROP_H)).resize(SIZE,Image.Resampling.LANCZOS)
    return np.asarray(im)

def hull2(points):
    pts=sorted(set(map(tuple,points)))
    def half(seq):
        out=[]
        for p in seq:
            while len(out)>1:
                a,b=out[-2:]
                if (b[0]-a[0])*(p[1]-a[1])>(b[1]-a[1])*(p[0]-a[0]):break
                out.pop()
            out.append(p)
        return out
    return half(pts)[:-1]+half(reversed(pts))[:-1]

def screen(pic,idx):
    return pic.screen(pic.stones[idx].verts())*np.array((540.,-540.))+(960.,540.)

def visible_edge(actual,on,off,pic,base,idx=0):
    poly=hull2(screen(pic,idx));outline=Image.new('L',SIZE);inside=Image.new('L',SIZE)
    ImageDraw.Draw(outline).line(poly+poly[:1],fill=1,width=12);ImageDraw.Draw(inside).polygon(poly,fill=1)
    y,x=np.nonzero((np.asarray(outline)[::2,::2]&np.asarray(inside)[::2,::2]));y*=2;x*=2
    # Distance beyond ANY supporting plane is a lower bound on distance from the old solid.
    xy=np.column_stack((x+.5,y+.5));d=(xy@AXES-(screen(base,idx)@AXES).max(0)).max(1)
    a,p,q=(im[y,x].astype('f4') for im in (actual,on,off));err=lambda b:np.abs(a-b).mean(1)
    matched=(d>1)&(np.abs(p-q).max(1)>20)&(err(p)+4<err(q))&(err(p)<19)
    # At least 24 independently sampled pixels of the new crystal skin, never a one-pixel outlier.
    ds=d[matched];return round(float(np.partition(ds,-24)[-24]),2) if len(ds)>=24 else 0.

def motion_frames(film,path,offset):
    def one(source):
        n=round(source*FPS)+1;t=n/FPS;actual=decoded(path,n-offset);on=view(film,n)
        require(float(np.abs(actual.astype('i2')-on).mean())<5.,(n,'wrong source frame'))
        film.show_beats=False
        try:off=view(film,n)
        finally:film.show_beats=True
        audio=film.sound.at(t);p=picture(t,audio,film.rhythm);base=picture(t,audio,film.rhythm,False)
        require(p.zoom==base.zoom==1.,(t,'camera is not locked'))
        return visible_edge(actual,on,off,p,base)
    warm=[one(t) for t in BUILD];groups={k:[one(t) for t in times] for k,times in DROP.items()}
    hot=sum(groups.values(),[])
    require(min(hot)>=16 and np.median(hot)>1.5*np.median(warm),('encoded drop not stronger than build',warm,groups))
    return dict(build_px=warm,drop_px=groups,phone_30fps=phone_motion(film,path,offset))

def phone_motion(film,path,offset):
    """Compare consecutive decoded frames at phone width; the same camera stays fixed in both takes."""
    w,h=384,216;out={}
    for k,beat in [('tunnel',108.333),('cutaway',115.200),('bloom_wide',120.667)]:
        first=round(beat*FPS)-2;count=11
        raw=sp.check_output(['ffmpeg','-nostdin','-v','error','-ss',f'{(first-offset-.12)/FPS:.8f}','-i',str(path),'-map','0:v:0','-frames:v',str(count),'-vf',f'scale={w}:{h}:flags=lanczos','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
        seq=np.frombuffer(raw,'u1').reshape(count,h,w,3).astype('f4');curves=[];errors=[]
        for i,actual in enumerate(seq):
            t=(first+i)/FPS
            def ref():return np.asarray(film.image(t).resize((w,h),Image.Resampling.LANCZOS),'f4')
            on=ref();film.show_beats=False
            try:off=ref()
            finally:film.show_beats=True
            diff=np.abs(on-off).max(2);curves.append(int((diff>22).sum()));errors.append(float(np.abs(actual-on).mean()))
            if i in (3,4):closer(actual,on,off,(k,t,'phone-size physical attack missing'))
        require(max(errors)<4.5 and max(curves[3:5])>1.8*min(curves[6:10]),(k,'missing attack/release at native cadence',curves,errors))
        out[k]=dict(frames=count,peak_changed_pixels=max(curves[3:5]),recovery_changed_pixels=min(curves[6:10]))
    return out

def rect(n,key,box):
    x,y,X,Y=box
    if key=='pen':
        left=window(n);z=1920/CROP_W;x,X=(x-left)*z,(X-left)*z;y,Y=(y-CROP_Y)*z,(Y-CROP_Y)*z
    return np.s_[max(0,round(y)):min(1080,round(Y)),max(0,round(x)):min(1920,round(X))]

def ink_samples(film,path,key,offset):
    letters=film.letters
    timed=[212.70,218.00,219.28,220.033,220.10,221.3667,223.75]
    ns=set(SIX)|{round(t*FPS) for t in timed};centers={};sampled=0;track_checks=0
    if key is None:ns.update(round(t*FPS) for t in (14.16,17.55,55.23,55.34,126.64,168.80))
    for n in sorted(ns):
        t=n/FPS;actual=decoded(path,n-offset);on=view(film,n,key);row,j=letters.timeline.at(t)
        require(row is not None,(n,'unexpected lyric probe'));num=row['id'];bases,_,_,rails=letters.setting(num)
        x,y=letters.lyric_origin(shot_at(t),rails);width=letters.lyric_width+letters.wrapped_slack
        require(np.abs(actual.astype('i2')-on).mean()<5.,(n,'wrong lyric frame/crop'))
        letters.show_underline=False
        try:off=view(film,n,key)
        finally:letters.show_underline=True
        m=stroke_at(letters.runs(num),round(t*1000));delta=np.abs(on.astype('i2')-off).max(2)
        if m is None:
            require(not delta.any(),(n,'line during a rest/row release'))
            # The entire subtitle area must match the plate without ANY underline.
            region=rect(n,key,(x,y,x+width+8,y+letters.lyric_sheet[1]));e=np.abs(actual[region].astype('i2')-off[region]);require(e.mean()<4.,(n,'stray ink in rest'))
            continue
        l,r,line,gain=m;band=rect(n,key,(x-2,y+line-8,x+width+8,y+line+8))
        if np.count_nonzero(delta>5)>15:
            require(np.count_nonzero(delta>5)==np.count_nonzero(delta[band]>5),(n,'ink outside Japanese baseline'))
            sampled+=1
        if n in SIX:
            a=actual[band].astype('f4');b=off[band].astype('f4');v=on[band].astype('f4')
            closer(a,v,b,(n,'Japanese stroke absent from bitstream'))
            # Do NOT window the x axis to the predicted syllable. Measure the encoded mark
            # across the full Japanese baseline after subtracting the ink-free picture.
            mass=np.maximum(0,np.abs(a-b).max(2)-31).sum(0);require(mass.sum()>350,(n,'no encoded pen'))
            z=1920/CROP_W if key=='pen' else 1.;centers[n]=float(np.dot(np.arange(len(mass)),mass)/mass.sum()/z)
        if rails==1 and j is not None and gain>.20:
            letters.show_highlight=False
            try:bare=view(film,n,key)
            finally:letters.show_highlight=True
            for mask in bases:  # Separate Japanese, romaji and Chinese; the no-pen reference still has all three inks.
                (_,w,h),bx,by=mask;b=rect(n,key,(x+bx,y+by,x+bx+w,y+by+h))
                closer(actual[b].astype('f4'),off[b].astype('f4'),bare[b].astype('f4'),(n,'one karaoke track lost its colour'))
            track_checks+=1
    xs=[centers[n] for n in SIX];dx=np.diff(xs)
    require(xs[-1]-xs[0]>35 and dx.min()>-3 and dx.max()<35 and sampled>=6 and track_checks>0,('encoded pen handoff',xs,sampled,track_checks))
    return dict(japanese_baseline_probes=sampled,trilingual_colour_probes=track_checks,six_frame_centres_source_px=[round(x,1) for x in xs])

def verify_reels(probe,pcm,sync,decode=True):
    from render import Film
    film=Film(*SIZE,'v3.2');dst=ROOT/'pv'/'v3.2'/'样片';sr=12000;source=pcm(AUDIO,sr);out={}
    for key,(name,span) in REELS.items():
        path=dst/name;v,a=probe(path)['streams'];length=len(span)/FPS
        require((v['width'],v['height'],v['avg_frame_rate'],v['codec_name'],v['pix_fmt'],v['color_space'],int(v['nb_frames']))==(*SIZE,'30/1','h264','yuv420p','bt709',len(span)),'wrong preview video')
        require((a['codec_name'],a['channels'],a['sample_rate'])==('aac',2,'44100') and all(abs(float(s['start_time']))<.001 and abs(float(s['duration'])-length)<.001 for s in (v,a)),'wrong proof audio clock')
        check_clock(path,v,len(span))
        reference=source[span.start*(sr//FPS):span.stop*(sr//FPS)];sound=pcm(path,sr)
        align=[sync(reference,sound,t,sr) for t in (1.,length/2,length-2.)];require(all(abs(lag)<1.5 and corr>.97 for lag,corr in align),(name,align))
        details=motion_frames(film,path,span.start) if key=='drop' else ink_samples(film,path,key,span.start)
        if decode:sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
        out[key]=dict(frames=len(span),seconds=length,audio_lag_ms_and_correlation=align,full_decode=decode,**details)
    return out

def edition_frames(path,read_frame):
    from render import Film
    film=Film(*SIZE,'v3.2');result=motion_frames(film,path,0);result.update(ink_samples(film,path,None,0))
    # Independently probe physical motion after the last ring cuts to the tide, and the wet single-stone coda.
    for t in (*LAST,172.5,265.):
        if t not in LAST:
            t=max((b for b in film.rhythm.beats if t-.45<b.time<t+.45),key=lambda b:b.salience).time
        n=round(t*FPS)+1;target=(640,360);actual=read_frame(path,(n-.12)/FPS,*target)
        def thumb():return np.asarray(film.image(n/FPS).resize(target,Image.Resampling.LANCZOS),'f4')
        on=thumb();film.show_beats=False
        try:closer(actual,on,thumb(),(n,'encoded quiet/late shot lost the physical beat'))
        finally:film.show_beats=True
    return result

def compare_previews(master):
    folder=ROOT/'pv'/'v3.2'/'样片';report={}
    for key,(name,span) in REELS.items():
        crop=track(key)[-1]+',' if key=='pen' else ''
        down='scale=640:360:flags=lanczos,format=yuv420p'
        graph=f'[0:v]trim=start_frame={span.start}:end_frame={span.stop},setpts=PTS-STARTPTS,{crop}{down}[master];[1:v]{down}[proof];[master][proof]ssim=stats_file=-:shortest=1[out]'
        text=sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(master),'-i',str(folder/name),'-filter_complex',graph,'-map','[out]','-an','-f','null','-'],text=True)
        ss=[float(s) for s in re.findall(r'\bAll:([\d.]+)',text)]
        require(len(ss)==len(span) and min(ss)>.97 and np.mean(ss)>.99,(key,'feature/proof mismatch',len(ss),min(ss,default=0)))
        report[key]=dict(frames=len(ss),min_ssim=round(min(ss),5),mean_ssim=round(float(np.mean(ss)),5))
    return report
