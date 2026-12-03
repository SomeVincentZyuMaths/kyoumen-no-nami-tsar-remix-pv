"""One recording-time performance, heard in every shot. Distances are in half picture heights."""
from math import copysign

import numpy as np

from shared.score import FPS, ease, shot_at
from v2.camera import CAM_Z, FOCAL, project, separate_silhouettes
from v3.layout import layout3
from v31.edit import cut_at
from v31.rhythm import Beat, Rhythm
from v31.scene import Picture, centre, montage, shift_cast


class Performance:
    def __init__(self, sound):
        # Reuse the source onset detector, not V3.1's scene gates or fan gain.
        mix = self.mix = Rhythm(sound)
        self.beats = mix.beats
        notes = [Beat(b.time, b.weight * (.55 + .45 * min(1., b.salience / 1.35)), b.salience) for b in mix.beats]
        self.push, self.recoil = mix.envelope(notes)
        self.build_ref = max(.26,float(np.percentile([mix.sample(self.push,b.time+1/FPS) for b in notes if 90.31<b.time<99.60],92)))
        self.last_lens = mix.envelope([Beat(b.time, 1., b.salience) for b in mix.accents['corona']], camera=True)[0]

    def pulse(self, t):
        size=self.mix.sample(self.push,t);kick=self.mix.sample(self.recoil,t)
        # The filtered snare roll is much quieter than the incoming bass. Give its
        # strongest transients the build range, not the 14% downbeat range.
        lift=ease(90.31,91.15,t)*(1-ease(99.10,101.30,t))
        if lift:
            size+=lift*(min(1.,size/self.build_ref)-size)
            kick+=lift*(max(-.30,min(1.,kick/self.build_ref))-kick)
        return size,kick


def score(t):
    """Peak size at a strong hit; word-level rests and picture cuts never restart this curve."""
    soft = .031
    warm = ease(90.310, 91.0, t) * (1 - ease(106.82, 106.94, t))
    first = ease(106.82, 106.94, t) * (1 - ease(123., 124.491, t))
    quiet_break = ease(171.736, 172.50, t) * (1 - ease(188.7, 189.561, t))
    last = ease(237.230, 237.68, t) * (1 - ease(254.2, 254.9, t))
    return soft + warm * (.018 + .024 * ease(90.31, 106.82, t)) + .109 * first + .024 * quiet_break + .103 * last


def picture(t, audio, performance, enabled=True):
    shot = shot_at(t); clock = t; zoom = 1.; index = cut_at(t)
    if index is not None:
        shot, clock, anchor, landing, zoom = montage(index, t)
    stones, wakes, focus, hz = layout3(shot, clock, audio); k = shot.scene
    if index is not None:
        pts = project(np.array([s.p for s in stones]), hz)
        dx = landing * (anchor - centre(pts, k)[0]); shift_cast(stones, wakes, dx); focus = (focus[0] + dx, hz)
    elif 237.23 < t < 248.65:
        zoom += .020 * performance.mix.sample(performance.last_lens, t)
    pic = Picture(shot, clock, stones, wakes, focus, hz, float(zoom))
    if not enabled:  # QA takes out only the physical beat; same camera, natural drift, lighting and text.
        return pic

    power = score(t)
    if k == 'bloom_wide':
        # A common translation in WORLD coordinates. No independent scaling or contact retiming.
        _, kick = performance.pulse(t)
        dx = (CAM_Z - stones[0].p[2]) / FOCAL * (.054 * power / .140) * kick
        for s in stones: s.p[0] += dx
        return pic

    points = project(np.array([s.p for s in stones]), hz); origin = centre(points, k)
    circle = k in ('corona', 'tide'); arc = k == 'bloom'; card = k in ('tunnel','cutaway')
    for i, s in enumerate(stones):
        hero = i == 0 and not circle
        if circle: delay = .24 * i / max(1, len(stones)-1)
        elif hero: delay = 0.
        elif arc: delay = .018 + .082 * ((i-1) % 8)/7
        else: delay = (1. + (i%3)*.48)/FPS
        size, kick = performance.pulse(t-delay)
        q = (CAM_Z - s.p[2])/FOCAL
        if hero and wakes:
            # Tangential slide: plane intersection, water wake and virtual image move together.
            dx = copysign(1., points[i,0]) * .69 * power * kick * q
            s.p[0] += dx
            for rim in wakes:
                rim.center[0] += dx; rim.rim[:,0] += dx
            continue
        if hero:
            # Keep the large credit crystal on the right and plant the arch keystone in place.
            s.s *= 1 + power * size * (.87 if arc else 1.)
            s.p[0] += copysign(1., points[i,0]) * power * kick * q * (.12 if card else .08)
            if k=='cutaway':s.p[1] -= .20 * power * size * q  # leave the fixed chapter heading clear
        else:
            radial = points[i] - origin; radial /= max(1.e-9, float(np.linalg.norm(radial)))
            s.s *= 1 + power * size * (.95 if circle or card else .89)
            travel = (.62 if circle else .54 if arc else .39) * power * kick * q
            s.p[:2] += radial * (1., .42) * travel
        if s.opening or s.p[1] < .40 or card and hero:
            s.p[1] += max(0., .020 - float(s.verts()[:,1].min()))
        if k=='cutaway' and not hero:
            separate_silhouettes(stones[0],s,points[i]-origin,.025)
    return pic
