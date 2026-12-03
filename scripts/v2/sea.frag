#version 330
#include "world.glsl"
in vec2 uv;out vec4 frag;
uniform vec2 res,focus;uniform float t,horizon,bright,mode;
uniform vec4 audio;uniform vec3 sky,mist,deep,light,mineral,accent;
uniform sampler2D reflectionMap;
uniform vec4 contactPoint;
uniform vec2 rim[32];uniform int rimCount;
// Signed distance to the convex horizontal cross-section, not a circle painted over the stone.
float rimDistance(vec2 p){
    float ds=100.;bool inside=true;vec2 a=rim[rimCount-1];
    for(int i=0;i<32;i++){if(i>=rimCount)break;vec2 b=rim[i],e=b-a,v=p-a;
        ds=min(ds,length(v-e*clamp(dot(v,e)/max(1e-10,dot(e,e)),0.,1.)));
        if(e.x*v.y-e.y*v.x<0.)inside=false;a=b;}
    return inside?-ds:ds;
}
float hash(vec2 p){vec3 z=fract(p.xyx*vec3(.1031,.11369,.13787));z+=dot(z,z.yzx+19.19);return fract((z.x+z.y)*z.z);}
float noise2(vec2 p){vec2 i=floor(p),u=fract(p);u=u*u*(3.-2.*u);return mix(mix(hash(i),hash(i+vec2(1,0)),u.x),mix(hash(i+vec2(0,1)),hash(i+1.),u.x),u.y);}
void main(){
    vec2 p=(uv*2.-1.)*vec2(res.x/res.y,1.);float h=p.y-horizon;vec2 d=p-vec2(focus.x*.65,horizon+.61);float dr=length(d);
    vec3 col=mix(mist,sky,smoothstep(-.05,1.22,h));float cloud=noise2(p*vec2(1.4,3.2)+t*.012)+.44*noise2(p*vec2(3.1,6.)-t*.009);
    col+=(cloud-.71)*.052;col+=light*.14*exp(-dot(d,d)*2.);col=mix(col,light,.075*(1.-smoothstep(.48,.50,dr)));
    float arc=1.-smoothstep(.001,.004,abs(dr-.495));col+=light*arc*(.07+.085*cos(atan(d.y,d.x)*3.));
    float beam=p.x*.64+p.y*.72+.095*sin(p.x*2.+t*.034);col+=mix(light,accent,.32)*pow(.5+.5*cos(beam*13.-t*.08),21.)*(.041+.026*audio.z)*smoothstep(-.07,.5,h);
    float land=.008+.009*sin(2.7*p.x)+.006*sin(6.1*p.x+.5)+.003*sin(p.x*16.);col=mix(col,mix(deep,mist,.57),.62*(1.-smoothstep(land-.003,land+.003,h))*smoothstep(-.009,.002,h));
    if(h<0.){
        vec3 hit=waterHit(p,horizon);vec2 w=hit.xz;float dst=length(w-contactPoint.xy),nearC=contactPoint.w*(1.-smoothstep(contactPoint.z,contactPoint.z+.13,dst));
        float live=smoothstep(.012,.22,-h);float n=noise2(w*vec2(.85,2.2)+vec2(t*.040,-t*.035));float sw=sin(w.y*9.+w.x*1.4+3.*n+t*.58);
        vec3 water=mix(mist,deep,smoothstep(0.,.82,-h));water+=(n-.5)*.038*live;
        float stripe=pow(max(0.,sw),10.)*(1.-smoothstep(.2,2.2,fwidth(w.y*9.)));
        water+=light*stripe*live*(.016+.11*exp(-abs(p.x-focus.x)*3.))*smoothstep(.25,.77,n);
        vec2 dist=vec2(sin(w.y*10.+2.*n+t)*.0027,(n-.5)*.0021)*live*(1.-nearC);
        vec4 r=texture(reflectionMap,clamp(uv+dist,vec2(.001),vec2(.999)));
        float fres=.31+.30*pow(1.-normalize(vec3(-hit.x,CAM_Y,CAM_Z-hit.z)).y,4.);
        // Linear filtering of a transparent-black mirror is already premultiplied at its silhouette.
        water=water*(1.-r.a*fres*live)+r.rgb*fres*live;water=mix(water,deep,nearC*.12);
        if(rimCount>=3){float gap=dst-contactPoint.z;
            if(gap<.16)gap=rimDistance(w);
            float q=dst*4.5-t*.64+.08*sin(2.1*w.x+.17*t);
            float wave=(1.-smoothstep(.022,min(.26,.046+fwidth(q)),abs(fract(q+.5)-.5)))*exp(-2.6*dst)*smoothstep(.03,.16,dst)*(1.-smoothstep(.52,.84,dst));
            float lip=1.-smoothstep(.002,.009+fwidth(dst),abs(gap));
            water+=mix(light,mineral,.33)*live*(.09*wave*smoothstep(.015,.09,gap)+.15*lip);
        }
        col=mix(water,col,smoothstep(-.008,0.,h));
    }
    col*=1.-.21*dot((uv-.5)*vec2(1.,.85),(uv-.5)*vec2(1.,.85));col+=(hash(gl_FragCoord.xy+floor(t*8.)*vec2(1,7))-.5)*.006;
    frag=vec4(clamp(col,0.,1.),1.);
}
