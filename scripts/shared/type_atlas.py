"""Native-size type plates, typeset once, then animated and composited on the GPU."""
from __future__ import annotations
from functools import lru_cache
import math, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import moderngl as gl
import numpy as np

FONTS=Path(os.environ.get('TSAR_FONT_DIR',str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts')))
FILES={'jp':'NotoSerifSC-VF.ttf','cn':'Noto Sans SC (TrueType).otf','caps':'bahnschrift.ttf','mono':'consola.ttf','italic':'georgiai.ttf','folio':'georgia.ttf'}
@lru_cache(maxsize=None)
def font(f,size,weight):
    face=ImageFont.truetype(str(FONTS/FILES[f]),size)
    if f=='jp':
        try: face.set_variation_by_axes([weight])
        except OSError: pass
    return face

VERT='''#version 330
in vec2 p; out vec2 uv; uniform vec4 box;
void main(){ uv=p; vec2 at=(box.xy+box.zw*p)/vec2(1920.,1080.); gl_Position=vec4(at.x*2.-1.,1.-at.y*2.,0.,1.); }'''
FRAG='''#version 330
in vec2 uv;out vec4 frag;uniform sampler2D glyph;uniform vec4 ink;uniform float reveal;
void main(){float wipe=1.-smoothstep(reveal*1.3-.24,reveal*1.3,uv.x);frag=vec4(ink.rgb,ink.a*texture(glyph,uv).r*wipe);}'''

def tracked(s,which,size,tracking,weight):
    f=font(which,size,weight); x=0; boxes=[]; at=[]
    for c in s:
        b=f.getbbox(c,anchor='ls'); boxes.append((b[0]+x,b[1],b[2]+x,b[3])); at.append(x)
        x+=f.getlength(c)+tracking
    l=math.floor(min(b[0] for b in boxes)); r=math.ceil(max(b[2] for b in boxes)); top=min(b[1] for b in boxes); bot=max(b[3] for b in boxes)
    im=Image.new('L',(max(1,r-l+4),max(1,bot-top+4))); d=ImageDraw.Draw(im)
    for c,x in zip(s,at): d.text((x-l+2,2-top),c,font=f,fill=255,anchor='ls',stroke_width=0)
    return im

class TypeAtlas:
    def __init__(self,ctx):
        self.ctx=ctx; self.prog=ctx.program(vertex_shader=VERT,fragment_shader=FRAG)
        point=ctx.buffer(np.array([[0,0],[1,0],[0,1],[1,1]],'f4').tobytes());self.vao=ctx.simple_vertex_array(self.prog,point,'p')
        self.cache={}
        self.solid=self.texture(Image.new('L',(1,1),255))
        mark=Image.new('L',(116,100)); d=ImageDraw.Draw(mark)
        d.line([(5,49),(51,8),(99,49),(51,90),(5,49)],fill=255,width=5,joint='curve')
        d.line([(29,69),(73,29)],fill=255,width=4); d.line([(32,45),(51,29),(74,49),(51,69)],fill=255,width=3)
        d.line([(0,76),(112,29)],fill=255,width=3);self.mark=self.texture(mark)
    def texture(self,im):
        tex=self.ctx.texture(im.size,1,im.tobytes(),alignment=1);tex.filter=(gl.LINEAR,gl.LINEAR);tex.repeat_x=tex.repeat_y=False
        return (tex,*im.size)
    def mask(self,s,f,size,k=0,w=530):
        key=s,f,size,k,w
        if key not in self.cache: self.cache[key]=self.texture(tracked(*key))
        return self.cache[key]
    def place(self,mask,x,y,color,alpha=1.,wipe=1.,width=None,height=None):
        if alpha<.003: return
        tex,w,h=mask; self.prog['box'].value=(float(x),float(y),float(w if width is None else width),float(h if height is None else height))
        self.prog['ink'].value=(*color,float(min(1.,alpha)));self.prog['reveal'].value=float(wipe);tex.use(0);self.vao.render(gl.TRIANGLE_STRIP)
    def text(self,s,f,size,x,y,color,k=0,w=530,a=1.,wipe=1.,align='left'):
        m=self.mask(s,f,size,k,w)
        if align=='right': x-=m[1]
        if align=='center': x-=m[1]*.5
        self.place(m,x,y,color,a,wipe);return m[1],m[2]
    def rule(self,x,y,w,h,color,a=1.): self.place(self.solid,x,y,color,a,width=w,height=h)
