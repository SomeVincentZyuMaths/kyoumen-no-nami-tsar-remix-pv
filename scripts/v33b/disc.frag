#version 330
// A continuous quiet rim, joined rectangular roots, then fine wedges of sky at the high tips.
in vec2 uv;
out vec4 frag;
uniform sampler2D src;
uniform vec2 res, centre, motion;
uniform float bands[42], horizon, zoom, day;
uniform vec4 textBox, extraBox, hudLeft, hudRight;
uniform vec3 mineral, keyLight;

float paper(vec2 p,vec4 box){
    return smoothstep(0.,18.,length(max(max(box.xy-p,p-box.zw),vec2(0.))));
}
void main(){
    vec3 clean=texture(src,uv).rgb;frag=vec4(clean,1.);
    vec2 p=(2.*uv-1.)*vec2(res.x/res.y,1.);
    const float R=.495*540.;
    vec2 d=(p-centre)*540.;float r=length(d), u=r-R, aa=1080./res.y;
    if(p.y<=horizon || u< -6.5-aa || u>motion.x+2.5+aa)return;
    float angle=atan(d.y,max(.001,abs(d.x)));
    const float limit=radians(65.), pitch=2.*limit/42.;
    float loc=(limit-angle)/pitch;int i=int(floor(loc));float frac=fract(loc)-.5;
    float rimWidth=mix(4.0,5.9,clamp((motion.x-27.)/67.,0.,1.));
    float rim=smoothstep(-rimWidth-aa*.60,-rimWidth+aa*.60,u)*(1.-smoothstep(1.35-aa*.60,1.35+aa*.60,u));
    float fill=0.,energy=0.;
    if(i>=0 && i<42){
        energy=bands[i];int j=clamp(i+(frac>0.?1:-1),0,41);
        // Mostly flat caps, not a smooth neon doughnut. The small slope connects the wave envelope.
        float height=1.35+motion.x*mix(energy,bands[j],.28*abs(frac));
        float lateral=r*abs(sin(frac*pitch));
        float halfWidth=R*sin(pitch*.5)*.985;
        float bar=1.-smoothstep(halfWidth-aa*.55,halfWidth+aa*.55,lateral);
        float joined=.28*motion.x*min(energy,bands[j]);
        float seam=smoothstep(joined+2.,joined+10.,u);
        fill=mix(1.,bar,seam)*(1.-smoothstep(height-aa*.65,height+aa*.65,u))*smoothstep(-.4,.7,u);
    }
    float coverage=max(rim,fill);if(coverage<.001)return;
    vec2 pivot=vec2(.5,.5+.5*horizon), at=pivot+(uv-pivot)*zoom;
    vec2 printAt=vec2(at.x,1.-at.y)*vec2(1920.,1080.);
    float clear=paper(printAt,textBox)*paper(printAt,extraBox)*paper(printAt,hudLeft)*paper(printAt,hudRight);
    float upper=smoothstep(-.69,.69,sin(angle));
    vec3 pearl=mix(keyLight,vec3(.94,.95,.97),.71);
    vec3 ice=mix(mix(mineral,vec3(.64,.96,.98),.74),pearl,.17);
    vec3 night=mix(pearl,ice,upper);
    vec3 daylight=mix(vec3(.28,.34,.39),mix(vec3(.12,.31,.34),mineral*.50,.20),upper);
    float weight=max(.64*rim,fill*(.91+.09*energy));
    frag=vec4(mix(clean,mix(night,daylight,day),clear*motion.y*weight),1.);
}
