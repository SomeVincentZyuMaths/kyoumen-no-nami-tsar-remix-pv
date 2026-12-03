"""V3 sets the ink inside the glyph, not on top of it. Alpha, position and weight stay fixed."""
import moderngl as gl
import numpy as np
from shared.optics import rgb
from shared.type_atlas import VERT
from v2.lettering import LettersV2

INK='''#version 330
in vec2 uv;out vec4 frag;
uniform sampler2D glyph,activeMask;uniform vec4 ink,activeUV;uniform vec3 sung;
void main(){
    float cov=texture(glyph,uv).r;vec2 a=activeUV.xy+uv*activeUV.zw;
    float on=0.;if(all(greaterThanEqual(a,vec2(0)))&&all(lessThan(a,vec2(1))))
        on=clamp(texture(activeMask,a).r/max(.0001,cov),0.,1.);
    frag=vec4(mix(ink.rgb,sung,on),cov*ink.a);
}'''

class LettersV3(LettersV2):
    translation_face,translation_weight='jp',465  # same variable serif as the 590-weight Japanese
    underlines=False
    imprint,afterimage='03','III'

    def __init__(self,ctx):
        super().__init__(ctx)
        self.pen=ctx.program(vertex_shader=VERT,fragment_shader=INK)
        rect=ctx.buffer(np.array([[0,0],[1,0],[0,1],[1,1]],'f4').tobytes())
        self.pen_vao=ctx.simple_vertex_array(self.pen,rect,'p');self.pen['activeMask'].value=1

    def line_number(self,num,x,y,sub,ink):
        self.text(f'{num:02d}  /  35','folio',25,x+4,y-33,sub,1.15)

    def chapter_edge(self,shot):
        # The third rigid body exits through the top right. Move the chapter, not the impact.
        return 1060 if shot.scene=='bloom_wide' else super().chapter_edge(shot)

    def lyric_ink(self,bases,voiced,translated,x,y,day,fg,sub,current):
        for m,active,c,opacity in zip(bases,(voiced,voiced,translated),(fg,sub,sub),(.93,.96,.99)):
            self.stamp(m,x+1,y+2,rgb('faf3dc' if day else '0a1321'),.34)
            (tex,w,h),bx,by=m
            if active:
                (selector,aw,ah),ax,ay=active
                window=((bx-ax)/aw,(by-ay)/ah,w/aw,h/ah)
            else:
                selector=self.solid[0];window=(-1.,-1.,0.,0.)
            tex.use(0);selector.use(1)
            self.pen['box'].value=(x+bx,y+by,w,h);self.pen['activeUV'].value=window
            self.pen['ink'].value=(*c,opacity);self.pen['sung'].value=current
            self.pen_vao.render(gl.TRIANGLE_STRIP)
