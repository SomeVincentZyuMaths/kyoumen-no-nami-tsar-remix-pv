#version 330
in vec3 local,W,BC;
flat in vec3 N,edges;
flat in mat3 normalMat;
flat in float mirrored,seed,id,explosion,sizeHint;
out vec4 frag;
uniform sampler2D backdrop;
uniform vec2 res;
uniform float t,horizon,bright;
uniform vec4 audio;
uniform vec3 sky,mist,deep,light,mineral,accent;
uniform vec4 planes[112];
uniform int planeCount;
float sat(float x){return clamp(x,0.,1.);}
float strip(float x,float mid,float width,float softness){return 1.-smoothstep(width,width+softness,abs(x-mid));}
vec3 studio(vec3 r){
    r=normalize(r);
    float h=r.y+.13*r.x; float tilt=r.x*.72-r.y*.49+r.z*.48;
    vec3 c=mix(deep*.55,mix(sky,mist,.53),smoothstep(-.85,.98,h));
    c=mix(c,mineral,.25+.18*r.x); c*=.63+.37*smoothstep(-.7,.8,r.z);
    c+=mix(light,vec3(1.),.67)*strip(h,.47,.10,.075)*(.49+.28*sat(r.z+.4));
    c+=light*strip(h,.69,.023,.055)*.60;
    c+=mix(accent,light,.27)*strip(tilt,-.19,.105,.085)*.72;
    c+=vec3(.95,.99,1.)*strip(tilt,-.034,.020,.038)*.91;
    c*=1.-strip(r.z-r.y*.23,-.43,.11,.075)*.54;
    float soft=pow(max(0.,dot(r,normalize(vec3(-.58,.69,.32)))),12.);
    return c+light*.49*soft;
}
vec3 backNormal(vec3 ray){
    vec3 dir=transpose(normalMat)*ray;
    float best=1.e6; vec3 bestN=-N;
    for(int i=0;i<112;i++){
        if(i>=planeCount) break;
        vec4 p=planes[i]; float den=dot(p.xyz,dir);
        if(den>.0001){ float d=(p.w-dot(p.xyz,local))/den;
            if(d>.00032 && d<best){best=d;bestN=normalize(normalMat*p.xyz);} }
    }
    return bestN;
}
void main(){
#ifdef WORLD_V2
    if(W.y<0.) discard;
    vec3 bg=mirrored>.5 ? sky : texture(backdrop,gl_FragCoord.xy/res).rgb;
    vec3 eye=normalize(W-vec3(0.,mirrored>.5 ? -CAM_Y : CAM_Y,CAM_Z));vec3 n=N;
#else
    vec3 bg=texture(backdrop,gl_FragCoord.xy/res).rgb;
    if(mirrored>.5 && W.y>horizon+.004) discard;
    vec3 eye=normalize(vec3(W.x*.075,W.y*.055,-1.)); vec3 n=N;
#endif
    if(dot(eye,n)>0.) n=-n;
#ifdef EDITION_V3
    // A nested, unbroken smoky crystal is only visible through the seams. Negative seeds tag
    // this material; it uses the same camera, depth test and mirror pass as the outer facets.
    if(seed<0.){
        float lambert=.5+.5*dot(n,normalize(vec3(-.47,.78,.40)));
        float rim=pow(1.-abs(dot(-eye,n)),2.4);
        vec3 core=mix(deep*.68,mix(mineral,accent,.24)*.54,.22+.64*lambert);
        core+=studio(reflect(eye,n))*(.065+.12*rim);
        frag=vec4(clamp(core,.008,1.),1.);return;
    }
#endif
    vec3 entering=refract(eye,n,1./1.57);
    vec3 exitN= sizeHint>.085 ? backNormal(entering): -n;
    vec3 outRay=refract(entering,-exitN,1.57);
    if(dot(outRay,outRay)<.1) outRay=reflect(entering,-exitN);
    vec3 front=studio(reflect(eye,n)),rear=studio(outRay);
    vec3 dispersion=vec3(studio(normalize(outRay+vec3(.031,-.015,0.))).r,rear.g,
                         studio(normalize(outRay-vec3(.033,-.012,0.))).b);
    float fres=.085+.87*pow(1.-abs(dot(-eye,n)),3.2);
    float variation=.5+.5*sin(id*6.02+seed*7.31);
    vec3 tint=mix(mineral,accent,.11+.29*variation+.13*sin(seed));
    vec3 angled=texture(backdrop,clamp(gl_FragCoord.xy/res+.065*vec2(outRay.x,outRay.y),.002,.998)).rgb;
#ifdef WORLD_V2
    if(mirrored>.5) angled=mix(deep,mist,.4+.25*outRay.y);
#endif
    vec3 transmitted=mix(angled,dispersion,.82)*mix(vec3(1.),tint,.41);
    vec3 col=mix(transmitted,front,.23+.58*fres);
    col+=tint*(.076+.19*pow(sat(dot(exitN,n)*-.5+.45),2.));
    // Slight growth lamellae, not a wireframe: only the true physical face borders get a bevel.
    float vein=local.y*.73+local.x*.36+dot(local,exitN)*.21;
    float band=pow(.5+.5*sin(30.*vein+sin(local.z*7.+seed)),29.);
    col+=mix(tint,light,.38)*band*.059;
    vec3 b=BC/max(fwidth(BC),vec3(.00001))+(1.-edges)*1.e4;
    float edge=1.-smoothstep(.13,1.17,min(b.x,min(b.y,b.z)));
    col+=mix(light,vec3(1.),.52)*edge*(.15+.42*sat(dot(n,normalize(vec3(-.48,.71,.42)))));
    float spark=pow(sat(dot(reflect(eye,n),normalize(vec3(-.54,.68,.62)))),70.);
    col+=vec3(1.,.98,.91)*spark*(.66+.26*audio.w);
    col=mix(col,light,.019); col=clamp(col,.008,1.);
#ifdef EDITION_V3
    col=mix(col,mix(mist,sky,.48),.23*smoothstep(.25,1.65,-W.z));
#endif
#ifndef WORLD_V2
    if(mirrored>.5){
        float depth=horizon-W.y;float ripple=.5+.5*sin(W.y*163.+sin(W.x*18.+t*.67)*2.+t*.91);
        col=mix(bg,col,(.13+.25*ripple)*exp(-depth*2.4));
    }
#endif
    frag=vec4(col,1.);
}
