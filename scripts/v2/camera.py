"""One camera definition for the GPU, the projected silhouettes and the QA checks."""
import numpy as np

CAM_Y, CAM_Z, FOCAL = .52, 4.60, 4.26
GLSL = f'const float CAM_Y={CAM_Y}, CAM_Z={CAM_Z}, FOCAL={FOCAL};'

def project(points, horizon):
    """Return x and y in half-frame-height units, before the aspect correction."""
    depth = CAM_Z - points[:, 2]
    return (points[:, :2] - (0., CAM_Y)) * (FOCAL/depth[:, None]) + (0., horizon)

def separate_silhouettes(hero, companion, direction, gap):
    """Move only the companion. A positive screen gap prevents accidental glued silhouettes;
    real impacts deliberately bypass this composition rule. The common horizon cancels."""
    d = np.array(direction, dtype=float); d /= np.linalg.norm(d)
    v = companion.verts()
    target = max(project(hero.verts(), 0.) @ d) + gap
    push = max((target - project(v, 0.) @ d) * (CAM_Z-v[:, 2]) / FOCAL)
    companion.p[:2] += max(0., push)*d
