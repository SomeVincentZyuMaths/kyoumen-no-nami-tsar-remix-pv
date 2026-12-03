"""Original dense crystal choreography; deliberately preserved for v1."""
import math
from shared.score import ease

def layout(shot,t,sound):
    sin,cos,pi=math.sin,math.cos,math.pi
    rel=t-shot.t; bass,body,air,pulse=map(float,sound); key=shot.scene
    buckets={k:[] for k in ('lance','emerald','brilliant','shard')}
    def add(k,x,y,z,sz,ang,frac=0,seed=0,mirror=False):
        vals=[x,y,z,seed,*ang,frac,*sz]; buckets[k].append(vals+[0.])
        if mirror: buckets[k].append(vals+[1.])
    def halo(x,y,n,rx,ry,scale=.1,speed=.12,roll=0,seed=0,mirror=False):
        for i in range(n):
            h=hash1(i+seed); a=2*pi*(i+.30*h)/n+t*speed; radial=.77+.34*hash1(i+23+seed)
            dx,dy=rx*cos(a)*radial,ry*sin(a)*radial
            px=x+dx*cos(roll)-dy*sin(roll);py=y+dy*cos(roll)+dx*sin(roll)
            v=scale*(.33+.8*h); z=.48*sin(a+.2)+.18*(h-.5)
            add('shard',px,py,z,(v*.58,v*(1.+.5*h),v*.47),(.32+sin(a),a*1.3+i,-a+.47),0,h,mirror)
    # Secondary 'dust' consists of real cut pieces; detuned clocks keep them from looking like a UI spinner.
    sway=sin(t*.287)*.025; flick=1.+.019*bass+.011*pulse
    horizon=-.43; mode=0; x=.86; y=.18+sway
    if key in ('relic','relic_close'):
        x=.83+.045*sin(t*.14); y=.18+sway; s=(.48 if key=='relic' else .58)*flick
        tilt=-.37+.10*sin(t*.10); add('lance',x,y,.17,(s,s*1.46,s*.68),(.20+.06*sin(t*.2),t*.214+.53,tilt),.006,1,True)
        halo(x,y,8,.69,.28,.081,.086,-.24,3); add('shard',x-.35,y+.56,.25,(.036,.095,.031),(.16,t*.33,.58),seed=4)
    elif key=='shoal':
        x=-.95+.055*sin(rel*.19); y=.17+sway; horizon=-.34
        add('emerald',x,y,.24,(.61,.67,.55),(.57+rel*.026,t*.181,.38),.008,3,True)
        add('lance',x-.36,y-.13,-.14,(.24,.61,.22),(.21,-t*.22,-.61),.004,2,True); halo(x,y,10,.71,.32,.082,.09,.18,8)
    elif key in ('blade','blade_dusk'):
        x=.92; y=.18+.04*sin(rel*.33); mode=1; tilt=-.69 if key=='blade' else .50
        add('shard',x,y,.18,(.48,.89,.40),(.33+.20*sin(t*.11),t*.26,tilt+.05*sin(t*.21)),.055+.034*bass,2,True)
        halo(x,y,10,.69,.44,.095,.11,-tilt*.82,12)
    elif key in ('daybreak','crown','crown_light'):
        x=-.87 if key=='daybreak' else .91;y=.23+.026*sin(t*.26);horizon=-.46;mode=1
        if key=='daybreak':
            add('lance',x+.1,y-.04,.24,(.44,.78,.36),(.20,t*.23,-.29),.014,4,True)
            add('lance',x-.35,y-.22,.06,(.29,.64,.25),(.14,t*.25+.4,.53),.01,1,True)
        else:
            s=(.63 if key=='crown' else .70)*flick
            add('brilliant',x,y,.19,(s,s*1.12,s*.91),(.68+.17*sin(t*.17),t*.24,(-.29 if key=='crown' else .39)+.09*sin(t*.22)),.035+.054*bass,6,True)
        halo(x,y,14,.83,.35,.088,.17,-.29,21)
    elif key in ('twin','twin_light'):
        x=-.92; y=.15+sway;mode=1;horizon=-.49
        add('lance',x-.16,y+.07,.19,(.41,.73,.34),(.39,t*.20,.41),.025,3,True)
        add('shard',x+.33,y-.09,.30,(.25,.66,.27),(.34,1.-t*.21,-.55),.017,8,True)
        halo(x,y,10,.76,.38,.086,.13,.22,27)
    elif key in ('bloom','bloom_wide'):
        x=.36-.21*ease(5.5,9.,rel) if key=='bloom' else -.02;y=.08;mode=2;horizon=-.62
        scale=1.0 if key=='bloom' else .77; open_=.56+.43*ease(0,3.9,rel)+.06*bass
        for i in range(15):
            a=2*pi*i/15.+t*.106; h=hash1(i+2);rad=(.36+.27*h)*open_*scale
            x1=x+cos(a)*rad*1.20; y1=y+sin(a)*rad*.85
            size=(.27+.42*h)*scale*(.97+.045*bass)
            add('lance' if i%3==0 else 'shard',x1,y1,.4*sin(a*2.1)+h*.18,(size*.29,size,size*.26),
                (.27+.7*cos(a),a*2.+rel*.18,a-pi/2+.22*sin(a*2.1)+.19*(h-.5)),.035+.065*pulse,h)
        add('brilliant',x,y,.72,(.35*scale,.40*scale,.31*scale),(.4,t*.33,.29),.12+.12*bass,4)
        halo(x,y,24,1.22 if key=='bloom' else 1.55,.65,.115,.16,.19,75)
    elif key=='corona':
        # The last drop is an opening aperture, not a reprise of the compact first flower.
        x=.45-.27*ease(6.,10.,rel);y=.08;mode=5;horizon=-.63
        k=ease(.1,6.2,rel); radius=.57+.19*k+.036*bass
        for i in range(22):
            h=hash1(i+81);a=2*pi*i/22.+rel*.16; rr=radius*(.88+.19*h)
            dx=cos(a)*rr*1.16;dy=sin(a)*rr*.74;roll=.27
            px=x+dx*cos(roll)-dy*sin(roll);py=y+dy*cos(roll)+dx*sin(roll)
            s=(.15+.24*h)*(.92+.13*bass)
            add('shard' if i%3 else 'lance',px,py,.30*sin(a)+h*.18,(s*.40,s,s*.36),
                (.28+.58*cos(a),a*1.7+t*.13,a+roll+.30+.24*h),.026+.073*pulse,h)
        add('brilliant',x,y,.08,(.17,.20,.16),(.69,t*.30,.54),.14+.12*bass,4)
        halo(x,y,12,1.19,.70,.079,.11,.22,81)
    elif key=='tunnel':
        x=-.10; y=.09;mode=2;horizon=-.82
        for layer in range(4):
            phase=(rel*.112+layer/4.)%1.; zoom=.16+phase**1.6*2.52; cnt=11+layer%2
            for i in range(cnt):
                h=hash1(i+layer*20); a=2*pi*(i+.18*h)/cnt+.53*layer+t*.102
                sz=(.032+.095*h)*zoom
                add('shard',x+cos(a)*zoom*1.26,y+sin(a)*zoom*.74,phase*.9,(sz,sz*2.1,sz*.66),(.4+sin(a),a+rel*.4,-a+.5),.025,h)
        add('brilliant',x,y,-.07,(.25,.25,.25),(.46,t*.30,.4),.36+.22*bass,5)
    elif key=='cutaway':
        x=.79-.23*ease(0,8,rel); y=.04; mode=2; horizon=-.62
        add('emerald',x,y,.09,(1.21,1.29,1.0),(.73+.14*sin(t*.15),t*.20,-.46+rel*.017),.17+.09*bass,3)
        halo(x,y,13,1.6,.58,.17,.115,-.21,31)
    elif key=='nocturne':
        x=-.91; y=.15+.045*sin(rel*.26);horizon=-.39;mode=3
        add('emerald',x,y,.28,(.55,.70,.47),(.48+sin(t*.13)*.21,t*.15,-.37),.006,2,True)
        halo(x,y,6,.59,.28,.082,.056,.62,34)
    elif key=='pendulum':
        x=.90+.09*sin(rel*.21); y=.22+.071*cos(rel*.27);horizon=-.37;mode=3
        add('lance',x,y,.13,(.35,.69,.31),(.22,t*.143,.15+.38*sin(rel*.21)),.009,7,True)
        add('shard',x-.37,y-.14,-.14,(.13,.24,.12),(.56,-t*.22,-.76),0,5,True)
        halo(x,y,6,.69,.26,.063,.077,-.22,38)
    elif key=='stillwater':
        x=.36+.07*sin(rel*.20); y=.04+.075*cos(rel*.27);mode=3;horizon=-.28
        add('brilliant',x,y,.12,(.25,.29,.23),(.67,-t*.14,.42),0,6,True)
        add('shard',x+.27,y+.30,-.1,(.040,.073,.04),(.33,t*.2,.54),0,7,True)
    elif key=='droplet':
        x=.09; y=.20;mode=3;horizon=-.55
        # Unequal sizes make this a suspended mobile rather than a rotating necklace.
        for i in range(7):
            h=hash1(i+44);px=x+(i-3)*.31;py=y+.24*sin(i*.93+rel*.19);size=(.08+.14*h)*(1.40 if i==3 else 1.)
            add('brilliant' if i%2==0 else 'shard',px,py,.23*sin(i),(size*.72,size*1.32,size*.69),(.49,t*.18+i,(i-3)*.27),.008,h,True)
    elif key=='ascent':
        x=.91;y=.15+.065*sin(rel*.24);mode=4;horizon=-.50
        for i in range(5):
            h=hash1(i+5);s=[.69,.56,.39,.27,.18][i];px=x+[-.01,-.27,.31,.48,-.48][i];py=y+[-.01,-.14,-.17,.08,.17][i]
            add('lance',px,py,i*-.08,(s*.44,s,s*.40),(.19+.13*i,t*.20+i*.77,[.03,.53,-.47,-.67,.79][i]),.025+.03*bass,h,True)
        halo(x,y,16,.72,.47,.10,.16,-.65,42)
    elif key in ('tide','echo','coda'):
        x=.34 if key=='tide' else .86; y=.20+sway;horizon=-.39;mode=5 if key=='tide' else 0
        if key=='tide':
            for i in range(21):
                p=(i+1)/22.; a=8.8*p+rel*.22;rr=(1.-ease(0,9,rel)*.58)*(1.54-.91*p);s=.058+.16*p
                add('shard',x+rr*cos(a),y+.62*rr*sin(a),.28*cos(a),(s*.50,s,s*.40),(.42,t*.17+i,-a+.4),.03,p)
        else:
            s=.47 if key=='echo' else .40
            add('lance',x,y,.14,(s,s*1.42,s*.69),(.21,t*.153,-.38+.05*sin(t*.22)),.004,1,True)
            halo(x,y,4,.56,.24,.06,.052,-.32,4)
    return (x,y),horizon,mode,buckets

def hash1(v):
    a=math.sin(v*74.713+.131)*43758.5453; return a-math.floor(a)
