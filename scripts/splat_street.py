#!/usr/bin/env python3
"""
A rainy street corner at 3am, built entirely from 3D Gaussians and rendered
with a small Gaussian-splatting rasterizer, from a fixed isometric camera.

    .venv/Scripts/python scripts/splat_street.py           # assets/street.webp and art/street.ply
    .venv/Scripts/python scripts/splat_street.py --still   # one frame, to build/street_still.png

Needs the packages in requirements.txt, installed into the repo's own .venv.

Every object is a cloud of anisotropic Gaussians (position, rotation, three
scales, colour, opacity), the same primitive a 3DGS capture produces. The
lighting is baked into their colours from a few lights: the magenta neon
sign, the purple doorway, the cold glow of a vending machine, a sodium street
lamp and a phone. Wet ground is half transparent over mirrored copies of the
bright things, which is where the reflections in the puddles come from.

The renderer sorts the Gaussians by depth, projects each one's 3D covariance
to a 2D ellipse, and alpha-composites them back to front, the way 3DGS does.
It renders small and scales up with hard pixels, for the look of a pixel-art
game. The scene is also written as a standard 3DGS .ply, so it opens in any
splat viewer.
"""

import math
import sys
from pathlib import Path

import numpy as np
from numba import njit, prange

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dotfont  # noqa: E402

RNG = np.random.default_rng(3)


def hexc(h, k=1.0):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]) * k


# ------------------------------------------------------------------ the splat store

class Scene:
    """Gaussians, with what the lighting pass needs: albedo, normal, emission."""

    def __init__(self):
        self.parts = []

    def add(self, pos, axes, scale, albedo, opacity, normal=None, emit=None, lit=True, mirror=False):
        n = len(pos)
        albedo = np.broadcast_to(np.asarray(albedo, float), (n, 3)).copy()
        self.parts.append(dict(
            pos=np.asarray(pos, float), axes=np.asarray(axes, float), scale=np.asarray(scale, float),
            albedo=albedo, opacity=np.broadcast_to(np.asarray(opacity, float), (n,)).copy(),
            normal=(np.zeros((n, 3)) if normal is None else np.broadcast_to(np.asarray(normal, float), (n, 3)).copy()),
            emit=(np.zeros((n, 3)) if emit is None else np.broadcast_to(np.asarray(emit, float), (n, 3)).copy()),
            lit=np.full(n, lit), mirror=np.full(n, mirror)))

    def merged(self):
        keys = self.parts[0].keys()
        return {k: np.concatenate([p[k] for p in self.parts]) for k in keys}


def frame_of(u, v, n):
    """Per-row orthonormal axes as columns (u, v, n)."""
    return np.stack([u, v, n], axis=-1)


def quad(S, o, u, v, step, albedo_fn, normal, op=.95, thick=.012, jitter=.35, emit_fn=None, mirror=False, lit=True, fill=.62):
    """A rectangle o + a*u + b*v covered with flat Gaussians facing `normal`."""
    o, u, v, normal = (np.asarray(x, float) for x in (o, u, v, normal))
    lu, lv = np.linalg.norm(u), np.linalg.norm(v)
    uh, vh = u / lu, v / lv
    na, nb = max(1, int(lu / step)), max(1, int(lv / step))
    a, b = np.meshgrid((np.arange(na) + .5) / na, (np.arange(nb) + .5) / nb, indexing="ij")
    a, b = a.ravel(), b.ravel()
    a = np.clip(a + RNG.uniform(-jitter, jitter, a.shape) / na, 0, 1)
    b = np.clip(b + RNG.uniform(-jitter, jitter, b.shape) / nb, 0, 1)
    pos = o + a[:, None] * u + b[:, None] * v
    n = len(pos)
    axes = np.broadcast_to(frame_of(uh, vh, normal / np.linalg.norm(normal)), (n, 3, 3))
    scale = np.tile([lu / na * fill, lv / nb * fill, thick], (n, 1))
    alb = albedo_fn(a * lu, b * lv, pos)
    emit = None if emit_fn is None else emit_fn(a * lu, b * lv, pos)
    S.add(pos, axes, scale, alb, op, normal, emit, lit, mirror)
    return pos


def box(S, x0, x1, y0, y1, z0, z1, albedo_fn, step=.08, faces="front top left", op=.97, mirror=False):
    """The faces of a box the camera can see: front (-y), top (+z), left (-x)."""
    if "front" in faces:
        quad(S, (x0, y0, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0), step, albedo_fn, (0, -1, 0), op, mirror=mirror)
    if "top" in faces:
        quad(S, (x0, y0, z1), (x1 - x0, 0, 0), (0, y1 - y0, 0), step, albedo_fn, (0, 0, 1), op, mirror=mirror)
    if "left" in faces:
        quad(S, (x0, y0, z0), (0, y1 - y0, 0), (0, 0, z1 - z0), step, albedo_fn, (-1, 0, 0), op, mirror=mirror)
    if "right" in faces:
        quad(S, (x1, y0, z0), (0, y1 - y0, 0), (0, 0, z1 - z0), step, albedo_fn, (1, 0, 0), op, mirror=mirror)


def flat(c, noise=0.0, k=1.0):
    c = np.asarray(c, float) * k

    def f(a, b, p):
        out = np.tile(c, (len(a), 1))
        if noise:
            out *= (1 + RNG.normal(0, noise, (len(a), 1)))
        return out
    return f


def blob(S, center, radii, count, albedo, op=.9, emit=None, size=1.0):
    """An ellipsoid filled with small round Gaussians, normals pointing outward."""
    c, r = np.asarray(center, float), np.asarray(radii, float)
    d = RNG.normal(size=(count, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    rad = RNG.uniform(.55, 1.0, count) ** .5
    pos = c + d * rad[:, None] * r
    nrm = d / r
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    s = (r.prod() / count) ** (1 / 3) * 1.15 * size
    axes = np.broadcast_to(np.eye(3), (count, 3, 3))
    S.add(pos, axes, np.full((count, 3), s), albedo, op, nrm, emit)


def tube(S, pts, radius, albedo, op=.95, emit=None, step=None, mirror=False):
    """Gaussians strung along a polyline: pipes, poles, neon tubes, wires."""
    pts = np.asarray(pts, float)
    step = step or radius * 1.2
    out_p, out_a, out_n = [], [], []
    for p0, p1 in zip(pts[:-1], pts[1:]):
        seg = p1 - p0
        ln = np.linalg.norm(seg)
        t = seg / ln
        k = max(1, int(ln / step))
        for i in range(k):
            out_p.append(p0 + seg * (i + .5) / k)
            # an axis frame with the long axis along the tube
            a = np.cross(t, [0, 0, 1]) if abs(t[2]) < .9 else np.cross(t, [1, 0, 0])
            a /= np.linalg.norm(a)
            b = np.cross(t, a)
            out_a.append(np.stack([t, a, b], axis=-1))
            out_n.append(-a if a[1] > 0 else a)
    n = len(out_p)
    scale = np.tile([step * .75, radius, radius], (n, 1))
    S.add(np.array(out_p), np.array(out_a), scale, albedo, op, np.array(out_n), emit, mirror=mirror)


def glow(S, center, radii, color, op=.12, count=1):
    """Light hanging in wet air: a few large, faint, emissive Gaussians."""
    c = np.asarray(center, float)
    pos = c + RNG.normal(0, .15, (count, 3)) * np.asarray(radii)
    S.add(pos, np.broadcast_to(np.eye(3), (count, 3, 3)), np.tile(radii, (count, 1)), (0, 0, 0), op, None,
          np.tile(color, (count, 1)), lit=False)


# ------------------------------------------------------------------ the street

def noise2(a, b, freq, seed):
    """Cheap smooth value noise from a few sines, for stains and wear."""
    r = np.random.default_rng(seed)
    out = np.zeros_like(a)
    for _ in range(4):
        fx, fy, ph = r.uniform(.5, 1.5, 3) * [freq, freq, 6.28]
        out += np.sin(a * fx + ph) * np.sin(b * fy + ph * .7)
    return out / 4


LIGHTS = []   # (pos, colour, intensity, radius, spot dir or None, spot cos)


def build(neon_on=True):
    S = Scene()
    LIGHTS.clear()
    PINK, PURPLE, SODIUM, VEND, PHONE = hexc("#ff2fb0"), hexc("#7a3cff"), hexc("#ffb050"), hexc("#bfe8ff"), hexc("#8fe0ff")
    neon = 1.0 if neon_on else .12
    LIGHTS.extend([
        (np.array([-2.55, -.9, 3.6]), PINK, 2.6 * neon, 2.1, None, 0),
        (np.array([-4.0, -.6, 2.0]), PURPLE, 1.8, 2.0, None, 0),
        (np.array([3.85, -1.0, 1.1]), VEND, .8, 1.3, None, 0),
        (np.array([4.9, -3.3, 5.8]), SODIUM, 2.6, 4.2, np.array([-.12, .05, -1.0]), math.cos(math.radians(30))),
        (np.array([-5.15, -1.15, 1.05]), PHONE, .55, .45, None, 0),
    ])

    # ---- the street: wet asphalt, puddles that hold the neon
    def asphalt(a, b, p):
        return (hexc("#17151f")[None, :] * (1 + .25 * noise2(a, b, 2.2, 1))[:, None]
                * (1 + RNG.normal(0, .12, (len(a), 1))))
    PUDDLES = ((-3.9, -4.7, 1.8, .75), (1.2, -6.4, 1.3, .4), (-6.4, -3.4, .8, .35), (3.2, -1.75, .7, .32),
               (-4.2, -1.6, .8, .3), (4.6, -5.6, .9, .3))

    def wet(part, pos, base_op):
        """Wet ground lets a little reflection through; puddles let most of it through."""
        part["opacity"][:] = base_op
        pud = np.zeros(len(pos), bool)
        for cx, cy, rx, ry in PUDDLES:
            w = noise2(pos[:, 0], pos[:, 1], 3, abs(int(cx * 10))) * .25
            pud |= ((pos[:, 0] - cx) / rx) ** 2 + ((pos[:, 1] - cy) / ry) ** 2 < 1 + w
        part["opacity"][pud] = .2
        part["albedo"][pud] = hexc("#2a2440")

    pos = quad(S, (-9, -12, 0), (19, 0, 0), (0, 9.6, 0), .07, asphalt, (0, 0, 1), op=.8, thick=.006)
    wet(S.parts[-1], pos, .8)
    th = np.linspace(0, 2 * np.pi, 30)
    tube(S, np.stack([-.6 + .42 * np.cos(th), -6.1 + .42 * np.sin(th), np.full_like(th, .01)], 1), .03, hexc("#0a090e"), step=.03)
    quad(S, (-.9, -6.4, .008), (.6, 0, 0), (0, .6, 0), .05, flat(hexc("#1e1b26"), .2), (0, 0, 1), op=.9)
    # lane line, faded
    quad(S, (-9, -8.2, .002), (19, 0, 0), (0, .12, 0), .06, flat(hexc("#8a8270"), .2), (0, 0, 1), op=.5)

    # ---- the pavement and its red curb
    def concrete(a, b, p):
        return hexc("#3d3746")[None, :] * (1 + .18 * noise2(a, b, 1.6, 2))[:, None] * (1 + RNG.normal(0, .08, (len(a), 1)))
    pos = quad(S, (-9, -2.4, .15), (19, 0, 0), (0, 2.4, 0), .07, concrete, (0, 0, 1), op=.84, thick=.006)
    wet(S.parts[-1], pos, .84)
    quad(S, (-9, -2.4, 0), (19, 0, 0), (0, 0, .15), .04, flat(hexc("#7d1a2e"), .1), (0, -1, 0))
    quad(S, (-9, -2.4, .15), (19, 0, 0), (0, .07, 0), .035, flat(hexc("#a3243c"), .1), (0, 0, 1))
    for x in np.arange(-9, 10, 1.6):   # paving joints
        quad(S, (x, -2.33, .152), (.02, 0, 0), (0, 2.3, 0), .03, flat(hexc("#221e2a")), (0, 0, 1), op=.6)

    # ---- the building
    def plaster(a, b, p):
        stains = np.clip(noise2(a, b, 1.1, 5) * .5 + .5, 0, 1)
        streak = (np.sin(a * 9.0) > .93) * np.clip(1 - b / 4, 0, 1) * .25
        base = hexc("#4d4058")[None, :] * (.85 + .3 * stains[:, None]) * (1 - streak[:, None])
        base[b < .5] *= .7
        return base * (1 + RNG.normal(0, .05, (len(a), 1)))
    quad(S, (-6.6, 0, .15), (15.6, 0, 0), (0, 0, 7.8), .085, plaster, (0, -1, 0), op=.98)
    quad(S, (-6.6, 0, .15), (15.6, 0, 0), (0, 0, .45), .05, flat(hexc("#2c2532"), .1), (0, -1, 0))   # plinth
    # the alley on the left: a dark recess, a drainpipe
    quad(S, (-9, 1.6, 0), (2.4, 0, 0), (0, 0, 7.8), .1, flat(hexc("#1a1622"), .1), (0, -1, 0))
    quad(S, (-6.6, 0, 0), (0, 1.6, 0), (0, 0, 7.8), .09, flat(hexc("#2a2232"), .1), (-1, 0, 0))
    tube(S, [(-6.45, -.08, 0), (-6.45, -.08, 7.8)], .06, hexc("#30283a"))
    # the doorway: recessed, purple light inside
    box(S, -4.65, -3.35, 0, .3, .15, 2.35, flat(hexc("#2a1e3e"), .05), .05, "front")
    quad(S, (-4.55, .3, .15), (1.1, 0, 0), (0, 0, 2.1), .05, flat(hexc("#1a1030")), (0, -1, 0),
         emit_fn=lambda a, b, p: np.tile(PURPLE * .55, (len(a), 1)) * (1 - b / 2.4)[:, None], lit=False, mirror=True)
    quad(S, (-4.7, -.02, 2.35), (1.4, 0, 0), (0, 0, .1), .04, flat(hexc("#1c1622")), (0, -1, 0))
    # the awning, corrugated, lit from beneath
    def awning(a, b, p):
        band = (np.floor(a / .14) % 2)[:, None]
        return hexc("#2d3a52")[None, :] * (.75 + .35 * band)
    quad(S, (-5.9, -1.25, 2.4), (3.6, 0, 0), (0, 1.25, .42), .05, awning, (0, -.32, .95), op=.98)
    quad(S, (-5.9, -1.25, 2.38), (3.6, 0, 0), (0, 0, .07), .03, flat(hexc("#1b2233")), (0, -1, 0))
    # the step she sits on, a bag beside her
    box(S, -6.2, -4.8, -.85, 0, .15, .62, lambda a, b, p: concrete(a, b, p) * 1.15, .045)
    blob(S, (-6.0, -.45, .78), (.16, .14, .16), 220, hexc("#3a3022"))
    # the shop window: dark glass, blinds behind, the street in it
    def glass(a, b, p):
        blinds = (np.floor(b / .09) % 2)[:, None]
        return hexc("#14121e")[None, :] * (1 + .5 * blinds)
    quad(S, (-1.3, -.01, 1.0), (4.2, 0, 0), (0, 0, 1.6), .045, glass, (0, -1, 0), op=.98,
         emit_fn=lambda a, b, p: np.outer(np.clip(1 - np.abs(a - 1.2) / 1.6, 0, 1) * .12, PINK))
    quad(S, (-1.38, -.03, .92), (4.36, 0, 0), (0, 0, .08), .03, flat(hexc("#241d2c")), (0, -1, 0))
    # windows upstairs, one warm and awake
    for wx, lit_ in ((-5.2, False), (-.6, True), (2.6, False), (5.6, False)):
        def win(a, b, p, lit_=lit_):
            blinds = (np.floor(b / .1) % 2)[:, None]
            return (hexc("#3a2a1c") if lit_ else hexc("#120f1a"))[None, :] * (1 + .4 * blinds)
        quad(S, (wx, -.01, 3.75), (1.6, 0, 0), (0, 0, 1.4), .05, win, (0, -1, 0), op=.98,
             emit_fn=(lambda a, b, p: np.tile(hexc("#ffb060") * .75, (len(a), 1)) * (np.floor(b / .1) % 2 == 0)[:, None]) if lit_ else None)
        quad(S, (wx - .08, -.05, 3.65), (1.76, 0, 0), (0, 0, .1), .03, flat(hexc("#2b2333")), (0, -1, 0))
    # an air conditioner, a vent, a wire across
    box(S, -5.3, -4.5, -.45, 0, 2.95, 3.45, flat(hexc("#56505e"), .08), .04)
    box(S, 1.0, 1.8, -.35, 0, 3.4, 3.8, flat(hexc("#4a4452"), .08), .04)
    tube(S, [(-6.6, -.1, 6.0), (-3, -.25, 5.6), (1, -.25, 5.75), (8.6, -.1, 6.2)], .018, hexc("#0c0a10"), step=.04)

    # ---- the neon sign, flat on the wall above the door, facing the street
    sx0, sx1, sy0, sy1, sz0, sz1 = -3.05, -2.05, -.16, -.02, 2.75, 5.05
    box(S, sx0, sx1, sy0, sy1, sz0, sz1, flat(hexc("#08060a")), .035, "front left top")
    tube(S, [(sx0 + .2, -.09, sz1), (sx0 + .2, -.09, sz1 + .35)], .018, hexc("#222222"))
    tube(S, [(sx1 - .2, -.09, sz1), (sx1 - .2, -.09, sz1 + .35)], .018, hexc("#222222"))
    glyph = []
    pitch = .13
    for gi, ch in enumerate("3AM"):
        for r, bits in enumerate(dotfont.FONT[ch]):
            for c, bit in enumerate(bits):
                if bit == "1":
                    x = sx0 + (sx1 - sx0) / 2 + (c - 2) * pitch
                    z = sz1 - .22 - (gi * 8 + r) * .085
                    glyph.append((x, sy0 - .02, z))
    gp = np.array(glyph)
    gn = len(gp)
    S.add(gp, np.broadcast_to(np.eye(3), (gn, 3, 3)), np.tile([.05, .015, .034], (gn, 1)), (0, 0, 0), .97, None,
          np.tile(PINK * 2.4 * neon, (gn, 1)), lit=False, mirror=True)
    # its border tube
    tube(S, [(sx0 + .06, sy0 - .015, sz0 + .07), (sx0 + .06, sy0 - .015, sz1 - .07), (sx1 - .06, sy0 - .015, sz1 - .07),
             (sx1 - .06, sy0 - .015, sz0 + .07), (sx0 + .06, sy0 - .015, sz0 + .07)], .02, (0, 0, 0),
         emit=PINK * 1.5 * neon, step=.03, mirror=True)
    glow(S, ((sx0 + sx1) / 2, sy0 - .5, (sz0 + sz1) / 2), (.8, .5, 1.2), PINK * neon, .04, 3)

    # ---- the vending machine, the only bright thing on the block
    vx0, vx1, vy0, vy1, vz0, vz1 = 3.4, 4.3, -.78, -.06, .15, 2.05
    box(S, vx0, vx1, vy0, vy1, vz0, vz1, flat(hexc("#c9d2dc"), .03), .04, "left top")
    def vend_face(a, b, p):
        return np.tile(hexc("#1b2230"), (len(a), 1))
    def vend_emit(a, b, p):
        out = np.tile(VEND * .55, (len(a), 1))
        shelf = ((b > .9) & (b < 1.75))
        rows = (np.floor((b - .9) / .21) % 1 == 0) & shelf
        prod = shelf & ((b - .9) % .21 > .05) & ((a % .15) > .04) & (a > .08) & (a < .82)
        cols = np.array([hexc("#ff5a7a"), hexc("#5affc8"), hexc("#ffd45a"), hexc("#7a9cff")])
        k = (np.floor(a / .15).astype(int) + np.floor(b / .21).astype(int)) % 4
        out[prod] = cols[k[prod]] * 1.1
        out[b < .75] *= .35
        out[(b > .75) & (b < .88)] = hexc("#1a1a22")
        return out * (1 + .1 * rows[:, None] * 0)
    quad(S, (vx0, vy0 - .005, vz0), (vx1 - vx0, 0, 0), (0, 0, vz1 - vz0), .022, vend_face, (0, -1, 0), op=.99,
         emit_fn=vend_emit, mirror=True, lit=False)
    glow(S, (3.85, -1.3, 1.1), (1.0, .8, 1.0), VEND, .05, 2)

    # ---- a street lamp, sodium, its cone full of rain
    tube(S, [(5.9, -2.25, .15), (5.9, -2.25, 6.1), (5.0, -3.2, 5.95)], .06, hexc("#26222c"))
    blob(S, (4.9, -3.3, 5.85), (.2, .13, .07), 80, (0, 0, 0), .95, emit=SODIUM * 2.2)
    for i in range(10):   # the cone of light, as a stack of faint discs
        t = i / 9
        z = 5.7 - t * 5.5
        r = .22 + t * 1.8
        S.add(np.array([[4.9 - t * .7, -3.3 + t * .3, z]]), np.array([np.eye(3)]), np.array([[r, r * .9, .35]]),
              (0, 0, 0), .05, None, np.array([SODIUM * .55]), lit=False)
    glow(S, (4.9, -3.3, 5.75), (.55, .55, .45), SODIUM, .18, 2)

    # ---- the car, an old boxy sedan, parked at the curb
    car(S)
    # ---- her: sitting on the step, hood up, bent over a phone
    girl(S, PHONE)
    # trash bags and a planter
    for c in ((4.7, -.35, .42), (5.15, -.5, .36), (4.95, -.85, .3)):
        blob(S, c, (.3, .26, .27), 260, hexc("#1e1a26"))
    box(S, 7.7, 8.7, -.6, 0, .15, .6, flat(hexc("#3a3440"), .1), .045)
    for i in range(140):
        p = (8.2 + RNG.normal(0, .25), -.3 + RNG.normal(0, .12), .65 + abs(RNG.normal(0, .3)))
        blob(S, p, (.07, .07, .09), 3, hexc("#1f3a2c") * RNG.uniform(.7, 1.3))

    # ---- haze: the air itself is lit
    glow(S, (-2.5, -2.5, 2.0), (3.5, 2.5, 2.5), PINK * neon, .035, 3)
    glow(S, (5.5, -4.0, 2.5), (2.5, 2.5, 3.0), SODIUM, .04, 2)
    glow(S, (0, -6, 4), (9, 6, 4), hexc("#2a2350"), .05, 2)
    return S


def car(S):
    """An 80s three-box sedan, made of a lower body, a glasshouse and wheels."""
    x0, x1, y0, y1 = .4, 4.8, -4.25, -2.55
    paint = hexc("#3c414e")
    def body(a, b, p):
        return np.tile(paint, (len(a), 1)) * (1 + RNG.normal(0, .04, (len(a), 1)))
    # lower body
    box(S, x0, x1, y0, y1, .28, .86, body, .05, "front top left right")
    # bumpers and a dark sill
    quad(S, (x0 - .05, y0 - .02, .3), (x1 - x0 + .1, 0, 0), (0, 0, .12), .03, flat(hexc("#202028")), (0, -1, 0))
    quad(S, (x0 - .05, y0, .28), (0, y1 - y0, 0), (0, 0, .2), .03, flat(hexc("#202028")), (-1, 0, 0))
    # glasshouse: sloped screens front and back, flat roof
    gx0, gx1 = 1.45, 3.75
    def glass(a, b, p):
        """Dark glass with the pink sky caught in its upper half."""
        t = np.clip(b / .5, 0, 1)[:, None]
        return hexc("#0f121c")[None, :] * (1 - t) + hexc("#3a2448")[None, :] * t
    quad(S, (gx0, y0 + .12, .86), (gx1 - gx0, 0, 0), (0, 0, .5), .04, glass, (0, -1, 0), op=.97)   # side windows
    quad(S, (gx0 + .02, y0 + .12, 1.0), (.04, 0, 0), (0, 0, .36), .02, body, (0, -1, 0))
    quad(S, (2.55, y0 + .11, .86), (.08, 0, 0), (0, 0, .5), .02, body, (0, -1, 0))   # the B pillar
    quad(S, (x0 + .1, y0 - .012, .6), (x1 - x0 - .2, 0, 0), (0, 0, .03), .02, flat(hexc("#15161c")), (0, -1, 0))   # crease
    quad(S, (x0 + .1, y0 - .014, .82), (x1 - x0 - .2, 0, 0), (0, 0, .025), .02, flat(hexc("#8a8e9a")), (0, -1, 0))  # chrome
    for sxx in (1.6, 2.6, 3.55):   # door seams
        quad(S, (sxx, y0 - .012, .34), (.02, 0, 0), (0, 0, .48), .02, flat(hexc("#15161c")), (0, -1, 0))
    quad(S, (gx0 - .55, y0 + .12, .86), (.55, 0, .5), (0, y1 - y0 - .24, 0), .04, glass, (-.67, 0, .74), op=.97)  # windscreen
    quad(S, (gx1, y0 + .12, 1.36), (.6, 0, -.5), (0, y1 - y0 - .24, 0), .04, glass, (.64, 0, .77), op=.97)
    quad(S, (gx0, y0 + .12, 1.36), (gx1 - gx0, 0, 0), (0, y1 - y0 - .24, 0), .045, body, (0, 0, 1))   # roof
    quad(S, (x0, y0 - .01, .84), (x1 - x0, 0, 0), (0, 0, .025), .02, flat(hexc("#9a90b8")), (0, -1, 0))
    quad(S, (gx0, y0 + .1, 1.34), (gx1 - gx0, 0, 0), (0, 0, .025), .02, flat(hexc("#9a90b8")), (0, -1, 0))
    # wheels, dark, with a dull rim
    for wx in (1.25, 4.0):
        th = np.linspace(0, 2 * np.pi, 40)
        ring = np.stack([wx + .33 * np.cos(th), np.full_like(th, y0 - .01), .33 + .33 * np.sin(th)], 1)
        tube(S, ring, .07, hexc("#0c0c10"), step=.04)
        blob(S, (wx, y0 - .02, .33), (.2, .03, .2), 90, hexc("#0a0a0e"))
        blob(S, (wx, y0 - .04, .33), (.12, .02, .12), 40, hexc("#6a6e78"))
    # lights: a lit tail lamp, dead headlamps
    blob(S, (x1 + .01, y0 + .25, .7), (.02, .18, .06), 30, (0, 0, 0), .9, emit=hexc("#ff2030") * .9)
    blob(S, (x0 - .01, y0 + .25, .66), (.02, .16, .06), 30, hexc("#c8ccd8"))
    # the shadow it throws on wet road
    quad(S, (x0 - .1, y0 - .2, .003), (x1 - x0 + .2, 0, 0), (0, y1 - y0 + .3, 0), .08, flat(hexc("#06050a")), (0, 0, 1), op=.6)


def girl(S, PHONE):
    """Sitting on the step, hood up, knees together, looking down at a phone."""
    sx, sy, sz, k = -5.45, -.4, .62, 1.3

    def part(off, radii, count, albedo, **kw):
        blob(S, (sx + off[0] * k, sy + off[1] * k, sz + off[2] * k), tuple(r * k for r in radii), count, albedo, **kw)

    coat, hood, skin, red = hexc("#3a2f4a"), hexc("#2a2238"), hexc("#d29a86"), hexc("#a3263c")
    part((0, .02, .32), (.17, .13, .27), 360, coat)                 # torso, bent forward
    part((0, -.1, .72), (.13, .13, .14), 200, hood)                 # hood
    part((0, -.19, .66), (.065, .04, .075), 50, skin)              # face, lit by the phone
    part((-.1, -.24, .08), (.1, .24, .09), 150, red)                # skirt over the thighs
    part((.1, -.24, .08), (.1, .24, .09), 150, red)
    part((-.1, -.5, -.2), (.055, .055, .23), 80, skin * .85)       # shins
    part((.1, -.5, -.2), (.055, .055, .23), 80, skin * .85)
    part((-.1, -.56, -.43), (.07, .11, .05), 40, hexc("#121016"))  # boots
    part((.1, -.56, -.43), (.07, .11, .05), 40, hexc("#121016"))
    part((-.15, -.22, .3), (.06, .2, .07), 80, coat)               # arms to the knees
    part((.15, -.22, .3), (.06, .2, .07), 80, coat)
    part((0, -.4, .36), (.045, .015, .065), 16, (0, 0, 0), op=.95, emit=PHONE * 2.0)   # the phone
    glow(S, (sx, sy - .5 * k, sz + .5 * k), (.3, .3, .3), PHONE, .14, 1)


# ------------------------------------------------------------------ lighting

def light(P):
    alb, nrm, pos = P["albedo"], P["normal"], P["pos"]
    amb = hexc("#26305a") * .85
    acc = np.tile(amb, (len(pos), 1))
    for lp, col, inten, rad, sdir, scos in LIGHTS:
        d = lp - pos
        dist = np.linalg.norm(d, axis=1) + 1e-6
        l = d / dist[:, None]
        has_n = np.linalg.norm(nrm, axis=1) > 0
        ndl = np.where(has_n, np.clip((nrm * l).sum(1), 0, 1) * .85 + .15, .7)
        att = inten / (1 + (dist / rad) ** 2)
        if sdir is not None:
            sd = sdir / np.linalg.norm(sdir)
            cosang = (-l * sd).sum(1)
            att *= np.clip((cosang - scos) / (1 - scos) * 3, 0, 1)
        acc += (att * ndl)[:, None] * col
    lit = alb * acc
    col = np.where(P["lit"][:, None], lit, 0) + P["emit"]
    return col


def with_mirrors(P, col):
    """Wet ground reflects: copy what glows, flip it under the street, dim and stretch it."""
    m = P["mirror"] | (np.max(P["emit"], axis=1) > .3)
    keys = ("pos", "axes", "scale", "opacity")
    R = {k: P[k][m].copy() for k in keys}
    R["pos"][:, 2] = -R["pos"][:, 2] - .02
    flip = np.diag([1, 1, -1])
    R["axes"] = flip @ R["axes"]
    R["scale"] = R["scale"] * [1.2, 1.2, 1.8]
    R["opacity"] = R["opacity"] * .75
    rcol = col[m] * .55
    out = {k: np.concatenate([P[k], R[k]]) for k in keys}
    return out, np.concatenate([col, rcol])


# ------------------------------------------------------------------ camera and rasterizer

class Camera:
    """Orthographic, isometric-ish: looking down at the block from the street side."""

    def __init__(self, w, h, az=20, el=36, target=(-.9, -2.6, 1.9), span=14.2):
        a, e = math.radians(az), math.radians(el)
        f = np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e)])
        r = np.cross(f, [0, 0, 1])
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        self.f, self.r, self.u = f, r, u
        self.w, self.h = w, h
        self.k = w / span
        self.t = np.asarray(target, float)

    def project(self, pos, axes, scale):
        d = pos - self.t
        sx = (d @ self.r) * self.k + self.w / 2
        sy = -(d @ self.u) * self.k + self.h / 2
        depth = d @ self.f
        # 3D covariance, then onto the screen plane
        M = axes * scale[:, None, :]
        cov = M @ np.transpose(M, (0, 2, 1))
        J = np.stack([self.r * self.k, -self.u * self.k])
        c2 = np.einsum("ij,njk,lk->nil", J, cov, J)
        c2[:, 0, 0] += .3
        c2[:, 1, 1] += .3
        return sx, sy, depth, c2


@njit(parallel=True, fastmath=True)
def _raster(px, py, ca, cb, cc, rad, col, alpha, order, W, H, strips):
    img = np.zeros((H, W, 3))
    for s in prange(strips):
        y0 = s * H // strips
        y1 = (s + 1) * H // strips
        for k in range(order.shape[0]):
            i = order[k]
            r = rad[i]
            if py[i] + r < y0 or py[i] - r >= y1:
                continue
            xa = max(0, int(px[i] - r))
            xb = min(W - 1, int(px[i] + r) + 1)
            ya = max(y0, int(py[i] - r))
            yb = min(y1 - 1, int(py[i] + r) + 1)
            for y in range(ya, yb + 1):
                dy = y + .5 - py[i]
                for x in range(xa, xb + 1):
                    dx = x + .5 - px[i]
                    pw = -.5 * (ca[i] * dx * dx + 2 * cb[i] * dx * dy + cc[i] * dy * dy)
                    if pw < -4.5:
                        continue
                    a = alpha[i] * math.exp(pw)
                    if a > .99:
                        a = .99
                    if a < .004:
                        continue
                    img[y, x, 0] = img[y, x, 0] * (1 - a) + col[i, 0] * a
                    img[y, x, 1] = img[y, x, 1] * (1 - a) + col[i, 1] * a
                    img[y, x, 2] = img[y, x, 2] * (1 - a) + col[i, 2] * a
    return img


def render(G, col, cam):
    sx, sy, depth, c2 = cam.project(G["pos"], G["axes"], G["scale"])
    det = c2[:, 0, 0] * c2[:, 1, 1] - c2[:, 0, 1] ** 2
    ca, cb, cc = c2[:, 1, 1] / det, -c2[:, 0, 1] / det, c2[:, 0, 0] / det
    mid = (c2[:, 0, 0] + c2[:, 1, 1]) / 2
    lam = mid + np.sqrt(np.maximum(mid ** 2 - det, .1))
    rad = 3 * np.sqrt(lam)
    order = np.argsort(-depth).astype(np.int64)   # far to near
    img = _raster(sx, sy, ca, cb, cc, rad, np.ascontiguousarray(col), G["opacity"].astype(float), order,
                  cam.w, cam.h, 32)
    return img


# ------------------------------------------------------------------ rain and the finish

def steam_layer(t, base=(-.6, -6.1, 0), n=26, seed=4):
    """Soft puffs rising out of a manhole, fading as they climb; loops with the clip."""
    r = np.random.default_rng(seed)
    ph = (r.uniform(0, 1, n) + t) % 1
    pos = np.stack([base[0] + r.normal(0, .18, n) + ph * .7, base[1] + r.normal(0, .15, n), base[2] + ph * 2.4], 1)
    s = (.12 + ph * .4)[:, None] * [1, 1, 1.3]
    op = .09 * np.sin(np.pi * ph) ** 2
    col = np.tile(hexc("#8a6aa8") * .7, (n, 1))
    return {"pos": pos, "axes": np.broadcast_to(np.eye(3), (n, 3, 3)), "scale": s, "opacity": op}, col


def splash_layer(f, n=40, seed=17):
    """Drops hitting the wet road: a new handful every frame."""
    r = np.random.default_rng(seed + f)
    x, y = r.uniform(-8, 8, n), r.uniform(-11, -.2, n)
    z = np.where(y > -2.4, .16, .01)
    pos = np.stack([x, y, z], 1)
    col = np.tile(hexc("#b8b0e0") * .6, (n, 1))
    return {"pos": pos, "axes": np.broadcast_to(np.eye(3), (n, 3, 3)), "scale": np.tile([.05, .05, .01], (n, 1)),
            "opacity": np.full(n, .5)}, col


def rain_layer(cam, t, n=850, seed=9):
    """Streaks falling through the lit air, looping exactly once over the clip."""
    r = np.random.default_rng(seed)
    x = r.uniform(-9, 10, n)
    y = r.uniform(-12, 0, n)
    zspan = 9.0
    z0 = r.uniform(0, zspan, n)
    turns = r.integers(2, 4, n)
    z = (z0 - t * turns * zspan) % zspan
    pos = np.stack([x, y, z], 1)
    fall = np.array([.18, 0, -1.0])
    fall /= np.linalg.norm(fall)
    a = np.cross(fall, [0, 1, 0])
    a /= np.linalg.norm(a)
    b = np.cross(fall, a)
    axes = np.broadcast_to(np.stack([fall, a, b], -1), (n, 3, 3))
    scale = np.tile([.12, .006, .006], (n, 1))
    # each drop takes the colour of whatever light it falls through
    col = np.tile(hexc("#6a6a90") * .3, (n, 1))
    for lp, lc, inten, rad, sdir, scos in LIGHTS:
        d = np.linalg.norm(pos - lp, axis=1)
        att = inten / (1 + (d / (rad * 1.1)) ** 2) * .55
        if sdir is not None:
            l = (pos - lp) / d[:, None]
            att *= np.clip(((l * (sdir / np.linalg.norm(sdir))).sum(1) - scos) / (1 - scos) * 3, 0, 1) * 1.6
        col += att[:, None] * lc
    return {"pos": pos, "axes": axes, "scale": scale, "opacity": np.full(n, .38)}, col


def finish(img, scale):
    """Bloom, a soft tone curve, a little vignette; then hard pixels."""
    from scipy import ndimage
    bright = np.clip(img - 1.0, 0, None)
    bloom = np.stack([ndimage.gaussian_filter(bright[..., c], 6) for c in range(3)], -1)
    bloom2 = np.stack([ndimage.gaussian_filter(bright[..., c], 20) for c in range(3)], -1)
    out = img + bloom * .8 + bloom2 * .5
    out = out / (1 + out * .35)
    h, w = out.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    vig = 1 - .35 * (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) ** 1.4
    out *= vig[..., None]
    out = np.clip(out * 1.2, 0, 1)
    # down to the pixel grid: average blocks, then blow back up with hard edges
    hh, ww = h // scale, w // scale
    small = out[:hh * scale, :ww * scale].reshape(hh, scale, ww, scale, 3).mean((1, 3))
    return small


def to_image(small, up):
    from PIL import Image
    im = Image.fromarray((small * 255).astype(np.uint8))
    return im.resize((im.width * up, im.height * up), Image.NEAREST)


# ------------------------------------------------------------------ export

def write_ply(G, col, path):
    """A standard 3DGS .ply: position, DC colour, logit opacity, log scales, quaternion."""
    from scipy.spatial.transform import Rotation
    C0 = 0.28209479177387814
    n = len(G["pos"])
    R = G["axes"].copy()
    det = np.linalg.det(R)
    R[det < 0, :, 2] *= -1
    q = Rotation.from_matrix(R).as_quat()          # x, y, z, w
    q = q[:, [3, 0, 1, 2]]
    fdc = (np.clip(col, 0, 1) - .5) / C0
    op = np.clip(G["opacity"], 1e-4, 1 - 1e-4)
    logit = np.log(op / (1 - op))
    sc = np.log(np.maximum(G["scale"], 1e-5))
    props = ["x", "y", "z", "f_dc_0", "f_dc_1", "f_dc_2", "opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3"]
    data = np.concatenate([G["pos"], fdc, logit[:, None], sc, q], 1).astype("<f4")
    head = "ply\nformat binary_little_endian 1.0\nelement vertex %d\n" % n + "".join(f"property float {p}\n" for p in props) + "end_header\n"
    with open(path, "wb") as f:
        f.write(head.encode())
        f.write(data.tobytes())


def main():
    still = "--still" in sys.argv
    SS, PIX = 3, 3                       # supersample, then pixel size in the output
    W, H = 320 * SS, 180 * SS
    cam = Camera(W, H)
    frames_out = []
    scenes = {}
    for on in (True, False):
        S = build(on)
        P = S.merged()
        col = light(P)
        G, gcol = with_mirrors(P, col)
        scenes[on] = (G, gcol, [l for l in LIGHTS])
        if on:
            print(f"{len(P['pos'])} gaussians, {len(G['pos'])} with reflections")
            if not still:
                write_ply({k: P[k] for k in ("pos", "axes", "scale", "opacity")}, col, ROOT / "art" / "street.ply")
    bases = {}
    for on, (G, gcol, lights) in scenes.items():
        bases[on] = (G, gcol)
    N = 1 if still else 24
    flicker = {9, 10, 17}
    from PIL import Image
    for f in range(N):
        on = f not in flicker
        G, gcol = bases[on]
        LIGHTS[:] = scenes[on][2]
        layers = [rain_layer(cam, f / max(N, 1)), steam_layer(f / max(N, 1)), splash_layer(f)]
        allG = {k: np.concatenate([G[k]] + [lg[k] for lg, _ in layers]) for k in ("pos", "axes", "scale", "opacity")}
        img = render(allG, np.concatenate([gcol] + [lc for _, lc in layers]), cam)
        small = finish(img, SS)
        im = Image.fromarray((small * 255).astype(np.uint8))
        frames_out.append(im.resize((im.width * PIX, im.height * PIX), Image.NEAREST))
        print("frame", f)
    if still:
        out = ROOT / "build" / "street_still.png"
        out.parent.mkdir(exist_ok=True)
        frames_out[0].save(out)
        print(out)
        return
    out = ROOT / "assets" / "street.webp"
    frames_out[0].save(out, save_all=True, append_images=frames_out[1:], duration=83, loop=0, lossless=True, quality=100, method=4)
    print(out, out.stat().st_size / 1e6, "MB")


if __name__ == "__main__":
    main()
