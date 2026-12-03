#version 330
in vec2 uv;
out vec4 frag;
uniform vec2 res, focus;
uniform float t, horizon, bright, mode;
uniform vec4 audio;
uniform vec3 sky, mist, deep, light, mineral, accent;
float H(vec2 p){vec3 q=fract(vec3(p.xyx)*vec3(.1031,.11369,.13787));q+=dot(q,q.yzx+19.19);return fract((q.x+q.y)*q.z);}
float noise2(vec2 p){vec2 i=floor(p),u=fract(p);u=u*u*(3.-2.*u);return mix(mix(H(i),H(i+vec2(1,0)),u.x),mix(H(i+vec2(0,1)),H(i+1.),u.x),u.y);}
float ridge(float x,float w){return 1.-smoothstep(0.,max(w,.0001),abs(x));}
void main(){
    vec2 p=(uv*2.-1.)*vec2(res.x/res.y,1.); float y=p.y-horizon;
    float T=t*.105; vec2 sun=vec2(focus.x*.78,horizon+.48+.09*sin(t*.047));
    vec2 d=p-sun; float dr=length(d);
    vec3 col=mix(mist,sky,smoothstep(-.07,1.48,y));
    float clouds=noise2(vec2(p.x*.84+T*.17,p.y*2.5))*.6+noise2(vec2(p.x*2.1-T*.13,p.y*4.8))*.4;
    col+=(clouds-.48)*mix(.069,.037,bright);
    col=mix(col,light,.14*exp(-dot(d*vec2(.83,1.25),d*vec2(.83,1.25))*2.3));
    // A lens behind the specimen: a tinted body and a few partial, never flashing arcs.
    float disk=1.-smoothstep(.475,.485,dr); col=mix(col,mix(mist,light,.59),disk*(.092+.025*bright));
    float angle=atan(d.y,d.x);
    col+=light*ridge(dr-.482,.0028)*(.07+.13*pow(max(0.,sin(angle+T*.14)),4.));
    col+=light*ridge(dr-.506,.0019)*.11*smoothstep(.28,.95,cos(angle*2.-1.1));
    // Extremely fine suspended mineral dust, restricted to empty air.
    vec2 S=p*vec2(59.,59.)+vec2(T*.37,T*.69); vec2 cell=floor(S),f=fract(S)-.5;
    float pick=H(cell),star=1.-smoothstep(.013,.093,length(f-vec2(H(cell+17.),H(cell+6.))*.55+.275));
    col+=light*star*smoothstep(.83,.99,pick)*(.22-.09*bright)*smoothstep(-.1,.36,y);
    // Slender diagonal veils and long prismatic caustics, like light through a window.
    float b=p.x*.54+p.y*.76 + .13*sin(p.x*1.65+T*.36)+.055*sin(p.x*4.-p.y+T*.22);
    float shaft=pow(.5+.5*cos(b*10.-T*.38),15.)+.38*pow(.5+.5*cos(b*18.+T*.27),22.);
    col+=mix(light,accent,.25)*shaft*(.023+.021*audio.z)*smoothstep(-.23,.45,y)*(.27+.73*exp(-dr));
    if(mode==2. || mode==5.){
        float a=atan(d.y,d.x); float ribbon=pow(.5+.5*sin(a*12.+dr*1.45+T*.65),17.);
        col+=mix(mineral,accent,.45)*ribbon*.10*smoothstep(.11,1.55,dr);
    }
    // A low, irregular far shore prevents the plane of water reading as a flat graphic line.
    float land=.012+.018*sin(p.x*2.8+1.1)+.010*sin(p.x*7.4)+.005*sin(p.x*17.);
    float hills=(1.-smoothstep(land-.006,land+.004,y))*smoothstep(-.024,.005,y);
    col=mix(col,mix(deep,mist,.45),hills*.56);
    if(y<.012){
        float depth=max(0.,-y); float z=1./(.12+depth);
        vec2 w=vec2((p.x-focus.x*.15)*z,z*1.85);
        float n=noise2(w*vec2(1.25,2.2)+vec2(T*.65,-T*.34));
        float n2=noise2(w*vec2(2.3,5.6)-vec2(T*.73,T*.46));
        float wave=sin(w.y*11.8 + 3.5*n + 1.2*sin(w.x*2.2+T) + T*2.4);
        float fine=sin(w.y*24.+n2*3.+w.x*.7-T*3.);
        vec3 water=mix(mist,deep,smoothstep(-.015,.68,depth));
        water+=(n-.5)*.064*smoothstep(.015,.17,depth);
        float path=exp(-abs(p.x-focus.x)*mix(6.,1.85,smoothstep(.03,.75,depth)));
        float glint=pow(max(0.,wave),9.)*smoothstep(.17,.83,n2)*smoothstep(.015,.15,depth);
        float silk=pow(max(0.,fine),13.)*smoothstep(.32,.81,n)*smoothstep(.045,.24,depth);
        water+=light*(glint*(.042+path*.32)+silk*(.023+path*.075))*(.82+.18*audio.y);
        // Intersecting elliptical wake fronts. All line widths are screen anti-aliased.
        vec2 E=vec2((p.x-focus.x)*.86,(p.y-(horizon-.285))*4.4);
        float ed=length(E), a=atan(E.y,E.x);
        float v=ed*6.55 - T*.91 + .043*sin(a*7.+T)+.029*sin(a*13.-T*.43);
        float circ=abs(fract(v+.5)-.5), aa=max(.01,min(.16,fwidth(v)));
        float rings=(1.-smoothstep(.008,.012+aa*1.1,circ))*exp(-ed*1.18)*smoothstep(.025,.18,depth);
        water+=mix(light,mineral,.36)*rings*(.12+.20*pow(.5+.5*sin(a*3.7+ed*3.+T),3.));
        col=mix(water,col,smoothstep(-.007,.012,y));
    }
    col+=light*.06*ridge(y,.009);
    float vign=dot((uv-.5)*vec2(1.,.82),(uv-.5)*vec2(1.,.82)); col*=1.-vign*(.26-.12*bright);
    col+=(H(gl_FragCoord.xy+floor(t*9.)*vec2(1,7))-.5)*.009;
    frag=vec4(clamp(col,0.,1.),1.);
}
