"""Check the *encoded* reels: source-time matches, actual ink and motion at the two drops."""
import hashlib
import subprocess as sp
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shared.score import AUDIO, FPS, ROOT
from shared.type_atlas import FONTS, FILES as FONT_FILES
from v2.checks import require
from .edit import BREAK, CUTS, FAN, FILES, INTRO, IRIS, LANDING, REEL

SIZE=(640,360)

def grab(path,indices):
    ns=sorted(set(indices));select='+'.join(f'eq(n,{n})' for n in ns);w,h=SIZE
    raw=sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v:0',
        '-vf',f"select='{select}',scale={w}:{h}:flags=lanczos",'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    require(len(raw)==len(ns)*w*h*3,(path.name,'missing decoded samples'))
    return dict(zip(ns,np.frombuffer(raw,np.uint8).reshape(-1,h,w,3)))

def closer(actual,on,off,label):
    mask=np.abs(on-off).max(axis=2)>23
    require(mask.sum()>15,(label,'unmeasurable visual change'))
    a,b=(float(np.abs(actual-i)[mask].mean()) for i in (on,off))
    require(a<b*.85,(label,'H.264 matches wrong version',a,b))

def pictures(path,film,key,tiles):
    opening=key=='intro';film.style='relay' if opening else key
    clock=INTRO if opening else REEL
    if opening:
        grid=[c.frame for c in CUTS]+[LANDING,371]
        ns=set(grid+[c.frame-1 for c in CUTS[1:]]+[12,185,256,345,370,376,450,539]);ink={371,376};alts={}
    else:
        index={n:i for i,n in enumerate(clock) if n is not None}
        checks=[round(b.time*FPS) for group in film.rhythm.accents.values() for b in group]
        grid=[index[checks[j]+d] for j in (1,4) for d in (2,6)]
        ns=set(grid+[index[n+d] for n in checks for d in (0,2,7)]+[0,len(FAN)-1,len(FAN),len(FAN)+BREAK-1,len(FAN)+BREAK,len(clock)-1])
        ink={index[round(t*FPS)] for t in (89.4,237.10)};ns.update(ink)
        alts={i:('accent' if key=='relay' else 'relay') for i in grid[::2]}
        if key=='relay':alts.update({i:'unison' for i in grid[1::2]})
    decoded=grab(path,ns)
    def ref(t):return np.asarray(film.image(t).resize(SIZE,Image.Resampling.LANCZOS),'f4')
    errors=[]
    for i,p in decoded.items():
        actual=p.astype('f4');n=clock[i]
        if n is None:
            require(float(actual.std(axis=(0,1)).max())<1.2 and actual.max()<40,(key,i,'separator is not quiet navy'));continue
        t=n/FPS;on=ref(t);err=float(np.abs(on-actual).mean());errors.append(err)
        require(err<5.5,(key,i,t,'decoded frame/clock mismatch',err))
        if i in ink:
            require(film.letters.timeline.at(t)[1] is not None,(key,t,'sample has no sung syllable'))
            film.letters.show_highlight=False
            try:closer(actual,on,ref(t),(key,t,'sung ink'))
            finally:film.letters.show_highlight=True
        if i in alts:
            style=film.style;film.style=alts[i]
            try:closer(actual,on,ref(t),(key,t,'physical / lens accent'))
            finally:film.style=style
    if tiles is not None:
        for i in grid:
            im=Image.fromarray(decoded[i]).resize((320,180),Image.Resampling.LANCZOS)
            tiles.append((f'{key.upper()}   edit {i/FPS:05.2f}s  /  src {clock[i]/FPS:06.2f}s',im))
    return dict(decoded_picture_samples=len(decoded),worst_mean_abs_pixel_error=round(max(errors),2),sung_ink_proofs=len(ink),motion_counterexamples=len(alts))

def make_sheet(tiles,path):
    sheet=Image.new('RGB',(1320,((len(tiles)+3)//4)*213+10),'#101d25');d=ImageDraw.Draw(sheet);font=ImageFont.truetype(str(FONTS/FONT_FILES['mono']),12)
    for i,(label,im) in enumerate(tiles):
        x,y=10+330*(i%4),10+213*(i//4);sheet.paste(im,(x,y));d.text((x,y+185),label,font=font,fill='#c7dad7')
    sheet.save(path)

def verify_reels(probe,pcm,sync,decode=True,sheet=None):
    from render import Film
    sr=12000
    with AUDIO.open('rb') as stream:require(hashlib.file_digest(stream,'md5').hexdigest()=='da49c23a864e15e28eac648250f2f698','wrong mix')
    src=pcm(AUDIO,sr);sp_frame=sr//FPS
    def extract(clock):return src[clock.start*sp_frame:clock.stop*sp_frame]
    stitched=np.concatenate((extract(FAN),np.zeros(BREAK*sp_frame),extract(IRIS)));hashes=set();report={}
    film=Film(1920,1080,'v3.1');tiles=[] if sheet else None
    for key,name in FILES.items():
        path=ROOT/'pv'/'v3.1'/'样片'/name;streams=probe(path)['streams'];v,a=streams;opening=key=='intro'
        count=len(INTRO if opening else REEL);dur=count/FPS
        require((v['width'],v['height'],v['avg_frame_rate'],v['pix_fmt'],v['color_space'],v['codec_name'],int(v['nb_frames']))==
                (1920,1080,'30/1','yuv420p','bt709','h264',count),(name,'picture encoding or frame count'))
        require((a['codec_name'],a['channels'],a['sample_rate'])==('aac',2,'44100'),(name,'sound format'))
        require(all(abs(float(s['duration'])-dur)<.001 and abs(float(s['start_time']))<.001 for s in streams),(name,'track length or origin'))
        dst=pcm(path,sr);reference=extract(INTRO) if opening else stitched
        points=(.6,6.2,12.1,16.6) if opening else (.6,5.2,10.5,12.6,17.,23.5)
        alignment={str(t):sync(reference,dst,t,sr) for t in points}
        require(all(abs(lag)<=1.5 and corr>=.97 for lag,corr in alignment.values()),(name,'source waveform mismatch',alignment))
        if not opening:
            gap=dst[len(FAN)*sp_frame+sr//30:(len(FAN)+BREAK)*sp_frame-sr//30]
            require(np.abs(gap).max()<.0003,(name,'gap not silent'))
            hashes.add(sp.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-map','0:a:0','-c:a','copy',
                        '-f','hash','-hash','sha256','-'],text=True).strip())
        views=pictures(path,film,key,tiles)
        if decode:sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
        report[name]=dict(frames=count,seconds=dur,sync_lag_ms_and_correlation=alignment,full_decode=decode,**views)
    require(len(hashes)==1,'A/B/C sound payloads differ')
    if sheet:make_sheet(tiles,sheet)
    return dict(reels=report,identical_ABC_audio=hashes.pop())
