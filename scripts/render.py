# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0,<3", "moderngl>=5.12,<6", "Pillow>=11,<14"]
# ///
"""Offline renderer. The reference movie is deliberately not an input."""
from __future__ import annotations
import argparse, math, os, shutil, subprocess as sp, tempfile, time
from collections import deque
from pathlib import Path
import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shared.score import ROOT, AUDIO, TITLE, FPS, Sound, shot_at
from shared.optics import PAL, BRIGHT, cut_mesh
from v1.layout import layout
from v1.lettering import Lettering
from shared.type_atlas import FONTS, FILES
from v2.lettering import LettersV2
from v2.physics import KINDS, layout2
from v2.camera import GLSL as CAMERA_CONSTANTS
from v3.layout import layout3
from v3.lettering import LettersV3
from v31 import edit as reels
from v31.lettering import LettersV31
from v31.rhythm import Rhythm
from v31.scene import picture
from v32.lettering import LettersV32
from v32.scene import Performance, picture as picture32
from v32 import previews as proofs32
from v33 import previews as proof33, spectrum as sky33
from v33b import wave as sky33b
from v33b.lettering import LettersV33b
from v34.lettering import LettersV34

HERE=Path(__file__).resolve().parent
TMP=Path(os.environ.get('TSAR_PV_TMP',r'D:\temp\codex\tsar-gem-pv-518090801'))
VERT='''#version 330
in vec2 p; out vec2 uv; void main(){uv=p*.5+.5;gl_Position=vec4(p,0.,1.);}'''
COPY='''#version 330
in vec2 uv;out vec4 frag;uniform sampler2D src;void main(){frag=texture(src,uv);}'''
GLOW='''#version 330
in vec2 uv;out vec4 frag;uniform sampler2D src;uniform vec2 stepUV;
void main(){vec3 g=vec3(0.);for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){
vec3 c=texture(src,uv+vec2(x,y)*stepUV).rgb;float l=dot(c,vec3(.26,.55,.19));g+=c*smoothstep(.58,.96,l);}
frag=vec4(g/9.,1.);}'''
FINISH='''#version 330
in vec2 uv;out vec4 frag;uniform sampler2D src,blur;uniform vec2 px;uniform float bright;
#ifdef EDITION_V31
uniform float zoom,horizon;
#endif
void main(){vec2 at=uv;
#ifdef EDITION_V31
vec2 pivot=vec2(.5,.5+.5*horizon);at=pivot+(uv-pivot)/zoom;
#endif
vec3 c=texture(src,at).rgb;vec3 h=texture(blur,at).rgb*.24;
for(int i=0;i<6;i++){float a=6.2831853*float(i)/6.;vec2 d=vec2(cos(a),sin(a))*px;
h+=texture(blur,at+d*7.).rgb*.081;h+=texture(blur,at+d*19.).rgb*.045;}
c+=h*(1.-c)*mix(.29,.095,bright);frag=vec4(c,1.);}'''
YUV='''#version 330
out vec4 frag;uniform sampler2D src;uniform int w,h;
float Y(int x,int y){vec3 c=texelFetch(src,ivec2(x,h-1-y),0).rgb;return (16.+219.*dot(c,vec3(.2126,.7152,.0722)))/255.;}
float C(int x,int y,bool v){vec3 c=texture(src,vec2((2.*x+1.)/float(w),1.-(2.*y+1.)/float(h))).rgb;
return (128.+224.*dot(c,v?vec3(.5,-.454153,-.045847):vec3(-.114572,-.385428,.5)))/255.;}
void main(){int x=int(gl_FragCoord.x)*4,y=int(gl_FragCoord.y);
if(y<h){frag=vec4(Y(x,y),Y(x+1,y),Y(x+2,y),Y(x+3,y));}else{
bool v=y>=h+h/4;int row=2*((y-h)%(h/4))+(x>=w/2?1:0);x=x%(w/2);
frag=vec4(C(x,row,v),C(x+1,row,v),C(x+2,row,v),C(x+3,row,v));}}'''

def read(name): return (HERE/name).read_text(encoding='utf-8')

def shader(name,world=False,v3=False):
    src=read(name)
    if v3:src=src.replace('#version 330','#version 330\n#define EDITION_V3',1)
    if world:
        camera=read('v2/world.glsl').replace('#include "camera.constants"',CAMERA_CONSTANTS)
        if '#include "world.glsl"' in src:return src.replace('#include "world.glsl"',camera)
        return src.replace('#version 330','#version 330\n#define WORLD_V2\n'+camera,1)
    return src

class Film:
    def __init__(self,w,h,edition='v1'):
        self.edition=edition;self.v31=edition=='v3.1';self.v32=edition=='v3.2';self.v33=edition in ('v3.3','v3.3b','v3.4');self.scored=self.v31 or self.v32 or self.v33
        self.sky=sky33 if edition=='v3.3' else sky33b
        self.show_cores=True;self.show_beats=True;world=edition!='v1';v3=edition=='v3' or self.scored
        self.w,self.h=w,h;self.sound=Sound(with_rhythm=self.scored,spectrum_analysis=self.sky.envelopes if self.v33 else None);self.ctx=c=gl.create_standalone_context(require=330)
        if self.v31:self.rhythm=Rhythm(self.sound);self.style=reels.MASTER_STYLE
        if self.v32 or self.v33:self.rhythm=Performance(self.sound)
        print('OpenGL:',c.info['GL_RENDERER'],f'| {edition} | {w} × {h} | {self.sound.duration:.3f}s',flush=True)
        self.rect=c.buffer(np.array([[-1,-1],[1,-1],[-1,1],[1,1]],'f4').tobytes())
        def flat(code):
            p=c.program(vertex_shader=VERT,fragment_shader=code);return p,c.simple_vertex_array(p,self.rect,'p')
        finish=FINISH.replace('#version 330','#version 330\n#define EDITION_V31',1) if self.scored else FINISH
        self.sea=flat(shader('v2/sea.frag' if world else 'v1/sea.frag',world));self.copy=flat(COPY);self.glow=flat(GLOW);self.finish=flat(finish);self.pack=flat(YUV)
        if self.v33:
            self.disc=flat(read('v33/disc.frag' if edition=='v3.3' else 'v33b/disc.frag'));self.disc[0]['src'].value=0;self.show_spectrum=True
        def target(size,depth=False):
            tex=c.texture(size,4);tex.filter=(gl.LINEAR,gl.LINEAR);tex.repeat_x=tex.repeat_y=False
            return tex,c.framebuffer([tex],c.depth_renderbuffer(size) if depth else None)
        self.bg,self.bg_f=target((w,h));self.scene,self.scene_f=target((w,h),True)
        self.blurred,self.sm_f=target((max(1,w//6),max(1,h//6)));self.output,self.out_f=target((w,h))
        self.packed,self.pack_f=target((w//4,h*3//2))
        self.gem=c.program(vertex_shader=shader('v2/stone.vert' if world else 'v1/gem.vert',world),fragment_shader=shader('shared/gem.frag',world,v3))
        if world:
            self.reflection,self.reflect_f=target((w//2,h//2),True)
            self.sea[0]['reflectionMap'].value=1
            self.world_layout=layout3 if v3 else layout2
        self.mesh={}
        for kind in ('lance','emerald','brilliant','shard'):
            mesh,planes=cut_mesh(kind);vb=c.buffer(mesh.tobytes());ib=c.buffer(reserve=12*4*256,dynamic=True)
            vao=c.vertex_array(self.gem,[(vb,'3f 3f 3f 3f 3f f','point','normal','center','bary','mask','face'),
                                          (ib,'4f 4f 4f /i','place','angles','dims')]);padded=np.zeros((112,4),'f4');padded[:len(planes)]=planes
            self.mesh[kind]=vao,ib,padded.tobytes(),len(planes)
        self.letters={'v1':Lettering,'v2':LettersV2,'v3':LettersV3,'v3.1':LettersV31,'v3.2':LettersV32,'v3.3':LettersV32,'v3.3b':LettersV33b,'v3.4':LettersV34}[edition](c);self.finish[0]['blur'].value=1;self.pack[0]['w'].value=w;self.pack[0]['h'].value=h
        self.finish[0]['px'].value=(1/w,1/h);self.glow[0]['stepUV'].value=(2/w,2/h)
    def stones(self,groups):
        for kind,inst in groups.items():
            if not inst:continue
            vao,ib,b,n=self.mesh[kind];ib.write(np.asarray(inst,'f4').tobytes());self.gem['planes'].write(b);self.gem['planeCount'].value=n
            vao.render(gl.TRIANGLES,instances=len(inst))
    def frame(self,t,*,sky=None,show_type=True):
        c=self.ctx;w,h=self.w,self.h;text_shot=shot=shot_at(t);clock=t;sound=self.sound.at(t)
        world=self.edition!='v1';p,q=self.sea
        if world:
            if self.scored:
                pic=picture32(t,sound,self.rhythm,self.show_beats) if self.v32 or self.v33 else picture(t,sound,self.rhythm,self.style)
                shot,clock=pic.shot,pic.clock
                objects,wakes,focus,horizon=pic.stones,pic.wakes,pic.focus,pic.horizon
                self.finish[0]['zoom'].value=pic.zoom;self.finish[0]['horizon'].value=horizon
            else:objects,wakes,focus,horizon=self.world_layout(shot,t,sound)
            groups={k:[] for k in KINDS}
            for obj in objects:
                groups[obj.k].append(obj.instance())
                if (self.edition=='v3' or self.scored) and obj.opening>0 and self.show_cores:groups[obj.k].append(obj.core_instance())
        else:
            focus,horizon,mode,groups=layout(shot,t,sound);p['mode'].value=float(mode)
        pal=PAL[shot.palette];br=float(BRIGHT[shot.palette])
        common=dict(res=(float(w),float(h)),t=clock,horizon=horizon,bright=br,audio=tuple(map(float,sound)))
        common.update(zip(('sky','mist','deep','light','mineral','accent'),pal))
        c.disable(gl.BLEND|gl.CULL_FACE)
        for g in (p,self.gem):
            for name,val in common.items():
                if name in g:g[name].value=val
        if world:
            # Draw the virtual image into a separate transparent target with its own depth buffer.
            self.reflect_f.use();c.viewport=(0,0,*self.reflection.size);self.reflect_f.clear(0,0,0,0,depth=1.)
            c.enable(gl.DEPTH_TEST);c.depth_func='<';self.bg.use(0);self.gem['reflectionPass'].value=1.;self.stones(groups)
            self.gem['reflectionPass'].value=0.;self.reflection.use(1)
            if wakes:
                section=wakes[0];p['contactPoint'].value=(*section.center,section.radius,1.)
                buf=np.zeros((32,2),'f4');buf[:len(section.rim)]=section.rim;p['rim'].write(buf.tobytes());p['rimCount'].value=len(section.rim)
            else:p['contactPoint'].value=(0.,0.,0.,0.);p['rimCount'].value=0
        self.bg_f.use();c.viewport=(0,0,w,h);c.disable(gl.DEPTH_TEST)
        p['focus'].value=focus;q.render(gl.TRIANGLE_STRIP)
        self.scene_f.use();self.scene_f.clear(depth=1.);self.bg.use(0)
        if self.v33 and self.show_spectrum:
            (self.sky if sky is None else sky).paint(self.disc[0],self.sound,self.letters,t,text_shot,pic,pal,br,(w,h))
            # The first query of a lyric plate can upload a glyph texture: explicitly bind clean sea last.
            self.bg.use(0);self.disc[1].render(gl.TRIANGLE_STRIP)
        else:self.copy[1].render(gl.TRIANGLE_STRIP)
        c.enable(gl.DEPTH_TEST);c.depth_func='<';self.bg.use(0)
        self.stones(groups)
        c.disable(gl.DEPTH_TEST);self.sm_f.use();c.viewport=(0,0,*self.blurred.size);self.scene.use(0);self.glow[1].render(gl.TRIANGLE_STRIP)
        self.out_f.use();c.viewport=(0,0,w,h);self.scene.use(0);self.blurred.use(1);self.finish[0]['bright'].value=br
        self.finish[1].render(gl.TRIANGLE_STRIP)
        if show_type:self.letters.draw(t,text_shot,self.sound.duration)
    def intercut(self):
        self.out_f.use();self.ctx.viewport=(0,0,self.w,self.h);self.out_f.clear(.027,.064,.088,1.)
    def image(self,t,**options):
        self.frame(t,**options);raw=self.out_f.read(components=3,alignment=1)
        return Image.frombytes('RGB',(self.w,self.h),raw,'raw','RGB',0,-1)
    def to_pbo(self,pbo):
        self.pack_f.use();self.ctx.viewport=(0,0,*self.packed.size);self.output.use(0);self.pack[1].render(gl.TRIANGLE_STRIP)
        self.pack_f.read_into(pbo,components=4,alignment=1)

SAMPLES=[5.8,24.8,48.,58.,73.8,92.7,104.6,114.7,136.1,151.8,173.,185.4,198.5,223.,242.,258.2]
V2_SAMPLES=[5.8,12.58,29.6,48.,73.8,92.7,104.6,114.7,120.70,122.20,146.25,173.,207.20,223.,242.,255.46]
V3_SAMPLES=[5.8,18.4,29.6,48.,72.2,94.3,104.6,114.7,120.70,122.20,173.,196.4,242.6,252.,255.46,265.]
V31_SAMPLES=[0.,2.43,3.50,6.8,12.58,48.,72.2,94.53,104.6,114.7,120.70,173.,207.20,241.10,255.46,265.]
def contact(film,path):
    thumb=(384,216); sheet=Image.new('RGB',(4*400+16,4*252+22),'#101d25');d=ImageDraw.Draw(sheet)
    f=ImageFont.truetype(str(FONTS/FILES['mono']),15)
    for i,t in enumerate({'v1':SAMPLES,'v2':V2_SAMPLES,'v3':V3_SAMPLES,'v3.1':V31_SAMPLES,'v3.2':[0.,2.43,6.8,17.5,48.,57.1,95.,108.4,115.27,120.73,122.13,172.5,207.2,241.1,250.7,265.],
                          'v3.3b':[.6,2.43,7.4,17.5,57.1,94.5,107.633,115.233,120.7,144.,173.,207.2,221.,241.1,250.7,265.]}[film.edition]):
        img=film.image(t).resize(thumb,Image.Resampling.LANCZOS);x=16+(i%4)*400;y=14+(i//4)*252
        cut=reels.cut_at(t) if film.scored else None;scene=reels.CUTS[cut].scene if cut is not None else shot_at(t).scene
        sheet.paste(img,(x,y)); d.text((x,y+220),f'{int(t)//60:02}:{t%60:04.1f}   /   {scene.upper()}',font=f,fill='#c7dad7')
    sheet.save(path,quality=91,subsampling=0)

def choose_codec(request,fps=FPS):
    if request=='auto':
        r=sp.run(['ffmpeg','-hide_banner','-v','error','-f','lavfi','-i','color=s=640x360:r=30','-frames:v','1',
                  '-c:v','h264_nvenc','-f','null','-'],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
        request='nvenc' if r.returncode==0 else 'x264'
    rate,peak,buf=('11M','17M','34M') if fps==60 else ('8M','13M','26M')
    if request=='nvenc': return ['-c:v','h264_nvenc','-preset','p5','-tune','hq','-rc','vbr','-cq','20','-b:v',rate,
                                '-maxrate',peak,'-bufsize',buf,'-spatial_aq','1','-aq-strength','7','-bf','3']
    return ['-c:v','libx264','-preset','veryfast','-crf','17']

def encode(film,output,start,end,choice,fps=FPS):
    total=math.ceil(film.sound.duration*fps)
    start_i=max(0,round(start*fps));end_i=min(total,math.ceil(end*fps-1e-7));frames=end_i-start_i
    if frames<1:raise ValueError('empty clip')
    audio_duration=min(film.sound.duration,end_i/fps)-start_i/fps
    # The full scored editions use the continuous recording, including its natural ending. Never use
    # the comparison reels' silence, edge fades or second source seek in the feature.
    whole=film.scored and start_i==0 and end_i==total
    trim=[] if whole else ['-ss',f'{start_i/fps:.7f}','-t',f'{audio_duration:.7f}']
    track=[*trim,'-i',str(AUDIO),'-map','0:v:0','-map','1:a:0']
    encode_frames(film,output,range(start_i,end_i),track,choice,f'{start_i/fps:.3f} … {end_i/fps:.3f}',fps)

def encode_frames(film,output,clock,track,choice,label,fps=FPS):
    frames=len(clock)
    w,h=film.w,film.h; codec=choose_codec(choice,fps)
    film.sound.subframes=fps>FPS  # The authored shot/beat clock remains at 30; sample new poses at n/60.
    print(f'{frames} frames | encoder: {codec[1]} | {label}',flush=True)
    TMP.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='encode-',dir=TMP) as scratch:
        partial=Path(scratch)/'finished.mp4'
        cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','yuv420p','-video_size',f'{w}x{h}',
             '-framerate',str(fps),'-color_range','tv','-colorspace','bt709','-i','pipe:0',*track,*codec,'-g',str(fps*2),
             '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-c:a','aac','-b:a','320k',
             '-map_metadata','-1','-metadata','title='+TITLE,'-metadata','artist=TSAR / YURiKA',
             *(['-metadata',f'comment=折光体 {film.edition} | three-track karaoke'] if film.edition!='v1' else []),'-movflags','+faststart',str(partial)]
        proc=sp.Popen(cmd,stdin=sp.PIPE,bufsize=1024*1024);start_wall=time.monotonic()
        ring=[film.ctx.buffer(reserve=w*h*3//2) for _ in range(3)];pending=deque()
        try:
            for j,n in enumerate(clock):
                if len(pending)==len(ring):proc.stdin.write(pending.popleft().read())
                if n is None:film.intercut()
                else:film.frame(n/fps)
                pbo=ring[j%len(ring)];film.to_pbo(pbo);pending.append(pbo)
                if j and j%600==0: print(f'{j:5d}/{frames}   {j/(time.monotonic()-start_wall):.1f} fps',flush=True)
            while pending:proc.stdin.write(pending.popleft().read())
            proc.stdin.close();code=proc.wait()
            if code:raise RuntimeError(f'FFmpeg exited with {code}')
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            for pbo in ring:pbo.release()
        test=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames','-of','default=nw=1:nk=1',str(partial)],text=True)
        if int(test)!=frames:raise RuntimeError(f'Wrong encoded frame count: {test} vs {frames}')
        if partial.drive.lower()==output.resolve().drive.lower():os.replace(partial,output)
        else:shutil.move(str(partial),str(output))
        print(f'Saved {output} | {time.monotonic()-start_wall:.1f}s',flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--size',default='1920x1080');a.add_argument('--start',type=float,default=0.)
    a.add_argument('--edition',choices=('v1','v2','v3','v3.1','v3.2','v3.3','v3.3b','v3.4'),default='v1',help='only V3.3 is preview-only')
    a.add_argument('--end',type=float);a.add_argument('--output',type=Path);a.add_argument('--codec',choices=['auto','nvenc','x264'],default='auto')
    mode=a.add_mutually_exclusive_group();mode.add_argument('--still',type=float);mode.add_argument('--contact',action='store_true');mode.add_argument('--previews',action='store_true',help='render edition-specific 1080p sound proofs, not a feature');a.add_argument('--overwrite',action='store_true')
    mode.add_argument('--cover',action='store_true',help='render the V3.3b publication jacket, not a film frame')
    a.add_argument('--fps',type=int,choices=(30,60),default=FPS,help='output frame rate; use 60 for V3.4')
    args=a.parse_args();w,h=map(int,args.size.lower().split('x'))
    if args.edition=='v3.4':
        from v34 import MASTER, preview
        if args.fps!=60 or (w,h)!=(1920,1080) or args.start or args.end is not None or args.cover or args.contact or args.still is not None or (args.previews and args.output):
            a.error('V3.4: use --fps 60 for the full 1080p film; add --previews for the approved proof')
        out=MASTER.parent/'样片'/preview.NAME if args.previews else (args.output or MASTER)
        if out.exists() and not args.overwrite:a.error(f'Already exists: {out}; use --overwrite to replace')
        out.parent.mkdir(exist_ok=True,parents=True)
        film=Film(w,h,args.edition)
        if args.previews:encode_frames(film,out,preview.CLOCK,preview.track(),args.codec,preview.NAME,preview.RATE)
        else:encode(film,out,0,film.sound.duration,args.codec,args.fps)
        raise SystemExit(0)
    if args.fps!=FPS and (args.edition!='v3.3b' or args.contact or args.still is not None or args.cover or args.previews or (w,h)!=(1920,1080)):
        a.error('--fps 60 is for V3.3b 1920x1080 video only')
    if w%8 or h%4 or w*9!=h*16: a.error('use 16:9 with width divisible by 8 and height divisible by 4')
    folder=ROOT/'pv'/args.edition
    if args.cover:
        if args.edition!='v3.3b' or (w,h)!=(1920,1080) or args.start or args.end is not None:a.error('--cover requires V3.3b at 1920x1080, without a time range')
        out=args.output or folder/'封面.jpg'
        if out.suffix.lower() not in ('.jpg','.jpeg'):a.error('the jacket is a JPEG; use a .jpg or .jpeg output')
        if out.exists() and not args.overwrite:a.error(f'Already exists: {out}; use --overwrite to replace')
        from v33b.cover import save as save_cover
        save_cover(Film(w,h,args.edition),out,TMP);raise SystemExit(0)
    if args.edition=='v3.3' and not args.previews:a.error('the original V3.3 is a 28-second proof only: use --previews')
    if args.previews:
        if args.edition not in ('v3.1','v3.2','v3.3','v3.3b'):a.error('--previews requires V3.1 or later')
        if args.output or args.start or args.end is not None or (w,h)!=(1920,1080):a.error('the proof suite has fixed filenames, source clocks and 1920x1080 delivery')
        dest=folder/'样片'
        names=reels.FILES if args.edition=='v3.1' else {k:v[0] for k,v in proofs32.REELS.items()}
        if args.edition=='v3.3':names={'sky':proof33.NAME}
        elif args.edition=='v3.3b':names={'sky':sky33b.NAME}
        for name in names.values():
            if (dest/name).exists() and not args.overwrite:a.error(f'Already exists: {dest/name}; use --overwrite to replace')
        dest.mkdir(parents=True,exist_ok=True);film=Film(w,h,args.edition)
        for key,name in names.items():
            if film.v33:clock,track=proof33.CLOCK,proof33.track()
            elif film.v32:clock,track=proofs32.REELS[key][1],proofs32.track(key)
            else:
                film.style='relay' if key=='intro' else key
                clock,track=reels.INTRO if key=='intro' else reels.REEL,reels.track(AUDIO,key)
            encode_frames(film,dest/name,clock,track,args.codec,name)
        raise SystemExit(0)
    if args.edition in ('v3.1','v3.2','v3.3b') and not (args.output or args.contact or args.still is not None):
        if args.start or args.end is not None or (w,h)!=(1920,1080):a.error('use --output for a partial or resized video')
    suffix=' - 1080p60.mp4' if args.fps==60 else '.mp4'
    out=args.output or folder/(('分镜一览.jpg' if args.contact else '封面.jpg') if args.contact or args.still is not None else TITLE+suffix)
    if out.exists() and not args.overwrite:a.error(f'Already exists: {out}; use --overwrite to replace')
    out.parent.mkdir(exist_ok=True,parents=True); film=Film(w,h,args.edition)
    if args.contact:contact(film,out)
    elif args.still is not None:film.image(args.still).save(out,quality=95,subsampling=0)
    else:encode(film,out,args.start,args.end if args.end is not None else film.sound.duration,args.codec,args.fps)
