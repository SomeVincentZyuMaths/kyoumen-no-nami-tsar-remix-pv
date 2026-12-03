#version 330
// Copy clean sea into the display plate, adding ink ONLY outside the existing sky disc.
// The gem and its reflection still sample the original, untouched backdrop texture.
in vec2 uv;
out vec4 frag;
uniform sampler2D src;
uniform vec2 res, centre, motion;
uniform float bands[32], horizon, zoom, day, chapterEdge;
uniform vec4 textBox;
uniform vec3 mineral, keyLight;

float outsideBox(vec2 p, vec4 b){
    vec2 nearest = max(max(b.xy-p, p-b.zw), vec2(0.));
    return smoothstep(0., 20., length(nearest));
}

void main(){
    vec3 clean = texture(src, uv).rgb;
    frag = vec4(clean, 1.);
    vec2 p = (2.*uv-1.) * vec2(res.x/res.y, 1.);
    vec2 d = (p-centre)*540.;
    const float radius = .495*540.; // the faint arc in v2/sea.frag, half-height space
    float aa = 1080./res.y;
    float radial = length(d)-radius;
    if (p.y <= horizon || radial < -aa || radial > motion.x+aa) return;

    // The same bank on both sides: bass near 10/2 o'clock, air near 8/4 o'clock.
    const float limit = 1.0471975512;
    const float pitch = (2.*limit)/31.;
    float angle = atan(d.y, max(abs(d.x), .001));
    int i = int(floor((limit-angle)/pitch+.5));
    if (i < 0 || i > 31) return;
    float theta = limit-float(i)*pitch;
    vec2 arm = vec2(cos(theta),sin(theta));
    vec2 mirror = vec2(abs(d.x), d.y);
    float along = dot(mirror,arm)-radius;
    float across = abs(dot(mirror,vec2(-arm.y,arm.x)));
    float energy = bands[i], height = energy*motion.x;
    if (height < .8) return;
    float tip = clamp(along/max(height,1.), 0., 1.);
    float halfWidth = mix(2.95, 2.10, tip);
    // Flat root, gently bevelled tip: a small cut edge rather than a glowing neon tube.
    float bevel = max(0., across-(halfWidth-1.15))*.86;
    float sdf = max(max(-along,along-height+bevel), across-halfWidth);
    float fill = (1.-smoothstep(-.58*aa,.58*aa,sdf))*smoothstep(.8,3.,height);
    if (fill < .001) return;

    // Text is placed after the lens pass. Check distances in *final* 1920x1080 layout space.
    vec2 pivot=vec2(.5,.5+.5*horizon), at=pivot+(uv-pivot)*zoom;
    vec2 printAt=vec2(at.x,1.-at.y)*vec2(1920.,1080.);
    float paper = outsideBox(printAt,textBox)
                * outsideBox(printAt,vec4(89.,58.,509.,113.))
                * outsideBox(printAt,vec4(chapterEdge-292.,60.,chapterEdge+8.,110.));
    float f=float(i)/31.;
    vec3 silver=mix(mix(mineral,keyLight,.58),vec3(.86,.95,.97),.38+.22*f);
    vec3 shale=mix(vec3(.17,.27,.32),mineral*.46,.30+.16*(1.-f));
    vec3 pigment=mix(silver,shale,day);
    float alpha=fill*paper*motion.y*(.75+.25*energy)*(.93+.07*tip);
    frag=vec4(mix(clean,pigment,alpha),1.);
}
