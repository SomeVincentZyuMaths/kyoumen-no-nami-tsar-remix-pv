"""A pair of mirrored, frequency-resolved wings. All clocks are recording time."""
from functools import lru_cache

import numpy as np

from shared.score import FPS, ease

BANDS = 32


def envelopes(freq, magnitude):
    """Consume the existing centred STFT once. Each band has a fixed, whole-song reference."""
    centres = np.geomspace(55., 9000., BANDS)
    step = np.log(centres[1] / centres[0])
    log_f = np.log(np.maximum(freq, 1.))
    db = np.empty((len(magnitude), BANDS), 'f4')
    for i, centre in enumerate(centres):
        weight = np.maximum(0., 1. - np.abs(log_f - np.log(centre)) / (1.25 * step))
        rows = weight > 0
        w = (weight[rows] / weight[rows].sum()).astype('f4')
        band = magnitude[:, rows]
        power = np.einsum('ft,t,ft->f', band, w, band)
        db[:, i] = 10. * np.log10(np.maximum(power, 1.e-10))

    # Neighbours share a shoulder, not an envelope. The quietest notes can disappear;
    # a fixed global reference preserves rests and changes of level across the edit.
    ceiling = np.percentile(db, 97, axis=0).astype('f4')
    raw = np.clip((db - ceiling + 27.) / 27., 0., 1.) ** 1.65
    around = np.pad(raw, ((0, 0), (2, 2)), mode='edge')
    drive = sum(w * around[:, k:k+BANDS] for k, w in enumerate((.075, .20, .45, .20, .075)))
    rise = np.maximum(0., np.diff(drive, axis=0, prepend=drive[:1]))
    drive = np.minimum(1., drive + .26 * rise)
    result = np.empty_like(drive)
    level = np.zeros(BANDS, 'f4')
    for i, target in enumerate(drive):
        level += np.where(target > level, .84, .33) * (target - level)
        result[i] = level
    # Retract weak neighbours toward the rim. A loud mix otherwise reads like a dial
    # with permanent ticks instead of separate bass and treble crests.
    u = np.clip((result - .14) / .78, 0., 1.)
    return result * (.22 + .78 * u * u * (3. - 2. * u))


def dynamics(t):
    """Outer extent in 1080p design pixels; the resting disc never changes size."""
    drop = ease(106.82, 107.04, t) * (1. - ease(123., 124.491, t))
    build = ease(90.31, 106.70, t) * (1. - ease(106.82, 107.04, t))
    return 13.5 + 8.5 * build + 24. * drop, .50 + .075 * build + .21 * drop


@lru_cache(maxsize=64)
def lyric_box(letters, number, right):
    # Same cropped plates as the actual three tracks. Reserve the folio and the pen, too.
    bases, _, _, rails = letters.setting(number)
    x, y = (1017 if right else 140), (348 if rails == 1 else 305)
    right_edge = max(bx + w for (_, w, _), bx, _ in bases)
    bottom = max(by + h for (_, _, h), _, by in bases)
    return (x - 8, y - 39, x + max(130, right_edge) + 9, y + bottom + 10)


def text_box(letters, t, shot):
    row, _ = letters.timeline.at(t)
    if row:
        return lyric_box(letters, row['id'], shot.words == 'right')
    if 99.65 <= t < 109.90 or 110.32 <= t < 118.0:
        return (132., 300., 820., 747.)  # both original credit cards, including fine print
    return (-1000., -1000., -990., -990.)


def paint(program, sound, letters, t, shot, pic, palette, bright, size):
    n = min(len(sound.sky_bands) - 1, max(0, round(t * FPS)))
    program['bands'].write(sound.sky_bands[n].tobytes())
    program['res'].value = size
    program['centre'].value = (pic.focus[0] * .65, pic.horizon + .61)
    program['horizon'].value = pic.horizon
    program['zoom'].value = pic.zoom
    program['motion'].value = dynamics(t)
    program['textBox'].value = text_box(letters, t, shot)
    program['chapterEdge'].value = float(letters.chapter_edge(shot))
    program['day'].value = bright
    program['mineral'].value = palette[4]
    program['keyLight'].value = palette[3]
