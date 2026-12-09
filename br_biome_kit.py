"""
br_biome_kit.py - Modular 4-Biome Battle Royale Asset Kit for Kin Dynasty.

Run from Blender's Scripting tab (Blender 3.6+). Builds 24 origin-centred pieces,
one mesh each, transforms applied, per-corner vertex colours wired into the
Principled BSDF Base Color, laid out in a showcase grid (one row per collection).
Exports ~/br_biome_kit.glb as an UNCOMPRESSED GLB (no Draco). 1 unit = 1 m.
"""

import math
import os
import random

import bpy

TAU = math.tau
EXPORT_PATH = os.path.join(os.path.expanduser("~"), "br_biome_kit.glb")
TRI_BUDGET = 40000
SIZE_BUDGET_MB = 2.5
GRID_DX, GRID_DY = 60.0, 80.0
ROW = {"Core": 0, "NW": 1, "NE": 2, "SW": 3, "SE": 4}

# ----------------------------------------------------------------- palette
# name: vertex colour RGB (linear-ish). Every material is one Principled BSDF whose
# Base Color is fed by the painted vertex colour, so colours survive the GLB export.
PAL = {
    "stone": (0.52, 0.50, 0.47), "stone_dark": (0.30, 0.30, 0.33),
    "stone_light": (0.72, 0.70, 0.66), "stone_smooth": (0.62, 0.62, 0.66),
    "marble": (0.86, 0.85, 0.82), "marble_dark": (0.26, 0.28, 0.36),
    "gold": (0.88, 0.68, 0.28), "iron": (0.16, 0.16, 0.18), "water": (0.20, 0.45, 0.60),
    "sand": (0.80, 0.70, 0.50), "basalt": (0.30, 0.36, 0.46), "basalt_top": (0.46, 0.52, 0.62),
    "basalt_dark": (0.20, 0.24, 0.32), "wood": (0.42, 0.28, 0.15), "bark": (0.30, 0.22, 0.16),
    "indigo_bark": (0.16, 0.12, 0.30), "moss": (0.30, 0.52, 0.18), "leaf_green": (0.20, 0.50, 0.18),
    "leaf_light": (0.56, 0.78, 0.24), "rock_blue": (0.40, 0.45, 0.52),
    "canopy_indigo": (0.28, 0.22, 0.52), "canopy_purple": (0.50, 0.32, 0.70),
    "tendril": (0.85, 0.30, 0.80), "fungus_orange": (0.92, 0.44, 0.20),
    "fungus_red": (0.70, 0.12, 0.14), "fungus_gill": (0.92, 0.84, 0.70),
    "willow": (0.50, 0.80, 0.28), "willow_dark": (0.30, 0.60, 0.18),
    "bio_cyan": (0.35, 0.95, 1.00), "bio_magenta": (0.95, 0.30, 0.85),
    "cactus": (0.30, 0.62, 0.30), "terracotta": (0.72, 0.36, 0.22),
    "terracotta_light": (0.88, 0.56, 0.36), "sandstone": (0.84, 0.66, 0.44),
    "sandstone_moss": (0.42, 0.60, 0.30), "horn": (0.22, 0.20, 0.34), "horn_tip": (0.40, 0.36, 0.56),
    "obsidian": (0.22, 0.14, 0.30), "violet_stone": (0.26, 0.22, 0.36),
    "rune_violet": (0.55, 0.30, 1.00), "cyan_glow": (0.25, 0.95, 1.00), "window": (0.06, 0.07, 0.10),
}
ROUGH = {k: 0.85 for k in PAL}
ROUGH.update({"marble": 0.55, "marble_dark": 0.55, "gold": 0.35, "iron": 0.55, "water": 0.2,
              "cyan_glow": 0.2, "bio_cyan": 0.2, "bio_magenta": 0.25, "rune_violet": 0.2,
              "tendril": 0.4, "stone_smooth": 0.7})
EMIT = {"cyan_glow": ((0.25, 0.95, 1.0), 6.0), "bio_cyan": ((0.35, 0.95, 1.0), 3.0),
        "bio_magenta": ((0.95, 0.30, 0.85), 2.0), "rune_violet": ((0.55, 0.30, 1.0), 4.0),
        "tendril": ((0.95, 0.30, 0.85), 1.0)}
STRIPE = {"terracotta": ("terracotta", "terracotta_light")}
STONE_LIKE = {"stone", "stone_dark", "stone_light", "stone_smooth", "basalt", "basalt_dark",
              "sandstone", "terracotta", "rock_blue", "obsidian", "violet_stone", "marble",
              "marble_dark", "horn", "horn_tip", "sand", "stone"}


# ================================================================ geometry kit
class MB:
    """Mesh builder: welded vertices, n-gon faces, one material key per face."""

    def __init__(self):
        self.v, self.f, self.m, self._k = [], [], [], {}

    def vid(self, p):
        k = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
        i = self._k.get(k)
        if i is None:
            i = len(self.v)
            self.v.append((float(p[0]), float(p[1]), float(p[2])))
            self._k[k] = i
        return i

    def face(self, pts, mat):
        ids = []
        for p in pts:
            i = self.vid(p)
            if not ids or ids[-1] != i:
                ids.append(i)
        if len(ids) > 1 and ids[0] == ids[-1]:
            ids.pop()
        if len(ids) >= 3 and len(set(ids)) >= 3:
            self.f.append(ids)
            self.m.append(mat)

    def tris(self):
        return sum(len(f) - 2 for f in self.f)


def newell(pts):
    nx = ny = nz = 0.0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return nx, ny, nz


def solid(mb, faces):
    """Closed or near-closed shape whose faces are already consistently wound.
    Orientation is fixed globally from the signed volume."""
    vol = 0.0
    for pts, _ in faces:
        n, p = newell(pts), pts[0]
        vol += n[0] * p[0] + n[1] * p[1] + n[2] * p[2]
    for pts, m in faces:
        if m is not None:
            mb.face(list(reversed(pts)) if vol < 0 else pts, m)


def prism(mb, ring, w, mat_bot, mat_top, mat_side):
    q = [(x + w[0], y + w[1], z + w[2]) for x, y, z in ring]
    faces = [(list(reversed(ring)), mat_bot), (list(q), mat_top)]
    n = len(ring)
    for i in range(n):
        j = (i + 1) % n
        faces.append(([ring[i], ring[j], q[j], q[i]], mat_side))
    solid(mb, faces)


def loft(mb, rings, mat_side, mat_top=None, mat_bot=None):
    faces = []
    for a, b in zip(rings, rings[1:]):
        n = len(a)
        for i in range(n):
            j = (i + 1) % n
            faces.append(([a[i], a[j], b[j], b[i]], mat_side))
    faces.append((list(reversed(rings[0])), mat_bot))
    faces.append((list(rings[-1]), mat_top))
    solid(mb, faces)


def pyramid(mb, ring, apex, mat_base, mat_side):
    n = len(ring)
    faces = [(list(reversed(ring)), mat_base)]
    for i in range(n):
        faces.append(([ring[i], ring[(i + 1) % n], apex], mat_side))
    solid(mb, faces)


def cuboid(mb, C, m):
    """C: 8 corners indexed bx + 2*by + 4*bz. m: (x0, x1, y0, y1, z0, z1) materials."""
    quads = [((0, 1, 3, 2), m[4]), ((4, 5, 7, 6), m[5]), ((0, 1, 5, 4), m[2]),
             ((2, 3, 7, 6), m[3]), ((0, 2, 6, 4), m[0]), ((1, 3, 7, 5), m[1])]
    cc = [sum(p[k] for p in C) / 8.0 for k in range(3)]
    for idx, mat in quads:
        if mat is None:
            continue
        pts = [C[i] for i in idx]
        n = newell(pts)
        fc = [sum(p[k] for p in pts) / 4.0 - cc[k] for k in range(3)]
        mb.face(pts[::-1] if n[0] * fc[0] + n[1] * fc[1] + n[2] * fc[2] < 0 else pts, mat)


def box(mb, x0, y0, z0, x1, y1, z1, side, top=None, bot="same"):
    C = [(x1 if i & 1 else x0, y1 if i & 2 else y0, z1 if i & 4 else z0) for i in range(8)]
    cuboid(mb, C, (side, side, side, side, side if bot == "same" else bot, top or side))


def obox(mb, c, d, L, W, T, side, top=None, bot="same"):
    """Box with length L along d, width W, thickness T (vertical when d is horizontal)."""
    dl = math.sqrt(sum(x * x for x in d))
    d = [x / dl for x in d]
    u = [d[1] * 1.0, -d[0] * 1.0, 0.0]                    # d x up
    if math.sqrt(sum(x * x for x in u)) < 1e-6:
        u = [1.0, 0.0, 0.0]
    lu = math.sqrt(sum(x * x for x in u))
    u = [x / lu for x in u]
    v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    C = []
    for i in range(8):
        sa = 1 if i & 1 else -1
        sb = 1 if i & 2 else -1
        sc = 1 if i & 4 else -1
        C.append(tuple(c[k] + sa * L / 2 * d[k] + sb * W / 2 * u[k] + sc * T / 2 * v[k] for k in range(3)))
    cuboid(mb, C, (side, side, side, side, side if bot == "same" else bot, top or side))


def extrude(mb, poly, o, U, V, D, side, end):
    base = [tuple(o[i] + u * U[i] + v * V[i] for i in range(3)) for u, v in poly]
    top = [tuple(p[i] + D[i] for i in range(3)) for p in base]
    n = len(base)
    faces = [(list(reversed(base)), end), (list(top), end)]
    for i in range(n):
        j = (i + 1) % n
        faces.append(([base[i], base[j], top[j], top[i]], side))
    solid(mb, faces)


def circle_ring(cx, cy, z, r, n, phase=0.0):
    return [(cx + r * math.cos(phase + TAU * i / n), cy + r * math.sin(phase + TAU * i / n), z)
            for i in range(n)]


def square_ring(cx, cy, z, hw):
    return [(cx - hw, cy - hw, z), (cx + hw, cy - hw, z), (cx + hw, cy + hw, z), (cx - hw, cy + hw, z)]


def cylinder(mb, cx, cy, z0, z1, r, n, top, side, bot=None):
    prism(mb, circle_ring(cx, cy, z0, r, n), (0, 0, z1 - z0), bot, top, side)


def annulus_flat(mb, r0, r1, z, segs, mat, cx=0.0, cy=0.0):
    for i in range(segs):
        a, b = TAU * i / segs, TAU * (i + 1) / segs
        mb.face([(cx + r1 * math.cos(a), cy + r1 * math.sin(a), z),
                 (cx + r1 * math.cos(b), cy + r1 * math.sin(b), z),
                 (cx + r0 * math.cos(b), cy + r0 * math.sin(b), z),
                 (cx + r0 * math.cos(a), cy + r0 * math.sin(a), z)], mat)


def annulus(mb, r0, r1, z0, z1, segs, m_top, m_side, m_bot=None):
    def P(r, a, z):
        return (r * math.cos(a), r * math.sin(a), z)
    faces = []
    for i in range(segs):
        a, b = TAU * i / segs, TAU * (i + 1) / segs
        faces += [([P(r1, a, z1), P(r1, b, z1), P(r0, b, z1), P(r0, a, z1)], m_top),
                  ([P(r0, a, z0), P(r0, b, z0), P(r1, b, z0), P(r1, a, z0)], m_bot),
                  ([P(r1, a, z0), P(r1, b, z0), P(r1, b, z1), P(r1, a, z1)], m_side),
                  ([P(r0, b, z0), P(r0, a, z0), P(r0, a, z1), P(r0, b, z1)], m_side)]
    solid(mb, faces)


def sector(mb, r0, r1, a0, a1, z0, z1, segs, m_top, m_side, m_bot=None):
    angs = [a0 + (a1 - a0) * i / segs for i in range(segs + 1)]
    ring = [(r1 * math.cos(a), r1 * math.sin(a), z0) for a in angs]
    ring += [(r0 * math.cos(a), r0 * math.sin(a), z0) for a in reversed(angs)]
    prism(mb, ring, (0, 0, z1 - z0), m_bot, m_top, m_side)


def ring_at(p, d, r, n=5):
    """Ring of n points of radius r around p, perpendicular to direction d."""
    l = math.sqrt(sum(c * c for c in d))
    d = [c / l for c in d]
    ref = (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)
    u = [d[1] * ref[2] - d[2] * ref[1], d[2] * ref[0] - d[0] * ref[2], d[0] * ref[1] - d[1] * ref[0]]
    lu = math.sqrt(sum(c * c for c in u))
    u = [c / lu for c in u]
    v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    return [tuple(p[k] + r * (math.cos(TAU * i / n) * u[k] + math.sin(TAU * i / n) * v[k]) for k in range(3))
            for i in range(n)]


def tube(mb, path, radii, mat, n=6, end=None):
    rings = []
    for i, p in enumerate(path):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, len(path) - 1)]
        rings.append(ring_at(p, [b[k] - a[k] for k in range(3)], radii[i], n))
    loft(mb, rings, mat, end, end)


def ico(sub=1):
    t = (1 + math.sqrt(5)) / 2
    V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
         (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    F = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4],
         [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8],
         [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]]
    V = [tuple(c / math.sqrt(sum(q * q for q in v)) for c in v) for v in V]
    for _ in range(sub):
        cache, nf = {}, []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache:
                p = [(V[a][i] + V[b][i]) / 2 for i in range(3)]
                l = math.sqrt(sum(c * c for c in p))
                V.append(tuple(c / l for c in p))
                cache[k] = len(V) - 1
            return cache[k]
        for a, b, c in F:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]]
        F = nf
    return V, F


def blob(mb, c, r, rnd, mat, squash=0.8, jit=0.15):
    V, F = ico(1)
    pts = [(c[0] + x * r * (1 + rnd.uniform(-jit, jit)), c[1] + y * r * (1 + rnd.uniform(-jit, jit)),
            c[2] + z * r * squash * (1 + rnd.uniform(-jit, jit))) for x, y, z in V]
    solid(mb, [([pts[i] for i in f], mat) for f in F])


def xform(p, rot=0.0, tilt=0.0, t=(0.0, 0.0, 0.0), s=1.0):
    x, y, z = p[0] * s, p[1] * s, p[2] * s
    ct, st = math.cos(tilt), math.sin(tilt)
    y, z = y * ct - z * st, y * st + z * ct          # tilt about local X
    c, sn = math.cos(rot), math.sin(rot)
    x, y = x * c - y * sn, x * sn + y * c            # yaw about Z
    return (x + t[0], y + t[1], z + t[2])


def place(dst, src, x, y, z, rot=0.0, tilt=0.0, scale=1.0):
    for f, m in zip(src.f, src.m):
        dst.face([xform(src.v[i], rot, tilt, (x, y, z), scale) for i in f], m)


def chain(mb, p0, p1, mat, n=7, sag=0.3):
    pts = []
    for i in range(n + 1):
        t = i / n
        q = [p0[k] + (p1[k] - p0[k]) * t for k in range(3)]
        q[2] -= sag * 4 * t * (1 - t)                 # simple catenary sag
        pts.append(tuple(q))
    for a, b in zip(pts, pts[1:]):
        d = [b[k] - a[k] for k in range(3)]
        L = math.sqrt(sum(c * c for c in d))
        c = [(a[k] + b[k]) / 2 for k in range(3)]
        obox(mb, c, d, L * 1.1, 0.05, 0.12, mat)


def lin(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def _hash(x, y, z):
    return (math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453) % 1.0


def paint(mat, p):
    """Per-corner colour: stripes for mesas, grime at stone bases, hash variation."""
    x, y, z = p
    c = PAL[mat]
    if mat in STRIPE:
        a, b = STRIPE[mat]
        c = PAL[a] if int(math.floor(z / 0.7)) % 2 == 0 else PAL[b]
    k = 0.92 + 0.16 * _hash(round(x, 2), round(y, 2), round(z, 2))
    if mat in STONE_LIKE:
        k *= 1.0 - 0.30 * max(0.0, 1.0 - z / 1.2)
    if mat in EMIT:
        k = 1.0
    return (min(1.0, c[0] * k), min(1.0, c[1] * k), min(1.0, c[2] * k), 1.0)


# ================================================================ core pieces
def p_colosseum():
    """Center_Colosseum: 44 m elevated duel arena with recessed ring and 4 bridges."""
    mb = MB()
    annulus_flat(mb, 7.5, 21.2, -1.2, 40, "sand")                  # recessed sand ring
    cylinder(mb, 0, 0, -1.2, 0.6, 7.5, 32, "marble", "stone")      # raised duel dais
    annulus_flat(mb, 4.9, 5.4, 0.62, 32, "marble_dark")
    annulus_flat(mb, 1.8, 2.2, 0.62, 24, "gold")
    for k in range(4):                                             # perimeter wall, 4 gate gaps
        a0, a1 = math.radians(k * 90 + 8), math.radians((k + 1) * 90 - 8)
        sector(mb, 19.5, 22.0, a0, a1, -1.2, 2.4, 6, "stone_light", "stone")
    for k in range(4):                                             # cardinal bridges across the ring
        a = math.radians(k * 90)
        obox(mb, (13.5 * math.cos(a), 13.5 * math.sin(a), -0.3), (math.cos(a), math.sin(a), 0),
             14.0, 4.0, 1.8, "stone", "marble", "stone")
    return mb


def p_chained_monolith():
    """Shrine_Chained_Monolith: basin on a cracked dais, 3 leaning pillars, floating shard, chains."""
    mb = MB()
    cylinder(mb, 0, 0, 0.0, 0.6, 2.6, 8, "stone_light", "stone")   # dais
    annulus(mb, 1.2, 1.9, 0.6, 1.5, 16, "stone_light", "stone")    # basin rim
    annulus_flat(mb, 0.0, 1.2, 1.25, 16, "water")                  # basin water
    lean, PH = 0.2, 4.8
    tops = []
    for a_deg in (90, 210, 330):
        a = math.radians(a_deg)
        pil = MB()
        loft(pil, [circle_ring(0, 0, 0, 0.55, 8), circle_ring(0, 0, PH, 0.42, 8)],
             "stone_dark", "stone_dark", "stone")
        cx, cy = 3.6 * math.cos(a), 3.6 * math.sin(a)
        place(mb, pil, cx, cy, 0.6, rot=a - math.pi / 2, tilt=lean)
        tops.append(xform((0, 0, PH), a - math.pi / 2, lean, (cx, cy, 0.6)))
    shard = MB()                                                   # floating pointed monolith
    loft(shard, [circle_ring(0, 0, 0, 0.9, 8, 0.2), circle_ring(0, 0, 2.0, 0.55, 8, 0.2)],
         "basalt", None, "basalt_dark")
    pyramid(shard, circle_ring(0, 0, 2.0, 0.55, 8, 0.2), (0, 0, 3.2), "basalt_top", "basalt")
    place(mb, shard, 0, 0, 3.1, rot=0.3, tilt=0.12)
    for (a_deg, top) in zip((90, 210, 330), tops):
        a = math.radians(a_deg)
        chain(mb, top, (0.6 * math.cos(a), 0.6 * math.sin(a), 4.6), "iron", n=8, sag=0.6)
    return mb


def p_brazier():
    """Shrine_Brazier: tapered basalt pillar with a glowing cyan flame."""
    mb = MB()
    box(mb, -0.8, -0.8, 0.0, 0.8, 0.8, 0.5, "stone_dark", "stone_light")
    loft(mb, [square_ring(0, 0, 0.5, 0.9), square_ring(0, 0, 4.6, 0.55)], "basalt", "basalt_top", "basalt_dark")
    cylinder(mb, 0, 0, 4.6, 4.8, 0.7, 8, "iron", "iron")
    pyramid(mb, circle_ring(0, 0, 4.8, 0.5, 6), (0, 0, 6.4), "cyan_glow", "cyan_glow")
    pyramid(mb, circle_ring(0, 0, 4.8, 0.3, 5, 0.3), (0, 0, 5.9), "cyan_glow", "cyan_glow")
    return mb


def p_watchtower():
    """Tower_Watchtower: octagonal stone tower, 11 m, crenellated roof, wrap-around stairs."""
    mb = MB()
    TOPZ = 9.8
    loft(mb, [circle_ring(0, 0, 0, 3.0, 8, 0.39), circle_ring(0, 0, TOPZ, 2.8, 8, 0.39)],
         "stone", "stone_light", "stone_dark")
    box(mb, -0.55, -3.0, 0.0, 0.55, -2.7, 2.4, "window")           # arched doorway (dark)
    for k in range(8):                                             # crenellations
        a = 0.39 + k * math.pi / 4
        obox(mb, (2.7 * math.cos(a), 2.7 * math.sin(a), TOPZ + 0.6), (math.cos(a), math.sin(a), 0),
             0.7, 0.7, 1.2, "stone_light", "stone_light", None)
    for z in (3.0, 6.0):                                           # timber beams
        for k in range(8):
            a = 0.39 + k * math.pi / 4
            obox(mb, (3.15 * math.cos(a), 3.15 * math.sin(a), z), (math.cos(a), math.sin(a), 0),
                 0.9, 0.28, 0.28, "wood")
    N = 17                                                         # wrap-around stone stairs
    for k in range(N):
        h = TOPZ * (k + 1) / N
        a = math.radians(-30) + k * 0.36
        obox(mb, (3.7 * math.cos(a), 3.7 * math.sin(a), h / 2), (-math.sin(a), math.cos(a), 0),
             1.3, 1.0, h, "stone_light", "stone_light", "stone_dark")
    return mb


def p_wallrun_slab():
    """WallRun_Parkour_Slab: 12 x 4.5 x 0.7 m flat-faced slab with chamfered top edges."""
    mb = MB()
    poly = [(-0.35, 0.0), (0.35, 0.0), (0.35, 4.2), (0.2, 4.5), (-0.2, 4.5), (-0.35, 4.2)]
    extrude(mb, poly, (-6.0, 0.0, 0.0), (0, 1, 0), (0, 0, 1), (12.0, 0, 0), "stone_smooth", "stone_smooth")
    return mb


# ================================================================ NW - Emerald Highlands
def p_crystal_bridge():
    """NW_Crystal_Bridge_Span: fractured 16 x 8 m bridge, gold trim, cyan crystals, 4 pillars."""
    mb = MB()
    for k in range(4):
        x0, x1 = -8 + 4 * k + 0.12, -8 + 4 * (k + 1) - 0.12
        box(mb, x0, -1.6, 7.2, x1, 1.6, 8.0, "stone", "stone_light", "stone_dark")
        box(mb, x0, -1.7, 8.0, x1, -1.5, 8.12, "gold")
        box(mb, x0, 1.5, 8.0, x1, 1.7, 8.12, "gold")
        for y in (-1.2, 1.2):
            pyramid(mb, square_ring(x0 + 0.5, y, 8.12, 0.16), (x0 + 0.5, y, 8.8), "cyan_glow", "cyan_glow")
    for x in (-6, -2, 2, 6):                                       # WallRun_NW_Pillar
        box(mb, x - 1.1, -1.1, 0.0, x + 1.1, 1.1, 0.5, "stone_dark", "stone")
        loft(mb, [square_ring(x, 0, 0.5, 0.8), square_ring(x, 0, 7.2, 0.7)], "stone", "stone_light", None)
    return mb


def p_floating_ruin():
    """NW_Floating_Pillar_Ruin: L-shaped platform, severed pillar, cyan-glowing floating chunk."""
    mb = MB()
    box(mb, -5.0, -5.0, -0.8, 5.0, -1.0, 0.6, "stone_dark", "stone_light")
    box(mb, -5.0, -1.0, -0.8, -1.0, 5.0, 0.6, "stone_dark", "stone_light")
    jag = [(x, y, z + (0.5 if i % 2 else 0.0)) for i, (x, y, z) in enumerate(circle_ring(1.5, -2.5, 3.6, 0.85, 8))]
    loft(mb, [circle_ring(1.5, -2.5, 0.6, 0.9, 8), circle_ring(1.5, -2.5, 3.0, 0.85, 8), jag],
         "stone", "stone_light", "stone_dark")
    cx, cy = 1.8, -2.2
    loft(mb, [circle_ring(cx, cy, 5.2, 1.0, 7, 0.4), circle_ring(cx, cy, 5.8, 1.1, 7, 0.4)],
         "stone_dark", None, "stone")
    loft(mb, [circle_ring(cx, cy, 5.8, 1.1, 7, 0.4), circle_ring(cx, cy, 6.2, 1.1, 7, 0.4)],
         "cyan_glow", None, None)
    loft(mb, [circle_ring(cx, cy, 6.2, 1.1, 7, 0.4), circle_ring(cx, cy, 6.9, 0.8, 7, 0.4)],
         "stone_dark", "stone_light", None)
    return mb


def p_rune_altar():
    """NW_Rune_Altar_Block: 2.5 m carved knotwork pedestal with glowing rune corners."""
    mb = MB()
    box(mb, -1.2, -1.2, 0.0, 1.2, 1.2, 0.4, "stone_dark", "stone")
    box(mb, -0.95, -0.95, 0.4, 0.95, 0.95, 0.8, "stone", "stone")
    loft(mb, [square_ring(0, 0, 0.8, 0.85), square_ring(0, 0, 2.1, 0.65)], "stone", None, "stone_dark")
    box(mb, -0.85, -0.85, 2.1, 0.85, 0.85, 2.5, "stone_light", "stone_light")
    for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):              # carved knotwork on each face
        tx, ty = -ny, nx
        for ox, oz in ((0.28, 0.0), (-0.28, 0.0), (0.0, 0.22), (0.0, -0.22)):
            c = (nx * 0.8 + tx * ox, ny * 0.8 + ty * ox, 1.4 + oz)
            obox(mb, c, (tx, ty, 0), 0.18, 0.12, 0.18, "stone_dark")
    for sx in (-1, 1):                                             # glowing rune corners
        for sy in (-1, 1):
            box(mb, sx * 1.05 - 0.08, sy * 1.05 - 0.08, 0.4, sx * 1.05 + 0.08, sy * 1.05 + 0.08, 0.6,
                "rune_violet")
    return mb


def p_sunken_courtyard():
    """NW_Sunken_Courtyard: 22 x 22 m courtyard recessed 3 m, tiled floor, stair, 4 pillars."""
    mb = MB()
    H, I = 11.0, 9.5
    box(mb, -H, -H, -3.0, H, -I, 0.0, "stone", "stone_light")       # rim south
    box(mb, -H, I, -3.0, H, H, 0.0, "stone", "stone_light")         # rim north
    box(mb, I, -I, -3.0, H, I, 0.0, "stone", "stone_light")         # rim east
    box(mb, -H, -I, -3.0, -I, -2.0, 0.0, "stone", "stone_light")    # rim west (stair gap at y -2..2)
    box(mb, -H, 2.0, -3.0, -I, I, 0.0, "stone", "stone_light")
    box(mb, -I, -I, -3.2, I, I, -3.0, "stone_dark", "stone_dark")   # floor base
    for i in range(4):                                             # tiled floor
        for j in range(4):
            x0 = -I + 0.2 + i * 4.7
            y0 = -I + 0.2 + j * 4.7
            box(mb, x0, y0, -3.0, x0 + 4.5, y0 + 4.5, -2.96,
                "stone_dark" if (i + j) % 2 else "stone", None)
    for j in range(6):                                             # stone stair descending west
        x0 = -H + 0.25 * j
        box(mb, x0, -2.0, -3.2, x0 + 0.25, 2.0, -0.5 * (j + 1), "stone", "stone_light")
    for x, y in ((-7, -7), (-7, 7), (7, -7), (7, 7)):              # courtyard pillars
        loft(mb, [square_ring(x, y, -3.0, 0.8), square_ring(x, y, 3.0, 0.7)], "stone_light", "stone_light", None)
    return mb


def p_highland_tree():
    """NW_Highland_Tree: stylised green canopy tree, six blob clusters."""
    rnd = random.Random(21)
    mb = MB()
    loft(mb, [circle_ring(0, 0, 0, 0.55, 6), circle_ring(0, 0, 2.6, 0.42, 6), circle_ring(0, 0, 5.0, 0.28, 6)],
         "bark", None, "bark")
    for i in range(6):
        a = TAU * i / 6 + rnd.uniform(-0.2, 0.2)
        c = (2.0 * math.cos(a), 2.0 * math.sin(a), 6.2 + rnd.uniform(-0.6, 0.6))
        blob(mb, c, rnd.uniform(1.6, 2.0), rnd, "leaf_green" if i % 2 else "leaf_light", 0.85)
    blob(mb, (0.0, 0.0, 7.3), 2.0, rnd, "leaf_light", 0.85)
    return mb


def p_moss_boulder():
    """NW_Moss_Boulder: faceted grey-blue boulder with moss on the upward faces."""
    rnd = random.Random(31)
    mb = MB()
    V, F = ico(1)
    pv = []
    for x, y, z in V:
        k = 0.8 + 0.4 * rnd.random()
        pv.append((x * k * 2.0, y * k * 1.6, max(z * k * 1.4, -0.3) + 0.6))
    faces = []
    for f in F:
        pts = [pv[i] for i in f]
        n = newell(pts)
        ln = math.sqrt(sum(c * c for c in n)) or 1.0
        faces.append((pts, "moss" if n[2] / ln > 0.55 else "rock_blue"))
    solid(mb, faces)
    return mb


# ================================================================ NE - Astral Grove
def p_nebula_tree():
    """NE_Cosmic_Nebula_Tree: 18 m twisted indigo trunk, shelf canopies, magenta tendrils."""
    rnd = random.Random(41)
    mb = MB()
    N = 12
    rings = []
    for i in range(N + 1):
        t = i / N
        r = 1.2 * (1 - t) + 0.45 * t
        rings.append(circle_ring(0.6 * math.sin(t * 3.0), 0.0, 18.0 * t, r, 7, t * 2.2))
    loft(mb, rings, "indigo_bark")
    for i in range(9):
        a = TAU * i / 9 + rnd.uniform(-0.3, 0.3)
        R = rnd.uniform(1.6, 3.2)
        c = (R * math.cos(a), R * math.sin(a), 14.0 + rnd.uniform(-1.2, 2.2))
        blob(mb, c, rnd.uniform(1.6, 2.4), rnd, "canopy_purple" if i % 3 else "canopy_indigo", 0.4)
    for i in range(6):
        a = TAU * i / 6
        p0 = (3.0 * math.cos(a), 3.0 * math.sin(a), 13.0)
        path = [p0, (p0[0] * 1.1, p0[1] * 1.1, p0[2] - 2.0), (p0[0] * 1.2, p0[1] * 1.2, p0[2] - 4.5)]
        tube(mb, path, [0.12, 0.08, 0.03], "tendril", n=4)
    return mb


def p_shelf_fungus_tree():
    """NE_Shelf_Fungus_Tree: 11 m tree with five walkable orange-red bracket shelves."""
    mb = MB()
    loft(mb, [circle_ring(0, 0, 0, 0.8, 8), circle_ring(0, 0, 5.0, 0.55, 8), circle_ring(0, 0, 10.6, 0.4, 8)],
         "bark", None, "bark")
    for i, (z, r) in enumerate([(5.0, 3.2), (6.3, 2.7), (7.6, 2.2), (8.9, 1.7), (10.2, 1.2)]):
        cylinder(mb, 0, 0, z, z + 0.35, r, 12, "fungus_orange" if i % 2 == 0 else "fungus_red",
                 "fungus_red", "fungus_gill")
    return mb


def p_willow_tree():
    """NE_Willow_Glow_Tree: drooping lime-green willow with 12 hanging strands."""
    rnd = random.Random(51)
    mb = MB()
    loft(mb, [circle_ring(0, 0, 0, 0.6, 6), circle_ring(0, 0, 4.0, 0.4, 6)], "bark", None, "bark")
    blob(mb, (0.0, 0.0, 5.4), 3.4, rnd, "willow", 0.55)
    for i in range(3):
        a = TAU * i / 3
        blob(mb, (2.2 * math.cos(a), 2.2 * math.sin(a), 4.6), 1.4, rnd, "willow_dark", 0.6)
    for i in range(12):
        a = TAU * i / 12 + rnd.uniform(-0.1, 0.1)
        r0 = 2.9 + rnd.uniform(-0.3, 0.3)
        path = [(r0 * math.cos(a), r0 * math.sin(a), 5.2),
                (r0 * 1.15 * math.cos(a), r0 * 1.15 * math.sin(a), 3.4),
                (r0 * 1.25 * math.cos(a), r0 * 1.25 * math.sin(a), 0.8)]
        tube(mb, path, [0.14, 0.10, 0.05], "willow", n=4)
    return mb


def p_biolume_fern():
    """NE_Biolume_Fern_Cluster: seven glowing cyan and magenta fronds on a mossy base."""
    rnd = random.Random(61)
    mb = MB()
    blob(mb, (0.0, 0.0, 0.25), 0.9, rnd, "moss", 0.5)
    for i in range(7):
        a = TAU * i / 7 + rnd.uniform(-0.2, 0.2)
        L = rnd.uniform(1.6, 2.4)
        base = (0.2 * math.cos(a), 0.2 * math.sin(a), 0.3)
        mid = (L * 0.55 * math.cos(a), L * 0.55 * math.sin(a), 0.3 + L * 0.55)
        tip = (L * 0.85 * math.cos(a), L * 0.85 * math.sin(a), 0.3 + L * 0.3)
        tube(mb, [base, mid, tip], [0.12, 0.08, 0.01], "bio_cyan" if i % 2 == 0 else "bio_magenta", n=4)
    return mb


def p_circular_sanctuary():
    """NE_Circular_Sanctuary: 16 m stepped dais with ramp, broken columns and a fallen column."""
    mb = MB()
    for k in range(1, 5):
        cylinder(mb, 0, 0, 0.4 * (k - 1), 0.4 * k, 8.0 - 0.8 * (k - 1), 24,
                 "stone_light" if k % 2 else "stone", "stone")
    ramp = [(5.5, 0.0), (10.0, 0.0), (5.5, 1.6)]
    extrude(mb, ramp, (0, -1.5, 0), (1, 0, 0), (0, 0, 1), (0, 3.0, 0), "stone", "stone_light")
    for i, h in enumerate([4.6, 3.6, 2.2, 4.2, 1.6, 3.0]):
        a = TAU * i / 6 + 0.3
        cx, cy = 4.8 * math.cos(a), 4.8 * math.sin(a)
        loft(mb, [circle_ring(cx, cy, 1.6, 0.5, 8), circle_ring(cx, cy, 1.6 + h, 0.42, 8)],
             "stone_light", None, "stone_dark")
    obox(mb, (6.8 * math.cos(3.5), 6.8 * math.sin(3.5), 0.45), (-math.sin(3.5), math.cos(3.5), 0),
         3.2, 0.9, 0.9, "stone_light")
    return mb


# ================================================================ SW - Crimson Mesa
def p_viaduct():
    """WallRun_SW_Viaduct: 20 x 12 m sandstone viaduct, tall pillars, carved parapets, moss."""
    mb = MB()
    for x in (-8.5, -2.8, 2.8, 8.5):
        box(mb, x - 1.4, -1.4, 0.0, x + 1.4, 1.4, 1.2, "sandstone_moss", "sandstone")
        loft(mb, [square_ring(x, 0, 1.2, 1.0), square_ring(x, 0, 10.2, 0.85)], "sandstone")
        box(mb, x - 1.25, -1.25, 10.2, x + 1.25, 1.25, 10.9, "sandstone", "sandstone")
    box(mb, -10.0, -1.8, 10.9, 10.0, 1.8, 11.6, "sandstone", "sandstone", "sandstone")
    for y in (-1.6, 1.6):
        for k in range(8):
            x = -9.5 + k * 2.5
            box(mb, x, y - 0.25, 11.6, x + 1.8, y + 0.25, 12.4, "sandstone", "terracotta_light")
    for x in (-6.0, 0.5, 6.0):
        box(mb, x, -0.8, 11.6, x + 2.4, 0.8, 11.66, "moss")
    return mb


def p_mesa_arch():
    """SW_Natural_Mesa_Arch: 18 m span, 11 m tall terracotta natural arch, 5 m deep."""
    mb = MB()
    poly = [(-9.0, 0.0)]
    poly += [(9 * math.cos(t), 2 + 9 * math.sin(t)) for t in lin(math.pi, 0.0, 17)]
    poly += [(9.0, 0.0)]
    poly += [(5 * math.cos(t), 5 * math.sin(t)) for t in lin(0.0, math.pi, 17)]
    extrude(mb, poly, (0, -2.5, 0), (1, 0, 0), (0, 0, 1), (0, 5.0, 0), "terracotta", "terracotta")
    return mb


def p_flat_mesa():
    """WallRun_SW_Mesa: stepped flat-top canyon mesa, 14 m wide, 8 m tall, smooth sides."""
    mb = MB()
    box(mb, -7.0, -5.0, 0.0, 7.0, 5.0, 3.0, "terracotta", "terracotta_light")
    box(mb, -6.0, -4.5, 3.0, 6.0, 4.5, 5.5, "terracotta", "terracotta_light")
    box(mb, -5.0, -4.0, 5.5, 5.0, 4.0, 8.0, "terracotta", "terracotta_light")
    return mb


def p_basalt_cluster():
    """SW_Blue_Basalt_Cluster: organ-pipe hexagonal columns up to 9 m, with rubble."""
    rnd = random.Random(81)
    mb = MB()
    for x, y, h, r in [(0.0, 0.0, 9.0, 1.2), (-1.8, 0.9, 7.5, 0.95), (1.9, -0.4, 8.4, 1.0),
                       (0.9, 2.0, 6.0, 0.9), (-0.9, -2.0, 9.0, 0.85), (2.6, 1.8, 5.2, 0.75),
                       (-2.6, -1.2, 6.8, 0.8)]:
        prism(mb, circle_ring(x, y, 0.0, r, 6, 0.52), (0, 0, h), "basalt_dark", "basalt_top", "basalt")
    for _ in range(6):
        blob(mb, (rnd.uniform(-3.5, 3.5), rnd.uniform(-3.5, 3.5), 0.2), rnd.uniform(0.4, 0.7), rnd,
             "basalt_dark", 0.6)
    return mb


def p_cactus_cluster():
    """SW_Desert_Cactus_Cluster: three cacti, two with arms, on a sand patch."""
    mb = MB()
    cylinder(mb, 0, 0, 0.0, 0.15, 2.6, 16, "sand", "sand")
    for x, y, h, arm in [(-1.0, -0.4, 4.2, True), (1.1, 0.3, 3.2, False), (0.2, -1.1, 2.6, True)]:
        cylinder(mb, x, y, 0.1, h, 0.32, 8, "cactus", "cactus")
        if arm:
            obox(mb, (x + 0.6, y, h * 0.55), (1, 0, 0), 1.2, 0.36, 0.36, "cactus")
            cylinder(mb, x + 1.2, y, h * 0.55, h * 0.55 + 1.3, 0.2, 8, "cactus", "cactus")
    return mb


# ================================================================ SE - Abyssal Horn Wasteland
def horn(mb, cy, s):
    N = 14
    path, rings = [], []
    for i in range(N + 1):
        th = math.pi - math.pi * i / N
        path.append((10.0 * s * math.cos(th), cy, 20.0 * s * math.sin(th)))
    for i, p in enumerate(path):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, N)]
        r = (1.8 * (1 - i / N) + 0.35 * (i / N)) * s
        rings.append(ring_at(p, [b[k] - a[k] for k in range(3)], r, 6))
    loft(mb, rings, "horn", "horn_tip", "horn")


def p_horn_arch():
    """SE_Colossal_Horn_Arch: two curved horn ribs up to 20 m, with broken rubble."""
    mb = MB()
    horn(mb, -4.0, 1.0)
    horn(mb, 3.0, 0.7)
    rnd = random.Random(91)
    for _ in range(5):
        blob(mb, (rnd.uniform(-4, 4), rnd.uniform(-6, 5), 0.3), rnd.uniform(0.6, 1.0), rnd, "obsidian", 0.6)
    return mb


def spire(h, r):
    mb = MB()
    loft(mb, [circle_ring(0, 0, 0, r, 6), circle_ring(0, 0, h * 0.7, r * 0.55, 6)], "obsidian", None, "obsidian")
    pyramid(mb, circle_ring(0, 0, h * 0.7, r * 0.55, 6), (0, 0, h), "obsidian", "violet_stone")
    return mb


def p_obsidian_spire():
    """WallRun_SE_Spire: jagged cluster of smooth angled obsidian spires, up to 10 m."""
    mb = MB()
    for x, y, h, r, tilt, rot in [(0.0, 0.0, 10.0, 1.5, 0.0, 0.0), (2.0, -1.0, 7.0, 1.2, 0.25, 1.0),
                                  (-1.8, 1.4, 8.2, 1.3, -0.2, 2.2), (1.0, 2.6, 5.0, 1.0, 0.35, 3.5)]:
        place(mb, spire(h, r), x, y, 0.0, rot=rot, tilt=tilt)
    return mb


def p_void_archway():
    """SE_Void_Ruin_Archway: fractured 8 m Gothic archway with violet rune seams."""
    mb = MB()
    box(mb, -3.0, -1.2, 0.0, -1.8, 1.2, 5.0, "violet_stone", "violet_stone", "violet_stone")
    box(mb, 1.8, -1.2, 0.0, 3.0, 1.2, 5.0, "violet_stone", "violet_stone", "violet_stone")
    left = [(-3.0, 5.0), (0.0, 8.4), (0.0, 6.6), (-1.8, 4.6)]
    right = [(3.0, 5.0), (0.3, 7.6), (0.0, 6.6), (1.8, 4.6)]        # right wedge is fractured
    for poly in (left, right):
        extrude(mb, poly, (0, -1.2, 0), (1, 0, 0), (0, 0, 1), (0, 2.4, 0), "violet_stone", "violet_stone")
    for x in (-2.4, 2.4):
        box(mb, x - 0.2, -1.25, 1.2, x + 0.2, -1.18, 4.0, "rune_violet")
    return mb


# ================================================================ piece registry
PIECES = [
    ("Core", "Center_Colosseum", p_colosseum),
    ("Core", "Shrine_Chained_Monolith", p_chained_monolith),
    ("Core", "Shrine_Brazier", p_brazier),
    ("Core", "Tower_Watchtower", p_watchtower),
    ("Core", "WallRun_Parkour_Slab", p_wallrun_slab),
    ("NW", "NW_Crystal_Bridge_Span", p_crystal_bridge),
    ("NW", "NW_Floating_Pillar_Ruin", p_floating_ruin),
    ("NW", "NW_Rune_Altar_Block", p_rune_altar),
    ("NW", "NW_Sunken_Courtyard", p_sunken_courtyard),
    ("NW", "NW_Highland_Tree", p_highland_tree),
    ("NW", "NW_Moss_Boulder", p_moss_boulder),
    ("NE", "NE_Cosmic_Nebula_Tree", p_nebula_tree),
    ("NE", "NE_Shelf_Fungus_Tree", p_shelf_fungus_tree),
    ("NE", "NE_Willow_Glow_Tree", p_willow_tree),
    ("NE", "NE_Biolume_Fern_Cluster", p_biolume_fern),
    ("NE", "NE_Circular_Sanctuary", p_circular_sanctuary),
    ("SW", "WallRun_SW_Viaduct", p_viaduct),
    ("SW", "SW_Natural_Mesa_Arch", p_mesa_arch),
    ("SW", "WallRun_SW_Mesa", p_flat_mesa),
    ("SW", "SW_Blue_Basalt_Cluster", p_basalt_cluster),
    ("SW", "SW_Desert_Cactus_Cluster", p_cactus_cluster),
    ("SE", "SE_Colossal_Horn_Arch", p_horn_arch),
    ("SE", "WallRun_SE_Spire", p_obsidian_spire),
    ("SE", "SE_Void_Ruin_Archway", p_void_archway),
]


# ================================================================ Blender layer
MATS = {}


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.collections):
        for b in list(block):
            block.remove(b)


def make_materials():
    for key, col in PAL.items():
        m = bpy.data.materials.new("MAT_" + key)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = ROUGH[key]
        if key in EMIT:
            ecol, strength = EMIT[key]
            for name in ("Emission Color", "Emission"):
                if name in bsdf.inputs:
                    bsdf.inputs[name].default_value = (*ecol, 1.0)
                    break
            bsdf.inputs["Emission Strength"].default_value = strength
        MATS[key] = m


def to_mesh(name, mb):
    me = bpy.data.meshes.new(name)
    me.from_pydata(mb.v, [], mb.f)
    keys, idx = [], []
    for k in mb.m:
        if k not in keys:
            keys.append(k)
        idx.append(keys.index(k))
    for k in keys:
        me.materials.append(MATS[k])
    me.polygons.foreach_set("material_index", idx)
    cols = []
    for f, m in zip(mb.f, mb.m):
        for i in f:
            cols.extend(paint(m, mb.v[i]))
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    attr.data.foreach_set("color", cols)
    me.color_attributes.active_color = attr
    me.update()
    return me


def main():
    clear_scene()
    make_materials()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    cols = {}
    for grp in ("Core", "NW", "NE", "SW", "SE"):
        name = "Core" if grp == "Core" else "Biome_" + grp
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        cols[grp] = c

    counters, total_tris = {}, 0
    for grp, name, fn in PIECES:
        mb = fn()
        mesh = to_mesh("M_" + name, mb)
        i = counters.get(grp, 0)
        counters[grp] = i + 1
        obj = bpy.data.objects.new(name, mesh)
        obj.location = (i * GRID_DX, -ROW[grp] * GRID_DY, 0.0)     # showcase grid
        cols[grp].objects.link(obj)
        for o in bpy.context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        total_tris += mb.tris()

    print("Pieces: %d | triangles (approx): %d / budget %d%s"
          % (len(PIECES), total_tris, TRI_BUDGET, "" if total_tris <= TRI_BUDGET else "  ** OVER BUDGET **"))
    try:
        bpy.ops.export_scene.gltf(filepath=EXPORT_PATH, export_format="GLB", export_apply=True,
                                  export_draco_mesh_compression_enable=False)
        mb_size = os.path.getsize(EXPORT_PATH) / 1e6
        print("Exported %s (%.2f MB)%s" % (EXPORT_PATH, mb_size,
                                           "" if mb_size <= SIZE_BUDGET_MB else "  ** OVER SIZE BUDGET **"))
    except Exception as exc:
        print("GLB export failed:", exc)


if __name__ == "__main__":
    main()
