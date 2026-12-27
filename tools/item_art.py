#!/usr/bin/env python3
"""High-resolution 64x64 item art for the Tinkers' Construct mod.

Every sprite is drawn as vector-like shapes on a 256x256 canvas (16x supersampled
from a 16-unit design grid), shaded with multi-stop gradients, bevelled edges,
specular glints and dark contours, then reduced to a crisp 64x64 RGBA texture.
Only Pillow is required, so regenerating the whole catalogue stays fast.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter

RES = 64
SS = 4
W = RES * SS
H = W
K = W / 16.0

# ---------------------------------------------------------------------------
# Colour + canvas helpers
# ---------------------------------------------------------------------------

def clamp8(v):
    return max(0, min(255, int(round(v))))


def C(c, a=255):
    if len(c) == 4:
        return c if a == 255 else (c[0], c[1], c[2], a)
    return (c[0], c[1], c[2], a)


def mix(a, b, t):
    return tuple(clamp8(a[i] + (b[i] - a[i]) * t) for i in range(3))


def lighten(c, f):
    return mix(c, (255, 255, 255), f)


def darken(c, f):
    return mix(c, (10, 8, 10), f)


def lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _new_rgba():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def _new_mask():
    return Image.new("L", (W, H), 0)


def _px(pts):
    return [(x * K, y * K) for x, y in pts]


def _make_poly_mask(pts):
    m = _new_mask()
    ImageDraw.Draw(m).polygon(_px(pts), fill=255)
    return m


def _make_ellipse_mask(box):
    m = _new_mask()
    x0, y0, x1, y1 = box
    ImageDraw.Draw(m).ellipse([x0 * K, y0 * K, x1 * K, y1 * K], fill=255)
    return m


def _make_rrect_mask(box, radius):
    m = _new_mask()
    x0, y0, x1, y1 = box
    ImageDraw.Draw(m).rounded_rectangle(
        [x0 * K, y0 * K, x1 * K, y1 * K], radius=radius * K, fill=255)
    return m


def _make_stroke_mask(pts, width, closed=False):
    """Round-jointed, round-capped stroke mask."""
    m = _new_mask()
    d = ImageDraw.Draw(m)
    p = _px(pts)
    if closed:
        p = p + [p[0]]
    wpx = max(1, int(round(width * K)))
    d.line(p, fill=255, width=wpx, joint="curve")
    r = wpx / 2.0
    for x, y in p:
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return m


def _quad(p0, c, p1, n=12):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u * u * p0[0] + 2 * u * t * c[0] + t * t * p1[0],
                    u * u * p0[1] + 2 * u * t * c[1] + t * t * p1[1]))
    return out


def _cubic(p0, c0, c1, p1, n=16):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * c0[0] + 3 * u * t * t * c1[0] + t ** 3 * p1[0],
                    u ** 3 * p0[1] + 3 * u * u * t * c0[1] + 3 * u * t * t * c1[1] + t ** 3 * p1[1]))
    return out


def _strip_poly(p0, p1, w0, w1, tip=0.0):
    """Polygon for a tapered blade from p0 to p1 (optionally pointed)."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    if tip > 0:
        sx, sy = p1[0] - ux * tip, p1[1] - uy * tip
        return [(p0[0] + nx * w0, p0[1] + ny * w0),
                (sx + nx * w1, sy + ny * w1),
                p1,
                (sx - nx * w1, sy - ny * w1),
                (p0[0] - nx * w0, p0[1] - ny * w0)]
    return [(p0[0] + nx * w0, p0[1] + ny * w0),
            (p1[0] + nx * w1, p1[1] + ny * w1),
            (p1[0] - nx * w1, p1[1] - ny * w1),
            (p0[0] - nx * w0, p0[1] - ny * w0)]


# ---------------------------------------------------------------------------
# Gradients
# ---------------------------------------------------------------------------

@lru_cache(maxsize=512)
def _grad_small(stops_key, angle):
    stops = [(t, c[:3]) for t, c in stops_key]
    sw = 64
    im = Image.new("RGBA", (sw, sw))
    px = im.load()
    ang = math.radians(angle)
    ca, sa = math.cos(ang), math.sin(ang)
    corners = [(0, 0), (sw, 0), (0, sw), (sw, sw)]
    vs = [((x / sw - 0.5) * ca + (y / sw - 0.5) * sa) for x, y in corners]
    vmin, vmax = min(vs), max(vs)
    span = (vmax - vmin) or 1.0
    for y in range(sw):
        for x in range(sw):
            t = ((x / sw - 0.5) * ca + (y / sw - 0.5) * sa - vmin) / span
            t = max(0.0, min(1.0, t))
            if t <= stops[0][0]:
                c = stops[0][1]
            elif t >= stops[-1][0]:
                c = stops[-1][1]
            else:
                c = stops[-1][1]
                for i in range(len(stops) - 1):
                    t0, c0 = stops[i]
                    t1, c1 = stops[i + 1]
                    if t0 <= t <= t1:
                        f = 0 if t1 == t0 else (t - t0) / (t1 - t0)
                        c = tuple(clamp8(c0[j] + (c1[j] - c0[j]) * f) for j in range(3))
                        break
            px[x, y] = (c[0], c[1], c[2], 255)
    return im.resize((W, H), Image.Resampling.BICUBIC)


def _grad(stops, angle=90):
    key = tuple((round(t, 3), tuple(c[:3])) for t, c in stops)
    return _grad_small(key, round(angle, 1))


def pal_stops(pal, angle_hi=0.0):
    return [(0.0, pal["hi"]), (0.28 + angle_hi, pal["base"]),
            (0.68 + angle_hi, pal["base"]), (1.0, pal["lo"])]


# ---------------------------------------------------------------------------
# Sketch canvas
# ---------------------------------------------------------------------------

class Sketch:
    def __init__(self):
        self.im = _new_rgba()
        self.sil = _new_mask()

    def _add(self, mask, stops=None, angle=90, flat=None):
        if flat is not None:
            layer = Image.new("RGBA", (W, H), C(flat))
        else:
            layer = _grad(stops, angle).copy()
        layer.putalpha(mask)
        self.im.alpha_composite(layer)
        self.sil = ImageChops.lighter(self.sil, mask)
        return mask

    def poly(self, pts, pal=None, angle=90, stops=None, flat=None):
        m = _make_poly_mask(pts)
        return self._add(m, stops or (pal_stops(pal) if pal else None), angle, flat)

    def rrect(self, box, radius, pal=None, angle=90, stops=None, flat=None):
        m = _make_rrect_mask(box, radius)
        return self._add(m, stops or (pal_stops(pal) if pal else None), angle, flat)

    def ellipse(self, box, pal=None, angle=90, stops=None, flat=None):
        m = _make_ellipse_mask(box)
        return self._add(m, stops or (pal_stops(pal) if pal else None), angle, flat)

    def stroke(self, pts, width, pal=None, angle=90, stops=None, flat=None, closed=False):
        m = _make_stroke_mask(pts, width, closed=closed)
        return self._add(m, stops or (pal_stops(pal) if pal else None), angle, flat)

    def mask_poly(self, pts):
        return _make_poly_mask(pts)

    def mask_ellipse(self, box):
        return _make_ellipse_mask(box)

    def paint(self, mask, draw_fn):
        layer = _new_rgba()
        d = ImageDraw.Draw(layer)
        draw_fn(d)
        a = ImageChops.multiply(layer.getchannel("A"), mask)
        layer.putalpha(a)
        self.im.alpha_composite(layer)


# ---------------------------------------------------------------------------
# Detail drawing helpers (all in 16-unit coordinates)
# ---------------------------------------------------------------------------

def dline(d, pts, color, w=0.25, joint="curve"):
    p = _px(pts)
    wpx = max(1, int(round(w * K)))
    d.line(p, fill=C(color), width=wpx, joint=joint)
    r = wpx / 2.0
    for x, y in p:
        d.ellipse([x - r, y - r, x + r, y + r], fill=C(color))


def dpoly(d, pts, color):
    d.polygon(_px(pts), fill=C(color))


def dellipse(d, box, color):
    x0, y0, x1, y1 = box
    d.ellipse([x0 * K, y0 * K, x1 * K, y1 * K], fill=C(color))


def drect(d, box, color, radius=0.0):
    x0, y0, x1, y1 = box
    if radius:
        d.rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=radius * K, fill=C(color))
    else:
        d.rectangle([x0 * K, y0 * K, x1 * K, y1 * K], fill=C(color))


def darc(d, box, start, end, color, w=0.25):
    x0, y0, x1, y1 = box
    d.arc([x0 * K, y0 * K, x1 * K, y1 * K], start, end, fill=C(color),
          width=max(1, int(round(w * K))))


def dglint(d, x, y, size=0.8, color=(255, 255, 255, 220)):
    """Small four-point sparkle."""
    s = size
    dpoly(d, [(x, y - s), (x + s * 0.28, y - s * 0.28), (x + s, y),
              (x + s * 0.28, y + s * 0.28), (x, y + s),
              (x - s * 0.28, y + s * 0.28), (x - s, y),
              (x - s * 0.28, y - s * 0.28)], color)


# ---------------------------------------------------------------------------
# Palettes
# ---------------------------------------------------------------------------

WOOD = {"base": (138, 106, 61), "hi": (184, 148, 94), "lo": (77, 53, 23)}
DARK_WOOD = {"base": (102, 74, 46), "hi": (148, 110, 72), "lo": (54, 36, 20)}
STEEL = {"base": (150, 160, 170), "hi": (232, 238, 244), "lo": (70, 78, 86)}
IRON = {"base": (205, 207, 210), "hi": (250, 251, 253), "lo": (112, 115, 120)}
GOLD = {"base": (208, 164, 64), "hi": (255, 236, 150), "lo": (116, 80, 24)}
COBALT = {"base": (44, 116, 208), "hi": (168, 220, 255), "lo": (18, 54, 102)}
LEATHER = (58, 40, 26, 235)
LEATHER_HI = (112, 78, 46, 235)
OUTLINE = (20, 14, 12)

MATERIAL_PALS = {
    "wood": {"base": (156, 122, 72), "hi": (216, 180, 123), "lo": (93, 66, 36)},
    "stone": {"base": (127, 127, 127), "hi": (189, 189, 189), "lo": (74, 74, 74)},
    "iron": {"base": (214, 214, 214), "hi": (255, 255, 255), "lo": (139, 139, 139)},
    "flint": {"base": (75, 75, 79), "hi": (138, 138, 146), "lo": (38, 38, 42)},
    "cactus": {"base": (47, 125, 50), "hi": (110, 193, 111), "lo": (23, 68, 26)},
    "bone": {"base": (223, 217, 189), "hi": (251, 247, 226), "lo": (155, 148, 117)},
    "obsidian": {"base": (58, 38, 96), "hi": (145, 107, 214), "lo": (29, 18, 51)},
    "netherrack": {"base": (122, 43, 43), "hi": (181, 77, 77), "lo": (69, 22, 22)},
    "slime": {"base": (98, 177, 94), "hi": (168, 227, 161), "lo": (47, 109, 45)},
    "paper": {"base": (237, 232, 214), "hi": (255, 255, 255), "lo": (178, 170, 144)},
    "cobalt": COBALT,
    "ardite": {"base": (165, 59, 22), "hi": (224, 122, 68), "lo": (94, 30, 11)},
    "manyullyn": {"base": (91, 51, 150), "hi": (208, 176, 245), "lo": (42, 22, 71)},
    "copper": {"base": (197, 106, 43), "hi": (240, 163, 95), "lo": (113, 57, 20)},
    "bronze": {"base": (185, 130, 71), "hi": (230, 184, 122), "lo": (109, 72, 34)},
    "alumite": {"base": (199, 131, 182), "hi": (255, 197, 236), "lo": (115, 69, 104)},
    "steel": {"base": (141, 148, 156), "hi": (214, 220, 227), "lo": (78, 85, 92)},
    "blueslime": {"base": (75, 169, 174), "hi": (151, 226, 228), "lo": (36, 98, 103)},
    "pigiron": {"base": (201, 133, 130), "hi": (242, 179, 174), "lo": (122, 74, 72)},
}

BASE_TOOL_PAL = {
    "pickaxe": COBALT,
    "shovel": COBALT,
    "axe": COBALT,
    "broad_sword": COBALT,
    "sledge_hammer": COBALT,
    "excavator": COBALT,
    "potion_launcher": {"base": (93, 100, 108), "hi": (170, 178, 186), "lo": (44, 48, 54)},
}

BASE_TOOL_KIND = {
    "pickaxe": "pickaxe",
    "shovel": "shovel",
    "axe": "hatchet",
    "broad_sword": "broadsword",
    "sledge_hammer": "hammer",
    "excavator": "excavator",
    "potion_launcher": "crossbow",
}

TOOL_KINDS = {
    "pickaxe", "shovel", "hatchet", "broadsword", "longsword", "rapier",
    "dagger", "cutlass", "frypan", "battlesign", "mattock", "chisel",
    "lumberaxe", "cleaver", "scythe", "excavator", "hammer", "battleaxe",
    "shortbow", "longbow", "crossbow",
}


def source_palette(src):
    """Extract a base/highlight/shadow palette from the 16x16 reference sprite."""
    im = src.convert("RGBA")
    px = [p[:3] for p in im.getdata() if p[3] > 120]
    bright = [p for p in px if lum(p) > 38]
    if len(bright) >= 8:
        px = bright
    if not px:
        return {"base": (150, 150, 150), "hi": (220, 220, 220), "lo": (70, 70, 70)}
    px.sort(key=lum)
    n = len(px)

    def avg(sl):
        sl = sl or [(120, 120, 120)]
        return tuple(clamp8(sum(c[i] for c in sl) / len(sl)) for i in range(3))
    lo = avg(px[int(n * 0.04):max(int(n * 0.04) + 1, int(n * 0.20))])
    base = avg(px[int(n * 0.30):max(int(n * 0.30) + 1, int(n * 0.72))])
    hi = avg(px[int(n * 0.84):max(int(n * 0.84) + 1, n)])
    # keep a little punch in the highlight without washing out the base
    hi = lighten(hi, 0.18)
    return {"base": base, "hi": hi, "lo": lo}


# ---------------------------------------------------------------------------
# Finishing: subtle shadow, dark contour, downsample
# ---------------------------------------------------------------------------

def finish(sk, outline=OUTLINE, shadow=True):
    base = _new_rgba()
    if shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sa = sk.sil.point(lambda v: int(v * 0.22))
        sh.putalpha(sa)
        sh = sh.filter(ImageFilter.GaussianBlur(9))
        moved = _new_rgba()
        moved.paste(sh, (6, 8), sh)
        base.alpha_composite(moved)
    if outline is not None:
        expanded = sk.sil.filter(ImageFilter.MaxFilter(9))
        ring = ImageChops.subtract(expanded, sk.sil)
        ol = Image.new("RGBA", (W, H), C(outline))
        ol.putalpha(ring)
        base.alpha_composite(ol)
    base.alpha_composite(sk.im)
    return base.resize((RES, RES), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# Shared tool pieces
# ---------------------------------------------------------------------------

def draw_handle(sk, p_start, p_end, width, hp=WOOD, wrap=True, pommel=True, seed=0):
    """Wooden handle from p_start (grip end) to p_end (head socket)."""
    m = sk.stroke([p_start, p_end], width, hp, angle=42)
    dx, dy = p_end[0] - p_start[0], p_end[1] - p_start[1]
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    rnd = random.Random(seed)

    def detail(d):
        # long grain streaks
        for off, col, wd in [(-width * 0.26, C(hp["hi"], 150), 0.18),
                             (-width * 0.06, C(hp["lo"], 120), 0.16),
                             (width * 0.22, C(hp["lo"], 150), 0.20)]:
            a = (p_start[0] + nx * off + ux * 0.55, p_start[1] + ny * off + uy * 0.55)
            b = (p_end[0] + nx * off - ux * 0.55, p_end[1] + ny * off - uy * 0.55)
            dline(d, [a, b], col, wd)
        # short wood grain ticks
        for _ in range(5):
            t = rnd.uniform(0.15, 0.75)
            off = rnd.uniform(-width * 0.32, width * 0.32)
            px_ = p_start[0] + ux * L * t + nx * off
            py_ = p_start[1] + uy * L * t + ny * off
            ll = rnd.uniform(0.35, 0.8)
            dline(d, [(px_, py_), (px_ + ux * ll, py_ + uy * ll)], C(hp["lo"], 105), 0.14)
        # leather grip wraps
        if wrap and L > 2.2:
            bands = 4 if L > 5 else 3
            for i in range(bands):
                t = 0.10 + i * (0.085 if L > 5 else 0.07)
                cx_ = p_start[0] + ux * L * t
                cy_ = p_start[1] + uy * L * t
                half = width * 0.62
                a = (cx_ + nx * half, cy_ + ny * half)
                b = (cx_ - nx * half, cy_ - ny * half)
                dline(d, [a, b], LEATHER, 0.36)
                a2 = (a[0] - ux * 0.10, a[1] - uy * 0.10)
                b2 = (b[0] - ux * 0.10, b[1] - uy * 0.10)
                dline(d, [a2, b2], C(LEATHER_HI, 150), 0.12)
    sk.paint(m, detail)

    if pommel:
        r = width * 0.62
        pm = sk.ellipse([p_start[0] - r, p_start[1] - r, p_start[0] + r, p_start[1] + r],
                        stops=[(0, hp["hi"]), (0.5, hp["base"]), (1, hp["lo"])], angle=40)
        sk.paint(pm, lambda d: darc(d, [p_start[0] - r * 0.7, p_start[1] - r * 0.7,
                                        p_start[0] + r * 0.7, p_start[1] + r * 0.7],
                                    190, 310, C(hp["hi"], 160), 0.15))
    return m


def socket(sk, cx, cy, w, h, pal, angle=90):
    m = sk.rrect([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 0.35,
                 stops=[(0, pal["lo"]), (0.35, pal["base"]), (1, pal["lo"])], angle=angle)
    sk.paint(m, lambda d: dline(d, [(cx - w * 0.32, cy - h * 0.30), (cx + w * 0.32, cy - h * 0.30)],
                                C(pal["hi"], 190), 0.18))
    return m


def metal_finish(sk, mask, pal, edge=None, shade=None, glints=()):
    """Bright bevel edge, dark inner shade line, and white specular glints."""
    def detail(d):
        if edge:
            dline(d, edge, C(pal["hi"], 225), 0.32)
            dline(d, [(x * 0.98 + 0.08, y * 0.98 + 0.04) for x, y in edge],
                  (255, 255, 255, 150), 0.14)
        if shade:
            dline(d, shade, C(pal["lo"], 190), 0.34)
        for gx, gy, gs in glints:
            dglint(d, gx, gy, gs, (255, 255, 255, 210))
    sk.paint(mask, detail)


def crescent_poly(p_start, p_tip, c_outer, c_inner, n=18):
    outer = _quad(p_start, c_outer, p_tip, n)
    inner = _quad(p_tip, c_inner, p_start, n)
    return outer + inner[1:-1]


def _sword_blade(sk, pal, base, tip, w0, w1, edge_side=1, fuller=True, glint=True):
    dx, dy = tip[0] - base[0], tip[1] - base[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = -uy * edge_side, ux * edge_side
    pl = _strip_poly(base, tip, w0, w1, tip=1.5)
    m = sk.poly(pl, pal, angle=55)
    sx, sy = tip[0] - ux * 1.5, tip[1] - uy * 1.5
    edge = [(base[0] + nx * w0 * 0.92, base[1] + ny * w0 * 0.92),
            (sx + nx * w1 * 0.92, sy + ny * w1 * 0.92),
            (tip[0] - ux * 0.2, tip[1] - uy * 0.2)]
    shade = [(base[0] - nx * w0 * 0.88, base[1] - ny * w0 * 0.88),
             (sx - nx * w1 * 0.88, sy - ny * w1 * 0.88)]
    def detail(d):
        dline(d, edge, C(pal["hi"], 235), 0.30)
        dline(d, [(edge[0][0] - nx * w0 * 0.25, edge[0][1] - ny * w0 * 0.25),
                  (edge[1][0] - nx * w1 * 0.25, edge[1][1] - ny * w1 * 0.25)],
              (255, 255, 255, 120), 0.14)
        dline(d, shade, C(pal["lo"], 200), 0.30)
        if fuller:
            dline(d, [(base[0] - nx * w0 * 0.28, base[1] - ny * w0 * 0.28),
                      (sx - nx * w1 * 0.18, sy - ny * w1 * 0.18)],
                  C(pal["lo"], 130), 0.17)
        if glint:
            gx, gy = base[0] + ux * L * 0.55, base[1] + uy * L * 0.55
            dglint(d, gx + nx * w0 * 0.25, gy + ny * w0 * 0.25, 0.68)
    sk.paint(m, detail)
    return m


def _draw_sword(sk, pal, hp, kind):
    specs = {
        "broadsword": (10.4, 1.12, 0.82, 2.05, 2.9, 0.86),
        "longsword": (11.4, 0.82, 0.58, 1.52, 3.8, 0.78),
        "rapier": (11.6, 0.46, 0.27, 1.45, 3.4, 0.62),
        "dagger": (6.4, 0.92, 0.62, 1.42, 2.6, 0.78),
        "cutlass": (9.8, 1.05, 0.78, 1.85, 2.7, 0.85),
        "cleaver": (10.0, 1.72, 1.28, 1.75, 2.8, 0.95),
    }
    L, w0, w1, guard_half, grip_len, grip_w = specs[kind]
    base = (6.15, 9.15)
    ux, uy = 0.7071, -0.7071
    nx, ny = 0.7071, 0.7071
    tip = (base[0] + ux * L, base[1] + uy * L)

    # blade
    if kind == "cutlass":
        # curved sabre blade, widening toward a clipped tip
        outer = _cubic(base, (base[0] + ux * 4.0 + nx * 0.25, base[1] + uy * 4.0 + ny * 0.25),
                       (tip[0] - 1.2, tip[1] + 0.4), (tip[0] + 0.65, tip[1] - 0.55), 14)
        inner = _cubic((tip[0] + 0.15, tip[1] + 0.45),
                       (tip[0] - 1.0 - nx * 1.0, tip[1] + 1.0 - ny * 1.0),
                       (base[0] + ux * 3.6 - nx * 0.8, base[1] + uy * 3.6 - ny * 0.8),
                       (base[0] - nx * 0.82, base[1] - ny * 0.82), 12)
        pts = [(base[0] + nx * w0, base[1] + ny * w0)] + outer + \
              [(tip[0] + 0.85, tip[1] + 0.15)] + inner + \
              [(base[0] - nx * w0, base[1] - ny * w0)]
        m = sk.poly(pts, pal, angle=60)
        metal_finish(sk, m, pal, edge=outer[:-1],
                     shade=[(base[0] - nx * 0.9, base[1] - ny * 0.9),
                            (base[0] + ux * 3.2 - nx * 0.95, base[1] + uy * 3.2 - ny * 0.95)],
                     glints=[(base[0] + ux * 4.4 + nx * 0.1, base[1] + uy * 4.4 + ny * 0.1, 0.7)])
    elif kind == "cleaver":
        pts = [(base[0] + nx * w0, base[1] + ny * w0),
               (tip[0] + nx * w1 - 0.5, tip[1] + ny * w1 - 0.5),
               (tip[0] + ux * 0.9 + nx * w1 * 0.45, tip[1] + uy * 0.9 + ny * w1 * 0.45),
               (tip[0] + ux * 0.1 - nx * w1, tip[1] + uy * 0.1 - ny * w1),
               (base[0] - nx * w0, base[1] - ny * w0)]
        m = sk.poly(pts, pal, angle=55)
        def detail(d):
            dline(d, [(base[0] + nx * w0 * 0.9, base[1] + ny * w0 * 0.9),
                      (tip[0] + nx * w1 * 0.9 - 0.4, tip[1] + ny * w1 * 0.9 - 0.4)],
                  C(pal["hi"], 235), 0.34)
            dline(d, [(base[0] - nx * w0 * 0.86, base[1] - ny * w0 * 0.86),
                      (tip[0] - nx * w1 * 0.86, tip[1] - ny * w1 * 0.86)],
                  C(pal["lo"], 195), 0.36)
            cx_, cy_ = base[0] + ux * 5.4 + nx * 0.25, base[1] + uy * 5.4 + ny * 0.25
            dellipse(d, [cx_ - 0.62, cy_ - 0.45, cx_ + 0.62, cy_ + 0.45], (22, 16, 14, 235))
            darc(d, [cx_ - 0.62, cy_ - 0.45, cx_ + 0.62, cy_ + 0.45], 190, 300,
                 C(pal["hi"], 180), 0.13)
            dglint(d, base[0] + ux * 7.4, base[1] + uy * 7.4, 0.75)
        sk.paint(m, detail)
    else:
        m = _sword_blade(sk, pal, base, tip, w0, w1, edge_side=1, fuller=(kind != "rapier"),
                         glint=(kind in ("broadsword", "longsword", "cutlass")))
        if kind == "rapier":
            def rap(d):
                dline(d, [(base[0] + nx * 0.35, base[1] + ny * 0.35),
                          (tip[0] - ux * 1.2 + nx * 0.25, tip[1] - uy * 1.2 + ny * 0.25)],
                      C(pal["hi"], 220), 0.24)
            sk.paint(m, rap)

    # guard
    g_start = (base[0] - nx * guard_half - ux * 0.25, base[1] - ny * guard_half - uy * 0.25)
    g_end = (base[0] + nx * guard_half - ux * 0.25, base[1] + ny * guard_half - uy * 0.25)
    if kind == "cutlass":
        # cupped hand guard
        g = sk.stroke([(base[0] + nx * 0.4, base[1] + ny * 0.4),
                       (base[0] + nx * 1.45 - ux * 0.8, base[1] + ny * 1.45 - uy * 0.8),
                       (base[0] + nx * 0.2 - ux * 1.7, base[1] + ny * 0.2 - uy * 1.7)],
                      0.65, pal, angle=45)
        metal_finish(sk, g, pal)
    elif kind == "rapier":
        # swept basket: elliptical guard + quillons
        c0 = (base[0] - ux * 0.2, base[1] - uy * 0.2)
        ring = sk.mask_ellipse([c0[0] - 1.65, c0[1] - 1.55, c0[0] + 1.65, c0[1] + 1.55])
        ring = ImageChops.subtract(ring, sk.mask_ellipse([c0[0] - 1.15, c0[1] - 1.05,
                                                          c0[0] + 1.15, c0[1] + 1.05]))
        sk._add(ring, pal_stops(pal), 50)
        sk.stroke([g_start, g_end], 0.62, pal, angle=45)
    else:
        gm = sk.stroke([g_start, g_end], 0.82 if kind != "dagger" else 0.72, pal, angle=35)
        sk.paint(gm, lambda d: dline(d, [(g_start[0] * 0.9 + g_end[0] * 0.1, g_start[1] * 0.9 + g_end[1] * 0.1 - 0.18),
                                         (g_start[0] * 0.1 + g_end[0] * 0.9, g_start[1] * 0.1 + g_end[1] * 0.9 - 0.18)],
                                     C(pal["hi"], 210), 0.2))
        for gp in (g_start, g_end):
            sk.ellipse([gp[0] - 0.42, gp[1] - 0.42, gp[0] + 0.42, gp[1] + 0.42], pal, angle=45)
    # grip + pommel
    grip_end = (base[0] - ux * grip_len, base[1] - uy * grip_len)
    grip_start = (base[0] - ux * 0.55, base[1] - uy * 0.55)
    draw_handle(sk, grip_end, grip_start, grip_w, hp, wrap=True, pommel=False, seed=11)
    pr = 0.62 if kind != "dagger" else 0.52
    pm = sk.ellipse([grip_end[0] - pr, grip_end[1] - pr, grip_end[0] + pr, grip_end[1] + pr], pal, angle=45)
    sk.paint(pm, lambda d: dline(d, [(grip_end[0] - 0.25, grip_end[1] - 0.15),
                                     (grip_end[0] + 0.15, grip_end[1] - 0.30)], (255, 255, 255, 190), 0.16))


def _draw_pickaxe_head(sk, pal, cx=8.0, cy=4.0, scale=1.0):
    pts = [(cx - 6.0, cy + 1.9), (cx - 6.15, cy + 0.5), (cx - 5.1, cy - 1.0),
           (cx - 3.1, cy - 2.1), (cx, cy - 2.7), (cx + 3.1, cy - 2.1),
           (cx + 5.1, cy - 1.0), (cx + 6.15, cy + 0.5), (cx + 6.0, cy + 1.9),
           (cx + 4.65, cy + 1.0), (cx + 3.6, cy - 0.1), (cx + 2.05, cy - 0.85),
           (cx, cy - 1.05), (cx - 2.05, cy - 0.85), (cx - 3.6, cy - 0.1),
           (cx - 4.65, cy + 1.0)]
    if scale != 1.0:
        pts = [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in pts]
    m = sk.poly(pts, pal, angle=70)
    outer = [(cx - 6.0, cy + 1.7), (cx - 6.0, cy + 0.5), (cx - 5.0, cy - 1.0),
             (cx - 3.0, cy - 2.0), (cx, cy - 2.55), (cx + 3.0, cy - 2.0),
             (cx + 5.0, cy - 1.0), (cx + 6.0, cy + 0.5), (cx + 6.0, cy + 1.7)]
    inner = [(cx - 4.7, cy + 1.0), (cx - 3.6, cy - 0.1), (cx - 2.0, cy - 0.9),
             (cx, cy - 1.1), (cx + 2.0, cy - 0.9), (cx + 3.6, cy - 0.1), (cx + 4.7, cy + 1.0)]
    if scale != 1.0:
        outer = [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in outer]
        inner = [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in inner]
    metal_finish(sk, m, pal, edge=outer, shade=inner,
                 glints=[(cx - 3.7, cy - 1.1, 0.62), (cx + 3.8, cy - 0.9, 0.55)])
    return m


def _draw_shovel_head(sk, pal, cx=11.2, cy=4.6, scale=1.0):
    raw = [(cx + 0.1, cy - 3.55), (cx + 2.2, cy - 2.95), (cx + 3.35, cy - 0.6),
           (cx + 3.1, cy + 1.65), (cx + 1.75, cy + 3.45), (cx + 0.15, cy + 3.95),
           (cx - 1.55, cy + 2.95), (cx - 2.55, cy + 0.9), (cx - 2.25, cy - 1.5),
           (cx - 1.05, cy - 3.0)]
    pts = [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in raw]
    m = sk.poly(pts, pal, angle=60)
    def detail(d):
        ridge = [(cx + 0.65, cy - 2.9), (cx + 0.4, cy + 3.1)]
        if scale != 1.0:
            ridge = [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in ridge]
        dline(d, ridge, C(pal["lo"], 150), 0.28)
        dline(d, [(cx - 0.25, cy - 2.75), (cx - 0.35, cy + 2.85)], C(pal["hi"], 205), 0.24)
        dline(d, [(cx - 1.15, cy - 2.65), (cx - 2.05, cy - 0.5), (cx + 0.15, cy + 3.55)],
              C(pal["hi"], 220), 0.30)
        dline(d, [(cx + 2.85, cy - 0.4), (cx + 2.5, cy + 1.55), (cx + 1.45, cy + 3.1)],
              C(pal["lo"], 180), 0.26)
        dglint(d, cx - 0.9, cy - 1.6, 0.6)
    sk.paint(m, detail)
    return m


def _draw_hatchet_head(sk, pal, cx=11.0, cy=4.8, scale=1.0):
    raw = [(cx - 2.4, cy - 2.8), (cx + 1.4, cy - 3.2), (cx + 3.6, cy - 1.4),
           (cx + 4.0, cy + 1.1), (cx + 2.2, cy + 3.2), (cx - 0.3, cy + 3.6),
           (cx - 2.0, cy + 2.2), (cx - 2.1, cy - 0.3)]
    pts = [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in raw]
    m = sk.poly(pts, pal, angle=35)
    edge = [(cx + 2.7, cy - 2.4), (cx + 3.55, cy - 0.9), (cx + 3.55, cy + 1.0), (cx + 2.1, cy + 2.8)]
    if scale != 1.0:
        edge = [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in edge]
    metal_finish(sk, m, pal, edge=edge, shade=[(cx - 1.9, cy + 2.0), (cx - 1.9, cy - 0.2)],
                 glints=[(cx + 1.4, cy - 1.9, 0.6)])
    # poll / hammer back
    poll_box = [cx - 3.5, cy - 2.3, cx - 1.7, cy + 2.0]
    if scale != 1.0:
        poll_box = [cx + (poll_box[0] - cx) * scale, cy + (poll_box[1] - cy) * scale,
                    cx + (poll_box[2] - cx) * scale, cy + (poll_box[3] - cy) * scale]
    pm = sk.rrect(poll_box, 0.35, stops=[(0, pal["hi"]), (0.45, pal["base"]), (1, pal["lo"])], angle=20)
    sk.paint(pm, lambda d: dline(d, [(poll_box[0] + 0.3, poll_box[1] + 0.45),
                                     (poll_box[2] - 0.3, poll_box[1] + 0.45)], C(pal["hi"], 210), 0.2))
    return m


def _draw_hammer_head(sk, pal, cx=10.6, cy=4.5, scale=1.0):
    def tf(x, y):
        return (cx + (x - cx) * scale, cy + (y - cy) * scale)
    # 3d box: top, front, right faces
    top = [tf(7.2, 1.0), tf(13.2, 1.7), tf(12.4, 3.2), tf(6.5, 2.5)]
    front = [tf(6.5, 2.5), tf(12.4, 3.2), tf(12.1, 7.3), tf(6.2, 6.6)]
    side = [tf(12.4, 3.2), tf(13.2, 1.7), tf(12.9, 5.8), tf(12.1, 7.3)]
    mtop = sk.poly(top, stops=[(0, pal["hi"]), (0.6, pal["base"]), (1, pal["lo"])], angle=35)
    mfront = sk.poly(front, stops=[(0, pal["hi"]), (0.35, pal["base"]), (1, pal["lo"])], angle=70)
    mside = sk.poly(side, stops=[(0, pal["lo"]), (0.6, darken(pal["base"], 0.25)), (1, darken(pal["lo"], 0.25))], angle=80)
    def detail(d):
        dline(d, [tf(7.2, 1.05), tf(13.15, 1.72)], C(pal["hi"], 235), 0.3)
        dline(d, [tf(6.5, 2.55), tf(12.35, 3.25)], (255, 255, 255, 125), 0.16)
        dline(d, [tf(12.1, 7.25), tf(6.2, 6.55)], C(pal["lo"], 220), 0.3)
        # banding and rivets
        for u in (0.30, 0.68):
            x0, y0 = tf(6.3 + 6.0 * u, 2.4 + 0.85 * u)
            x1, y1 = tf(6.05 + 6.05 * u, 6.75 + 0.9 * u)
            dline(d, [(x0, y0), (x1, y1)], C(pal["lo"], 170), 0.28)
            dline(d, [(x0 + 0.18, y0), (x1 + 0.18, y1)], C(pal["hi"], 150), 0.13)
        for rx, ry in [tf(7.35, 3.6), tf(11.55, 6.1)]:
            dellipse(d, [rx - 0.28, ry - 0.28, rx + 0.28, ry + 0.28], C(pal["lo"], 235))
            dellipse(d, [rx - 0.16, ry - 0.16, rx + 0.14, ry + 0.14], C(pal["hi"], 220))
        dglint(d, tf(8.6, 2.25)[0], tf(8.6, 2.25)[1], 0.72)
    sk.paint(ImageChops.lighter(ImageChops.lighter(mtop, mfront), mside), detail)
    return mfront


def _draw_excavator_head(sk, pal):
    return _draw_shovel_head(sk, pal, cx=11.0, cy=4.8, scale=1.24)


def _draw_chisel_head(sk, pal):
    raw = [(10.3, 1.8), (12.7, 1.3), (13.3, 2.5), (13.0, 4.7), (11.6, 6.1), (10.2, 5.5), (9.7, 3.7)]
    m = sk.poly(raw, pal, angle=45)
    metal_finish(sk, m, pal, edge=[(12.7, 1.35), (13.25, 2.5), (12.95, 4.6)],
                 shade=[(10.35, 1.95), (9.85, 3.7), (10.25, 5.35)], glints=[(11.4, 2.6, 0.58)])
    return m


def _draw_mattock_head(sk, pal):
    # pick on the left, adze on the right, hub in the middle
    pick = crescent_poly((9.6, 5.0), (2.2, 5.4), (4.4, 1.6), (4.9, 3.7))
    mp = sk.poly(pick, pal, angle=50)
    metal_finish(sk, mp, pal, edge=_quad((9.4, 4.6), (4.4, 1.9), (2.4, 5.1), 12),
                 shade=_quad((9.2, 5.3), (4.9, 3.9), (2.8, 5.4), 10))
    adze = [(10.0, 3.0), (12.7, 1.6), (14.3, 2.4), (13.7, 5.8), (11.2, 6.9), (9.8, 5.4)]
    ma = sk.poly(adze, pal, angle=60)
    metal_finish(sk, ma, pal, edge=[(12.6, 1.7), (14.2, 2.45), (13.65, 5.75)],
                 shade=[(10.3, 3.1), (10.0, 5.2), (11.3, 6.65)], glints=[(11.5, 2.45, 0.58)])
    hub = sk.rrect([8.4, 2.9, 10.4, 6.6], 0.45, stops=[(0, pal["hi"]), (0.45, pal["base"]), (1, pal["lo"])], angle=80)
    sk.paint(hub, lambda d: dline(d, [(8.85, 3.5), (8.85, 6.0)], C(pal["hi"], 190), 0.2))


def _double_axe_head(sk, pal, pointed=False):
    # left and right axe blades around a central hub
    if pointed:
        left = [(8.6, 1.9), (5.2, 1.2), (2.1, 3.3), (1.5, 5.6), (3.2, 8.0), (5.6, 8.7), (8.2, 7.0), (7.6, 4.5)]
        right = [(9.4, 1.9), (12.8, 1.2), (14.5, 3.3), (14.8, 5.6), (13.1, 8.0), (10.7, 8.7), (8.9, 7.0), (9.4, 4.5)]
    else:
        left = [(8.3, 1.8), (4.3, 1.4), (1.6, 2.8), (1.2, 6.2), (2.1, 8.4), (5.2, 8.2), (8.1, 6.9), (7.5, 4.5)]
        right = [(9.7, 1.8), (13.7, 1.4), (14.5, 2.8), (14.8, 6.2), (13.9, 8.4), (10.8, 8.2), (9.9, 6.9), (10.5, 4.5)]
    for pts, edge in [(left, [(8.1, 2.2), (4.5, 1.8), (2.0, 3.0), (1.6, 6.1), (2.5, 8.1)]),
                      (right, [(9.9, 2.2), (13.5, 1.8), (14.2, 3.0), (14.4, 6.1), (13.5, 8.1)])]:
        m = sk.poly(pts, pal, angle=40 if pts is left else 140)
        metal_finish(sk, m, pal, edge=edge, glints=[(3.6, 3.1, 0.58), (12.6, 3.1, 0.58)])
    hub = sk.rrect([7.5, 2.7, 10.5, 7.2], 0.45,
                   stops=[(0, pal["hi"]), (0.4, pal["base"]), (1, pal["lo"])], angle=90)
    sk.paint(hub, lambda d: (dline(d, [(8.1, 3.3), (8.1, 6.4)], C(pal["hi"], 190), 0.22),
                             dline(d, [(9.9, 3.3), (9.9, 6.4)], C(pal["lo"], 170), 0.2)))
    if pointed:
        sk.poly([(8.0, 2.2), (9.0, 2.2), (8.5, 0.7)], pal, angle=90)


def _draw_scythe_blade(sk, pal, handle_end=(9.4, 4.7)):
    outer = _quad((10.0, 3.8), (5.2, -0.4), (1.1, 2.8), 20)
    inner = _quad((1.1, 2.8), (5.8, 1.7), (9.2, 5.1), 18)
    pts = outer + inner[1:-1]
    m = sk.poly(pts, pal, angle=55)
    metal_finish(sk, m, pal, edge=outer[:-2], shade=inner[:-2],
                 glints=[(6.3, 1.7, 0.68), (3.2, 2.2, 0.5)])
    return m


def _draw_pan(sk, pal):
    cx, cy, r = 6.2, 5.9, 4.25
    outer = sk.ellipse([cx - r, cy - r, cx + r, cy + r],
                       stops=[(0, pal["hi"]), (0.35, pal["base"]), (1, pal["lo"])], angle=125)
    inner_r = r - 0.8
    inner_col = mix(pal["lo"], (26, 24, 28), 0.62)
    inner = sk.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r],
                       stops=[(0, darken(inner_col, 0.25)), (0.55, inner_col),
                              (1, mix(inner_col, pal["base"], 0.35))], angle=130)
    def detail(d):
        darc(d, [cx - r + 0.25, cy - r + 0.25, cx + r - 0.25, cy + r - 0.25], 185, 300,
             C(pal["hi"], 235), 0.32)
        darc(d, [cx - inner_r + 0.1, cy - inner_r + 0.1, cx + inner_r - 0.1, cy + inner_r - 0.1],
             200, 315, (255, 255, 255, 100), 0.16)
        darc(d, [cx - inner_r + 0.1, cy - inner_r + 0.1, cx + inner_r - 0.1, cy + inner_r - 0.1],
             20, 135, C(pal["lo"], 150), 0.2)
        dglint(d, cx - 2.2, cy - 2.3, 0.65)
    sk.paint(ImageChops.lighter(outer, inner), detail)
    # handle towards bottom-right
    draw_handle(sk, (14.0, 13.7), (8.7, 8.4), 1.15, DARK_WOOD, wrap=True, pommel=False, seed=31)
    # hanging hole
    hm = sk.mask_ellipse([13.15, 12.85, 14.0, 13.7])
    sk.paint(hm, lambda d: dellipse(d, [13.15, 12.85, 14.0, 13.7], (22, 16, 14, 230)))
    sk.stroke([(cx + 2.8, cy + 2.7), (cx + 3.8, cy + 3.7)], 0.85, pal, angle=45)


def _draw_battlesign(sk, pal):
    draw_handle(sk, (7.5, 14.0), (7.7, 8.0), 1.12, DARK_WOOD, wrap=True, pommel=True, seed=41)
    board = sk.rrect([1.6, 1.5, 11.6, 8.3], 0.55,
                     stops=[(0, pal["hi"]), (0.35, pal["base"]), (1, pal["lo"])], angle=75)
    def detail(d):
        dline(d, [(2.2, 2.0), (11.0, 2.0)], C(pal["hi"], 220), 0.26)
        dline(d, [(1.9, 7.9), (11.2, 7.9)], C(pal["lo"], 200), 0.24)
        # plank grooves + nail heads
        for yy in (3.5, 5.3):
            dline(d, [(2.25, yy), (10.95, yy)], C(pal["lo"], 135), 0.15)
        for nx_, ny_ in [(2.35, 2.35), (10.85, 2.35), (2.35, 7.4), (10.85, 7.4)]:
            dellipse(d, [nx_ - 0.24, ny_ - 0.24, nx_ + 0.24, ny_ + 0.24], C(pal["lo"], 235))
            dellipse(d, [nx_ - 0.13, ny_ - 0.13, nx_ + 0.1, ny_ + 0.1], C(pal["hi"], 220))
        # painted battle mark
        dline(d, [(4.1, 4.4), (8.8, 4.0)], C((35, 24, 20, 190)), 0.34)
        dline(d, [(4.6, 5.6), (8.2, 5.3)], C((35, 24, 20, 150)), 0.22)
        dglint(d, 4.0, 2.1, 0.6)
    sk.paint(board, detail)
    # metal edge caps
    for bx in (1.55, 11.05):
        cm = sk.rrect([bx, 1.45, bx + 0.55, 8.35], 0.2,
                      stops=[(0, pal["hi"]), (0.5, pal["base"]), (1, pal["lo"])], angle=90)
        sk.paint(cm, lambda d: dline(d, [(bx + 0.17, 1.9), (bx + 0.17, 7.7)], C(pal["hi"], 190), 0.16))


def _draw_bow(sk, pal, hp, long_bow=False):
    if long_bow:
        p0, p1 = (3.0, 1.0), (3.5, 15.0)
        c_out = (13.2, 8.0)
        c_in = (10.0, 8.0)
        grip_t = 0.5
    else:
        p0, p1 = (4.1, 1.7), (4.6, 14.3)
        c_out = (12.2, 8.0)
        c_in = (9.3, 8.0)
        grip_t = 0.5
    # outer and inner curves define a tapered wooden bow limb
    outer = _quad(p0, c_out, p1, 20)
    inner = _quad(p1, c_in, p0, 20)
    pts = outer + inner[1:-1]
    m = sk.poly(pts, pal, angle=25)
    def detail(d):
        dline(d, outer, C(pal["hi"], 225), 0.28)
        dline(d, inner, C(pal["lo"], 200), 0.30)
        # limb bindings
        for t in (0.24, 0.76):
            i = int(t * 20)
            ox, oy = outer[i]
            ix, iy = inner[20 - i]
            dline(d, [(ox, oy), (ix, iy)], LEATHER, 0.4)
        dglint(d, outer[12][0] - 0.2, outer[12][1] + 0.3, 0.5)
    sk.paint(m, detail)
    # string
    string_col = (236, 232, 216, 235)
    s = _make_stroke_mask([p0, p1], 0.22)
    sk._add(s, flat=string_col)
    sk.paint(s, lambda d: dline(d, [((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5),
                                    (p0[0] + (p1[0] - p0[0]) * 0.12, p0[1] + (p1[1] - p0[1]) * 0.12)],
                                (160, 150, 130, 160), 0.1))
    # centre grip wrap
    mid_y = 8.0
    mid = _quad(p0, c_out, p1, 20)[10]
    for dy in (-1.05, -0.55, 0.0, 0.55, 1.05):
        y = mid_y + dy
        xa = mid[0] - 1.9
        xb = mid[0] + 0.8
        dline(ImageDraw.Draw(sk.im), [(xa, y - 0.25), (xb, y + 0.25)], LEATHER, 0.36)
    cap = sk.ellipse([mid[0] - 2.0, mid[1] - 1.15, mid[0] + 0.7, mid[1] + 1.15],
                     stops=[(0, hp["hi"]), (0.5, hp["base"]), (1, hp["lo"])], angle=40)
    sk.paint(cap, lambda d: dline(d, [(mid[0] - 1.5, mid[1] - 0.55), (mid[0] + 0.2, mid[1] - 0.55)],
                                  C(hp["hi"], 180), 0.15))
    for dy in (-0.45, 0.0, 0.45):
        def band(d, yy=mid[1] + dy):
            dline(d, [(mid[0] - 1.8, yy - 0.3), (mid[0] + 0.5, yy + 0.3)], LEATHER, 0.28)
        sk.paint(cap, band)


def _draw_crossbow(sk, pal, hp):
    # wood stock pointing up-right
    draw_handle(sk, (3.9, 13.5), (10.2, 4.5), 1.35, hp, wrap=True, pommel=True, seed=51)
    # bow limbs across the top, perpendicular to stock
    limb_a = _quad((10.2, 4.6), (4.8, 1.4), (1.5, 2.6), 16)
    limb_b = _quad((10.2, 4.6), (12.4, 8.6), (14.0, 9.3), 16)
    for curve in (limb_a, limb_b):
        # tapered strip along curve
        pts_l = []
        pts_r = []
        n = len(curve)
        for i, (x, y) in enumerate(curve):
            t = i / (n - 1)
            w = 0.85 * (1 - t) + 0.42 * t
            j0 = max(0, i - 1)
            j1 = min(n - 1, i + 1)
            dx, dy = curve[j1][0] - curve[j0][0], curve[j1][1] - curve[j0][1]
            L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L, dx / L
            pts_l.append((x + nx * w, y + ny * w))
            pts_r.append((x - nx * w, y - ny * w))
        pts = pts_l + list(reversed(pts_r))
        m = sk.poly(pts, pal, angle=55)
        metal_finish(sk, m, pal, edge=curve, glints=[])
    # string + trigger line
    tip_a, tip_b = limb_a[-1], limb_b[-1]
    draw_point = (7.4, 9.0)
    s1 = _make_stroke_mask([tip_a, draw_point, tip_b], 0.20)
    sk._add(s1, flat=(236, 232, 216, 235))
    # steel bolt loaded along the stock
    b0, b1 = (7.1, 9.4), (12.1, 2.6)
    bm = sk.stroke([b0, b1], 0.42, STEEL, angle=45)
    sk.paint(bm, lambda d: dline(d, [(b0[0] + 0.4, b0[1] - 0.3), (b1[0] - 0.4, b1[1] + 0.35)],
                                  (245, 248, 250, 200), 0.13))
    sk.poly([(12.1, 2.6), (13.0, 1.0), (11.2, 2.4)], STEEL, angle=55)
    # trigger housing
    tm = sk.rrect([6.6, 9.2, 8.5, 11.0], 0.28, stops=[(0, pal["hi"]), (0.5, pal["base"]), (1, pal["lo"])], angle=70)
    sk.paint(tm, lambda d: (dline(d, [(6.9, 9.6), (8.2, 9.6)], C(pal["hi"], 210), 0.16),
                            dline(d, [(7.0, 10.5), (7.6, 10.8)], C(pal["lo"], 220), 0.2)))
    # centre binding
    socket(sk, 10.1, 4.65, 1.9, 1.25, pal, angle=80)


# ---------------------------------------------------------------------------
# Tool renderers
# ---------------------------------------------------------------------------

def render_tool(kind, pal, seed=0):
    sk = Sketch()
    hp = WOOD
    if kind == "pickaxe":
        draw_handle(sk, (3.7, 13.5), (8.3, 4.6), 1.15, hp, seed=seed)
        socket(sk, 8.0, 4.35, 2.0, 1.25, pal, angle=80)
        _draw_pickaxe_head(sk, pal, 8.0, 3.8)
    elif kind == "shovel":
        draw_handle(sk, (3.8, 13.5), (9.8, 6.8), 1.12, hp, seed=seed + 1)
        socket(sk, 9.85, 6.9, 1.35, 1.05, pal, angle=60)
        _draw_shovel_head(sk, pal, 11.0, 4.7)
    elif kind == "hatchet":
        draw_handle(sk, (3.7, 13.5), (9.8, 6.4), 1.16, hp, seed=seed + 2)
        socket(sk, 9.8, 6.3, 1.35, 1.05, pal, angle=70)
        _draw_hatchet_head(sk, pal, 11.0, 4.7)
    elif kind in ("broadsword", "longsword", "rapier", "dagger", "cutlass", "cleaver"):
        _draw_sword(sk, pal, hp, kind)
    elif kind == "frypan":
        _draw_pan(sk, pal)
    elif kind == "battlesign":
        _draw_battlesign(sk, pal)
    elif kind == "mattock":
        draw_handle(sk, (3.7, 13.5), (9.6, 6.0), 1.15, hp, seed=seed + 3)
        _draw_mattock_head(sk, pal)
    elif kind == "chisel":
        draw_handle(sk, (3.7, 13.5), (10.0, 5.7), 1.05, hp, seed=seed + 4)
        socket(sk, 10.05, 5.65, 1.3, 1.0, pal, angle=55)
        _draw_chisel_head(sk, pal)
    elif kind == "lumberaxe":
        draw_handle(sk, (3.7, 13.5), (8.6, 6.1), 1.18, hp, seed=seed + 5)
        _double_axe_head(sk, pal, pointed=False)
    elif kind == "battleaxe":
        draw_handle(sk, (3.7, 13.5), (8.7, 6.2), 1.18, hp, seed=seed + 6)
        _double_axe_head(sk, pal, pointed=True)
    elif kind == "scythe":
        draw_handle(sk, (3.7, 13.6), (9.5, 4.6), 1.18, hp, seed=seed + 7)
        socket(sk, 9.45, 4.65, 1.3, 1.05, pal, angle=45)
        _draw_scythe_blade(sk, pal)
    elif kind == "excavator":
        draw_handle(sk, (3.7, 13.5), (9.4, 6.9), 1.28, hp, seed=seed + 8)
        socket(sk, 9.6, 6.8, 1.65, 1.15, pal, angle=60)
        _draw_excavator_head(sk, pal)
    elif kind == "hammer":
        draw_handle(sk, (3.7, 13.5), (9.2, 6.6), 1.25, hp, seed=seed + 9)
        socket(sk, 9.15, 6.65, 1.55, 1.15, pal, angle=80)
        _draw_hammer_head(sk, pal)
    elif kind == "shortbow":
        _draw_bow(sk, pal, hp, long_bow=False)
    elif kind == "longbow":
        _draw_bow(sk, pal, hp, long_bow=True)
    elif kind == "crossbow":
        _draw_crossbow(sk, pal, hp)
    else:
        return None
    return finish(sk)


def render_base_tool(item_id):
    return render_tool(BASE_TOOL_KIND[item_id], BASE_TOOL_PAL[item_id], seed=7)


def split_material_tool(item_id):
    for mid in sorted(MATERIAL_PALS, key=len, reverse=True):
        prefix = mid + "_"
        if item_id.startswith(prefix):
            kind = item_id[len(prefix):]
            if kind in TOOL_KINDS:
                return mid, kind
    return None, None

# ---------------------------------------------------------------------------
# Materials: ingots, nuggets, dusts, gems, chunks, blobs, bricks
# ---------------------------------------------------------------------------

def render_ingot(pal, seed=0):
    sk = Sketch()
    top_pts = [(3.2, 5.9), (10.3, 2.9), (14.3, 5.7), (7.2, 8.8)]
    left_pts = [(3.2, 5.9), (7.2, 8.8), (7.2, 11.9), (3.2, 9.0)]
    right_pts = [(7.2, 8.8), (14.3, 5.7), (14.3, 8.8), (7.2, 11.9)]
    top = sk.poly(top_pts, stops=[(0, pal["hi"]), (0.32, pal["base"]),
                                  (0.70, lighten(pal["base"], 0.10)), (1, pal["lo"])], angle=55)
    left = sk.poly(left_pts, stops=[(0, pal["base"]), (0.42, pal["base"]), (1, pal["lo"])], angle=105)
    right = sk.poly(right_pts, stops=[(0, mix(pal["base"], pal["lo"], 0.38)),
                                      (0.55, mix(pal["base"], pal["lo"], 0.68)),
                                      (1, darken(pal["lo"], 0.28))], angle=105)

    def top_detail(d):
        dpoly(d, [(3.7, 5.85), (10.25, 3.05), (13.4, 5.4), (6.7, 8.1)],
              (255, 255, 255, 42))
        dpoly(d, [(4.2, 5.55), (8.2, 3.75), (9.4, 4.15), (5.4, 6.05)],
              (255, 255, 255, 95))
        dline(d, [(3.3, 5.85), (10.3, 2.97), (14.15, 5.68)], C(pal["hi"], 235), 0.28)
        dline(d, [(3.9, 6.45), (10.05, 3.55)], (255, 255, 255, 140), 0.12)
        # brushed-metal streaks + embossed diamond stamp
        for t, off, ln in [(0.2, 0.0, 1.5), (0.45, 0.15, 1.8), (0.66, -0.1, 1.4)]:
            x = 4.0 + t * 8.2 + off
            y = 5.7 - t * 2.4 + off * 0.3
            dline(d, [(x, y), (x + ln, y - 0.48)], C(pal["lo"], 105), 0.11)
        dpoly(d, [(9.2, 5.05), (10.05, 5.35), (9.3, 6.05), (8.45, 5.72)],
              C(pal["lo"], 95))
        dline(d, [(9.2, 5.12), (10.0, 5.4), (9.3, 5.98)], C(pal["hi"], 150), 0.10)
        dglint(d, 10.55, 3.95, 0.68)
    sk.paint(top, top_detail)

    def left_detail(d):
        dline(d, [(3.55, 6.55), (6.85, 8.85)], C(pal["hi"], 190), 0.24)
        dline(d, [(3.5, 8.7), (6.9, 11.3)], C(pal["lo"], 210), 0.30)
        dline(d, [(4.0, 7.55), (6.7, 9.55)], (255, 255, 255, 65), 0.13)
    sk.paint(left, left_detail)

    def right_detail(d):
        dline(d, [(7.5, 9.1), (14.0, 6.0)], C(pal["hi"], 125), 0.18)
        dline(d, [(7.5, 11.45), (14.0, 8.45)], C(pal["lo"], 225), 0.34)
        for i in range(4):
            x = 8.2 + i * 1.25
            dline(d, [(x, 10.75 - i * 0.28), (x + 0.55, 9.65 - i * 0.28)],
                  C(pal["lo"], 100), 0.11)
        # rim reflection
        dline(d, [(13.9, 6.2), (13.9, 8.3)], C(pal["hi"], 150), 0.15)
    sk.paint(right, right_detail)
    # crisp seam lines between faces
    def seams(d):
        dline(d, [(3.25, 5.95), (7.2, 8.82), (14.2, 5.75)], C(pal["lo"], 160), 0.16)
        dline(d, [(7.2, 8.85), (7.2, 11.86)], C(pal["lo"], 190), 0.18)
    sk.paint(ImageChops.lighter(ImageChops.lighter(top, left), right), seams)
    return finish(sk)


def render_nugget(pal, seed=0):
    sk = Sketch()
    outer = [(4.4, 6.1), (7.7, 3.3), (11.6, 4.4), (13.4, 7.3),
             (12.0, 10.6), (8.6, 12.7), (5.1, 11.4), (3.4, 8.9)]
    m = sk.poly(outer, stops=[(0, pal["hi"]), (0.35, pal["base"]),
                              (0.72, pal["base"]), (1, pal["lo"])], angle=55)

    def facets(d):
        dpoly(d, [(4.5, 6.1), (7.7, 3.4), (8.6, 6.4), (5.5, 7.6)],
              C(pal["hi"], 170))
        dpoly(d, [(8.6, 6.4), (11.55, 4.55), (13.1, 7.35), (9.6, 8.7)],
              (255, 255, 255, 48))
        dpoly(d, [(5.5, 7.6), (8.6, 6.4), (9.6, 9.2), (6.4, 10.7)],
              C(pal["base"], 80))
        dpoly(d, [(9.6, 9.2), (13.1, 7.35), (11.85, 10.45), (8.65, 12.4)],
              C(pal["lo"], 130))
        dpoly(d, [(5.1, 11.2), (6.4, 10.7), (9.6, 9.2), (8.65, 12.4)],
              C(pal["lo"], 175))
        dline(d, [(4.55, 6.15), (7.7, 3.45), (11.5, 4.5)], C(pal["hi"], 235), 0.27)
        dline(d, [(8.65, 12.55), (12.0, 10.5)], C(pal["lo"], 220), 0.24)
        dline(d, [(5.55, 7.65), (8.6, 6.45), (9.55, 9.2)], (255, 255, 255, 80), 0.13)
        dline(d, [(9.6, 9.2), (8.7, 12.25)], C(pal["lo"], 150), 0.13)
        dglint(d, 7.0, 4.9, 0.62)
    sk.paint(m, facets)
    return finish(sk)


def render_dust(pal, seed=0):
    sk = Sketch()
    mask = _new_mask()
    md = ImageDraw.Draw(mask)
    for box in [(2.2, 9.9, 13.8, 13.4), (3.6, 7.7, 12.4, 12.6),
                (4.9, 6.0, 11.1, 10.4), (6.1, 4.7, 10.0, 8.6),
                (6.9, 4.1, 9.3, 6.5)]:
        md.ellipse([box[0] * K, box[1] * K, box[2] * K, box[3] * K], fill=255)
    sk._add(mask, stops=[(0, pal["hi"]), (0.35, pal["base"]),
                         (0.72, pal["base"]), (1, pal["lo"])], angle=108)
    rnd = random.Random(seed + 5)

    def grains(d):
        for _ in range(260):
            gx = rnd.uniform(2.2, 13.8)
            gy = rnd.uniform(3.8, 13.4)
            r = rnd.uniform(0.7, 2.0) / K * 1.0  # internal pixels -> units
            r_units = rnd.uniform(0.06, 0.17)
            col = rnd.choice([C(pal["hi"], 210), C(pal["base"], 190),
                              C(pal["lo"], 180), (255, 255, 255, 110)])
            d.ellipse([(gx - r_units) * K, (gy - r_units) * K,
                       (gx + r_units) * K, (gy + r_units) * K], fill=col)
        # bright crest and shaded foot
        dline(d, _quad((5.1, 7.9), (8.0, 3.7), (10.9, 7.9), 12), C(pal["hi"], 150), 0.55)
        dline(d, _quad((4.0, 11.6), (8.0, 13.0), (12.0, 11.6), 12), C(pal["lo"], 155), 0.55)
    sk.paint(mask, grains)
    # spilled grains around the pile (not outlined)
    d = ImageDraw.Draw(sk.im)
    for _ in range(10):
        ang = rnd.uniform(0, math.pi)
        gx = 8.0 + math.cos(ang) * rnd.uniform(5.2, 6.7)
        gy = 11.3 + math.sin(ang) * rnd.uniform(1.7, 2.3)
        r = rnd.uniform(0.08, 0.16)
        d.ellipse([(gx - r) * K, (gy - r) * K, (gx + r) * K, (gy + r) * K],
                  fill=C(rnd.choice([pal["base"], pal["lo"], pal["hi"]]), 220))
    return finish(sk)


def render_gem(pal, seed=0, tall=False):
    sk = Sketch()
    if tall:
        outer = [(8.0, 1.3), (11.8, 4.2), (12.9, 8.2), (11.2, 12.3),
                 (8.0, 14.7), (4.8, 12.3), (3.1, 8.2), (4.2, 4.2)]
    else:
        outer = [(8.0, 1.8), (11.7, 3.5), (14.0, 7.4), (11.6, 11.7),
                 (8.0, 14.2), (4.4, 11.7), (2.0, 7.4), (4.3, 3.5)]
    m = sk.poly(outer, stops=[(0, pal["hi"]), (0.30, pal["base"]),
                              (0.70, pal["base"]), (1, pal["lo"])], angle=55)

    def facets(d):
        # brilliant-cut facets
        dpoly(d, [(8.0, 3.2), (11.4, 5.6), (8.0, 8.3), (4.6, 5.6)],
              (255, 255, 255, 70))
        dpoly(d, [(4.4, 3.55), (8.0, 1.95), (8.0, 3.2), (4.6, 5.6)],
              C(pal["hi"], 155))
        dpoly(d, [(8.0, 1.95), (11.6, 3.55), (11.4, 5.6), (8.0, 3.2)],
              (255, 255, 255, 55))
        dpoly(d, [(2.3, 7.45), (4.6, 5.6), (8.0, 8.3), (4.55, 11.4)],
              C(pal["base"], 85))
        dpoly(d, [(13.75, 7.45), (11.4, 5.6), (8.0, 8.3), (11.45, 11.4)],
              C(pal["lo"], 110))
        dpoly(d, [(4.55, 11.4), (8.0, 8.3), (11.45, 11.4), (8.0, 13.95)],
              C(pal["lo"], 150))
        # crisp facet lines
        dline(d, [(4.45, 3.6), (8.0, 1.95), (11.55, 3.55)], C(pal["hi"], 240), 0.28)
        dline(d, [(4.65, 5.65), (8.0, 3.25), (11.35, 5.65)], (255, 255, 255, 135), 0.16)
        dline(d, [(8.0, 3.25), (8.0, 8.25)], (255, 255, 255, 110), 0.14)
        dline(d, [(4.65, 5.65), (8.0, 8.25), (11.35, 5.65)], C(pal["lo"], 135), 0.14)
        dline(d, [(4.6, 11.35), (8.0, 8.25), (11.4, 11.35)], C(pal["lo"], 150), 0.14)
        dline(d, [(2.3, 7.5), (4.6, 11.35)], C(pal["lo"], 170), 0.22)
        dline(d, [(13.7, 7.5), (11.4, 11.35)], C(pal["lo"], 190), 0.22)
        dglint(d, 6.1, 4.4, 0.70)
        dglint(d, 10.1, 9.7, 0.40)
    sk.paint(m, facets)
    return finish(sk)


def render_chunk(pal, seed=0, style="ore"):
    """Raw ore chunk, grout/slag clod, or jagged bone-like shard."""
    sk = Sketch()
    rnd = random.Random(seed + 17)
    rock_lo = mix(pal["lo"], (52, 50, 58), 0.55)
    rock = mix(pal["base"], (104, 102, 108), 0.45)
    rock_hi = lighten(rock, 0.28)
    outer = [(3.0, 6.3), (5.4, 3.3), (9.1, 2.2), (12.6, 4.2),
             (13.9, 8.1), (12.2, 11.6), (8.4, 13.2), (4.7, 11.7), (2.5, 9.1)]
    if style in ("grout", "slag"):
        outer = [(3.2, 8.4), (4.4, 5.2), (7.3, 3.4), (10.4, 4.1),
                 (13.2, 6.5), (13.6, 9.6), (11.2, 12.2), (7.4, 13.0), (4.2, 11.2)]
    elif style == "bone":
        outer = [(4.2, 5.1), (6.2, 2.2), (9.0, 3.2), (11.6, 2.0), (13.6, 4.4),
                 (12.0, 6.7), (13.0, 9.8), (10.7, 12.7), (8.0, 11.4),
                 (5.6, 13.2), (3.8, 10.9), (4.9, 8.4), (2.9, 6.6)]
    base_stops = [(0, rock_hi), (0.33, rock), (0.72, rock), (1, rock_lo)]
    if style == "slag":
        base_stops = [(0, (78, 64, 58)), (0.35, (52, 44, 43)), (1, (24, 20, 21))]
    elif style == "bone":
        base_stops = [(0, lighten(pal["hi"], 0.15)), (0.4, pal["base"]),
                      (0.75, mix(pal["base"], pal["lo"], 0.4)), (1, pal["lo"])]
    m = sk.poly(outer, stops=base_stops, angle=115)

    def detail(d):
        # big rock facets
        facets = [
            [(3.4, 6.4), (5.6, 3.6), (8.0, 4.4), (6.3, 7.8)],
            [(8.0, 4.4), (11.8, 4.2), (12.8, 7.6), (9.4, 8.2), (7.2, 7.2)],
            [(6.3, 7.8), (9.4, 8.2), (10.1, 11.2), (7.8, 12.4), (5.1, 10.9)],
            [(9.4, 8.2), (12.8, 7.6), (11.8, 11.0), (10.1, 11.2)],
        ]
        for i, pts in enumerate(facets):
            col = C(rock_hi if i == 0 else (rock_lo if i >= 2 else rock), 75)
            dpoly(d, pts, col)
        for a, b, c in [((3.5, 6.4), (6.3, 7.8), (8.0, 4.4)),
                        ((8.0, 4.4), (9.4, 8.2), (12.7, 7.5)),
                        ((6.3, 7.8), (7.8, 12.3), (5.1, 10.9)),
                        ((9.4, 8.2), (10.1, 11.2), (11.8, 11.0))]:
            dline(d, [a, b, c], C(rock_lo, 170), 0.20)
        dline(d, [(3.4, 6.3), (5.5, 3.5), (9.0, 2.4)], C(rock_hi, 205), 0.24)
        if style == "ore":
            # embedded metallic nuggets and veins
            spots = [(5.6, 6.1, 1.15, 0.9, 22), (9.9, 5.3, 1.35, 0.95, -20),
                     (8.8, 9.4, 1.05, 0.8, 30), (11.0, 9.9, 0.75, 0.6, 10),
                     (5.4, 9.6, 0.7, 0.55, -30)]
            for cx_, cy_, rx, ry, ang in spots:
                pts = []
                n = 7
                for k in range(n):
                    th = 2 * math.pi * k / n
                    rr = 1.0 + rnd.uniform(-0.22, 0.2)
                    pts.append((cx_ + math.cos(th) * rx * rr,
                                cy_ + math.sin(th) * ry * rr))
                nm = sk.poly(pts, stops=[(0, pal["hi"]), (0.45, pal["base"]),
                                         (1, pal["lo"])], angle=55)
                sk.paint(nm, lambda dd, cx_=cx_, cy_=cy_: (
                    dline(dd, [(cx_ - 0.35, cy_ - 0.25), (cx_ + 0.25, cy_ - 0.38)],
                          (255, 255, 255, 150), 0.14),
                    dline(dd, [(cx_ - 0.25, cy_ + 0.3), (cx_ + 0.4, cy_ + 0.1)],
                          C(pal["lo"], 170), 0.14),
                ))
            dglint(d, 10.0, 4.9, 0.62)
            dglint(d, 5.4, 5.7, 0.44)
        elif style == "slag":
            for _ in range(6):
                x0, y0 = rnd.uniform(4.6, 11.0), rnd.uniform(4.2, 10.8)
                pts = [(x0, y0)]
                for _k in range(3):
                    pts.append((pts[-1][0] + rnd.uniform(-1.2, 1.4),
                                pts[-1][1] + rnd.uniform(-0.8, 0.9)))
                dline(d, pts, (68, 38, 24, 220), 0.34)
                dline(d, pts, (240, 124, 34, 235), 0.18)
            dglint(d, 9.0, 5.2, 0.5, (255, 200, 110, 220))
        elif style == "grout":
            for _ in range(5):
                x0, y0 = rnd.uniform(4.2, 11.0), rnd.uniform(4.4, 11.0)
                dline(d, [(x0, y0), (x0 + rnd.uniform(-1.2, 1.4), y0 + rnd.uniform(-1.0, 1.0))],
                      C(pal["lo"], 160), 0.16)
            for _ in range(35):
                gx, gy = rnd.uniform(3.6, 12.4), rnd.uniform(3.6, 12.2)
                r = rnd.uniform(0.06, 0.18)
                d.ellipse([(gx - r) * K, (gy - r) * K, (gx + r) * K, (gy + r) * K],
                          fill=C(rnd.choice([pal["hi"], pal["lo"], rock_hi]), 150))
            dglint(d, 6.0, 5.0, 0.4)
        elif style == "bone":
            for _ in range(4):
                x0, y0 = rnd.uniform(4.5, 10.5), rnd.uniform(4.0, 10.5)
                dline(d, [(x0, y0), (x0 + rnd.uniform(-0.9, 1.2), y0 + rnd.uniform(-1.0, 1.0))],
                      C(pal["lo"], 135), 0.16)
            for gx, gy in [(5.6, 4.4), (10.9, 5.0), (9.1, 9.4), (6.7, 10.2)]:
                dglint(d, gx, gy, 0.36, (212, 174, 255, 190))
            dglint(d, 6.8, 3.6, 0.48)
    sk.paint(m, detail)
    return finish(sk)


def render_blob(pal, seed=0, glossy=True):
    sk = Sketch()
    rnd = random.Random(seed + 29)
    if glossy:
        cx, cy, r = 8.0, 8.3, 5.5
        m = sk.ellipse([cx - r, cy - r, cx + r, cy + r],
                       stops=[(0, pal["hi"]), (0.30, pal["base"]),
                              (0.68, mix(pal["base"], pal["lo"], 0.30)),
                              (1, pal["lo"])], angle=125)
        def detail(d):
            # translucent lower rim bounce
            darc(d, [cx - r + 0.25, cy - r + 0.25, cx + r - 0.25, cy + r - 0.25],
                 20, 150, C(pal["hi"], 135), 0.30)
            # soft main highlight + hot glint
            dellipse(d, [cx - 3.9, cy - 4.1, cx - 1.0, cy - 1.7], (255, 255, 255, 110))
            dellipse(d, [cx - 3.45, cy - 3.65, cx - 1.9, cy - 2.25], (255, 255, 255, 190))
            dglint(d, cx - 2.25, cy - 3.15, 0.62)
            # shaded crescent bottom-right
            darc(d, [cx - r + 0.4, cy - r + 0.4, cx + r - 0.4, cy + r - 0.4],
                 15, 105, C(pal["lo"], 160), 0.45)
            for _ in range(4):
                bx = cx + rnd.uniform(-2.6, 2.8)
                by = cy + rnd.uniform(-0.5, 3.4)
                br = rnd.uniform(0.18, 0.42)
                dellipse(d, [bx - br, by - br * 0.8, bx + br, by + br * 0.8],
                         (255, 255, 255, 70))
                darc(d, [bx - br, by - br * 0.8, bx + br, by + br * 0.8],
                     190, 320, (255, 255, 255, 130), 0.10)
        sk.paint(m, detail)
    else:
        outer = [(3.1, 8.6), (4.0, 5.7), (6.5, 3.7), (9.7, 3.0), (12.5, 4.7),
                 (13.9, 7.7), (13.0, 10.8), (10.5, 12.8), (7.2, 13.1), (4.5, 11.6)]
        m = sk.poly(outer, stops=[(0, pal["hi"]), (0.35, pal["base"]),
                                  (0.72, pal["base"]), (1, pal["lo"])], angle=115)
        def detail(d):
            dpoly(d, [(4.2, 6.0), (6.6, 3.9), (8.5, 5.2), (6.5, 7.7)],
                  C(pal["hi"], 120))
            dpoly(d, [(9.7, 3.4), (12.2, 4.9), (12.9, 7.4), (10.3, 7.0)],
                  (255, 255, 255, 42))
            dpoly(d, [(5.0, 10.6), (7.2, 8.3), (10.3, 8.8), (11.9, 11.0),
                      (9.8, 12.4), (7.2, 12.7)], C(pal["lo"], 150))
            for _ in range(42):
                gx, gy = rnd.uniform(3.8, 12.8), rnd.uniform(3.5, 12.3)
                rr = rnd.uniform(0.06, 0.18)
                d.ellipse([(gx - rr) * K, (gy - rr) * K,
                           (gx + rr) * K, (gy + rr) * K],
                          fill=C(rnd.choice([pal["hi"], pal["lo"], (255, 255, 255, 110)]), 160))
            dline(d, [(3.7, 6.3), (6.5, 3.9), (9.7, 3.2)], C(pal["hi"], 210), 0.25)
            dline(d, [(4.8, 11.4), (7.1, 12.7)], C(pal["lo"], 210), 0.28)
            dglint(d, 6.2, 5.0, 0.52)
        sk.paint(m, detail)
    return finish(sk)


def render_brick(pal, seed=0):
    sk = Sketch()
    top_pts = [(2.8, 6.3), (10.0, 3.1), (13.8, 5.3), (6.8, 8.6)]
    left_pts = [(2.8, 6.3), (6.8, 8.6), (6.8, 11.3), (2.8, 9.0)]
    right_pts = [(6.8, 8.6), (13.8, 5.3), (13.8, 8.0), (6.8, 11.3)]
    top = sk.poly(top_pts, stops=[(0, pal["hi"]), (0.4, pal["base"]), (1, pal["lo"])], angle=55)
    left = sk.poly(left_pts, stops=[(0, pal["base"]), (1, pal["lo"])], angle=105)
    right = sk.poly(right_pts, stops=[(0, mix(pal["base"], pal["lo"], 0.5)),
                                      (1, darken(pal["lo"], 0.25))], angle=105)
    rnd = random.Random(seed + 3)
    def detail(d):
        dline(d, [(2.95, 6.32), (9.98, 3.18), (13.68, 5.35)], C(pal["hi"], 225), 0.25)
        dpoly(d, [(4.0, 6.05), (8.8, 3.95), (10.4, 4.7), (5.8, 6.85)], (255, 255, 255, 42))
        for _ in range(16):
            gx, gy = rnd.uniform(3.8, 12.6), rnd.uniform(4.2, 10.5)
            rr = rnd.uniform(0.05, 0.13)
            d.ellipse([(gx - rr) * K, (gy - rr) * K, (gx + rr) * K, (gy + rr) * K],
                      fill=C(pal["lo"], 120))
        dline(d, [(3.25, 8.5), (6.5, 10.8)], C(pal["lo"], 180), 0.22)
        dline(d, [(7.0, 10.9), (13.5, 7.85)], C(pal["lo"], 195), 0.24)
        dglint(d, 9.5, 4.2, 0.5)
    sk.paint(ImageChops.lighter(ImageChops.lighter(top, left), right), detail)
    return finish(sk)


# ---------------------------------------------------------------------------
# String / binding coils
# ---------------------------------------------------------------------------

def render_string(pal, seed=0, kind="coil"):
    sk = Sketch()
    if kind in ("binding", "tough"):
        if kind == "tough":
            pal = {"base": (86, 118, 88), "hi": (160, 192, 148), "lo": (38, 58, 44)}
        if kind == "binding":
            pts_list = [
                [(3.0, 11.7), (7.0, 8.6), (12.8, 4.6)],
                [(3.3, 8.2), (7.5, 7.6), (12.5, 8.0)],
                [(4.2, 12.6), (8.8, 9.8), (12.4, 10.6)],
            ]
        else:
            pts_list = [
                [(2.7, 10.8), (7.2, 8.4), (13.2, 5.4)],
                [(3.2, 12.8), (8.0, 10.4), (13.0, 9.0)],
                [(4.0, 7.7), (8.6, 7.8), (12.2, 8.8)],
            ]
        w = 1.12 if kind == "tough" else 0.98
        for pts in pts_list:
            m = sk.stroke(pts, w, pal, angle=40)
            def detail(d, pts=pts):
                dline(d, [(pts[0][0] + 0.25, pts[0][1] - 0.22),
                          (pts[-1][0] - 0.25, pts[-1][1] - 0.25)],
                      C(pal["hi"], 195), 0.19)
                dline(d, [(pts[0][0] + 0.15, pts[0][1] + 0.32),
                          (pts[-1][0] - 0.15, pts[-1][1] + 0.30)],
                      C(pal["lo"], 170), 0.18)
                if kind == "tough":
                    for t in (0.22, 0.45, 0.7):
                        x0 = pts[0][0] + (pts[-1][0] - pts[0][0]) * t
                        y0 = pts[0][1] + (pts[-1][1] - pts[0][1]) * t
                        dline(d, [(x0 - 0.35, y0 + 0.48), (x0 + 0.40, y0 - 0.44)],
                              C(pal["lo"], 150), 0.15)
            sk.paint(m, detail)
        if kind == "tough":
            cm = sk.ellipse([6.35, 6.4, 9.65, 9.7], stops=[(0, (204, 218, 224)),
                           (0.45, (120, 136, 144)), (1, (54, 66, 74))], angle=45)
            def cdetail(d):
                dellipse(d, [7.15, 7.2, 8.85, 8.9], (32, 40, 44, 235))
                darc(d, [6.55, 6.6, 9.45, 9.5], 192, 298, (242, 250, 254, 195), 0.20)
                dline(d, [(7.45, 7.55), (8.3, 7.48)], (255, 255, 255, 190), 0.15)
            sk.paint(cm, cdetail)
        return finish(sk)

    # coiled bowstring: three stacked rings + loose tail, tied with a cord
    if pal is None:
        pal = {"base": (232, 222, 198), "hi": (255, 252, 238), "lo": (154, 138, 112)}
    def ellipse_pts(cx, cy, rx, ry, rot=0.0, n=34):
        pts = []
        ca, sa = math.cos(rot), math.sin(rot)
        for i in range(n):
            th = 2 * math.pi * i / n
            x, y = math.cos(th) * rx, math.sin(th) * ry
            pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        return pts

    loops = [
        ((8.0, 8.3), 4.65, 3.15, -0.26, 0.78),
        ((7.9, 8.35), 3.65, 2.35, -0.26, 0.74),
        ((7.85, 8.4), 2.55, 1.55, -0.26, 0.66),
    ]
    for (cx, cy), rx, ry, rot, w in loops:
        pts = ellipse_pts(cx, cy, rx, ry, rot)
        m = sk.stroke(pts, w, pal, angle=45, closed=True)
        def detail(d, cx=cx, cy=cy, rx=rx, ry=ry, rot=rot):
            # twist ticks and specular arc on each loop
            for k in range(10):
                th = k * 2 * math.pi / 10 + 0.2
                p_in = (cx + math.cos(th) * (rx - 0.25), cy + math.sin(th) * (ry - 0.25))
                p_out = (cx + math.cos(th) * (rx + 0.25), cy + math.sin(th) * (ry + 0.25))
                pr = rot_pts([p_in, p_out], cx, cy, rot)
                dline(d, pr, C(pal["lo"], 130), 0.12)
            arc = ellipse_pts(cx, cy, rx, ry, rot, n=40)[5:16]
            dline(d, arc, C(pal["hi"], 205), 0.20)
            arc2 = ellipse_pts(cx, cy, rx, ry, rot, n=40)[23:33]
            dline(d, arc2, C(pal["lo"], 170), 0.22)
        sk.paint(m, detail)
    # loose tail end
    tail = _quad((11.6, 10.1), (14.4, 11.8), (12.4, 13.7), 12)
    tm = sk.stroke(tail, 0.72, pal, angle=45)
    def tdetail(d):
        dline(d, [(x - 0.12, y - 0.12) for x, y in tail], C(pal["hi"], 190), 0.17)
        dline(d, [(x + 0.14, y + 0.16) for x, y in tail], C(pal["lo"], 160), 0.16)
    sk.paint(tm, tdetail)
    # small tie cord grouping the coils
    tie = sk.stroke([(5.3, 10.1), (6.6, 11.35)], 0.86,
                    {"base": (150, 104, 56), "hi": (226, 184, 122), "lo": (72, 42, 20)}, angle=45)
    def tied(d):
        dline(d, [(5.45, 10.25), (6.45, 11.2)], (255, 226, 178, 190), 0.15)
        dline(d, [(5.22, 10.5), (6.22, 11.4)], (64, 38, 18, 180), 0.17)
    sk.paint(tie, tied)
    return finish(sk)


# ---------------------------------------------------------------------------
# Tool part icons, pattern silhouettes, casts
# ---------------------------------------------------------------------------

PART_KINDS = {
    "tool_handle": "rod", "tough_handle": "tough_rod",
    "pickaxe_head": "pickaxe", "shovel_head": "shovel", "axe_head": "axe",
    "broad_axe_head": "broad_axe", "hammer_head": "hammer",
    "excavator_head": "excavator", "chisel_head": "chisel",
    "scythe_blade": "scythe", "mattock_head": "mattock",
    "sword_blade": "sword_blade", "large_sword_blade": "large_sword",
    "knife_blade": "knife", "frypan_head": "frypan", "sign_head": "sign",
    "wide_guard": "wide_guard", "large_guard": "large_guard",
    "medium_guard": "medium_guard", "full_guard": "full_guard",
    "crossbar": "crossbar", "large_plate": "plate",
    "binding": "binding", "tough_binding": "tough_binding",
    "bowstring": "bowstring", "tough_rod": "tough_rod",
    "arrowhead": "arrowhead", "shuriken_part": "shuriken",
    "bow_limb_part": "bow_limb", "crossbow_limb_part": "crossbow_limb",
    "crossbow_body_part": "crossbow_body", "bolt_part": "bolt",
    "tool_shard": "shard", "tool_rod": "rod", "gear": "gear",
    "fletching": "fletching",
}


def _sil_params(kind, cx, cy, s):
    def T(pts):
        return [(cx + (x - 8.0) * s, cy + (y - 8.0) * s) for x, y in pts]
    def L(d, pts, w, col, joint="curve"):
        dline(d, T(pts), col, max(0.06, w * s), joint=joint)
    def P(d, pts, col):
        dpoly(d, T(pts), col)
    def E(d, box, col):
        x0, y0, x1, y1 = box
        dellipse(d, [cx + (x0 - 8.0) * s, cy + (y0 - 8.0) * s,
                     cx + (x1 - 8.0) * s, cy + (y1 - 8.0) * s], col)
    def Q(d, p0, c, p1, w, col, n=14):
        L(d, _quad(p0, c, p1, n), w, col)
    return T, L, P, E, Q


def draw_silhouette(d, kind, cx=8.0, cy=8.0, s=1.0, color=(70, 48, 30, 215)):
    """Draws a recognizable filled silhouette for a tool part / cast cavity."""
    T, L, P, E, Q = _sil_params(kind, cx, cy, s)
    if kind in ("rod", "tough_rod"):
        w = 1.65 if kind == "tough_rod" else 1.35
        L(d, [(3.2, 13.1), (12.8, 2.9)], w, color, joint="curve")
        E(d, [2.3, 12.2, 4.3, 14.2], color)
        E(d, [11.8, 1.9, 13.7, 3.8], color)
        if kind == "tough_rod":
            for t in (0.30, 0.68):
                x = 3.2 + t * 9.6
                y = 13.1 - t * 10.2
                L(d, [(x - 0.8, y - 0.9), (x + 1.0, y + 0.8)], 0.55, color)
    elif kind == "pickaxe":
        outer = _quad((2.0, 7.4), (8.0, -0.4), (14.0, 7.4), 16)
        inner = _quad((3.0, 7.6), (8.0, 3.6), (13.0, 7.6), 16)
        P(d, outer + inner[::-1], color)
        P(d, [(7.0, 4.2), (9.0, 4.2), (9.6, 10.2), (6.4, 10.2)], color)
    elif kind == "mattock":
        outer = _quad((2.2, 7.0), (8.0, 0.8), (13.8, 7.0), 16)
        inner = _quad((3.4, 7.2), (8.0, 4.0), (12.6, 7.2), 16)
        P(d, outer + inner[::-1], color)
        P(d, [(6.6, 7.8), (9.4, 7.8), (10.6, 12.6), (7.4, 13.6)], color)
    elif kind == "shovel":
        P(d, [(8, 1.2), (11.6, 4.2), (11.1, 8.4), (9.0, 10.8), (8.0, 11.4),
              (7.0, 10.8), (4.9, 8.4), (4.4, 4.2)], color)
        P(d, [(6.9, 10.6), (9.1, 10.6), (8.7, 14.2), (7.3, 14.2)], color)
    elif kind == "excavator":
        P(d, [(8, 0.7), (11.6, 3.0), (13.4, 7.0), (12.4, 10.8), (9.4, 13.2),
              (8.0, 13.8), (6.6, 13.2), (3.6, 10.8), (2.6, 7.0), (4.4, 3.0)], color)
    elif kind == "axe":
        P(d, [(8.6, 2.0), (11.6, 2.8), (13.9, 6.2), (13.5, 10.2), (11.0, 12.8),
              (8.8, 12.2), (9.9, 9.3), (9.0, 6.8), (9.7, 4.0)], color)
        P(d, [(6.2, 3.4), (8.6, 3.8), (8.9, 12.2), (6.3, 12.6)], color)
    elif kind == "broad_axe":
        P(d, [(7.4, 2.0), (4.6, 2.2), (1.9, 5.8), (1.6, 9.8), (4.0, 12.8), (7.2, 13.2),
              (6.7, 9.8), (7.3, 7.4), (6.7, 4.6)], color)
        P(d, [(8.6, 2.0), (11.4, 2.2), (14.1, 5.8), (14.4, 9.8), (12.0, 12.8), (8.8, 13.2),
              (9.3, 9.8), (8.7, 7.4), (9.3, 4.6)], color)
        P(d, [(7.0, 3.0), (9.0, 3.0), (9.3, 12.8), (6.7, 12.8)], color)
    elif kind == "hammer":
        E(d, [2.2, 2.6, 13.8, 9.0], color)
        P(d, [(6.8, 8.4), (9.2, 8.4), (9.0, 14.2), (7.0, 14.2)], color)
        P(d, [(9.2, 8.4), (10.4, 11.2), (9.2, 10.2)], color)
    elif kind == "chisel":
        L(d, [(3.4, 12.8), (10.6, 5.6)], 1.45, color)
        P(d, [(10.0, 5.4), (12.4, 2.0), (14.2, 1.8), (14.0, 3.7), (11.3, 6.2)], color)
    elif kind == "knife":
        P(d, [(2.7, 12.8), (4.4, 11.3), (11.6, 3.5), (13.5, 2.0), (14.2, 3.1),
              (12.7, 4.8), (6.0, 12.2), (4.2, 13.6)], color)
    elif kind == "large_sword":
        P(d, [(2.6, 13.5), (4.4, 10.8), (11.2, 2.4), (13.1, 1.2), (14.4, 2.5),
              (13.3, 4.5), (5.9, 12.2), (3.2, 14.0)], color)
        L(d, [(2.4, 9.8), (6.8, 14.0)], 1.1, color)
        P(d, [(1.6, 13.4), (3.4, 14.8), (2.4, 15.2), (1.2, 14.3)], color)
    elif kind == "sword_blade":
        P(d, [(3.1, 12.7), (4.5, 11.2), (12.1, 2.7), (13.5, 2.0), (13.9, 3.2),
              (12.1, 4.6), (5.6, 12.1), (4.0, 13.3)], color)
    elif kind in ("wide_guard", "large_guard", "medium_guard", "full_guard"):
        if kind == "medium_guard":
            p0, p1 = (4.0, 10.6), (12.0, 6.0)
            r = 0.8
        else:
            p0, p1 = (2.6, 11.4), (13.4, 4.9)
            r = 1.05
        L(d, [p0, p1], 1.5 if kind != "full_guard" else 1.7, color)
        E(d, [p0[0] - r, p0[1] - r, p0[0] + r, p0[1] + r], color)
        E(d, [p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], color)
        if kind == "large_guard":
            L(d, [(2.2, 9.2), (3.4, 11.8), (5.2, 13.2)], 0.9, color)
            L(d, [(10.8, 2.8), (12.6, 4.2), (13.8, 6.9)], 0.9, color)
        if kind == "full_guard":
            E(d, [5.5, 5.7, 10.5, 10.7], color)
            E(d, [6.9, 7.1, 9.1, 9.3], (0, 0, 0, 0))
        P(d, [(8.0, 6.2), (9.8, 8.0), (8.0, 9.8), (6.2, 8.0)], color)
    elif kind == "crossbar":
        L(d, [(3.0, 12.4), (13.0, 3.6)], 1.0, color)
        L(d, [(4.6, 4.4), (11.6, 11.8)], 0.9, color)
        P(d, [(8.0, 6.2), (9.8, 8.0), (8.0, 9.8), (6.2, 8.0)], color)
    elif kind == "plate":
        P(d, [(8, 1.6), (12.2, 3.4), (14.2, 7.8), (12.4, 12.2), (8, 14.4),
              (3.6, 12.2), (1.8, 7.8), (3.8, 3.4)], color)
    elif kind == "scythe":
        outer = _quad((2.2, 3.4), (12.8, 0.6), (14.2, 11.6), 18)
        inner = _quad((4.4, 5.2), (10.8, 3.8), (12.1, 9.8), 18)
        P(d, outer + inner[::-1], color)
        E(d, [11.6, 9.6, 14.2, 12.4], color)
    elif kind == "frypan":
        E(d, [1.8, 3.4, 10.8, 12.4], color)
        P(d, [(9.8, 8.8), (14.6, 12.4), (13.8, 13.8), (9.0, 10.4)], color)
        E(d, [5.4, 7.0, 7.2, 8.8], (0, 0, 0, 0))
    elif kind == "sign":
        drect(d, [(1.8, 2.8), (14.2, 9.6)] if False else
              [cx + (1.8 - 8.0) * s, cy + (2.8 - 8.0) * s,
               cx + (14.2 - 8.0) * s, cy + (9.6 - 8.0) * s],
              color, radius=0.5 * s)
        P(d, [(7.0, 8.8), (9.0, 8.8), (9.0, 14.4), (7.0, 14.4)], color)
    elif kind == "arrowhead":
        P(d, [(8.0, 1.0), (12.7, 8.2), (9.2, 7.2), (9.2, 13.8), (6.8, 13.8),
              (6.8, 7.2), (3.3, 8.2)], color)
    elif kind == "shuriken":
        P(d, [(8.0, 0.8), (9.9, 6.1), (15.2, 8.0), (9.9, 9.9), (8.0, 15.2),
              (6.1, 9.9), (0.8, 8.0), (6.1, 6.1)], color)
        E(d, [6.6, 6.6, 9.4, 9.4], (0, 0, 0, 0))
    elif kind in ("bow_limb", "crossbow_limb"):
        pts = _quad((3.2, 13.2), (0.8, 8.0), (4.0, 2.2), 16)
        for a, b in zip(pts[:-1], pts[1:]):
            L(d, [a, b], 1.45, color, joint="curve")
        E(d, [2.2, 12.2, 4.4, 14.2], color)
        E(d, [2.9, 1.2, 5.0, 3.2], color)
    elif kind == "crossbow_body":
        P(d, [(11.8, 2.8), (14.3, 1.6), (14.0, 4.2), (8.2, 11.4), (9.6, 13.0),
              (8.0, 14.6), (5.6, 12.4), (4.2, 10.4), (2.6, 9.0), (4.0, 7.6),
              (6.4, 9.4)], color)
        L(d, [(7.2, 11.6), (6.0, 10.4), (7.2, 9.8)], 0.5, color)
    elif kind == "bolt":
        L(d, [(2.8, 13.2), (12.8, 3.2)], 0.9, color)
        P(d, [(12.2, 3.6), (14.6, 1.4), (14.2, 4.4)], color)
        P(d, [(2.6, 11.0), (4.2, 9.6), (5.0, 13.4), (3.0, 14.0)], color)
    elif kind == "shard":
        P(d, [(7.6, 1.4), (11.6, 4.2), (12.7, 8.8), (9.4, 14.5), (5.0, 10.6),
              (3.2, 5.8)], color)
    elif kind == "binding":
        L(d, [(3.0, 11.8), (13.0, 4.6)], 1.25, color)
        L(d, [(3.4, 7.6), (12.4, 8.2)], 1.15, color)
        L(d, [(4.2, 12.6), (12.2, 10.6)], 1.05, color)
    elif kind == "tough_binding":
        L(d, [(2.8, 11.0), (13.2, 5.0)], 1.7, color)
        L(d, [(3.4, 12.8), (12.8, 9.2)], 1.5, color)
        L(d, [(4.0, 7.8), (12.0, 8.8)], 1.45, color)
        E(d, [6.6, 6.6, 9.4, 9.4], color)
    elif kind == "bowstring":
        pts = [(3.2, 11.2), (11.8, 3.6), (12.4, 9.8), (4.0, 10.4), (10.8, 5.2),
               (5.4, 12.6)]
        L(d, pts, 0.85, color)
    elif kind == "fletching":
        L(d, [(2.6, 13.4), (12.0, 3.0)], 0.55, color)
        for cy0 in (5.2, 7.8, 10.4):
            P(d, [(4.0 + (10.4 - cy0) * 0.6, cy0 + 1.2),
                  (10.0, cy0 - 1.6), (6.6 + (10.4 - cy0) * 0.55, cy0 + 0.2)], color) if False else None
        for k in range(3):
            ox = 2.0 + k * 2.2
            oy = 9.8 - k * 2.2
            P(d, [(ox, oy + 0.6), (ox + 1.8, oy - 2.0), (ox + 2.8, oy - 1.8),
                  (ox + 1.8, oy + 0.9)], color)
    elif kind == "gear":
        for k in range(8):
            th = 2 * math.pi * k / 8
            cxk = 8.0 + math.cos(th) * 5.4
            cyk = 8.0 + math.sin(th) * 5.4
            pts = [(cxk + math.cos(th + a) * 1.4 * s, cyk + math.sin(th + a) * 1.4 * s)
                   for a in (-0.5, 0.5, 2.6, 3.6)]
            P(d, [(8.0 + (x - 8.0) / s, 8.0 + (y - 8.0) / s) for x, y in pts] if s != 1.0 else pts, color)
        E(d, [2.6, 2.6, 13.4, 13.4], color)
        E(d, [6.4, 6.4, 9.6, 9.6], (0, 0, 0, 0))
    elif kind == "ingot":
        P(d, [(2.6, 7.2), (8.4, 3.6), (13.4, 6.4), (7.6, 10.4)], color)
        P(d, [(2.6, 7.2), (7.6, 10.4), (7.6, 12.6), (2.6, 9.4)], color)
        P(d, [(7.6, 10.4), (13.4, 6.4), (13.4, 8.8), (7.6, 12.6)], color)
    elif kind == "gem":
        P(d, [(8.0, 1.6), (12.0, 4.2), (13.6, 8.0), (8.0, 14.0), (2.4, 8.0), (4.0, 4.2)], color)
    elif kind == "nugget":
        P(d, [(4.6, 6.2), (7.8, 3.4), (11.4, 4.6), (13.0, 7.4), (11.8, 10.8),
              (8.4, 12.6), (5.0, 11.2), (3.4, 8.8)], color)


PARCH = {"base": (222, 198, 148), "hi": (247, 234, 199), "lo": (164, 130, 84)}


def pattern_tex(kind, seed=0, blank=False):
    """Carved parchment tool pattern (or blank grid pattern)."""
    sk = Sketch()
    rnd = random.Random(seed + 41)
    # layered sheet behind
    sk.poly([(2.8, 2.2), (13.2, 1.9), (14.6, 3.4), (14.2, 14.2), (12.4, 15.1),
             (2.9, 14.7), (2.4, 13.0)],
            stops=[(0, (150, 122, 82)), (0.5, (114, 88, 58)), (1, (74, 54, 36))], angle=120)
    sheet = [(1.9, 1.5), (12.8, 1.2), (14.0, 2.8), (13.8, 13.9), (12.1, 14.6),
             (2.2, 14.1), (1.6, 12.4), (1.8, 2.8)]
    m = sk.poly(sheet, stops=[(0, (250, 239, 207)), (0.28, (232, 211, 168)),
                              (0.68, (213, 187, 140)), (1, (176, 143, 94))], angle=118)

    def detail(d):
        # aged edge darkening
        dline(d, [(2.1, 2.6), (2.0, 12.4), (2.5, 13.9), (11.9, 14.3)],
              (128, 96, 60, 120), 0.55)
        dline(d, [(2.2, 1.75), (12.6, 1.45)], (255, 250, 232, 190), 0.30)
        # paper fibres and faint stains
        for _ in range(26):
            fx = rnd.uniform(2.6, 13.0)
            fy = rnd.uniform(2.3, 13.5)
            ang = rnd.uniform(-0.5, 0.5)
            ln = rnd.uniform(0.5, 1.5)
            dline(d, [(fx, fy), (fx + math.cos(ang) * ln, fy + math.sin(ang) * ln)],
                  (132, 102, 68, rnd.randint(22, 46)), 0.09)
        for sx, sy, sr in [(3.6, 12.9, 1.1), (12.2, 3.2, 0.8), (11.9, 12.9, 0.9)]:
            dellipse(d, [sx - sr, sy - sr * 0.7, sx + sr, sy + sr * 0.7],
                     (126, 92, 54, 26))
        # blueprint grid
        for g in range(1, 6):
            pos = 2.2 + g * 1.9
            dline(d, [(pos, 2.4), (pos, 13.3)], (86, 112, 138, 34), 0.09)
            dline(d, [(2.6, pos + 0.1), (13.2, pos + 0.1)], (86, 112, 138, 34), 0.09)
        # double border frame
        drect(d, [2.5 * K, 2.3 * K, 13.1 * K, 13.4 * K], (121, 88, 52, 120), radius=0.45 * K)
        drect(d, [2.75 * K, 2.55 * K, 12.85 * K, 13.15 * K], (121, 88, 52, 55), radius=0.35 * K)
        # corner ticks
        for cx0, cy0, dx, dy in [(3.0, 2.9, 1, 1), (12.6, 2.9, -1, 1),
                                 (3.0, 12.9, 1, -1), (12.6, 12.9, -1, -1)]:
            dline(d, [(cx0 + dx * 0.6, cy0), (cx0, cy0), (cx0, cy0 + dy * 0.6)],
                  (104, 74, 44, 155), 0.16)
        # main carved silhouette with chiselled offset highlight
        if not blank:
            draw_silhouette(d, kind, cx=8.0, cy=7.8, s=0.76, color=(120, 86, 50, 95))
            draw_silhouette(d, kind, cx=7.9, cy=7.65, s=0.76, color=(72, 48, 28, 222))
            draw_silhouette(d, kind, cx=7.72, cy=7.48, s=0.76, color=(60, 40, 24, 70))
        else:
            for gx in range(4):
                for gy in range(4):
                    pcx, pcy = 5.0 + gx * 1.9, 5.0 + gy * 1.9
                    dellipse(d, [pcx - 0.18, pcy - 0.18, pcx + 0.18, pcy + 0.18],
                             (92, 66, 42, 120))
            dline(d, [(4.2, 8.0), (11.6, 8.0)], (92, 66, 42, 75), 0.14)
            dline(d, [(8.0, 4.4), (8.0, 11.6)], (92, 66, 42, 75), 0.14)
        # fold in the upper-right corner
        dpoly(d, [(12.75, 1.25), (13.95, 2.85), (12.0, 2.9)], (244, 230, 192, 245))
        dpoly(d, [(12.75, 1.25), (12.0, 2.9), (11.8, 3.0)], (150, 118, 78, 200))
        dline(d, [(12.75, 1.3), (12.02, 2.88), (13.9, 2.85)], (132, 100, 66, 205), 0.16)
        # maker's stamp bottom right
        dellipse(d, [11.35, 11.45, 12.65, 12.75], (104, 72, 44, 110))
        darc(d, [11.42, 11.52, 12.58, 12.68], 0, 360, (104, 72, 44, 170), 0.12)
        dline(d, [(11.72, 11.92), (12.28, 11.92)], (104, 72, 44, 185), 0.18)
        dline(d, [(12.0, 11.92), (12.0, 12.36)], (104, 72, 44, 185), 0.18)
        # hole + pin
        dellipse(d, [2.65, 2.55, 3.35, 3.25], (58, 40, 26, 210))
        dellipse(d, [2.75, 2.68, 3.15, 3.08], (24, 16, 12, 230))
        dline(d, [(2.8, 2.6), (3.2, 2.55)], (255, 246, 220, 170), 0.10)
        dglint(d, 4.5, 2.7, 0.30, (255, 252, 236, 160))
    sk.paint(m, detail)
    return finish(sk)


CAST_KIND_MAP = {
    "ingot_cast": "ingot", "gem_cast": "gem", "nugget_cast": "nugget",
    "blank_cast": "blank", "shovel_head_cast": "shovel", "axe_head_cast": "axe",
    "large_guard_cast": "large_guard", "frypan_head_cast": "frypan",
    "sign_head_cast": "sign", "knife_blade_cast": "knife",
    "chisel_head_cast": "chisel", "pickaxe_head_cast": "pickaxe",
    "tough_rod_cast": "tough_rod", "tough_binding_cast": "tough_binding",
    "large_plate_cast": "plate", "broad_axe_head_cast": "broad_axe",
    "scythe_blade_cast": "scythe", "excavator_head_cast": "excavator",
    "large_sword_blade_cast": "large_sword", "hammer_head_cast": "hammer",
    "wide_guard_cast": "wide_guard", "medium_guard_cast": "medium_guard",
    "full_guard_cast": "full_guard", "crossbar_cast": "crossbar",
    "tool_handle_cast": "rod", "bowstring_cast": "bowstring",
    "fletching_cast": "fletching", "arrowhead_cast": "arrowhead",
    "shuriken_cast": "shuriken", "bow_limb_cast": "bow_limb",
    "crossbow_limb_cast": "crossbow_limb", "crossbow_body_cast": "crossbow_body",
    "bolt_part_cast": "bolt", "gear_cast": "gear",
}


def cast_tex(kind, seed=0):
    """Golden casting mould with a recessed dark cavity and raised imprint."""
    sk = Sketch()
    rnd = random.Random(seed + 53)
    gp = {"hi": (255, 242, 176), "base": (228, 178, 66), "lo": (150, 98, 28)}
    # thickness lip / underside
    sk.rrect([2.3, 2.3, 14.3, 14.5], 1.9,
             stops=[(0, (120, 76, 20)), (0.5, (86, 52, 14)), (1, (54, 32, 10))], angle=125)
    plate = sk.rrect([1.5, 1.3, 13.5, 13.5], 1.9,
                     stops=[(0, (255, 240, 164)), (0.28, (238, 193, 86)),
                            (0.62, (208, 152, 46)), (1, (132, 82, 20))], angle=122)

    def plate_detail(d):
        # brushed rim light and edge shading
        dline(d, [(3.1, 2.55), (4.4, 1.95), (10.5, 1.9), (12.2, 2.5)],
              (255, 252, 220, 225), 0.32)
        dline(d, [(2.0, 4.0), (2.0, 10.8), (2.9, 12.5)], (255, 232, 148, 130), 0.26)
        dline(d, [(3.0, 13.0), (11.8, 13.0)], (94, 56, 16, 190), 0.34)
        dline(d, [(13.1, 3.6), (13.1, 11.7)], (106, 64, 18, 155), 0.26)
        for _ in range(14):
            fx = rnd.uniform(2.5, 12.5)
            fy = rnd.uniform(2.2, 12.6)
            dline(d, [(fx, fy), (fx + rnd.uniform(-0.9, 1.0), fy + rnd.uniform(-0.35, 0.2))],
                  (255, 246, 196, 40), 0.10)
        # corner rivets
        for rx, ry in [(2.65, 2.55), (12.35, 2.55), (2.65, 12.35), (12.35, 12.35)]:
            dellipse(d, [rx - 0.50, ry - 0.50, rx + 0.50, ry + 0.50], (104, 62, 18, 220))
            dellipse(d, [rx - 0.38, ry - 0.42, rx + 0.34, ry + 0.30], (255, 228, 130, 240))
            dellipse(d, [rx - 0.24, ry - 0.30, rx + 0.05, ry - 0.02], (255, 252, 232, 235))
            darc(d, [rx - 0.42, ry - 0.42, rx + 0.42, ry + 0.42], 20, 165, (104, 62, 18, 160), 0.15)
            dline(d, [(rx - 0.16, ry + 0.34), (rx + 0.2, ry + 0.1)], (104, 62, 18, 170), 0.12)
    sk.paint(plate, plate_detail)

    # recessed cavity
    cav = sk.rrect([3.25, 3.05, 11.75, 11.75], 1.15,
                   stops=[(0, (86, 52, 16)), (0.35, (110, 70, 24)),
                          (0.75, (134, 88, 32)), (1, (88, 54, 18))], angle=125)

    def cav_detail(d):
        # inner shadow cast from the upper-left lip, bounce rim bottom-right
        dline(d, [(4.25, 3.35), (10.8, 3.35)], (44, 26, 8, 220), 0.72)
        dline(d, [(3.5, 4.25), (3.5, 10.7)], (44, 26, 8, 190), 0.60)
        dline(d, [(4.3, 11.45), (10.9, 11.45)], (232, 182, 74, 125), 0.32)
        dline(d, [(11.45, 4.2), (11.45, 10.6)], (232, 182, 74, 105), 0.28)
        darc(d, [3.35, 3.15, 11.65, 11.65], 8, 82, (255, 228, 142, 170), 0.18)
        if kind == "blank":
            dellipse(d, [6.3, 6.2, 8.7, 8.6], (212, 164, 66, 165))
            dellipse(d, [6.65, 6.55, 8.35, 8.25], (82, 50, 18, 230))
            for k in range(6):
                th = k * math.pi / 3
                dline(d, [(7.5 + math.cos(th) * 1.16, 7.4 + math.sin(th) * 1.16),
                          (7.5 + math.cos(th) * 1.72, 7.4 + math.sin(th) * 1.72)],
                      (212, 164, 66, 160), 0.22)
            dglint(d, 6.7, 6.5, 0.55)
        else:
            # raised relief with shadow and top-left highlight
            draw_silhouette(d, kind, cx=7.68, cy=7.56, s=0.64, color=(34, 18, 6, 210))
            draw_silhouette(d, kind, cx=7.46, cy=7.34, s=0.64, color=(194, 140, 46, 245))
            draw_silhouette(d, kind, cx=7.34, cy=7.22, s=0.61, color=(248, 206, 102, 235))
            dglint(d, 5.5, 5.0, 0.62)
            dglint(d, 9.8, 9.5, 0.36)
    sk.paint(cav, cav_detail)
    # bright lip around cavity
    def lip(d):
        darc(d, [3.18, 2.98, 11.82, 11.82], 0, 360, (255, 226, 138, 155), 0.16)
        darc(d, [3.34, 3.12, 11.66, 11.68], 190, 350, (64, 38, 12, 140), 0.18)
    sk.paint(plate, lip)
    return finish(sk)


def render_part(item_id, pal, seed=0, src=None):
    kind = PART_KINDS.get(item_id)
    if kind is None:
        # material-prefixed parts, e.g. manyullyn_pickaxe_head
        tail = item_id.split("_", 1)[-1] if "_" in item_id else item_id
        for suf, k in PART_KINDS.items():
            if item_id.endswith("_" + suf):
                kind = k
                break
        if kind is None:
            kind = "shard"
    if kind == "binding":
        return render_string(src or pal, seed, kind="binding")
    if kind == "tough_binding":
        return render_string(src or pal, seed, kind="tough")
    if kind == "bowstring":
        return render_string(pal, seed, kind="coil")
    if item_id in ("tool_handle",):
        return render_part_handle(pal, seed, tough=False)
    if item_id in ("tough_handle", "tough_rod", "tool_rod"):
        return render_part_handle(pal, seed, tough=True)
    return render_part_shape(kind, pal, seed)


def render_part_handle(pal, seed=0, tough=False):
    sk = Sketch()
    hp = {"base": (122, 102, 82), "hi": (196, 178, 150), "lo": (58, 46, 36)}
    if tough:
        hp = {"base": (74, 106, 82), "hi": (142, 178, 144), "lo": (30, 48, 36)}
    m = sk.stroke([(3.0, 13.2), (12.8, 3.0)], 1.55 if tough else 1.35, hp, angle=40)
    def detail(d):
        dline(d, [(3.45, 12.35), (12.25, 3.15)], C(hp["hi"], 190), 0.22)
        dline(d, [(2.8, 13.15), (12.45, 2.65)], C(hp["lo"], 190), 0.26)
        for t in (0.16, 0.34, 0.52, 0.70, 0.86):
            x = 3.0 + t * 9.8
            y = 13.2 - t * 10.2
            dline(d, [(x - 0.55, y + 0.52), (x + 0.62, y - 0.60)], C(hp["lo"], 150), 0.15)
        if tough:
            metal_pal = {"base": (98, 118, 128), "hi": (208, 224, 232), "lo": (42, 54, 62)}
            for t in (0.27, 0.70):
                x = 3.0 + t * 9.8
                y = 13.2 - t * 10.2
                bm = sk_for_band(sk, x, y, metal_pal)
        dglint(d, 10.7, 4.5, 0.42)
    sk.paint(m, detail)
    return finish(sk)


def sk_for_band(sk, x, y, pal):
    # angled metal ring drawn directly into the current sketch at 16-unit coords
    band = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    pts = [(x - 1.05, y + 0.72), (x + 0.88, y - 1.06), (x + 1.12, y - 0.72),
           (x - 0.82, y + 1.08)]
    bd.polygon(_px(pts), fill=(pal["base"][0], pal["base"][1], pal["base"][2], 255))
    bd.line(_px(pts[:2]), fill=(pal["hi"][0], pal["hi"][1], pal["hi"][2], 220), width=int(0.22 * K))
    bd.line(_px([pts[2], pts[3]]), fill=(pal["lo"][0], pal["lo"][1], pal["lo"][2], 235), width=int(0.24 * K))
    mask = Image.new("L", (W, W), 0)
    ImageDraw.Draw(mask).polygon(_px(pts), fill=255)
    # clip band with current silhouette (so it stays on the rod)
    mask = ImageChops.multiply(mask, sk.sil)
    sk.im.alpha_composite(Image.composite(band, Image.new("RGBA", (W, W), (0, 0, 0, 0)), mask))
    return band


def render_part_shape(kind, pal, seed=0):
    """A standalone tool part rendered large and centred."""
    sk = Sketch()
    if kind == "plate":
        outer = [(8.0, 1.5), (12.3, 3.4), (14.3, 7.9), (12.5, 12.3), (8.0, 14.5),
                 (3.5, 12.3), (1.7, 7.9), (3.7, 3.4)]
        m = sk.poly(outer, stops=[(0, pal["hi"]), (0.34, pal["base"]),
                                  (0.74, mix(pal["base"], pal["lo"], 0.3)), (1, pal["lo"])], angle=55)
        def detail(d):
            dpoly(d, [(8.0, 3.0), (11.3, 4.5), (12.6, 8.0), (11.4, 11.4), (8.0, 12.8),
                      (4.6, 11.4), (3.4, 8.0), (4.7, 4.5)], C(pal["lo"], 72))
            dline(d, [(8.0, 3.0), (11.3, 4.5), (12.6, 8.0)], C(pal["hi"], 150), 0.18)
            dline(d, [(2.6, 5.2), (3.6, 3.6), (7.8, 1.8)], C(pal["hi"], 225), 0.30)
            dline(d, [(2.0, 8.3), (3.7, 12.0), (7.6, 14.1)], C(pal["lo"], 200), 0.28)
            # central rivet boss
            dellipse(d, [6.2, 6.3, 9.8, 9.9], C(pal["lo"], 190))
            dellipse(d, [6.55, 6.62, 9.45, 9.55], C(pal["base"], 250))
            dellipse(d, [6.85, 6.9, 8.5, 8.55], C(pal["hi"], 240))
            dellipse(d, [7.08, 7.1, 7.75, 7.78], (255, 255, 255, 200))
            darc(d, [6.45, 6.52, 9.55, 9.65], 20, 160, (255, 255, 255, 110), 0.14)
            # corner rivets
            for rx, ry in [(8.0, 2.8), (11.8, 8.0), (8.0, 13.0), (4.2, 8.0)]:
                dellipse(d, [rx - 0.28, ry - 0.28, rx + 0.28, ry + 0.28], C(pal["lo"], 190))
                dellipse(d, [rx - 0.18, ry - 0.20, rx + 0.12, ry + 0.10], C(pal["hi"], 230))
            dglint(d, 5.3, 4.5, 0.55)
        sk.paint(m, detail)
        return finish(sk)
    # everything else: silhouette painter layered over its own coloured mass
    if kind in ("crossbar", "wide_guard", "large_guard", "medium_guard", "full_guard"):
        if kind == "crossbar":
            p0, p1 = (3.0, 12.4), (13.0, 3.6)
            w = 1.15
        elif kind == "medium_guard":
            p0, p1 = (4.0, 10.6), (12.0, 6.0); w = 1.45
        else:
            p0, p1 = (2.8, 11.2), (13.2, 5.0); w = 1.65
        mx = sk.stroke([p0, p1], w, pal, angle=45)
        if kind == "crossbar":
            sk.stroke([(4.7, 4.6), (11.5, 11.6)], w * 0.82, pal, angle=135)
        if kind == "full_guard":
            sk.ellipse([5.4, 5.6, 10.6, 10.8], stops=[(0, pal["hi"]), (0.45, pal["base"]), (1, pal["lo"])], angle=45)
            sk.ellipse([6.9, 7.1, 9.1, 9.3], stops=[(0, pal["lo"]), (0.5, pal["base"]), (1, pal["hi"])], angle=45)
        for ex, ey in (p0, p1):
            sk.ellipse([ex - 0.95, ey - 0.95, ex + 0.95, ey + 0.95],
                       stops=[(0, pal["hi"]), (0.45, pal["base"]), (1, pal["lo"])], angle=50)
        dm = _new_mask()
        dd = ImageDraw.Draw(dm)
        dd.line(_px([p0, p1]), fill=155, width=int(0.24 * K))
        # highlight glint
        def detail(d):
            dline(d, [(p0[0] + 0.1, p0[1] - 0.28), (p1[0] - 0.1, p1[1] - 0.28)],
                  C(pal["hi"], 220), 0.24)
            dline(d, [(p0[0] + 0.15, p0[1] + 0.45), (p1[0] - 0.15, p1[1] + 0.45)],
                  C(pal["lo"], 200), 0.26)
            dline(d, [(7.7, 6.4), (8.2, 6.0)], C(pal["hi"], 235), 0.20)
            dglint(d, p0[0] + 0.15, p0[1] - 0.55, 0.55)
            dglint(d, p1[0] - 0.35, p1[1] - 0.35, 0.42)
        sk.paint(mx, detail)
        return finish(sk)

    if kind in ("rod", "tough_rod"):
        return render_part_handle(pal, seed, tough=(kind == "tough_rod"))
    if kind in ("binding", "tough_binding", "bowstring"):
        return render_string(pal, seed, kind=("tough" if kind == "tough_binding" else
                                              ("coil" if kind == "bowstring" else "binding")))
    # silhouette-based solid shapes rendered with a gradient fill
    m = _new_mask()
    md = ImageDraw.Draw(m)
    sil_rgba = _new_rgba()
    draw_silhouette(ImageDraw.Draw(sil_rgba), kind, cx=8.0, cy=7.8, s=1.0, color=(255, 255, 255, 255))
    sil = sil_rgba.getchannel("A")
    # clip outer silhouette slightly inside for a clean outline margin
    sil = sil.filter(ImageFilter.MinFilter(3))
    sk.sil = ImageChops.lighter(sk.sil, sil)
    grad_mask = Image.new("L", (W, W), 0)
    grad_mask.paste(sil, (0, 0))
    # gradient over silhouette: bright top-left to darker bottom-right
    grad = _grad([(0.0, pal["hi"]), (0.3, pal["base"]),
                  (0.66, mix(pal["base"], pal["lo"], 0.32)), (1.0, pal["lo"])],
                 angle=52)
    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    layer.paste(grad, (0, 0), sil)
    sk.im.alpha_composite(layer)

    def detail(d):
        # bevelled inner highlight / shadow/ facet lines along the silhouette
        # derive edges by eroding the silhouette
        inner = sil.filter(ImageFilter.MinFilter(23))
        edge_hi = ImageChops.subtract(sil, inner).filter(ImageFilter.GaussianBlur(1.2))
        hi_layer = Image.new("RGBA", (W, W), C(pal["hi"], 115))
        # only keep the top-left-facing portion of the inner edge
        lit = Image.new("L", (W, W), 0)
        ld = ImageDraw.Draw(lit)
        ld.polygon(_px([(0, 0), (16, 0), (16, 7), (8, 14), (0, 16)]), fill=255)
        lit = lit.filter(ImageFilter.GaussianBlur(2.0))
        edge_hi = ImageChops.multiply(edge_hi, lit)
        sk.im.alpha_composite(Image.composite(hi_layer, Image.new("RGBA", (W, W), (0, 0, 0, 0)), edge_hi))
        # dark lower-right rim
        lo_m = Image.new("L", (W, W), 0)
        lod = ImageDraw.Draw(lo_m)
        lod.polygon(_px([(9, 0), (16, 0), (16, 16), (0, 16), (0, 12)]), fill=255)
        lo_m = lo_m.filter(ImageFilter.GaussianBlur(2.2))
        edge_lo = ImageChops.multiply(ImageChops.subtract(sil, sil.filter(ImageFilter.MinFilter(27))), lo_m)
        lo_layer = Image.new("RGBA", (W, W), C(pal["lo"], 150))
        sk.im.alpha_composite(Image.composite(lo_layer, Image.new("RGBA", (W, W), (0, 0, 0, 0)), edge_lo))
        # a few crisp specular accents near the top-left
        dglint(d, 5.2, 4.3, 0.58)
        if kind in ("hammer", "plate", "excavator", "shovel", "sign", "frypan", "gear"):
            dglint(d, 10.4, 10.6, 0.36)
        if kind in ("axe", "broad_axe", "sword_blade", "large_sword", "knife", "scythe"):
            dline(d, [(4.4, 10.6), (11.9, 3.0)], (255, 255, 255, 110), 0.13)
        if kind == "arrowhead":
            dline(d, [(8.0, 1.6), (8.0, 12.9)], C(pal["hi"], 175), 0.16)
            dline(d, [(8.3, 2.2), (11.2, 7.3)], C(pal["lo"], 120), 0.18)
        if kind == "shuriken":
            for a, b in [((8.0, 1.3), (8.0, 6.0)), ((1.4, 8.0), (6.0, 8.0)),
                         ((14.6, 8.0), (10.0, 8.0)), ((8.0, 14.7), (8.0, 10.0))]:
                dline(d, [a, b], C(pal["hi"], 140), 0.14)
        if kind == "gear":
            darc(d, [2.6, 2.6, 13.4, 13.4], 195, 305, C(pal["hi"], 170), 0.22)
            darc(d, [6.4, 6.4, 9.6, 9.6], 20, 170, C(pal["lo"], 210), 0.28)
        if kind == "bow_limb" or kind == "crossbow_limb":
            pts = _quad((3.2, 13.0), (1.1, 8.0), (4.0, 2.4), 14)
            dline(d, pts, C(pal["hi"], 175), 0.30)
            dline(d, [(x + 0.15, y + 0.45) for x, y in pts], C(pal["lo"], 165), 0.25)
        if kind == "crossbow_body":
            dline(d, [(12.6, 3.6), (8.0, 9.8)], C(pal["hi"], 160), 0.22)
            dline(d, [(11.9, 3.0), (6.7, 9.9)], C(pal["lo"], 150), 0.18)
        if kind == "bolt":
            dline(d, [(3.4, 12.2), (12.2, 3.5)], C(pal["hi"], 180), 0.15)
        if kind == "tool_handle" or kind == "tough_handle":
            dline(d, [(3.5, 12.2), (12.2, 3.2)], C(pal["hi"], 180), 0.22)
    # paint detail clipped on the union silhouette
    sk.paint(sk.sil, detail)
    return finish(sk)


# ---------------------------------------------------------------------------
# Books, paper, cloth, fletching, oreberries, food, ammo, special items
# ---------------------------------------------------------------------------

def rot_pts(pts, cx, cy, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca)
            for x, y in pts]


def heart_pts(cx, cy, s):
    pts = []
    for i in range(40):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s / 17.0, cy + y * s / 17.0))
    return pts


BOOK_PALS = {
    "tinker_manual": {"base": (148, 52, 44), "hi": (222, 116, 96), "lo": (72, 20, 18)},
    "materials_and_you": {"base": (54, 118, 118), "hi": (152, 206, 198), "lo": (22, 58, 60)},
    "materials_and_you_2": {"base": (92, 68, 146), "hi": (180, 152, 226), "lo": (42, 26, 78)},
    "smeltery_secrets": {"base": (92, 60, 44), "hi": (180, 128, 88), "lo": (40, 24, 18)},
    "tinkers_diary": {"base": (62, 108, 58), "hi": (152, 198, 114), "lo": (26, 50, 26)},
    "tinkers_weaponry": {"base": (64, 78, 112), "hi": (148, 168, 208), "lo": (26, 34, 56)},
}
GOLD_PAL = {"hi": (255, 240, 170), "base": (226, 178, 68), "lo": (136, 88, 24)}


def render_book(item_id, seed=0):
    sk = Sketch()
    rnd = random.Random(seed + 61)
    cp = BOOK_PALS.get(item_id, {"base": (120, 84, 60), "hi": (196, 152, 112), "lo": (58, 36, 24)})
    # page block (right + bottom edges)
    sk.rrect([3.6, 2.4, 14.05, 14.15], 0.55,
             stops=[(0, (255, 250, 230)), (0.45, (236, 222, 188)), (1, (176, 152, 112))], angle=120)
    # back cover lip
    sk.rrect([2.7, 2.05, 13.3, 13.85], 0.85,
             stops=[(0, cp["lo"]), (0.6, darken(cp["lo"], 0.18)), (1, darken(cp["lo"], 0.35))], angle=120)
    # main front cover
    cover_pts = [(1.9, 2.0), (2.5, 1.45), (11.9, 1.35), (12.75, 2.15),
                 (12.7, 12.7), (11.9, 13.5), (2.7, 13.55), (1.8, 12.8)]
    cm = sk.poly(cover_pts, stops=[(0, cp["hi"]), (0.24, cp["base"]),
                                   (0.62, mix(cp["base"], cp["lo"], 0.28)), (1, cp["lo"])], angle=118)

    def detail(d):
        # page edge lines on right and bottom
        for i in range(11):
            y = 3.0 + i * 0.95
            dline(d, [(12.62, y), (13.92, y + 0.12)], (146, 124, 88, 155), 0.14)
            dline(d, [(12.62, y + 0.24), (13.88, y + 0.36)], (255, 250, 232, 135), 0.12)
        for i in range(9):
            x = 4.2 + i * 1.05
            dline(d, [(x, 13.5), (x + 0.15, 14.08)], (146, 124, 88, 160), 0.13)
        for i in range(11):
            y = 2.9 + i * 0.95
            dline(d, [(13.35, y), (13.9, y + 0.55)], (104, 84, 58, 90), 0.10)

        # spine strip
        sp = sk.rrect([1.82, 1.62, 4.35, 13.38], 0.72,
                      stops=[(0, lighten(cp["base"], 0.15)), (0.35, cp["base"]),
                             (1, cp["lo"])], angle=8)
        def sp_detail(dd):
            dline(dd, [(2.18, 2.5), (2.18, 12.5)], C(cp["hi"], 165), 0.24)
            dline(dd, [(4.12, 2.1), (4.12, 12.9)], C(cp["lo"], 200), 0.24)
            for y in (3.15, 6.05, 9.0, 11.95):
                dline(dd, [(1.95, y), (4.22, y + 0.08)], (230, 186, 84, 190), 0.20)
                dline(dd, [(1.95, y + 0.22), (4.22, y + 0.30)], (60, 36, 14, 150), 0.16)
            dglint(dd, 3.0, 4.4, 0.34)
        sk.paint(sp, sp_detail)

        # gold border frame on front cover
        drect(d, [4.72 * K, 2.42 * K, 11.92 * K, 12.28 * K], (232, 188, 88, 165), radius=0.42 * K)
        drect(d, [4.92 * K, 2.62 * K, 11.72 * K, 12.08 * K], (74, 46, 18, 155), radius=0.34 * K)
        drect(d, [5.08 * K, 2.78 * K, 11.56 * K, 11.92 * K], (238, 198, 104, 115), radius=0.30 * K)
        for cx0, cy0, dx, dy in [(4.7, 2.4, 1, 1), (11.95, 2.4, -1, 1),
                                 (4.7, 12.3, 1, -1), (11.95, 12.3, -1, -1)]:
            dpoly(d, [(cx0, cy0), (cx0 + dx * 0.85, cy0), (cx0, cy0 + dy * 0.85)],
                  (244, 206, 110, 215))
            dline(d, [(cx0 + dx * 0.1, cy0 + dy * 0.1), (cx0 + dx * 0.8, cy0 + dy * 0.06)],
                  (255, 246, 200, 180), 0.12)
        # corner rivets
        for rx, ry in [(5.25, 2.95), (11.35, 2.95), (5.25, 11.72), (11.35, 11.72)]:
            dellipse(d, [rx - 0.18, ry - 0.18, rx + 0.18, ry + 0.18], (104, 62, 18, 210))
            dellipse(d, [rx - 0.10, ry - 0.12, rx + 0.08, ry + 0.06], (255, 232, 150, 235))

        # emblem medallion
        ecx, ecy = 8.35, 7.45
        dellipse(d, [ecx - 2.42, ecy - 2.42, ecx + 2.42, ecy + 2.42], (54, 34, 16, 235))
        dellipse(d, [ecx - 2.22, ecy - 2.26, ecx + 2.22, ecy + 2.18], (232, 188, 88, 245))
        dellipse(d, [ecx - 1.94, ecy - 1.98, ecx + 1.94, ecy + 1.90], (74, 44, 22, 255))
        darc(d, [ecx - 2.32, ecy - 2.36, ecx + 2.12, ecy + 2.08], 190, 292, (255, 246, 198, 200), 0.20)
        gold = (246, 212, 124, 240)
        gold_d = (128, 82, 24, 230)
        if item_id == "tinker_manual":
            draw_silhouette(d, "pickaxe", cx=ecx - 0.12, cy=ecy - 0.46, s=0.53, color=gold_d)
            draw_silhouette(d, "pickaxe", cx=ecx - 0.24, cy=ecy - 0.58, s=0.53, color=gold)
            draw_silhouette(d, "hammer", cx=ecx + 0.24, cy=ecy + 0.46, s=0.46, color=gold_d)
            draw_silhouette(d, "hammer", cx=ecx + 0.12, cy=ecy + 0.34, s=0.46, color=(206, 152, 52, 245))
        elif item_id == "materials_and_you":
            draw_silhouette(d, "pickaxe", cx=ecx, cy=ecy + 0.08, s=0.55, color=gold_d)
            draw_silhouette(d, "pickaxe", cx=ecx - 0.10, cy=ecy - 0.08, s=0.55, color=gold)
        elif item_id == "materials_and_you_2":
            draw_silhouette(d, "gear", cx=ecx, cy=ecy + 0.08, s=0.48, color=gold_d)
            draw_silhouette(d, "gear", cx=ecx - 0.10, cy=ecy - 0.08, s=0.48, color=gold)
        elif item_id == "smeltery_secrets":
            fl = [(ecx, ecy + 1.45), (ecx - 1.2, ecy + 0.25), (ecx - 0.85, ecy - 0.95),
                  (ecx - 0.32, ecy - 0.35), (ecx - 0.1, ecy - 1.55), (ecx + 0.72, ecy - 0.55),
                  (ecx + 0.95, ecy + 0.35), (ecx + 1.25, ecy + 0.55), (ecx + 0.65, ecy + 1.25)]
            dpoly(d, [(x + 0.1, y + 0.12) for x, y in fl], (146, 62, 16, 235))
            dpoly(d, fl, (250, 148, 52, 245))
            dpoly(d, [(ecx, ecy + 1.08), (ecx - 0.62, ecy + 0.24), (ecx - 0.15, ecy - 0.42),
                      (ecx + 0.2, ecy + 0.1), (ecx + 0.68, ecy + 0.42)],
                  (255, 224, 128, 245))
            dglint(d, ecx - 0.25, ecy + 0.35, 0.42)
        elif item_id == "tinkers_diary":
            dpoly(d, [(ecx - 0.2, ecy + 1.1), (ecx - 1.45, ecy + 0.2), (ecx - 1.2, ecy - 1.1),
                      (ecx - 0.35, ecy - 0.35)], (164, 214, 126, 240))
            dpoly(d, [(ecx + 0.2, ecy + 1.1), (ecx + 1.45, ecy + 0.1), (ecx + 1.1, ecy - 1.15),
                      (ecx + 0.3, ecy - 0.4)], (118, 176, 88, 240))
            dline(d, [(ecx, ecy + 1.25), (ecx, ecy - 1.35)], (96, 66, 34, 230), 0.30)
            dline(d, [(ecx, ecy - 1.35), (ecx - 0.25, ecy - 1.85), (ecx + 0.18, ecy - 2.02)],
                  (236, 222, 200, 240), 0.28)
            dline(d, [(ecx - 0.9, ecy + 0.2), (ecx - 1.25, ecy - 0.85)], (236, 250, 214, 150), 0.16)
        elif item_id == "tinkers_weaponry":
            for a, b, col in [((ecx - 1.75, ecy + 1.2), (ecx + 1.55, ecy - 1.35), gold_d),
                              ((ecx + 1.75, ecy + 1.2), (ecx - 1.55, ecy - 1.35), gold_d)]:
                dline(d, [(a[0] + 0.12, a[1] + 0.12), (b[0] + 0.12, b[1] + 0.12)], col, 0.52)
            for a, b in [((ecx - 1.75, ecy + 1.2), (ecx + 1.55, ecy - 1.35)),
                         ((ecx + 1.75, ecy + 1.2), (ecx - 1.55, ecy - 1.35))]:
                dline(d, [a, b], gold, 0.42)
            dline(d, [(ecx - 0.9, ecy + 0.35), (ecx - 0.45, ecy + 0.85)], gold, 0.40)
            dline(d, [(ecx + 0.9, ecy + 0.35), (ecx + 0.45, ecy + 0.85)], gold, 0.40)
            dglint(d, ecx + 0.4, ecy - 0.35, 0.42)

        # ribbon bookmark
        rib = [(9.65, 13.2), (10.85, 13.2), (10.78, 15.55), (10.2, 15.05), (9.62, 15.55)]
        dpoly(d, rib, (154, 32, 36, 245))
        dpoly(d, [(9.65, 13.2), (10.2, 13.2), (10.1, 15.2), (9.62, 15.55)], (218, 78, 68, 220))
        dline(d, [(9.9, 13.4), (9.86, 15.1)], (255, 152, 132, 170), 0.14)

        # clasp on right edge
        drect(d, [11.95 * K, 6.15 * K, 14.05 * K, 8.65 * K], (232, 188, 88, 240), radius=0.55 * K)
        drect(d, [12.2 * K, 6.48 * K, 13.8 * K, 8.32 * K], (80, 48, 18, 215), radius=0.35 * K)
        drect(d, [12.35 * K, 6.68 * K, 13.65 * K, 8.12 * K], (246, 208, 118, 230), radius=0.28 * K)
        dline(d, [(12.55, 7.0), (13.4, 7.0)], (255, 248, 206, 190), 0.14)

        # cover highlights and wear
        dline(d, [(4.7, 1.95), (11.6, 1.82), (12.35, 2.5)], C(cp["hi"], 190), 0.28)
        dline(d, [(2.9, 13.25), (11.75, 13.2)], C(cp["lo"], 210), 0.34)
        darc(d, [1.95, 1.55, 12.7, 13.5], 195, 255, (255, 255, 255, 55), 0.5)
        for _ in range(8):
            wx = rnd.uniform(5.4, 11.4)
            wy = rnd.uniform(3.0, 11.6)
            dline(d, [(wx, wy), (wx + rnd.uniform(-0.5, 0.6), wy + rnd.uniform(-0.3, 0.4))],
                  C(cp["hi"], 35), 0.12)
        dglint(d, 5.55, 3.35, 0.38)
        dglint(d, ecx + 0.5, ecy - 0.4, 0.42)
    sk.paint(cm, detail)
    return finish(sk)


def render_paper_stack(seed=0):
    sk = Sketch()
    rnd = random.Random(seed + 67)
    # bottom sheets
    sk.rrect([3.3, 3.2, 14.2, 14.0], 0.5, stops=[(0, (214, 192, 148)), (1, (132, 102, 64))], angle=120)
    sk.rrect([2.7, 2.6, 13.6, 13.7], 0.45, stops=[(0, (245, 232, 200)), (0.6, (206, 180, 132)), (1, (158, 126, 82))], angle=120)
    top = sk.poly([(1.9, 2.4), (12.5, 1.8), (13.7, 3.1), (13.2, 13.3), (11.7, 14.3), (2.3, 13.5), (1.6, 11.8)],
                  stops=[(0, (255, 250, 232)), (0.35, (240, 226, 194)),
                         (0.75, (218, 196, 152)), (1, (178, 148, 100))], angle=118)
    def detail(d):
        for i in range(9):
            y = 3.9 + i * 0.82
            dline(d, [(4.0, y), (4.05 + rnd.uniform(4.6, 6.8), y - 0.18)],
                  (112, 86, 56, 115), 0.13)
        # blueprint sketch: circular gear
        ecx, ecy = 9.3, 9.6
        darc(d, [ecx - 1.7, ecy - 1.7, ecx + 1.7, ecy + 1.7], 0, 360, (76, 104, 132, 120), 0.14)
        for k in range(8):
            th = k * math.pi / 4
            dline(d, [(ecx + math.cos(th) * 1.2, ecy + math.sin(th) * 1.2),
                      (ecx + math.cos(th) * 2.05, ecy + math.sin(th) * 2.05)],
                  (76, 104, 132, 105), 0.16)
        darc(d, [ecx - 0.55, ecy - 0.55, ecx + 0.55, ecy + 0.55], 0, 360, (76, 104, 132, 130), 0.12)
        # red wax seal
        dellipse(d, [10.0, 10.2, 12.35, 12.55], (128, 28, 30, 230))
        dellipse(d, [10.22, 10.4, 12.12, 12.32], (182, 48, 44, 245))
        darc(d, [10.05, 10.26, 12.28, 12.48], 185, 300, (248, 128, 108, 190), 0.24)
        dline(d, [(11.05, 10.95), (11.8, 10.95)], (252, 214, 176, 200), 0.22)
        dline(d, [(11.42, 10.95), (11.42, 11.75)], (252, 214, 176, 200), 0.22)
        # folded corner
        dpoly(d, [(12.5, 1.8), (13.72, 3.12), (11.75, 3.12)], (250, 238, 208, 250))
        dpoly(d, [(11.75, 3.12), (12.5, 1.8), (11.5, 3.25)], (154, 122, 80, 200))
        dline(d, [(12.5, 1.88), (11.82, 3.1), (13.62, 3.1)], (132, 100, 66, 200), 0.15)
        dline(d, [(2.1, 3.4), (2.05, 11.8), (2.7, 13.25)], (132, 100, 66, 120), 0.35)
        dline(d, [(2.3, 2.55), (12.3, 1.98)], (255, 252, 240, 215), 0.26)
        for _ in range(14):
            fx, fy = rnd.uniform(2.8, 12.4), rnd.uniform(2.8, 12.8)
            dline(d, [(fx, fy), (fx + rnd.uniform(-0.5, 0.7), fy + rnd.uniform(-0.3, 0.4))],
                  (132, 102, 68, 36), 0.09)
        dglint(d, 4.0, 3.0, 0.34)
    sk.paint(top, detail)
    return finish(sk)


def render_cloth(seed=0):
    sk = Sketch()
    pal = {"base": (182, 206, 222), "hi": (250, 254, 255), "lo": (104, 132, 156)}
    layers = [
        ([(2.4, 10.0), (11.4, 4.2), (14.0, 5.4), (13.4, 11.4), (4.2, 13.9)], 0.88, pal),
        ([(2.2, 8.7), (10.6, 3.1), (13.6, 4.1), (13.1, 9.6), (3.8, 12.4)], 0.94, pal),
        ([(2.4, 7.2), (10.4, 2.2), (13.4, 3.2), (12.8, 8.2), (3.7, 10.9)], 1.0, pal),
    ]
    for pts, shade, p in layers:
        m = sk.poly(pts, stops=[(0, p["hi"]), (0.32, p["base"]),
                                (0.72, mix(p["base"], p["lo"], 0.28)), (1, p["lo"])], angle=125)
        def detail(d, shade=shade):
            # silky folds and stitched hem
            dline(d, [(3.2, 6.6), (10.1, 2.65), (12.9, 3.5)], (255, 255, 255, 185), 0.28)
            dline(d, [(3.7, 9.8), (12.3, 7.2)], (255, 255, 255, 75), 0.55)
            dline(d, [(4.4, 11.4), (12.6, 7.9)], (86, 114, 140, 130), 0.32)
            for t in range(9):
                x0 = 3.5 + t * 1.02
                y0 = 9.6 - t * 0.62
                dline(d, [(x0, y0), (x0 + 0.35, y0 - 0.28)], (252, 254, 255, 170), 0.12)
        sk.paint(m, detail)
    # top sheen and sparkle
    def top_detail(d):
        darc(d, [4.2, 3.0, 12.8, 10.2], 202, 262, (255, 255, 255, 100), 0.6)
        dglint(d, 9.2, 3.8, 0.55)
        dglint(d, 12.1, 5.6, 0.32)
    sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 90 else 0), top_detail)
    return finish(sk)


def render_fletching(item_id, src, seed=0):
    sk = Sketch()
    kind = item_id.replace("fletching_", "")
    if kind == "feather":
        pal = {"base": (234, 226, 208), "hi": (255, 252, 242), "lo": (156, 140, 116)}
    elif kind == "leaf":
        pal = {"base": (92, 148, 68), "hi": (168, 212, 114), "lo": (42, 76, 32)}
    elif kind in ("slime", "slimeleaf"):
        pal = {"base": (104, 164, 84), "hi": (178, 226, 132), "lo": (44, 84, 36)}
    else:
        pal = {"base": (66, 136, 214), "hi": (172, 216, 255), "lo": (26, 64, 132)}
    base_pt = (8.1, 12.9)
    feather = [(8.1, 12.2), (6.9, 8.8), (7.0, 4.6), (8.1, 2.1), (9.4, 4.4),
               (9.6, 8.6), (8.9, 12.2)]
    for ang, shade in [(-0.62, 0.86), (0.62, 0.9), (0.0, 1.0)]:
        pts = rot_pts([(base_pt[0] + (x - 8.1) * shade, base_pt[1] + (y - 12.9) * shade)
                       for x, y in feather], base_pt[0], base_pt[1], ang)
        m = sk.poly(pts, stops=[(0, pal["hi"]), (0.36, pal["base"]),
                                (0.75, mix(pal["base"], pal["lo"], 0.3)), (1, pal["lo"])], angle=110)
        def detail(d, ang=ang):
            shaft = rot_pts([(8.1, 12.0), (8.1, 2.8)], base_pt[0], base_pt[1], ang)
            dline(d, shaft, C(pal["hi"], 220), 0.18)
            dline(d, [(shaft[1][0] + 0.12, shaft[1][1] + 0.1), (shaft[0][0] + 0.12, shaft[0][1] + 0.1)],
                  C(pal["lo"], 160), 0.13)
            for i in range(6):
                yy = 4.2 + i * 1.18
                lp = rot_pts([(8.1, yy + 0.5), (6.5, yy), (7.1, yy + 0.95)],
                             base_pt[0], base_pt[1], ang)
                rp = rot_pts([(8.1, yy + 0.5), (9.7, yy), (9.1, yy + 0.95)],
                             base_pt[0], base_pt[1], ang)
                dline(d, lp, C(pal["lo"], 115), 0.11)
                dline(d, rp, C(pal["lo"], 115), 0.11)
                dline(d, rot_pts([(7.2, yy + 0.25), (6.9, yy + 0.75)], base_pt[0], base_pt[1], ang),
                      C(pal["hi"], 140), 0.10)
        sk.paint(m, detail)
    # binding cord at the base
    cm = sk.stroke([(6.4, 12.2), (9.8, 12.6)], 0.85,
                   {"base": (128, 92, 52), "hi": (206, 170, 116), "lo": (64, 42, 22)}, angle=40)
    def cdetail(d):
        for x in (7.0, 7.9, 8.8):
            dline(d, [(x, 11.8), (x + 0.3, 13.0)], (58, 36, 18, 180), 0.15)
    sk.paint(cm, cdetail)
    if kind in ("slime", "blueslime", "slimeleaf"):
        def drops(d):
            for cx_, cy_, r in [(4.8, 9.6, 0.48), (12.0, 7.6, 0.38), (11.2, 11.6, 0.32)]:
                dellipse(d, [cx_ - r, cy_ - r, cx_ + r, cy_ + r], C(pal["hi"], 190))
                dellipse(d, [cx_ - r * 0.4, cy_ - r * 0.5, cx_ + r * 0.05, cy_ - r * 0.05],
                         (255, 255, 255, 210))
        sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 0 else 0), drops)
    return finish(sk)


BERRY_PALS = {
    "copper": ({"base": (196, 110, 54), "hi": (255, 192, 124), "lo": (96, 46, 20)}),
    "tin": ({"base": (166, 178, 188), "hi": (236, 244, 248), "lo": (80, 92, 102)}),
    "aluminum": ({"base": (188, 200, 214), "hi": (248, 252, 255), "lo": (92, 106, 122)}),
    "gold": ({"base": (226, 178, 48), "hi": (255, 244, 162), "lo": (128, 82, 18)}),
    "iron": ({"base": (128, 136, 146), "hi": (210, 218, 226), "lo": (58, 66, 74)}),
    "essence": ({"base": (152, 82, 198), "hi": (232, 186, 255), "lo": (68, 28, 104)}),
}


def render_oreberry(item_id, seed=0):
    sk = Sketch()
    metal = item_id.replace("_oreberry", "")
    pal = BERRY_PALS.get(metal, BERRY_PALS["iron"])
    rnd = random.Random(seed + 71)
    # leaves behind the berries
    for pts, p in [
        ([(7.8, 6.4), (4.2, 4.8), (1.9, 6.2), (4.6, 7.4), (7.6, 7.4)],
         {"base": (64, 116, 56), "hi": (142, 190, 96), "lo": (26, 56, 28)}),
        ([(8.4, 6.2), (11.4, 3.6), (14.2, 4.4), (12.2, 6.6), (9.2, 7.4)],
         {"base": (78, 132, 64), "hi": (166, 210, 112), "lo": (32, 64, 30)}),
    ]:
        m = sk.poly(pts, stops=[(0, p["hi"]), (0.4, p["base"]), (1, p["lo"])], angle=120)
        def detail(d, pts=pts):
            l0 = pts[0]; l1 = pts[1]; l2 = pts[2]; l3 = pts[3]
            dline(d, [(l0[0] - 0.1, l0[1] - 0.1), ((l1[0] + l2[0]) / 2 + 0.2, (l1[1] + l2[1]) / 2)],
                  (206, 238, 148, 150), 0.16)
            for t in (0.35, 0.55):
                px_ = (l1[0] * (1 - t) + l2[0] * t + l0[0] * t * 0.4)
                py_ = (l1[1] * (1 - t) + l2[1] * t + l0[1] * t * 0.4)
                dline(d, [(px_, py_), (px_ + 0.4, py_ + 0.6)], (26, 56, 28, 110), 0.10)
        sk.paint(m, detail)
    # stems
    stems = sk.stroke([(8.1, 7.0), (7.2, 5.4), (8.6, 4.3)], 0.42,
                      {"base": (96, 72, 44), "hi": (160, 128, 88), "lo": (44, 30, 18)}, angle=80)
    def sdetail(d):
        dline(d, [(7.8, 6.6), (7.3, 5.5)], (196, 164, 120, 160), 0.12)
    sk.paint(stems, sdetail)
    berries = [(5.6, 8.2, 2.55), (10.5, 7.8, 2.75), (8.0, 11.1, 2.45)]
    for idx, (bx, by, br) in enumerate(berries):
        m = sk.ellipse([bx - br, by - br, bx + br, by + br],
                       stops=[(0, pal["hi"]), (0.32, pal["base"]),
                              (0.70, mix(pal["base"], pal["lo"], 0.32)), (1, pal["lo"])], angle=125)
        def detail(d, bx=bx, by=by, br=br, idx=idx):
            # metallic speckles
            for _ in range(16):
                ang = rnd.uniform(0, 2 * math.pi)
                rr = rnd.uniform(0, br * 0.72)
                px_ = bx + math.cos(ang) * rr
                py_ = by + math.sin(ang) * rr * 0.85
                sr = rnd.uniform(0.07, 0.17)
                d.ellipse([(px_ - sr) * K, (py_ - sr) * K, (px_ + sr) * K, (py_ + sr) * K],
                          fill=C(rnd.choice([pal["lo"], pal["hi"], (255, 255, 255)]),
                                 rnd.randint(85, 170)))
            dellipse(d, [bx - br * 0.66, by - br * 0.68, bx - br * 0.14, by - br * 0.22],
                     (255, 255, 255, 105))
            dellipse(d, [bx - br * 0.54, by - br * 0.60, bx - br * 0.28, by - br * 0.38],
                     (255, 255, 255, 195))
            darc(d, [bx - br + 0.25, by - br + 0.25, bx + br - 0.25, by + br - 0.25],
                 18, 160, C(pal["lo"], 150), 0.38)
            # tiny calyx star at bottom
            star = []
            for k in range(10):
                th = k * math.pi / 5 - math.pi / 2
                rr = (0.62 if k % 2 == 0 else 0.28)
                star.append((bx + math.cos(th) * rr, by + br * 0.80 + math.sin(th) * rr * 0.75))
            dpoly(d, star, (48, 58, 38, 220))
            dglint(d, bx - br * 0.36, by - br * 0.42, 0.42 if idx == 1 else 0.34)
        sk.paint(m, detail)
    # upper-left leaf shine
    def shine(d):
        dglint(d, 3.5, 5.6, 0.36)
    sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 80 else 0), shine)
    return finish(sk)


JERKY_PALS = {
    "jerky_beef": {"base": (146, 62, 42), "hi": (214, 122, 86), "lo": (72, 24, 18)},
    "jerky_pork": {"base": (188, 118, 82), "hi": (242, 188, 148), "lo": (102, 52, 32)},
    "jerky_chicken": {"base": (198, 150, 86), "hi": (248, 214, 152), "lo": (108, 72, 32)},
    "jerky_mutton": {"base": (142, 78, 58), "hi": (208, 138, 108), "lo": (68, 30, 22)},
    "jerky_fish": {"base": (206, 138, 84), "hi": (250, 200, 146), "lo": (112, 60, 28)},
    "jerky_zombie": {"base": (98, 118, 72), "hi": (174, 196, 122), "lo": (42, 56, 32)},
    "jerky_blueslime": {"base": (54, 132, 188), "hi": (154, 218, 250), "lo": (22, 66, 106)},
    "jerky_blood": {"base": (116, 22, 32), "hi": (196, 66, 68), "lo": (52, 8, 12)},
}


def _jagged_strip(p0, p1, w0, w1, rnd, jitter=0.20, bend=0.35, n=12):
    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy) or 1.0
    ctrl = (mx - dy / ln * bend, my + dx / ln * bend)
    pts = _quad(p0, ctrl, p1, n)
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        t = i / (n - 1)
        tx = 2 * (1 - t) * (ctrl[0] - p0[0]) + 2 * t * (p1[0] - ctrl[0])
        ty = 2 * (1 - t) * (ctrl[1] - p0[1]) + 2 * t * (p1[1] - ctrl[1])
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        w = (w0 + (w1 - w0) * t) * 0.5
        if i not in (0, n - 1):
            w += rnd.uniform(-jitter, jitter)
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + right[::-1], pts


def render_jerky(item_id, src, seed=0):
    sk = Sketch()
    rnd = random.Random(seed + 73)
    pal = JERKY_PALS.get(item_id)
    if pal is None:
        base = src if src else {"base": (150, 82, 56), "hi": (216, 140, 100), "lo": (76, 34, 22)}
        pal = {"base": base["base"], "hi": base["hi"], "lo": base["lo"]}
    strips = [
        ((2.9, 9.6), (11.4, 3.2), 2.0, 2.5, 0.55),
        ((3.8, 12.6), (13.0, 6.9), 2.4, 2.9, -0.45),
    ]
    for p0, p1, w0, w1, bend in strips:
        poly, mid = _jagged_strip(p0, p1, w0, w1, rnd, bend=bend)
        m = sk.poly(poly, stops=[(0, pal["hi"]), (0.28, pal["base"]),
                                 (0.66, mix(pal["base"], pal["lo"], 0.28)), (1, pal["lo"])], angle=60)
        def detail(d, mid=mid, poly=poly, p0=p0, p1=p1):
            # outer rim light & dark edge
            dline(d, mid, C(pal["hi"], 105), 0.30)
            dline(d, [(x, y + 0.35) for x, y in mid], C(pal["lo"], 155), 0.22)
            # dried muscle fibres along the strip
            for k in range(4):
                off = (k - 1.5) * 0.38
                fiber = [(x, y + off) for x, y in mid]
                dline(d, fiber, C(pal["lo"] if k % 2 else pal["hi"], 110), 0.12)
            dline(d, [(p0[0] + 0.2, p0[1] + 0.2), (p0[0] + 0.7, p0[1] - 0.2)],
                  C(pal["lo"], 150), 0.24)
            # seasoning flecks
            for _ in range(16):
                t = rnd.uniform(0.1, 0.9)
                i = int(t * (len(mid) - 1))
                px_, py_ = mid[i]
                px_ += rnd.uniform(-0.7, 0.7); py_ += rnd.uniform(-0.7, 0.7)
                rr = rnd.uniform(0.06, 0.15)
                d.ellipse([(px_ - rr) * K, (py_ - rr) * K, (px_ + rr) * K, (py_ + rr) * K],
                          fill=rnd.choice([(58, 28, 16, 180), (252, 206, 120, 190),
                                           (94, 20, 20, 165), (255, 240, 212, 130)]))
            dglint(d, p0[0] + 1.0, p0[1] - 0.55, 0.40)
        sk.paint(m, detail)
    return finish(sk)


def render_bacon(src, seed=0):
    sk = Sketch()
    meat = {"base": (176, 54, 48), "hi": (238, 122, 104), "lo": (84, 18, 20)}
    fat = (250, 224, 194, 235)
    pts = [(2.2, 10.8), (4.8, 8.4), (7.6, 9.8), (10.2, 6.4), (13.7, 5.0)]
    smooth = _quad((2.2, 10.8), (4.4, 7.0), (7.4, 9.6), 10) + \
             _quad((7.4, 9.6), (10.8, 11.0), (13.8, 4.8), 12)[1:]
    m = sk.stroke(smooth, 2.7, meat, angle=40)
    def detail(d):
        # wavy fat marbling bands
        dline(d, smooth, fat, 0.92)
        dline(d, [(x, y - 0.12) for x, y in smooth], (255, 244, 226, 240), 0.30)
        dline(d, [(x, y + 0.68) for x, y in smooth], (232, 176, 140, 175), 0.20)
        # grilled edge and gloss
        dline(d, [(x - 0.1, y - 1.02) for x, y in smooth], C(meat["hi"], 155), 0.24)
        dline(d, [(x + 0.05, y + 1.06) for x, y in smooth], C(meat["lo"], 215), 0.30)
        # seared char strips
        for t in (0.22, 0.48, 0.74):
            i = int(t * (len(smooth) - 1))
            px_, py_ = smooth[i]
            dline(d, [(px_ - 0.45, py_ + 0.88), (px_ + 0.35, py_ - 0.80)],
                  (78, 22, 18, 120), 0.28)
        for gx, gy in [(4.4, 8.2), (8.2, 8.8), (11.9, 5.8)]:
            dglint(d, gx, gy - 0.45, 0.40)
    sk.paint(m, detail)
    return finish(sk)


# ---------------------------------------------------------------------------
# Ammunition and thrown weapons
# ---------------------------------------------------------------------------

STEEL = {"base": (142, 156, 170), "hi": (236, 244, 252), "lo": (56, 66, 78)}
WOOD_LIGHT = {"base": (152, 120, 82), "hi": (222, 194, 150), "lo": (78, 54, 32)}
GLASS_PAL = {"base": (112, 198, 224), "hi": (228, 250, 255), "lo": (38, 96, 132)}


def _draw_arrow_at(sk, p0, p1, head_pal, shaft_pal, fletch_pal, seed=0, glow=False):
    rnd = random.Random(seed)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy) or 1.0
    ux, uy = dx / ln, dy / ln
    nx, ny = -uy, ux
    mid = [(p0[0] + ux * ln * t, p0[1] + uy * ln * t) for t in (0.0, 0.5, 1.0)]
    shaft = sk.stroke(mid, 0.62, shaft_pal, angle=45)
    def sdetail(d):
        dline(d, [(p0[0] + ux * 0.6 - nx * 0.16, p0[1] + uy * 0.6 - ny * 0.16),
                  (p1[0] - ux * 1.9 - nx * 0.16, p1[1] - uy * 1.9 - ny * 0.16)],
              C(shaft_pal["hi"], 200), 0.13)
        if glow:
            dline(d, [(p0[0] + ux * 0.6 + nx * 0.14, p0[1] + uy * 0.6 + ny * 0.14),
                      (p1[0] - ux * 1.9 + nx * 0.14, p1[1] - uy * 1.9 + ny * 0.14)],
                  (255, 255, 255, 125), 0.15)
    sk.paint(shaft, sdetail)
    # fletching near the tail (three vanes)
    tail_cx, tail_cy = p0[0] + ux * ln * 0.20, p0[1] + uy * ln * 0.20
    for side, col_shadow in ((1, 0.0), (-1, 0.15)):
        fx, fy = tail_cx, tail_cy
        pts = [(fx + ux * 1.6, fy + uy * 1.6),
               (fx - nx * side * 0.15 + ux * 0.2, fy - ny * side * 0.15 + uy * 0.2),
               (fx - nx * side * 1.25 - ux * 1.0, fy - ny * side * 1.25 - uy * 1.0),
               (fx - nx * side * 1.15 + ux * 0.7, fy - ny * side * 1.15 + uy * 0.7)]
        fm = sk.poly(pts, stops=[(0, fletch_pal["hi"]), (0.45, fletch_pal["base"]),
                                 (1, fletch_pal["lo"])], angle=60)
        def fdetail(d, side=side, fx=fx, fy=fy):
            dline(d, [(fx + ux * 1.35, fy + uy * 1.35),
                      (fx - nx * side * 1.0 - ux * 0.75, fy - ny * side * 1.0 - uy * 0.75)],
                  C(fletch_pal["lo"], 160), 0.12)
            for k in range(3):
                bx = fx + ux * (1.0 - k * 0.55) - nx * side * (0.45 + k * 0.25)
                by = fy + uy * (1.0 - k * 0.55) - ny * side * (0.45 + k * 0.25)
                dline(d, [(bx, by), (bx - ux * 0.25 - nx * side * 0.45, by - uy * 0.25 - ny * side * 0.45)],
                      C(fletch_pal["lo"], 125), 0.10)
        sk.paint(fm, fdetail)
    # tail collar and thread wraps
    for t, w in ((0.08, 0.30), (0.18, 0.30), (0.74, 0.27)):
        ccx, ccy = p0[0] + ux * ln * t, p0[1] + uy * ln * t
        dcm = sk.stroke([(ccx - nx * 0.42, ccy - ny * 0.42),
                         (ccx + nx * 0.42, ccy + ny * 0.42)], w,
                        {"base": (206, 170, 108), "hi": (254, 232, 176), "lo": (112, 76, 34)}, angle=40)
        sk.paint(dcm, lambda d, ccx=ccx, ccy=ccy: dline(
            d, [(ccx - nx * 0.3, ccy - ny * 0.3), (ccx + nx * 0.3, ccy + ny * 0.3)],
            (255, 240, 192, 170), 0.10))
    # arrowhead: elongated diamond with barbs
    hx, hy = p1[0], p1[1]
    head_pts = [(hx + ux * 1.25, hy + uy * 1.25),
                (hx - nx * 0.98 + ux * 0.60, hy - ny * 0.98 + uy * 0.60),
                (hx - nx * 0.36 - ux * 0.22, hy - ny * 0.36 - uy * 0.22),
                (hx + nx * 0.36 - ux * 0.22, hy + ny * 0.36 - uy * 0.22),
                (hx + nx * 0.98 + ux * 0.60, hy + ny * 0.98 + uy * 0.60)]
    hm = sk.poly(head_pts, stops=[(0, head_pal["hi"]), (0.4, head_pal["base"]),
                                  (0.8, head_pal["base"]), (1, head_pal["lo"])], angle=55)
    def hdetail(d):
        dline(d, [(hx + ux * 1.05, hy + uy * 1.05), (hx - ux * 0.05, hy - uy * 0.05)],
              C(head_pal["hi"], 235), 0.16)
        dline(d, [(hx + ux * 0.55, hy + uy * 0.55),
                  (hx - nx * 0.52 + ux * 0.42, hy - ny * 0.52 + uy * 0.42)],
              C(head_pal["lo"], 145), 0.14)
        dline(d, [(hx + ux * 0.55, hy + uy * 0.55),
                  (hx + nx * 0.52 + ux * 0.42, hy + ny * 0.52 + uy * 0.42)],
              C(head_pal["lo"], 160), 0.14)
        dglint(d, hx + ux * 0.55, hy + uy * 0.55, 0.38)
    sk.paint(hm, hdetail)


def render_arrow_ammo(glass=False, seed=0):
    sk = Sketch()
    if glass:
        head = GLASS_PAL
        shaft = {"base": (162, 228, 242), "hi": (245, 254, 255), "lo": (68, 142, 174)}
        fletch = {"base": (124, 198, 226), "hi": (232, 250, 255), "lo": (52, 112, 148)}
    else:
        head = STEEL
        shaft = WOOD_LIGHT
        fletch = {"base": (222, 216, 200), "hi": (255, 253, 244), "lo": (134, 124, 106)}
    _draw_arrow_at(sk, (3.8, 13.1), (11.8, 4.1), head, shaft, fletch, seed + 1, glow=glass)
    _draw_arrow_at(sk, (2.3, 11.9), (10.4, 3.0), head, shaft, fletch, seed + 2, glow=glass)
    if glass:
        def spark(d):
            for gx, gy in [(5.0, 7.2), (11.4, 10.4), (9.2, 5.6), (6.2, 11.8)]:
                dglint(d, gx, gy, 0.36, (232, 252, 255, 220))
        sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 40 else 0), spark)
    return finish(sk)


def render_bolt_ammo(seed=0):
    sk = Sketch()
    p0, p1 = (2.7, 13.2), (11.8, 4.2)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy); ux, uy = dx / ln, dy / ln
    nx, ny = -uy, ux
    m = sk.stroke([p0, ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2), p1], 0.95, WOOD_LIGHT, angle=45)
    def detail(d):
        dline(d, [(p0[0] + ux * 0.6 - nx * 0.22, p0[1] + uy * 0.6 - ny * 0.22),
                  (p1[0] - ux * 2.0 - nx * 0.22, p1[1] - uy * 2.0 - ny * 0.22)],
              (236, 212, 172, 190), 0.16)
        # leather vanes at the tail
        for side in (1, -1):
            sx, sy = p0[0] + ux * ln * 0.30, p0[1] + uy * ln * 0.30
            dline(d, [(sx + nx * side * 0.2, sy + ny * side * 0.2),
                      (sx + nx * side * 1.25 + ux * 1.1, sy + ny * side * 1.25 + uy * 1.1)],
                  (124, 38, 32, 240), 0.42)
            dline(d, [(sx + nx * side * 0.72 + ux * 0.5, sy + ny * side * 0.72 + uy * 0.5),
                      (sx + nx * side * 1.14 + ux * 0.95, sy + ny * side * 1.14 + uy * 0.95)],
                  (200, 98, 76, 190), 0.14)
        for t in (0.52, 0.60):
            cx0, cy0 = p0[0] + ux * ln * t, p0[1] + uy * ln * t
            dline(d, [(cx0 - nx * 0.5, cy0 - ny * 0.5), (cx0 + nx * 0.5, cy0 + ny * 0.5)],
                  (72, 48, 26, 210), 0.22)
        dline(d, [(p0[0], p0[1]), (p0[0] + ux * 0.35, p0[1] + uy * 0.35)],
              (120, 132, 144, 230), 0.7)
    sk.paint(m, detail)
    # broad steel head
    hx, hy = p1[0], p1[1]
    head_pts = [(hx + ux * 1.7, hy + uy * 1.7),
                (hx - nx * 1.25 + ux * 0.35, hy - ny * 1.25 + uy * 0.35),
                (hx - nx * 0.42 - ux * 0.45, hy - ny * 0.42 - uy * 0.45),
                (hx + nx * 0.42 - ux * 0.45, hy + ny * 0.42 - uy * 0.45),
                (hx + nx * 1.25 + ux * 0.35, hy + ny * 1.25 + uy * 0.35)]
    hm = sk.poly(head_pts, stops=[(0, STEEL["hi"]), (0.38, STEEL["base"]),
                                  (0.78, mix(STEEL["base"], STEEL["lo"], 0.4)), (1, STEEL["lo"])], angle=55)
    def hdetail(d):
        dline(d, [(hx + ux * 1.4, hy + uy * 1.4), (hx - ux * 0.30, hy - uy * 0.30)],
              (255, 255, 255, 210), 0.18)
        dline(d, [(hx + ux * 0.45, hy + uy * 0.45), (hx - nx * 0.95 + ux * 0.3, hy - ny * 0.95 + uy * 0.3)],
              C(STEEL["lo"], 160), 0.16)
        dline(d, [(hx + ux * 0.45, hy + uy * 0.45), (hx + nx * 0.95 + ux * 0.3, hy + ny * 0.95 + uy * 0.3)],
              C(STEEL["lo"], 175), 0.16)
        dglint(d, hx + ux * 0.75, hy + uy * 0.75, 0.44)
    sk.paint(hm, hdetail)
    return finish(sk)


def render_throwing_knife(seed=0):
    sk = Sketch()
    # ring pommel
    ring = sk.ellipse([1.8, 10.5, 5.0, 13.7], stops=[(0, STEEL["hi"]), (0.5, STEEL["base"]), (1, STEEL["lo"])], angle=45)
    def rdetail(d):
        dellipse(d, [2.65, 11.35, 4.15, 12.85], (0, 0, 0, 0))
        darc(d, [1.95, 10.65, 4.85, 13.55], 195, 310, (255, 255, 255, 175), 0.20)
    sk.paint(ring, rdetail)
    # wrapped handle
    h = sk.stroke([(4.6, 11.6), (7.9, 8.5)], 1.3,
                  {"base": (110, 66, 42), "hi": (182, 132, 94), "lo": (48, 26, 16)}, angle=45)
    def hdetail(d):
        for t in (0.15, 0.38, 0.62, 0.85):
            x = 4.6 + t * 3.3; y = 11.6 - t * 3.1
            dline(d, [(x - 0.45, y + 0.42), (x + 0.48, y - 0.44)], (44, 24, 14, 190), 0.16)
        dline(d, [(4.75, 11.15), (7.75, 8.35)], (216, 166, 124, 150), 0.15)
    sk.paint(h, hdetail)
    # blade
    blade = [(7.4, 9.0), (13.3, 2.1), (14.5, 1.6), (14.1, 3.1), (8.8, 9.4)]
    bm = sk.poly(blade, stops=[(0, STEEL["hi"]), (0.3, STEEL["base"]),
                               (0.72, mix(STEEL["base"], STEEL["lo"], 0.3)), (1, STEEL["lo"])], angle=55)
    def bdetail(d):
        dline(d, [(8.15, 8.6), (13.7, 2.3)], (255, 255, 255, 215), 0.18)
        dline(d, [(8.55, 8.85), (13.95, 2.85)], C(STEEL["lo"], 155), 0.20)
        dline(d, [(7.75, 8.85), (8.55, 8.3)], (236, 190, 96, 240), 0.34)
        dglint(d, 11.2, 4.6, 0.42)
    sk.paint(bm, bdetail)
    return finish(sk)


def render_javelin(seed=0):
    sk = Sketch()
    p0, p1 = (2.3, 13.7), (12.0, 3.6)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy); ux, uy = dx / ln, dy / ln
    nx, ny = -uy, ux
    m = sk.stroke([p0, ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2), p1], 0.72, WOOD_LIGHT, angle=45)
    def detail(d):
        dline(d, [(p0[0] + ux * 0.5 - nx * 0.17, p0[1] + uy * 0.5 - ny * 0.17),
                  (p1[0] - ux * 2.0 - nx * 0.17, p1[1] - uy * 2.0 - ny * 0.17)],
              (240, 216, 178, 195), 0.15)
        # grip wraps in the middle
        for t in (0.42, 0.47, 0.52, 0.57):
            cx0, cy0 = p0[0] + ux * ln * t, p0[1] + uy * ln * t
            dline(d, [(cx0 - nx * 0.55, cy0 - ny * 0.55), (cx0 + nx * 0.55, cy0 + ny * 0.55)],
                  (92, 52, 30, 235), 0.24)
            dline(d, [(cx0 + ux * 0.12 - nx * 0.42, cy0 + uy * 0.12 - ny * 0.42),
                      (cx0 + ux * 0.12 + nx * 0.42, cy0 + uy * 0.12 + ny * 0.42)],
                  (212, 164, 112, 170), 0.10)
        dline(d, [(p0[0], p0[1]), (p0[0] + ux * 0.3, p0[1] + uy * 0.3)],
              (132, 144, 156, 235), 0.62)
    sk.paint(m, detail)
    hx, hy = p1[0], p1[1]
    head_pts = [(hx + ux * 2.4, hy + uy * 2.4),
                (hx - nx * 0.88 + ux * 1.25, hy - ny * 0.88 + uy * 1.25),
                (hx + ux * 0.78, hy + uy * 0.78),
                (hx + nx * 0.88 + ux * 1.25, hy + ny * 0.88 + uy * 1.25)]
    hm = sk.poly(head_pts, stops=[(0, STEEL["hi"]), (0.34, STEEL["base"]),
                                  (0.74, mix(STEEL["base"], STEEL["lo"], 0.35)), (1, STEEL["lo"])], angle=55)
    def hdetail(d):
        dline(d, [(hx + ux * 2.05, hy + uy * 2.05), (hx + ux * 0.4, hy + uy * 0.4)],
              (255, 255, 255, 215), 0.20)
        dline(d, [(hx + ux * 0.82, hy + uy * 0.82),
                  (hx - nx * 0.55 + ux * 1.12, hy - ny * 0.55 + uy * 1.12)],
              C(STEEL["lo"], 165), 0.16)
        dline(d, [(hx + ux * 0.82, hy + uy * 0.82),
                  (hx + nx * 0.55 + ux * 1.12, hy + ny * 0.55 + uy * 1.12)],
              C(STEEL["lo"], 175), 0.16)
        dline(d, [(hx + ux * 0.55, hy + uy * 0.55), (hx + ux * 1.02, hy + uy * 1.02)],
              (232, 188, 92, 240), 0.30)
        dglint(d, hx + ux * 1.2, hy + uy * 1.2, 0.48)
    sk.paint(hm, hdetail)
    return finish(sk)


def render_boneana(seed=0):
    sk = Sketch()
    outer = _quad((2.1, 11.2), (7.0, 0.4), (14.1, 8.8), 20)
    inner = _quad((4.3, 11.8), (7.8, 5.6), (12.2, 9.8), 20)
    banana = outer + inner[::-1]
    pal = {"base": (238, 198, 72), "hi": (255, 246, 168), "lo": (154, 104, 26)}
    m = sk.poly(banana, stops=[(0, pal["hi"]), (0.32, pal["base"]),
                               (0.72, mix(pal["base"], pal["lo"], 0.22)), (1, pal["lo"])], angle=60)
    def detail(d):
        # ridge line along the curve, brown tips, wrapped grip
        ridge = _quad((2.8, 10.6), (7.2, 2.0), (13.6, 8.6), 18)
        dline(d, ridge, C(pal["hi"], 130), 0.26)
        dline(d, [(x + 0.12, y + 0.42) for x, y in ridge], C(pal["lo"], 105), 0.18)
        dpoly(d, [(2.1, 11.2), (2.55, 10.15), (3.25, 10.75), (2.8, 11.85)], (112, 72, 30, 240))
        dpoly(d, [(13.2, 8.35), (14.1, 8.8), (13.85, 9.65), (12.95, 9.15)], (104, 66, 28, 240))
        # grip tape in the middle
        for t in (0.40, 0.47, 0.54, 0.61):
            i = int(t * 18)
            x, y = ridge[i]
            dline(d, [(x - 0.62, y + 0.72), (x + 0.66, y - 0.56)], (92, 54, 32, 235), 0.34)
            dline(d, [(x - 0.50, y + 0.62), (x + 0.42, y - 0.44)], (198, 148, 98, 150), 0.11)
        for gx, gy in [(4.6, 6.4), (5.6, 4.6), (10.9, 7.0)]:
            dglint(d, gx, gy, 0.38, (255, 252, 222, 210))
    sk.paint(m, detail)
    return finish(sk)


def render_shuriken(seed=0):
    return render_part_shape("shuriken", STEEL, seed)


def render_potion_launcher(seed=0):
    sk = Sketch()
    steel = STEEL
    # wooden stock
    stock_pts = [(4.6, 13.8), (8.4, 9.8), (11.0, 10.6), (13.6, 8.0), (12.2, 6.4),
                 (8.6, 8.8), (3.6, 12.4)]
    wpal = {"base": (138, 98, 58), "hi": (204, 162, 108), "lo": (68, 42, 22)}
    m = sk.poly(stock_pts, stops=[(0, wpal["hi"]), (0.36, wpal["base"]),
                                  (0.74, mix(wpal["base"], wpal["lo"], 0.32)), (1, wpal["lo"])], angle=50)
    def sdetail(d):
        dline(d, [(4.8, 13.35), (8.55, 9.45), (11.05, 10.25)], (232, 196, 144, 170), 0.24)
        dline(d, [(4.65, 12.1), (8.4, 9.45)], (60, 36, 18, 180), 0.30)
        dline(d, [(9.35, 9.65), (12.15, 7.05)], (224, 186, 132, 140), 0.18)
        for t in (0.25, 0.45, 0.65):
            x = 4.6 + t * 3.8; y = 13.4 - t * 3.6
            dline(d, [(x - 0.45, y + 0.25), (x + 0.45, y - 0.35)], (64, 40, 20, 150), 0.15)
        # trigger guard loop
        darc(d, [6.05, 10.15, 8.95, 13.05], 25, 155, (94, 64, 34, 235), 0.32)
    sk.paint(m, sdetail)
    # steel bow limbs
    limb_curve = _quad((1.8, 3.4), (8.4, 1.5), (14.6, 4.6), 16)
    lm = sk.stroke(limb_curve, 1.05, steel, angle=45)
    def ldetail(d):
        dline(d, [(x, y - 0.22) for x, y in limb_curve], (246, 252, 255, 180), 0.20)
        for i in (0, len(limb_curve) - 1):
            x, y = limb_curve[i]
            dline(d, [(x, y - 0.7), (x, y + 0.7)], (232, 188, 92, 235), 0.40)
        # bowstring
        dline(d, [(2.0, 3.6), (7.4, 6.4), (14.4, 4.8)], (224, 214, 190, 200), 0.16)
    sk.paint(lm, ldetail)
    # glass potion reservoir
    jar_c = (7.8, 5.3)
    jm = sk.ellipse([jar_c[0] - 2.3, jar_c[1] - 2.3, jar_c[0] + 2.3, jar_c[1] + 2.3],
                    stops=[(0, (236, 252, 255, 240)), (0.35, (146, 214, 232, 235)),
                           (0.72, (72, 148, 190, 235)), (1, (30, 74, 116, 240))], angle=125)
    def jdetail(d):
        # green glowing brew lower half
        dpoly(d, [(5.9, 6.0), (6.2, 7.1), (7.2, 7.45), (8.7, 7.35), (9.5, 6.8),
                  (9.6, 5.9), (9.1, 6.15), (8.2, 6.28), (7.0, 6.2)], (118, 224, 124, 230))
        dpoly(d, [(6.1, 6.25), (7.2, 6.42), (8.5, 6.36), (9.3, 6.12), (9.2, 6.06),
                  (8.3, 6.15), (7.0, 6.05)], (196, 252, 176, 210))
        # glass highlights
        darc(d, [jar_c[0] - 2.1, jar_c[1] - 2.1, jar_c[0] + 2.1, jar_c[1] + 2.1],
             188, 288, (255, 255, 255, 210), 0.30)
        dellipse(d, [6.0, 3.8, 7.1, 5.2], (255, 255, 255, 155))
        dglint(d, 6.35, 4.25, 0.50)
        for bx, by, br in [(7.6, 6.55, 0.14), (8.3, 6.9, 0.11), (6.9, 6.9, 0.09)]:
            dellipse(d, [bx - br, by - br, bx + br, by + br], (236, 255, 218, 215))
    sk.paint(jm, jdetail)
    # brass collar and neck
    collar = sk.rrect([6.95, 2.45, 8.65, 3.75], 0.35, stops=[(0, GOLD_PAL["hi"]), (0.45, GOLD_PAL["base"]), (1, GOLD_PAL["lo"])], angle=45)
    def cdetail(d):
        dline(d, [(7.15, 2.7), (7.15, 3.45)], (255, 246, 196, 190), 0.15)
        dline(d, [(7.5, 2.7), (8.4, 2.7)], (255, 242, 182, 170), 0.15)
    sk.paint(collar, cdetail)
    # rivets & muzzle hint
    def extras(d):
        for rx, ry in [(8.85, 9.9), (10.7, 9.0), (12.4, 7.4)]:
            dellipse(d, [rx - 0.28, ry - 0.28, rx + 0.28, ry + 0.28], (96, 58, 22, 225))
            dellipse(d, [rx - 0.17, ry - 0.20, rx + 0.10, ry + 0.08], (255, 228, 148, 235))
        dglint(d, 11.6, 6.6, 0.38)
    sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 70 else 0), extras)
    return finish(sk)


def render_diamond_apple(seed=0):
    sk = Sketch()
    pal = {"base": (66, 200, 210), "hi": (232, 255, 252), "lo": (16, 96, 128)}
    apple = [(8.0, 3.8), (6.2, 2.9), (4.0, 3.6), (2.6, 5.9), (2.3, 8.8), (3.3, 11.5),
             (5.4, 13.1), (8.0, 12.4), (10.6, 13.1), (12.7, 11.5), (13.7, 8.8),
             (13.4, 5.9), (12.0, 3.6), (9.8, 2.9)]
    m = sk.poly(apple, stops=[(0, pal["hi"]), (0.26, pal["base"]),
                              (0.62, mix(pal["base"], pal["lo"], 0.26)), (1, pal["lo"])], angle=120)
    def detail(d):
        # gem facets cut into the fruit
        facets = [
            [(8.0, 3.9), (5.9, 5.0), (8.0, 7.0), (10.1, 5.0)],
            [(4.1, 3.8), (5.9, 5.0), (4.0, 7.8), (2.8, 6.0)],
            [(12.0, 3.8), (10.1, 5.0), (12.0, 7.8), (13.2, 6.0)],
            [(2.6, 8.2), (4.0, 7.8), (5.0, 10.9), (3.3, 11.2)],
            [(13.4, 8.2), (12.0, 7.8), (11.0, 10.9), (12.7, 11.2)],
            [(5.0, 10.9), (8.0, 7.0), (11.0, 10.9), (8.0, 12.3)],
            [(5.9, 5.0), (8.0, 3.9), (10.1, 5.0), (8.0, 7.0)],
        ]
        for i, pts in enumerate(facets):
            col = (255, 255, 255, 70) if i in (0, 1, 6) else C(pal["lo"], 68)
            dpoly(d, pts, col)
        for a, b in [((8.0, 3.9), (8.0, 7.0)), ((4.0, 7.8), (8.0, 7.0)),
                     ((12.0, 7.8), (8.0, 7.0)), ((8.0, 7.0), (5.0, 10.9)),
                     ((8.0, 7.0), (11.0, 10.9)), ((8.0, 7.0), (8.0, 12.2))]:
            dline(d, [a, b], (255, 255, 255, 115), 0.14)
        dline(d, [(4.0, 3.6), (6.2, 2.95), (9.8, 2.95)], (255, 255, 255, 200), 0.28)
        dline(d, [(3.2, 5.8), (2.55, 8.6), (3.35, 11.2)], C(pal["lo"], 155), 0.24)
        # stem and leaf
        stem = _quad((8.0, 3.6), (8.4, 2.3), (9.2, 1.3), 10)
        dline(d, stem, (84, 56, 30, 240), 0.46)
        dline(d, [(x - 0.12, y - 0.05) for x, y in stem], (156, 116, 72, 170), 0.14)
        leaf = [(8.5, 2.7), (10.3, 1.0), (13.0, 1.4), (11.6, 3.1), (9.2, 3.4)]
        dpoly(d, leaf, (66, 150, 68, 245))
        dpoly(d, [(8.9, 2.7), (10.4, 1.4), (12.4, 1.55), (11.2, 2.85), (9.4, 3.05)], (134, 200, 96, 235))
        dline(d, [(8.8, 2.75), (12.1, 1.55)], (226, 246, 182, 180), 0.14)
        dglint(d, 5.3, 5.1, 0.55)
        dglint(d, 10.6, 8.6, 0.40)
        dglint(d, 7.2, 9.8, 0.32)
    sk.paint(m, detail)
    return finish(sk)


def render_creative_modifier(seed=0):
    sk = Sketch()
    purple = {"base": (150, 92, 222), "hi": (248, 224, 255), "lo": (62, 24, 124)}
    outer = [(8.0, 0.7), (9.5, 5.5), (14.6, 4.1), (11.6, 8.0), (14.6, 11.9),
             (9.5, 10.5), (8.0, 15.3), (6.5, 10.5), (1.4, 11.9), (4.4, 8.0),
             (1.4, 4.1), (6.5, 5.5)]
    m = sk.poly(outer, stops=[(0, purple["hi"]), (0.28, purple["base"]),
                              (0.66, mix(purple["base"], purple["lo"], 0.3)), (1, purple["lo"])], angle=48)
    def detail(d):
        # orbiting ring
        darc(d, [2.6, 3.3, 13.4, 12.7], 195, 345, (252, 206, 112, 175), 0.22)
        # inner core diamond
        core = [(8.0, 3.8), (10.4, 8.0), (8.0, 12.2), (5.6, 8.0)]
        dpoly(d, core, (255, 244, 200, 165))
        dpoly(d, [(8.0, 4.5), (9.2, 8.0), (8.0, 11.5), (6.8, 8.0)], (255, 255, 255, 215))
        dpoly(d, [(8.0, 1.2), (8.7, 5.9), (8.0, 7.6), (7.4, 5.9)], (236, 196, 255, 190))
        dpoly(d, [(8.0, 14.8), (7.3, 10.1), (8.0, 8.4), (8.6, 10.1)], (94, 50, 156, 150))
        for a, b in [((14.0, 4.4), (11.6, 7.8)), ((14.0, 11.6), (11.6, 8.2)),
                     ((2.0, 4.4), (4.4, 7.8)), ((2.0, 11.6), (4.4, 8.2))]:
            dline(d, [a, b], (255, 255, 255, 115), 0.14)
        # rainbow sparkles
        for gx, gy, col in [(4.4, 6.0, (255, 164, 232, 230)), (11.8, 6.4, (150, 236, 255, 230)),
                            (10.6, 10.0, (255, 228, 138, 230)), (5.7, 10.2, (180, 255, 190, 225))]:
            dglint(d, gx, gy, 0.46, col)
        dglint(d, 8.0, 6.8, 0.66)
    sk.paint(m, detail)
    return finish(sk)


# ---------------------------------------------------------------------------
# Armour, traveller gear, canisters, knapsack
# ---------------------------------------------------------------------------

WOOD_ARMOR = {"base": (158, 122, 78), "hi": (224, 194, 144), "lo": (82, 56, 32)}
LEATHER_PAL = {"base": (142, 94, 54), "hi": (214, 168, 112), "lo": (72, 42, 22)}
LEATHER_DARK_PAL = {"base": (92, 58, 36), "hi": (154, 112, 74), "lo": (44, 24, 12)}


def render_wood_armor(item_id, seed=0):
    sk = Sketch()
    pal = WOOD_ARMOR
    if item_id == "wood_helmet":
        # back strap
        sk.stroke(_quad((2.2, 8.6), (8, 12.6), (13.8, 8.6), 12), 1.5, LEATHER_DARK_PAL, angle=80)
        dome = [(2.9, 9.7), (2.8, 6.5), (4.4, 3.5), (7.2, 2.1), (10.1, 2.2),
                (12.4, 4.0), (13.4, 7.0), (13.1, 9.7)]
        m = sk.poly(dome, stops=[(0, pal["hi"]), (0.3, pal["base"]),
                                 (0.68, mix(pal["base"], pal["lo"], 0.3)), (1, pal["lo"])], angle=115)
        brim = sk.rrect([2.3, 8.5, 13.7, 10.7], 0.55,
                        stops=[(0, pal["hi"]), (0.4, pal["base"]), (1, pal["lo"])], angle=95)
        opening = sk.rrect([4.9, 8.9, 11.1, 13.7], 0.65, flat=(44, 30, 20))
        nose = sk.rrect([7.25, 8.5, 8.75, 13.8], 0.32,
                        stops=[(0, pal["hi"]), (0.4, pal["base"]), (1, pal["lo"])], angle=90)
        def detail(d):
            # plank seams over the dome
            for off in (-2.5, -1.2, 0.0, 1.2, 2.5):
                pts = [(8.0 + off, 2.4), (8.0 + off * 1.25, 5.6), (8.0 + off * 1.32, 8.6)]
                dline(d, pts, C(pal["lo"], 145), 0.16)
                dline(d, [(x - 0.12, y) for x, y in pts], C(pal["hi"], 80), 0.10)
            dline(d, [(3.5, 5.2), (4.9, 3.6), (7.0, 2.45)], C(pal["hi"], 190), 0.24)
            dline(d, [(3.05, 8.0), (3.6, 9.1)], C(pal["lo"], 185), 0.22)
            # brim highlight & rivets
            dline(d, [(2.7, 8.78), (6.0, 8.62)], C(pal["hi"], 180), 0.22)
            dline(d, [(2.55, 10.28), (11.6, 10.28)], C(pal["lo"], 190), 0.24)
            for rx in (3.4, 6.1, 9.9, 12.6):
                dellipse(d, [rx - 0.36, 9.25, rx + 0.36, 9.97], (98, 62, 30, 220))
                dellipse(d, [rx - 0.23, 9.33, rx + 0.12, 9.68], (238, 206, 150, 235))
            # face opening inner shadow and rim
            dline(d, [(5.15, 9.1), (5.15, 12.9), (5.6, 13.45)], (24, 16, 10, 230), 0.55)
            darc(d, [5.0, 6.1, 11.0, 13.7], 35, 145, C(pal["hi"], 155), 0.22)
            dline(d, [(7.48, 8.65), (7.48, 13.55)], (238, 208, 152, 180), 0.18)
            for sy in (10.2, 10.65):
                dline(d, [(5.2, sy), (7.2, sy + 0.08)], (124, 88, 50, 190), 0.20)
                dline(d, [(8.8, sy + 0.08), (10.8, sy)], (124, 88, 50, 190), 0.20)
            dglint(d, 5.7, 4.2, 0.46)
        sk.paint(ImageChops.lighter(sk.sil, Image.new("L", (W, W), 0)), detail)
        # mask top edge highlight on dome only is too broad; keep detail clipped to silhouette
        return finish(sk)
    if item_id == "wood_chestplate":
        # shoulder pauldrons first
        for box in ([1.5, 3.2, 5.3, 6.9], [10.7, 3.2, 14.5, 6.9]):
            sk.rrect(box, 0.9, stops=[(0, pal["hi"]), (0.36, pal["base"]),
                                      (1, mix(pal["base"], pal["lo"], 0.45))], angle=115)
        torso_pts = [(3.9, 3.8), (6.2, 2.8), (9.8, 2.8), (12.1, 3.8), (12.9, 6.2),
                     (12.5, 9.3), (11.6, 12.9), (4.4, 12.9), (3.5, 9.3), (3.1, 6.2)]
        m = sk.poly(torso_pts, stops=[(0, pal["hi"]), (0.28, pal["base"]),
                                      (0.66, mix(pal["base"], pal["lo"], 0.3)), (1, pal["lo"])], angle=112)
        # neck hole
        sk.ellipse([6.0, 1.6, 10.0, 4.4], flat=(46, 32, 22))
        def detail(d):
            # plank seams & grain
            for x0 in (5.2, 8.0, 10.8):
                dline(d, [(x0, 4.3), (x0 + (x0 - 8) * 0.12, 7.4), (x0 + (x0 - 8) * 0.05, 10.4)],
                      C(pal["lo"], 135), 0.16)
                dline(d, [(x0 - 0.12, 4.4), (x0 - 0.12 + (x0 - 8) * 0.10, 7.4)],
                      C(pal["hi"], 75), 0.10)
            dline(d, [(4.1, 7.1), (12.0, 7.1)], C(pal["lo"], 125), 0.15)
            # shoulder straps
            for a, b in [((5.0, 3.4), (6.7, 5.2)), ((11.0, 3.4), (9.3, 5.2))]:
                dline(d, [a, b], C(LEATHER_DARK_PAL["base"], 240), 0.62)
                dline(d, [a, b], C(LEATHER_PAL["hi"], 145), 0.18)
            # waist belt + buckle
            drect(d, [4.25 * K, 10.35 * K, 11.75 * K, 12.2 * K], (82, 52, 30, 245), radius=0.30 * K)
            dline(d, [(4.5, 10.7), (11.5, 10.7)], (188, 144, 92, 145), 0.16)
            dline(d, [(4.5, 11.85), (11.5, 11.85)], (38, 22, 12, 200), 0.20)
            drect(d, [6.85 * K, 10.25 * K, 9.15 * K, 12.4 * K], (232, 188, 90, 245), radius=0.35 * K)
            drect(d, [7.22 * K, 10.62 * K, 8.78 * K, 12.02 * K], (76, 44, 18, 225), radius=0.22 * K)
            dline(d, [(7.9, 10.95), (7.9, 11.75)], (250, 218, 132, 230), 0.20)
            # armhole edging
            dline(d, [(4.75, 3.9), (3.65, 6.2), (3.85, 9.0)], C(pal["lo"], 165), 0.24)
            dline(d, [(11.25, 3.9), (12.35, 6.2), (12.15, 9.0)], C(pal["lo"], 165), 0.24)
            darc(d, [3.05, 3.15, 5.85, 6.95], 200, 330, C(pal["hi"], 180), 0.22)
            darc(d, [10.15, 3.15, 12.95, 6.95], 210, 340, C(pal["hi"], 155), 0.20)
            # rivets
            for rx, ry in [(3.0, 4.0), (13.0, 4.0), (4.6, 9.6), (11.4, 9.6)]:
                dellipse(d, [rx - 0.30, ry - 0.30, rx + 0.30, ry + 0.30], (96, 60, 28, 220))
                dellipse(d, [rx - 0.18, ry - 0.20, rx + 0.12, ry + 0.08], (244, 212, 154, 235))
            # wood grain and highlights
            dline(d, [(4.6, 4.6), (5.3, 6.0), (5.0, 7.9)], C(pal["hi"], 95), 0.16)
            dline(d, [(4.05, 4.4), (5.6, 3.05), (9.6, 3.0)], C(pal["hi"], 190), 0.25)
            dline(d, [(4.6, 12.55), (11.4, 12.55)], C(pal["lo"], 205), 0.26)
            dglint(d, 4.65, 5.0, 0.42)
            dglint(d, 12.35, 4.55, 0.32)
        sk.paint(m, detail)
        return finish(sk)
    if item_id == "wood_leggings":
        # waist band
        sk.rrect([4.1, 2.3, 11.9, 5.3], 0.5, stops=[(0, pal["hi"]), (0.4, pal["base"]), (1, pal["lo"])], angle=100)
        left = [(4.25, 4.5), (7.95, 4.5), (7.7, 7.7), (7.3, 14.0), (4.0, 14.0), (3.6, 8.3)]
        right = [(8.05, 4.5), (11.75, 4.5), (12.4, 8.3), (12.0, 14.0), (8.7, 14.0), (8.3, 7.7)]
        for pts, angle in ((left, 115), (right, 60)):
            m = sk.poly(pts, stops=[(0, pal["hi"]), (0.3, pal["base"]),
                                    (0.68, mix(pal["base"], pal["lo"], 0.3)), (1, pal["lo"])], angle=angle)
            def detail(d, right=right is pts):
                offs = 1 if right else -1
                for x0 in (5.1, 6.55):
                    xx = x0 if not right else 16 - x0
                    dline(d, [(xx, 5.0), (xx + offs * 0.18, 8.2), (xx + offs * 0.05, 13.6)],
                          C(pal["lo"], 135), 0.15)
                # knee / shin straps
                for sy in (7.8, 11.2):
                    dline(d, [(3.9 if not right else 8.4, sy), (7.8 if not right else 12.25, sy + 0.08)],
                          (80, 50, 28, 225), 0.52)
                    dline(d, [(3.9 if not right else 8.4, sy - 0.15), (7.8 if not right else 12.25, sy - 0.07)],
                          (196, 150, 98, 135), 0.14)
                    rx = 6.9 if not right else 9.1
                    dellipse(d, [rx - 0.32, sy - 0.30, rx + 0.32, sy + 0.34], (228, 184, 88, 240))
                    dellipse(d, [rx - 0.16, sy - 0.14, rx + 0.10, sy + 0.12], (110, 68, 26, 225))
                dline(d, [(4.4 if not right else 11.55, 4.9), (5.0 if not right else 11.1, 7.3)],
                      C(pal["hi"], 175), 0.20)
                dline(d, [(4.1 if not right else 11.9, 12.4), (4.05 if not right else 11.95, 13.7)],
                      C(pal["lo"], 190), 0.22)
            sk.paint(m, detail)
        def detail(d):
            # waist belt + buckle
            dline(d, [(4.35, 3.05), (11.65, 3.05)], (206, 162, 108, 150), 0.18)
            drect(d, [4.1 * K, 3.75 * K, 11.9 * K, 5.0 * K], (82, 52, 30, 240), radius=0.22 * K)
            drect(d, [6.9 * K, 3.6 * K, 9.1 * K, 5.15 * K], (232, 188, 90, 245), radius=0.28 * K)
            drect(d, [7.22 * K, 3.92 * K, 8.78 * K, 4.84 * K], (76, 44, 18, 225), radius=0.18 * K)
            dline(d, [(7.9, 4.0), (7.9, 4.78)], (250, 218, 132, 230), 0.18)
            # gap shadow
            dline(d, [(8.0, 5.4), (8.0, 13.6)], (30, 20, 12, 235), 0.42)
            dglint(d, 5.2, 2.75, 0.40)
        sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 100 else 0), detail)
        return finish(sk)
    if item_id == "wood_boots":
        sk.rrect([3.2, 2.1, 9.7, 4.0], 0.52, stops=[(0, pal["hi"]), (0.4, pal["base"]), (1, pal["lo"])], angle=100)
        boot = [(4.1, 2.3), (9.3, 2.3), (9.15, 7.7), (12.5, 9.2), (13.8, 11.2),
                (13.2, 12.4), (4.0, 13.2), (3.1, 11.3), (3.9, 8.8)]
        m = sk.poly(boot, stops=[(0, pal["hi"]), (0.3, pal["base"]),
                                 (0.68, mix(pal["base"], pal["lo"], 0.3)), (1, pal["lo"])], angle=112)
        sole = sk.rrect([3.2, 12.05, 13.85, 13.85], 0.36, flat=(46, 32, 22))
        def detail(d):
            dline(d, [(4.5, 2.55), (4.55, 7.4), (4.3, 11.9)], C(pal["lo"], 135), 0.16)
            dline(d, [(6.7, 2.55), (6.75, 8.5)], C(pal["lo"], 135), 0.16)
            dline(d, [(8.8, 4.6), (8.75, 7.5)], C(pal["lo"], 135), 0.15)
            # toe cap seam
            darc(d, [8.2, 8.6, 13.8, 14.0], 195, 320, C(pal["hi"], 160), 0.24)
            darc(d, [8.3, 8.8, 13.6, 13.7], 200, 315, C(pal["lo"], 165), 0.18)
            # straps with brass buckles
            for (a, b, bx, by) in [((4.0, 5.2), (9.0, 6.0), 6.4, 5.7), ((4.4, 9.2), (10.0, 10.0), 6.9, 9.65)]:
                dline(d, [a, b], (80, 50, 28, 240), 0.58)
                dline(d, [(a[0], a[1] - 0.16), (b[0], b[1] - 0.16)], (200, 154, 102, 140), 0.14)
                drect(d, [(bx - 0.55) * K, (by - 0.55) * K, (bx + 0.55) * K, (by + 0.55) * K],
                      (234, 190, 92, 245), radius=0.22 * K)
                drect(d, [(bx - 0.31) * K, (by - 0.30) * K, (bx + 0.31) * K, (by + 0.28) * K],
                      (82, 48, 18, 225), radius=0.13 * K)
            dline(d, [(4.35, 3.0), (9.1, 3.0)], C(pal["hi"], 185), 0.20)
            dline(d, [(3.7, 11.9), (9.5, 12.0)], C(pal["lo"], 210), 0.24)
            dline(d, [(10.4, 10.4), (12.2, 11.2), (13.1, 12.0)], C(pal["hi"], 165), 0.24)
            dline(d, [(4.8, 8.0), (5.3, 7.2)], C(pal["hi"], 100), 0.18)
            dglint(d, 5.25, 4.25, 0.44)
            dglint(d, 11.9, 10.6, 0.38)
            # sole tread
            for tx in (4.4, 6.2, 8.0, 9.8, 11.6):
                dline(d, [(tx, 12.55), (tx + 0.7, 12.55)], (14, 10, 8, 225), 0.22)
        sk.paint(ImageChops.lighter(m, sole), detail)
        dline(ImageDraw.Draw(sk.im), [(3.6, 12.16), (13.5, 12.16)], (188, 144, 96, 150), 0.16)
        return finish(sk)
    return render_wood_armor("wood_helmet", seed)


def render_golden_head(seed=0):
    sk = Sketch()
    gp = GOLD_PAL
    # back neck guard
    sk.poly([(2.3, 9.0), (13.7, 9.0), (13.0, 12.5), (8.0, 13.8), (3.0, 12.5)],
            stops=[(0, gp["hi"]), (0.4, gp["base"]), (1, gp["lo"])], angle=100)
    dome = [(2.7, 9.8), (2.5, 6.6), (4.0, 3.6), (6.6, 2.1), (8.0, 1.2), (9.4, 2.1),
            (12.0, 3.6), (13.5, 6.6), (13.3, 9.8)]
    m = sk.poly(dome, stops=[(0, (255, 248, 200)), (0.26, gp["hi"]),
                             (0.5, gp["base"]), (0.8, mix(gp["base"], gp["lo"], 0.35)),
                             (1, gp["lo"])], angle=115)
    # crest fin
    crest = [(6.7, 2.5), (7.2, 0.8), (8.0, 0.4), (8.8, 0.8), (9.3, 2.5)]
    sk.poly(crest, stops=[(0, gp["hi"]), (0.45, gp["base"]), (1, gp["lo"])], angle=110)
    # dark face cavity + eye slit
    sk.rrect([5.25, 6.2, 10.75, 13.5], 0.65, flat=(38, 26, 18))
    sk.ellipse([4.9, 7.0, 11.1, 8.5], flat=(32, 22, 16))
    # nose bar
    sk.rrect([7.25, 6.0, 8.75, 13.8], 0.32, stops=[(0, gp["hi"]), (0.4, gp["base"]), (1, gp["lo"])], angle=90)
    # brow band
    brow = sk.rrect([2.55, 5.55, 13.45, 7.1], 0.5, stops=[(0, gp["hi"]), (0.4, gp["base"]), (1, gp["lo"])], angle=95)
    # forehead gem
    sk.ellipse([6.7, 3.7, 9.3, 6.3], stops=[(0, (255, 176, 160)), (0.35, (218, 54, 48)), (1, (98, 14, 18))], angle=120)
    def detail(d):
        # sweeping highlight on dome + engraved rays
        darc(d, [3.35, 2.5, 11.4, 11.4], 196, 286, (255, 255, 255, 190), 0.34)
        darc(d, [3.1, 2.9, 12.9, 13.6], 196, 250, (255, 250, 216, 105), 0.50)
        for off in (-1.7, 0.0, 1.7):
            dline(d, [(8.0 + off, 2.5), (8.0 + off * 1.5, 5.6)], C(gp["lo"], 150), 0.15)
            dline(d, [(8.0 + off - 0.10, 2.5), (8.0 + off * 1.5 - 0.10, 5.5)], C(gp["hi"], 120), 0.10)
        # crest ridges
        dline(d, [(7.35, 2.35), (7.6, 1.05), (8.0, 0.7)], (255, 252, 226, 195), 0.18)
        dline(d, [(8.65, 2.35), (8.4, 1.05)], C(gp["lo"], 170), 0.16)
        # brow band bevel
        dline(d, [(3.2, 5.78), (7.6, 5.68)], (255, 252, 224, 215), 0.25)
        dline(d, [(3.25, 6.88), (6.9, 6.88)], C(gp["lo"], 200), 0.24)
        dline(d, [(2.9, 7.36), (13.0, 7.36)], (74, 42, 14, 210), 0.26)
        # gem setting
        darc(d, [6.55, 3.55, 9.45, 6.45], 0, 360, (255, 238, 166, 200), 0.16)
        dpoly(d, [(7.8, 4.15), (8.6, 5.0), (7.8, 5.85), (7.0, 5.0)], (255, 226, 212, 165))
        dglint(d, 7.55, 4.55, 0.40, (255, 255, 255, 235))
        # cheek guards and nose guard
        dline(d, [(5.25, 8.0), (5.25, 13.0)], (255, 244, 190, 165), 0.22)
        dline(d, [(10.75, 8.0), (10.75, 13.0)], C(gp["lo"], 210), 0.24)
        dline(d, [(7.5, 6.4), (7.5, 13.5)], (255, 250, 214, 190), 0.17)
        dline(d, [(8.6, 6.4), (8.6, 13.5)], C(gp["lo"], 185), 0.19)
        # cheek breathing slits
        for sy in ((9.2, 9.8, 10.4),):
            for yy in sy:
                dline(d, [(5.6, yy), (6.95, yy + 0.06)], (244, 202, 104, 210), 0.18)
                dline(d, [(9.05, yy + 0.06), (10.4, yy)], (244, 202, 104, 210), 0.18)
        # rivets
        for rx, ry in [(2.95, 8.8), (13.05, 8.8), (3.3, 6.3), (12.7, 6.3), (4.6, 5.9), (11.4, 5.9)]:
            dellipse(d, [rx - 0.28, ry - 0.28, rx + 0.28, ry + 0.28], (112, 66, 18, 220))
            dellipse(d, [rx - 0.17, ry - 0.19, rx + 0.11, ry + 0.08], (255, 242, 188, 235))
        dline(d, [(2.95, 9.65), (13.0, 9.65)], (255, 244, 192, 150), 0.24)
        dline(d, [(3.2, 10.5), (4.4, 12.0)], C(gp["lo"], 175), 0.23)
        dglint(d, 4.75, 4.15, 0.52)
        dglint(d, 11.55, 4.5, 0.40)
    sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 200 else 0), detail)
    return finish(sk)


def render_travel_gear(item_id, seed=0):
    sk = Sketch()
    lp = LEATHER_PAL
    if item_id == "travel_goggles":
        # rear strap
        sk.stroke(_quad((1.1, 8.8), (8.0, 11.7), (14.9, 8.1), 14), 1.45, LEATHER_DARK_PAL, angle=80)
        # brass lens frames
        for cx_ in (5.15, 10.85):
            sk.ellipse([cx_ - 3.35, 4.45, cx_ + 3.35, 11.15], stops=[(0, (255, 242, 178)),
                        (0.3, (232, 188, 86)), (0.7, (176, 124, 38)), (1, (98, 58, 14))], angle=120)
            sk.ellipse([cx_ - 2.72, 5.08, cx_ + 2.72, 10.52], flat=(56, 38, 22))
            sk.ellipse([cx_ - 2.38, 5.42, cx_ + 2.38, 10.18], stops=[(0, (232, 252, 252)),
                        (0.22, (154, 224, 226)), (0.62, (52, 146, 164)), (1, (18, 66, 88))], angle=125)
        # bridge + side hinges
        sk.rrect([7.35, 6.25, 8.65, 9.35], 0.36, stops=[(0, (255, 240, 170)), (0.45, (222, 174, 66)), (1, (118, 74, 20))], angle=80)
        for hx in (1.25, 14.75):
            sk.ellipse([hx - 0.55, 7.0, hx + 0.55, 8.5], stops=[(0, (255, 240, 166)), (0.5, (206, 154, 48)), (1, (98, 58, 14))], angle=45)
        def detail(d):
            for cx_ in (5.15, 10.85):
                # lens reflections
                darc(d, [cx_ - 2.1, 5.7, cx_ + 2.1, 9.9], 190, 268, (255, 255, 255, 220), 0.34)
                dpoly(d, [(cx_ - 1.9, 6.3), (cx_ - 0.85, 5.72), (cx_ - 1.55, 8.0), (cx_ - 2.08, 8.0)],
                      (255, 255, 255, 105))
                darc(d, [cx_ - 2.05, 5.72, cx_ + 2.05, 9.9], 24, 130, (196, 246, 250, 115), 0.26)
                darc(d, [cx_ - 2.55, 5.22, cx_ + 2.55, 10.38], 25, 155, (250, 224, 138, 220), 0.24)
                darc(d, [cx_ - 2.95, 4.85, cx_ + 2.95, 10.75], 185, 300, (255, 252, 222, 215), 0.22)
                darc(d, [cx_ - 2.95, 4.85, cx_ + 2.95, 10.75], 20, 145, (86, 48, 12, 200), 0.24)
                dglint(d, cx_ - 1.15, 6.55, 0.46)
            # frame knurling
            for k in range(6):
                for cx_ in (5.15, 10.85):
                    th = math.radians(150 + k * 16)
                    x0 = cx_ + math.cos(th) * 2.88; y0 = 7.8 + math.sin(th) * 2.88
                    x1 = cx_ + math.cos(th) * 3.20; y1 = 7.8 + math.sin(th) * 3.20
                    dline(d, [(x0, y0), (x1, y1)], (96, 56, 14, 170), 0.14)
            dline(d, [(7.55, 6.5), (7.55, 9.1)], (255, 250, 212, 195), 0.18)
            dline(d, [(8.42, 6.5), (8.42, 9.1)], (110, 64, 16, 190), 0.16)
            # strap stitching
            dline(d, [(1.8, 9.2), (2.8, 9.85)], (178, 132, 82, 170), 0.16)
            dline(d, [(13.2, 9.85), (14.2, 9.2)], (178, 132, 82, 170), 0.16)
            dglint(d, 7.95, 6.45, 0.30)
        sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 0 else 0), detail)
        return finish(sk)
    if item_id == "travel_vest":
        body = [(4.5, 2.7), (6.3, 2.2), (10.0, 2.2), (11.8, 2.8), (13.4, 4.7),
                (13.8, 8.1), (12.8, 9.2), (12.9, 13.5), (4.0, 13.5), (4.2, 9.2),
                (3.2, 8.1), (3.6, 4.7)]
        m = sk.poly(body, stops=[(0, lp["hi"]), (0.26, lp["base"]),
                                 (0.66, mix(lp["base"], lp["lo"], 0.28)), (1, lp["lo"])], angle=112)
        def detail(d):
            # shirt opening under the vest
            dpoly(d, [(8.0, 3.2), (6.15, 2.45), (7.15, 6.4), (8.0, 8.8), (8.85, 6.4),
                      (9.85, 2.45)], (58, 50, 44, 245))
            dpoly(d, [(8.0, 3.9), (7.45, 6.4), (8.0, 8.0), (8.55, 6.4)], (154, 142, 124, 220))
            # lapels
            for sgn in (-1, 1):
                pts = [(8.0 + sgn * 0.2, 2.9), (8.0 + sgn * 1.75, 2.3), (8.0 + sgn * 1.05, 5.4),
                       (8.0 + sgn * 0.45, 7.9), (8.0 + sgn * 0.25, 5.4)]
                dpoly(d, pts, C(lp["hi"], 150))
                dline(d, [pts[0], pts[1], pts[2]], C(lp["lo"], 165), 0.17)
            # front seams & stitching
            dline(d, [(7.9, 8.8), (7.9, 13.2)], (72, 42, 22, 200), 0.20)
            for x0 in (4.65, 11.35):
                for yy in range(5, 13):
                    dline(d, [(x0, yy * 1.0 - 0.15), (x0, yy * 1.0 + 0.30)], (244, 212, 164, 165), 0.11)
            # chest pockets with flaps
            for px_ in (4.55, 8.75):
                drect(d, [px_ * K, 8.25 * K, (px_ + 2.65) * K, 10.75 * K], (86, 54, 30, 245), radius=0.34 * K)
                dpoly(d, [(px_, 8.25), (px_ + 2.65, 8.25), (px_ + 2.55, 9.35), (px_ + 1.32, 9.75),
                          (px_ + 0.1, 9.35)], C(lp["hi"], 175))
                dline(d, [(px_ + 0.15, 8.4), (px_ + 2.5, 8.4)], (255, 232, 188, 160), 0.15)
                dline(d, [(px_ + 0.2, 9.35), (px_ + 1.32, 9.7), (px_ + 2.45, 9.35)], (70, 40, 20, 200), 0.18)
                bx_, by_ = px_ + 1.32, 9.28
                dellipse(d, [bx_ - 0.28, by_ - 0.28, bx_ + 0.28, by_ + 0.28], (236, 194, 98, 250))
                dellipse(d, [bx_ - 0.14, by_ - 0.16, bx_ + 0.10, by_ + 0.08], (255, 240, 178, 235))
                for yy in (9.95, 10.3):
                    dline(d, [(px_ + 0.35, yy), (px_ + 2.3, yy)], (188, 140, 88, 140), 0.12)
            # waist belt & buckle
            drect(d, [4.15 * K, 10.7 * K, 11.85 * K, 12.35 * K], (78, 48, 26, 245), radius=0.24 * K)
            dline(d, [(4.4, 11.0), (11.6, 11.0)], (198, 152, 98, 150), 0.15)
            drect(d, [6.85 * K, 10.5 * K, 9.15 * K, 12.55 * K], (232, 188, 90, 248), radius=0.34 * K)
            drect(d, [7.22 * K, 10.86 * K, 8.78 * K, 12.2 * K], (76, 44, 18, 228), radius=0.2 * K)
            dline(d, [(7.9, 11.15), (7.9, 12.0)], (252, 220, 134, 235), 0.19)
            # shoulder seams, edges, highlights
            dline(d, [(4.5, 4.7), (6.4, 4.1), (9.6, 4.1), (11.5, 4.7)], (74, 44, 24, 165), 0.21)
            darc(d, [3.0, 2.05, 6.0, 6.95], 190, 310, C(lp["hi"], 195), 0.22)
            darc(d, [10.0, 2.05, 13.0, 6.95], 225, 350, C(lp["hi"], 150), 0.20)
            dline(d, [(4.35, 13.1), (11.7, 13.1)], C(lp["lo"], 200), 0.26)
            dline(d, [(4.3, 9.2), (4.4, 12.9)], C(lp["lo"], 150), 0.20)
            dline(d, [(11.7, 9.2), (11.6, 12.9)], C(lp["lo"], 150), 0.20)
            dglint(d, 4.75, 3.85, 0.44)
            dglint(d, 12.75, 5.05, 0.32)
        sk.paint(m, detail)
        return finish(sk)
    if item_id == "travel_boots":
        # fur cuff
        sk.rrect([3.5, 1.4, 10.1, 4.0], 0.8, stops=[(0, (255, 248, 230)), (0.4, (226, 206, 172)), (1, (150, 122, 88))], angle=105)
        boot = [(3.9, 2.5), (9.4, 2.5), (9.2, 7.6), (12.6, 9.1), (13.9, 11.1),
                (13.3, 12.4), (3.8, 13.3), (2.9, 11.2), (3.7, 8.6)]
        m = sk.poly(boot, stops=[(0, lp["hi"]), (0.26, lp["base"]),
                                 (0.66, mix(lp["base"], lp["lo"], 0.3)), (1, lp["lo"])], angle=112)
        sole = sk.rrect([2.8, 12.15, 14.0, 13.9], 0.38, flat=(42, 28, 18))
        def detail(d):
            # fluffy cuff tufts
            for i in range(7):
                x = 4.0 + i * 0.82
                dline(d, [(x, 1.85), (x + 0.35, 3.35)], (154, 124, 88, 150), 0.16)
                dline(d, [(x + 0.15, 1.9), (x + 0.48, 3.1)], (255, 250, 236, 165), 0.14)
            # straps & buckles
            for (a, b, bx_, by_) in [((3.8, 5.1), (9.25, 6.0), 6.4, 5.55),
                                     ((3.9, 8.6), (10.2, 9.7), 6.85, 9.1)]:
                dline(d, [a, b], (74, 44, 24, 245), 0.62)
                dline(d, [(a[0], a[1] - 0.17), (b[0], b[1] - 0.17)], (196, 148, 94, 150), 0.15)
                for t in (0.2, 0.4, 0.6, 0.8):
                    px_ = a[0] + (b[0] - a[0]) * t
                    py_ = a[1] + (b[1] - a[1]) * t
                    dline(d, [(px_ - 0.08, py_ - 0.26), (px_ + 0.08, py_ + 0.26)],
                          (240, 206, 152, 130), 0.10)
                drect(d, [(bx_ - 0.60) * K, (by_ - 0.60) * K, (bx_ + 0.60) * K, (by_ + 0.60) * K],
                      (234, 190, 92, 248), radius=0.24 * K)
                drect(d, [(bx_ - 0.34) * K, (by_ - 0.34) * K, (bx_ + 0.34) * K, (by_ + 0.32) * K],
                      (82, 48, 18, 228), radius=0.14 * K)
                dline(d, [(bx_ - 0.48, by_ - 0.42), (bx_ - 0.2, by_ - 0.48)],
                      (255, 248, 210, 200), 0.12)
            # toe seam, wrinkles, sole
            darc(d, [8.2, 8.5, 14.0, 14.0], 198, 318, (244, 204, 152, 170), 0.25)
            darc(d, [8.35, 8.75, 13.7, 13.7], 205, 315, (70, 40, 20, 175), 0.19)
            dline(d, [(4.3, 4.2), (4.35, 7.0), (4.1, 11.8)], (70, 40, 20, 160), 0.18)
            dline(d, [(7.2, 4.0), (7.35, 7.4)], (70, 40, 20, 120), 0.15)
            dline(d, [(4.5, 3.0), (9.0, 2.95)], (255, 228, 188, 150), 0.18)
            dline(d, [(3.5, 11.95), (9.6, 12.1)], (52, 30, 16, 205), 0.24)
            dline(d, [(10.3, 10.25), (12.2, 11.05), (13.15, 12.0)], (255, 228, 182, 190), 0.25)
            for tx in (4.1, 5.9, 7.7, 9.5, 11.3):
                dline(d, [(tx, 12.65), (tx + 0.7, 12.65)], (14, 10, 8, 225), 0.22)
            dglint(d, 5.1, 3.95, 0.46)
            dglint(d, 11.9, 10.45, 0.40)
        sk.paint(ImageChops.lighter(m, sole), detail)
        # sole welt line
        dline(ImageDraw.Draw(sk.im), [(3.3, 12.27), (13.6, 12.27)], (194, 148, 98, 160), 0.17)
        return finish(sk)
    if item_id == "travel_gloves":
        # cuff
        sk.rrect([3.5, 10.2, 11.2, 14.0], 0.85, stops=[(0, lp["hi"]), (0.3, lp["base"]), (1, lp["lo"])], angle=105)
        # thumb
        thumb = [(4.4, 7.3), (2.4, 5.2), (1.3, 6.2), (1.9, 8.0), (3.9, 9.7)]
        sk.poly(thumb, stops=[(0, lp["hi"]), (0.35, lp["base"]), (1, lp["lo"])], angle=80)
        # fingers
        fingers = [(4.05, 2.3, 5.72, 7.4, 0.82), (5.75, 1.35, 7.45, 7.4, 0.84),
                   (7.48, 1.75, 9.15, 7.4, 0.82), (9.18, 2.85, 10.75, 7.5, 0.78)]
        for (x0, y0, x1, y1, rr) in fingers:
            sk.rrect([x0, y0, x1, y1], rr, stops=[(0, lp["hi"]), (0.26, lp["base"]),
                                                  (0.7, mix(lp["base"], lp["lo"], 0.26)), (1, lp["lo"])], angle=100)
        # palm
        palm = [(3.8, 6.1), (10.9, 6.1), (11.4, 8.2), (10.8, 11.2), (4.1, 11.2), (3.4, 8.4)]
        m = sk.poly(palm, stops=[(0, lp["hi"]), (0.28, lp["base"]),
                                 (0.68, mix(lp["base"], lp["lo"], 0.3)), (1, lp["lo"])], angle=112)
        def detail(d):
            for x0, x1 in [(4.05, 5.72), (5.75, 7.45), (7.48, 9.15), (9.18, 10.75)]:
                dline(d, [((x0 + x1) / 2, 2.0 if x0 > 5.7 else 2.8), ((x0 + x1) / 2 + 0.05, 6.4)],
                      C(lp["hi"], 150), 0.16)
                dline(d, [(x1 - 0.22, 3.6), (x1 - 0.22, 6.4)], C(lp["lo"], 155), 0.16)
            # finger seams and creases
            for x0 in (5.73, 7.46, 9.16):
                dline(d, [(x0, 5.4), (x0, 7.5)], (52, 30, 16, 200), 0.20)
            for yy in (4.2, 4.6):
                dline(d, [(4.45, yy), (5.45, yy + 0.1)], (88, 54, 30, 125), 0.13)
                dline(d, [(6.1, yy - 0.4), (7.1, yy - 0.3)], (88, 54, 30, 125), 0.13)
                dline(d, [(7.8, yy - 0.25), (8.8, yy - 0.15)], (88, 54, 30, 125), 0.13)
            # thumb crease
            dline(d, [(4.1, 7.55), (2.1, 6.25)], (255, 224, 178, 165), 0.18)
            dline(d, [(3.9, 8.65), (2.2, 7.55)], (62, 36, 18, 155), 0.17)
            # palm stitching & seams
            for x0, y0, x1, y1 in [(4.25, 6.7, 10.75, 6.7), (4.15, 10.75, 10.95, 10.75),
                                   (3.95, 6.9, 4.1, 10.75), (10.95, 6.9, 10.85, 10.85)]:
                dline(d, [(x0, y0), (x1, y1)], (248, 218, 168, 150), 0.16)
            dline(d, [(4.3, 7.0), (10.7, 7.0)], (70, 40, 20, 140), 0.14)
            for i in range(6):
                xx = 4.6 + i * 0.95
                dline(d, [(xx, 9.9), (xx + 0.35, 10.15)], (246, 214, 164, 150), 0.11)
            darc(d, [5.1, 6.6, 9.6, 10.6], 20, 160, (255, 240, 208, 90), 0.7)
            # cuff band & snap
            drect(d, [3.9 * K, 11.3 * K, 10.9 * K, 12.9 * K], (78, 48, 26, 240), radius=0.30 * K)
            dline(d, [(4.1, 11.62), (10.7, 11.62)], (204, 158, 104, 155), 0.15)
            dline(d, [(4.15, 12.55), (10.65, 12.55)], (40, 22, 12, 190), 0.19)
            dellipse(d, [7.4, 11.65, 8.6, 12.85], (96, 58, 16, 235))
            dellipse(d, [7.62, 11.85, 8.42, 12.62], (238, 194, 96, 245))
            dellipse(d, [7.82, 12.0, 8.2, 12.34], (255, 240, 178, 235))
            dellipse(d, [5.05, 11.9, 5.65, 12.5], (236, 192, 94, 245))
            dglint(d, 5.25, 3.35, 0.38)
            dglint(d, 4.25, 8.0, 0.42)
            # thumb highlight
            dline(d, [(1.8, 6.45), (3.2, 8.1)], (255, 230, 188, 160), 0.19)
        sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 0 else 0), detail)
        return finish(sk)
    if item_id == "travel_belt":
        # looped belt ellipse band
        ring_pts = [(8.0 + math.cos(t * math.pi / 16) * 5.65, 7.6 + math.sin(t * math.pi / 16) * 3.65)
                    for t in range(32)]
        m = sk.stroke(ring_pts, 1.62, lp, angle=100, closed=True)
        def detail(d):
            # edge stitching
            for sgn in (-1, 1):
                pts = [(8.0 + math.cos(t * math.pi / 16) * (5.65 + sgn * 0.58),
                        7.6 + math.sin(t * math.pi / 16) * (3.65 + sgn * 0.40))
                       for t in range(32)]
                for i in range(0, 31):
                    a, b = pts[i], pts[i + 1]
                    if (i // 2) % 2 == 0:
                        dline(d, [a, b], (250, 222, 176, 160), 0.12)
            # holes on right side
            for k in range(4):
                th = -0.25 + k * 0.28
                hx = 8.0 + math.cos(th * 2.0) * 5.65
                hy = 7.6 + math.sin(th * 2.0) * 3.65
                dellipse(d, [hx - 0.22, hy - 0.22, hx + 0.22, hy + 0.22], (42, 24, 12, 235))
                dellipse(d, [hx - 0.15, hy - 0.16, hx + 0.02, hy + 0.0], (154, 110, 68, 180))
            # face sheen on top arc
            darc(d, [2.55, 4.15, 13.45, 11.05], 195, 292, (255, 230, 190, 150), 0.25)
            darc(d, [2.5, 4.1, 13.5, 11.1], 20, 118, (72, 42, 20, 160), 0.25)
            # keeper loop
            dline(d, [(7.1, 11.0), (9.05, 11.35)], (76, 46, 24, 245), 0.42)
            dline(d, [(7.25, 11.08), (8.95, 11.38)], (214, 170, 116, 145), 0.14)
            # brass buckle
            drect(d, [6.75 * K, 10.2 * K, 9.7 * K, 13.35 * K], (236, 192, 94, 250), radius=0.50 * K)
            drect(d, [7.15 * K, 10.62 * K, 9.3 * K, 12.95 * K], (74, 42, 18, 235), radius=0.35 * K)
            dline(d, [(8.22, 10.8), (8.22, 12.95)], (255, 242, 182, 235), 0.24)
            dline(d, [(8.55, 11.25), (8.55, 12.25)], (255, 242, 182, 210), 0.16)
            darc(d, [6.9, 10.35, 9.55, 13.2], 185, 295, (255, 250, 216, 200), 0.24)
            dline(d, [(6.95, 11.0), (6.95, 11.75)], (114, 68, 18, 210), 0.18)
            # side pouch
            drect(d, [10.35 * K, 9.35 * K, 14.15 * K, 12.65 * K], (84, 52, 28, 250), radius=0.55 * K)
            dpoly(d, [(10.35, 9.35), (14.15, 9.35), (13.95, 10.9), (12.2, 11.35), (10.55, 10.9)],
                  C(lp["hi"], 190))
            dline(d, [(10.55, 9.6), (13.95, 9.6)], (255, 234, 192, 165), 0.15)
            dline(d, [(10.65, 10.88), (12.2, 11.28), (13.85, 10.88)], (62, 34, 16, 205), 0.18)
            dellipse(d, [11.9, 10.45, 12.5, 11.05], (234, 190, 94, 245))
            dellipse(d, [12.05, 10.58, 12.33, 10.86], (255, 242, 184, 235))
            for i in range(4):
                dline(d, [(10.9 + i * 0.78, 11.75), (10.98 + i * 0.78, 12.35)], (226, 186, 134, 140), 0.11)
            dglint(d, 4.55, 4.95, 0.42)
            dglint(d, 10.45, 11.95, 0.30)
        sk.paint(m, detail)
        return finish(sk)
    if item_id == "knapsack":
        # carry handle
        sk.stroke(_quad((6.2, 2.9), (8.0, 0.5), (9.8, 2.9), 12), 0.72, LEATHER_DARK_PAL, angle=80)
        # side pockets
        for box in ([1.5, 7.0, 3.9, 11.4], [12.1, 7.0, 14.5, 11.4]):
            sk.rrect(box, 0.72, stops=[(0, lp["base"]), (0.45, mix(lp["base"], lp["lo"], 0.3)), (1, lp["lo"])], angle=110)
        # main body
        body = sk.rrect([3.1, 3.8, 12.9, 13.45], 1.45, stops=[(0, lp["hi"]), (0.26, lp["base"]),
                         (0.66, mix(lp["base"], lp["lo"], 0.3)), (1, lp["lo"])], angle=112)
        # top flap
        flap = sk.rrect([2.75, 2.65, 13.25, 7.95], 1.05, stops=[(0, lighten(lp["hi"], 0.08)), (0.26, lp["hi"]),
                        (0.6, lp["base"]), (1, mix(lp["base"], lp["lo"], 0.42))], angle=108)
        def detail(d):
            # side pockets details
            for bx0, bx1 in ((1.5, 3.9), (12.1, 14.5)):
                drect(d, [bx0 * K, 8.35 * K, bx1 * K, 9.85 * K], (82, 50, 26, 240), radius=0.28 * K)
                dline(d, [((bx0 + bx1) / 2 - 0.55, 8.7), ((bx0 + bx1) / 2, 9.25), ((bx0 + bx1) / 2 + 0.55, 8.7)],
                      (244, 212, 162, 170), 0.18)
                dline(d, [(bx0 + 0.3, 10.2), (bx0 + 0.3, 11.0)], (58, 32, 16, 165), 0.16)
                dline(d, [(bx1 - 0.32, 10.2), (bx1 - 0.32, 11.0)], (58, 32, 16, 165), 0.16)
            # main body seams and stitching
            for x0 in (4.2, 11.8):
                for yy in range(8, 13):
                    dline(d, [(x0, yy * 1.0 - 0.1), (x0, yy * 1.0 + 0.36)], (244, 214, 168, 155), 0.11)
            dline(d, [(3.6, 12.85), (12.4, 12.85)], (62, 36, 18, 190), 0.24)
            dline(d, [(3.55, 8.8), (3.7, 12.6)], (238, 204, 156, 125), 0.21)
            darc(d, [3.35, 3.55, 12.65, 13.15], 175, 270, (255, 238, 206, 85), 0.75)
            # flap highlight, seam, stitching
            dline(d, [(3.25, 4.55), (4.45, 3.3), (7.4, 2.92)], (255, 248, 232, 200), 0.27)
            dline(d, [(3.15, 7.85), (4.1, 7.85)], (66, 38, 20, 180), 0.24)
            darc(d, [2.75, 1.85, 13.25, 13.85], 26, 154, (255, 238, 206, 130), 0.22)
            for i in range(10):
                xx = 3.55 + i * 0.86
                dline(d, [(xx, 6.95), (xx + 0.36, 7.25)], (250, 224, 184, 165), 0.12)
            # centre strap + brass buckle
            drect(d, [7.15 * K, 3.1 * K, 8.85 * K, 11.15 * K], (76, 46, 24, 240), radius=0.20 * K)
            dline(d, [(7.45, 3.4), (7.45, 10.9)], (208, 166, 114, 140), 0.15)
            for yy in (5.6, 6.1, 9.3):
                dellipse(d, [7.7, yy, 8.3, yy + 0.55], (42, 24, 12, 230))
            drect(d, [6.6 * K, 7.45 * K, 9.4 * K, 10.1 * K], (236, 192, 94, 250), radius=0.38 * K)
            drect(d, [7.0 * K, 7.82 * K, 9.0 * K, 9.72 * K], (74, 42, 18, 232), radius=0.26 * K)
            dline(d, [(8.0, 7.95), (8.0, 9.65)], (255, 242, 182, 235), 0.20)
            darc(d, [6.75, 7.6, 9.25, 9.95], 190, 300, (255, 250, 220, 200), 0.22)
            # rivets on flap corners
            for rx, ry in [(3.9, 3.9), (12.1, 3.9)]:
                dellipse(d, [rx - 0.32, ry - 0.32, rx + 0.32, ry + 0.32], (94, 58, 26, 230))
                dellipse(d, [rx - 0.18, ry - 0.20, rx + 0.13, ry + 0.08], (246, 216, 162, 235))
            dglint(d, 5.9, 3.2, 0.42)
            dglint(d, 12.1, 4.6, 0.30)
        sk.paint(ImageChops.lighter(body, flap), detail)
        return finish(sk)
    if item_id == "travel_wings":
        # spread wings, mirrored around x=8; drawn back layer first
        wing_pal = {"base": (234, 214, 178), "hi": (255, 250, 238), "lo": (148, 118, 86)}
        feather_layers = [
            ([(7.5, 7.7), (5.6, 4.5), (2.8, 2.2), (1.0, 3.0), (1.8, 4.4),
              (0.9, 5.6), (2.5, 6.6), (1.7, 8.0), (3.5, 8.8), (3.0, 10.2),
              (5.0, 10.4), (4.7, 12.0), (6.8, 11.2), (7.4, 10.2)], 0),
            ([(7.0, 8.6), (4.8, 6.2), (2.4, 4.6), (1.7, 5.7), (2.8, 7.0),
              (2.2, 8.4), (4.0, 9.2), (3.8, 10.8), (5.4, 11.2), (5.2, 12.8),
              (7.0, 11.6)], 0.10),
        ]
        for pts, shade in feather_layers:
            for mirror in (False, True):
                wp = [(16 - x, y) if mirror else (x, y) for x, y in pts]
                m = sk.poly(wp, stops=[(0, lighten(wing_pal["hi"], shade)),
                                       (0.3, wing_pal["base"]),
                                       (0.68, mix(wing_pal["base"], wing_pal["lo"], 0.25)),
                                       (1, wing_pal["lo"])], angle=65 if not mirror else 115)
                def detail(d, mirror=mirror):
                    # leading edge rod + feather shafts
                    rod = [(7.3, 7.3), (5.4, 4.4), (2.6, 2.2)] if not mirror else [(8.7, 7.3), (10.6, 4.4), (13.4, 2.2)]
                    dline(d, rod, (98, 66, 38, 235), 0.42)
                    dline(d, [(x, y - 0.14) for x, y in rod], (214, 172, 112, 180), 0.14)
                    for fr in ([((6.6, 7.6), (2.2, 4.0)), ((5.9, 8.2), (1.6, 5.6)),
                                ((5.1, 8.8), (2.2, 7.5)), ((4.6, 9.4), (2.4, 9.4)),
                                ((4.2, 10.0), (3.3, 10.8))] if not mirror else
                               [((9.4, 7.6), (13.8, 4.0)), ((10.1, 8.2), (14.4, 5.6)),
                                ((10.9, 8.8), (13.8, 7.5)), ((11.4, 9.4), (13.6, 9.4)),
                                ((11.8, 10.0), (12.7, 10.8))]):
                        dline(d, fr, C(wing_pal["lo"], 145), 0.16)
                        mid = ((fr[0][0] + fr[1][0]) / 2, (fr[0][1] + fr[1][1]) / 2)
                        dline(d, [fr[0], fr[1]], (255, 252, 240, 115), 0.10)
                    # feather tip highlight
                    dglint(d, (2.0 if not mirror else 14.0), 3.2, 0.38)
                    dline(d, ([(7.0, 7.9), (4.4, 4.7), (2.2, 2.8)] if not mirror else
                              [(9.0, 7.9), (11.6, 4.7), (13.8, 2.8)]),
                          (255, 250, 238, 190), 0.22)
                sk.paint(m, detail)
        # centre harness / backpack strap with brass clasp
        harness = sk.rrect([6.1, 6.5, 9.9, 12.2], 0.95, stops=[(0, LEATHER_PAL["hi"]),
                          (0.3, LEATHER_PAL["base"]), (1, LEATHER_PAL["lo"])], angle=110)
        def hdetail(d):
            dline(d, [(6.8, 7.0), (6.8, 11.6)], (248, 218, 170, 145), 0.16)
            dline(d, [(9.2, 7.0), (9.2, 11.6)], (58, 34, 18, 170), 0.18)
            dline(d, [(6.3, 7.9), (7.9, 6.7)], (76, 46, 24, 235), 0.45)
            dline(d, [(8.1, 6.7), (9.7, 7.9)], (76, 46, 24, 235), 0.45)
            drect(d, [7.05 * K, 8.5 * K, 8.95 * K, 10.25 * K], (232, 188, 90, 250), radius=0.32 * K)
            drect(d, [7.35 * K, 8.82 * K, 8.65 * K, 9.93 * K], (76, 44, 18, 232), radius=0.22 * K)
            dline(d, [(8.0, 8.95), (8.0, 9.85)], (252, 222, 138, 235), 0.18)
            dglint(d, 7.0, 7.9, 0.36)
        sk.paint(harness, hdetail)
        return finish(sk)
    return sk_for_band


HEART_CANISTER_COLORS = {
    "red_heart_canister": {"base": (212, 48, 44), "hi": (255, 132, 104), "lo": (110, 16, 20)},
    "yellow_heart_canister": {"base": (238, 192, 48), "hi": (255, 238, 142), "lo": (142, 96, 16)},
    "green_heart_canister": {"base": (66, 188, 76), "hi": (170, 240, 144), "lo": (26, 90, 36)},
}


def render_heart_canister(item_id, seed=0):
    sk = Sketch()
    rnd = random.Random(seed + 83)
    glass = {"base": (170, 212, 226), "hi": (246, 253, 255), "lo": (88, 132, 156)}
    # cork / cap
    sk.rrect([5.2, 0.95, 10.8, 2.45], 0.42, stops=[(0, (255, 244, 198)), (0.4, (220, 172, 68)), (1, (112, 68, 16))], angle=100)
    # neck
    sk.rrect([5.8, 1.9, 10.2, 4.6], 0.35, stops=[(0, glass["hi"]), (0.35, glass["base"]), (1, glass["lo"])], angle=95)
    # body
    body = sk.rrect([3.0, 3.3, 13.0, 14.0], 3.0, stops=[(0, glass["hi"]), (0.26, glass["base"]),
                    (0.62, mix(glass["base"], glass["lo"], 0.32)), (1, glass["lo"])], angle=118)
    # inner chamber
    chamber = sk.rrect([4.25, 4.55, 11.75, 12.85], 2.15, stops=[(0, (92, 136, 156)), (0.4, (150, 194, 208)),
                       (0.75, (186, 224, 234)), (1, (120, 164, 184))], angle=118)
    liquid_pal = HEART_CANISTER_COLORS.get(item_id)
    if liquid_pal is not None:
        # liquid filling lower two-thirds of chamber
        liq_mask = _make_rrect_mask([4.45, 6.35, 11.55, 12.65], 1.95)
        top_ell = _make_ellipse_mask([4.45, 5.55, 11.55, 7.15])
        liq_mask = ImageChops.lighter(liq_mask, top_ell)
        sk._add(liq_mask, stops=[(0, liquid_pal["hi"]), (0.22, lighten(liquid_pal["base"], 0.12)),
                                 (0.55, liquid_pal["base"]), (0.85, liquid_pal["lo"]), (1, darken(liquid_pal["lo"], 0.2))], angle=118)
    def detail(d):
        # neck ring & cap rivets
        dline(d, [(5.3, 2.25), (10.7, 2.25)], (255, 248, 212, 200), 0.22)
        dline(d, [(5.55, 1.25), (9.4, 1.25)], (255, 252, 232, 175), 0.16)
        for rx in (6.1, 8.0, 9.9):
            dellipse(d, [rx - 0.22, 1.58, rx + 0.22, 2.02], (106, 64, 16, 215))
            dellipse(d, [rx - 0.12, 1.66, rx + 0.08, 1.86], (255, 236, 176, 220))
        # glass rim ring at neck/body shoulder
        darc(d, [3.25, 2.5, 12.75, 9.5], 25, 155, (255, 255, 255, 150), 0.26)
        if liquid_pal is not None:
            # meniscus highlight
            darc(d, [4.55, 5.65, 11.45, 7.25], 0, 180, C(liquid_pal["hi"], 215), 0.32)
            dline(d, [(5.1, 6.55), (10.9, 6.55)], (255, 255, 255, 115), 0.16)
            # bubbles
            for _ in range(10):
                bx = rnd.uniform(5.2, 10.8)
                by = rnd.uniform(7.3, 12.0)
                br = rnd.uniform(0.13, 0.32)
                dellipse(d, [bx - br, by - br, bx + br, by + br], C(liquid_pal["hi"], 90))
                darc(d, [bx - br, by - br, bx + br, by + br], 190, 300, (255, 255, 255, 175), 0.11)
            # glowing heart emblem
            hp = heart_pts(8.0, 9.15, 1.55)
            dpoly(d, [(x + 0.12, y + 0.16) for x, y in hp], (48, 12, 16, 130))
            dpoly(d, hp, (255, 244, 236, 225))
            dpoly(d, heart_pts(7.85, 8.95, 0.95), C(liquid_pal["hi"], 220))
            dglint(d, 7.15, 8.35, 0.42, (255, 255, 255, 235))
        else:
            # empty canister: faint dotted heart + inner glass sparkle
            for i in range(0, 40, 3):
                pass
            hp = heart_pts(8.0, 9.15, 1.5)
            for i in range(0, len(hp), 2):
                a = hp[i]; b = hp[(i + 1) % len(hp)]
                dline(d, [a, b], (118, 158, 178, 145), 0.16)
            dpoly(d, [(7.3, 8.2), (8.0, 7.0), (8.65, 7.55), (7.95, 8.9)], (236, 250, 255, 95))
            dglint(d, 6.1, 6.3, 0.42, (246, 255, 255, 220))
            dglint(d, 10.0, 10.1, 0.30, (246, 255, 255, 180))
        # glass reflections over everything
        darc(d, [3.35, 3.65, 12.65, 13.65], 190, 262, (255, 255, 255, 215), 0.42)
        darc(d, [3.6, 3.9, 12.4, 13.4], 200, 240, (255, 255, 255, 110), 0.30)
        dpoly(d, [(4.25, 5.2), (5.05, 4.55), (4.6, 7.1), (4.05, 7.6)], (255, 255, 255, 125))
        dline(d, [(11.55, 5.2), (11.75, 7.3), (11.55, 11.3)], (226, 248, 255, 155), 0.26)
        dline(d, [(4.3, 11.3), (5.6, 12.9), (9.9, 13.0)], (62, 102, 124, 180), 0.26)
        darc(d, [3.2, 3.45, 12.8, 13.8], 22, 148, (255, 255, 255, 115), 0.24)
        dglint(d, 4.85, 4.4, 0.52)
        dglint(d, 11.25, 10.5, 0.30)
    sk.paint(sk.im.getchannel("A").point(lambda a: 255 if a > 0 else 0), detail)
    return finish(sk)


# ---------------------------------------------------------------------------
# Master dispatcher
# ---------------------------------------------------------------------------

CAST_KIND_MAP.update({"binding_cast": "binding", "sword_blade_cast": "sword_blade"})

FIXED_PALS = {
    "raw_cobalt": {"base": (62, 128, 196), "hi": (154, 214, 250), "lo": (24, 62, 118)},
    "raw_aluminum": {"base": (184, 196, 208), "hi": (246, 250, 255), "lo": (90, 104, 120)},
    "grout": {"base": (178, 160, 132), "hi": (234, 222, 198), "lo": (96, 80, 60)},
    "slag": {"base": (72, 60, 56), "hi": (132, 108, 92), "lo": (32, 26, 26)},
    "necrotic_bone": {"base": (198, 186, 202), "hi": (244, 238, 246), "lo": (108, 92, 120)},
    "seared_brick": {"base": (128, 78, 62), "hi": (188, 124, 102), "lo": (62, 34, 28)},
    "blue_slime_gel": {"base": (58, 124, 214), "hi": (158, 208, 255), "lo": (24, 62, 132)},
    "coagulated_blood": {"base": (128, 26, 36), "hi": (212, 74, 78), "lo": (58, 10, 16)},
    "glue_ball": {"base": (190, 142, 72), "hi": (248, 218, 146), "lo": (96, 62, 26)},
    "moss_ball": {"base": (78, 112, 42), "hi": (158, 190, 86), "lo": (34, 54, 18)},
    "sky_slime_ball": {"base": (88, 170, 214), "hi": (190, 236, 252), "lo": (36, 88, 132)},
    "earth_slime_ball": {"base": (94, 146, 54), "hi": (176, 214, 106), "lo": (40, 74, 22)},
    "slime_crystal": {"base": (98, 174, 104), "hi": (196, 238, 188), "lo": (40, 86, 46)},
    "blue_slime_crystal": {"base": (58, 118, 220), "hi": (170, 212, 255), "lo": (22, 54, 130)},
    "lava_crystal": {"base": (232, 108, 32), "hi": (255, 214, 118), "lo": (118, 38, 14)},
    "silky_jewel": {"base": (92, 168, 222), "hi": (224, 248, 255), "lo": (32, 76, 124)},
}

BOOK_IDS = {"tinker_manual", "materials_and_you", "materials_and_you_2",
            "smeltery_secrets", "tinkers_diary", "tinkers_weaponry"}
WOOD_ARMOR_IDS = {"wood_helmet", "wood_chestplate", "wood_leggings", "wood_boots"}
TRAVEL_IDS = {"travel_goggles", "travel_vest", "travel_wings", "travel_boots",
              "travel_gloves", "travel_belt"}
CANISTER_IDS = {"heart_canister_empty", "red_heart_canister",
                "yellow_heart_canister", "green_heart_canister"}


def canon_pattern_kind(name):
    if name in PART_KINDS:
        return PART_KINDS[name]
    return {
        "bow_limb": "bow_limb", "crossbow_limb": "crossbow_limb",
        "crossbow_body": "crossbow_body", "shuriken": "shuriken",
        "shuriken_part": "shuriken", "large_plate": "plate",
        "tool_rod": "rod", "fletching": "fletching", "gear": "gear",
    }.get(name, name)


def render_item(item_id, src=None, seed=0):
    """Render one 64x64 item icon. `src` is the original 16x16 sprite (or None)."""
    h = 0
    for i, ch in enumerate(item_id):
        h = (h * 131 + (i + 1) * ord(ch)) % 1000003
    seed = (h + seed * 17) % 99731
    pal = source_palette(src) if src is not None else {
        "base": (150, 150, 150), "hi": (220, 220, 220), "lo": (70, 70, 70)}

    # base (non material-prefixed) tools
    if item_id in BASE_TOOL_KIND:
        if item_id == "potion_launcher":
            return render_potion_launcher(seed)
        return render_base_tool(item_id)
    mat, tkind = split_material_tool(item_id)
    if mat is not None:
        return render_tool(tkind, MATERIAL_PALS[mat], seed=seed)

    # patterns, casts and parts
    if item_id == "blank_pattern":
        return pattern_tex("blank", seed, blank=True)
    if item_id.startswith("pattern_"):
        return pattern_tex(canon_pattern_kind(item_id[len("pattern_"):]), seed)
    if item_id in CAST_KIND_MAP:
        return cast_tex(CAST_KIND_MAP[item_id], seed)
    if item_id.endswith("_cast"):
        return cast_tex(item_id[:-5], seed)

    # books & paper
    if item_id in BOOK_IDS:
        return render_book(item_id, seed)
    if item_id == "paper_stack":
        return render_paper_stack(seed)
    if item_id == "silky_cloth":
        return render_cloth(seed)

    # armour & traveller gear
    if item_id in WOOD_ARMOR_IDS:
        return render_wood_armor(item_id, seed)
    if item_id == "golden_head":
        return render_golden_head(seed)
    if item_id in TRAVEL_IDS or item_id == "knapsack":
        return render_travel_gear(item_id, seed)
    if item_id in CANISTER_IDS:
        return render_heart_canister(item_id, seed)

    # food & oreberries
    if item_id.startswith("jerky_"):
        return render_jerky(item_id, pal, seed)
    if item_id == "bacon":
        return render_bacon(pal, seed)
    if item_id.endswith("_oreberry"):
        return render_oreberry(item_id, seed)
    if item_id.startswith("fletching_"):
        return render_fletching(item_id, pal, seed)

    # specialised items
    if item_id == "diamond_apple":
        return render_diamond_apple(seed)
    if item_id == "creative_modifier":
        return render_creative_modifier(seed)
    if item_id == "silky_jewel":
        return render_gem(FIXED_PALS[item_id], seed)
    if item_id in ("slime_crystal", "lava_crystal"):
        return render_gem(FIXED_PALS[item_id], seed, tall=True)
    if item_id == "blue_slime_crystal":
        return render_gem(FIXED_PALS[item_id], seed, tall=True)
    if item_id in ("raw_cobalt", "raw_aluminum"):
        return render_chunk(FIXED_PALS[item_id], seed, style="ore")
    if item_id == "grout":
        return render_chunk(FIXED_PALS[item_id], seed, style="grout")
    if item_id == "slag":
        return render_chunk(FIXED_PALS[item_id], seed, style="slag")
    if item_id == "necrotic_bone":
        return render_chunk(FIXED_PALS[item_id], seed, style="bone")
    if item_id in ("blue_slime_gel", "coagulated_blood", "glue_ball", "moss_ball",
                   "sky_slime_ball", "earth_slime_ball"):
        return render_blob(FIXED_PALS[item_id], seed, glossy=True)
    if item_id == "seared_brick":
        return render_brick(FIXED_PALS[item_id], seed)

    # ammunition & thrown weapons
    if item_id == "arrow_ammo":
        return render_arrow_ammo(glass=False, seed=seed)
    if item_id == "glass_arrows":
        return render_arrow_ammo(glass=True, seed=seed)
    if item_id == "bolt_ammo":
        return render_bolt_ammo(seed)
    if item_id == "shuriken":
        return render_shuriken(seed)
    if item_id == "throwing_knife":
        return render_throwing_knife(seed)
    if item_id == "javelin":
        return render_javelin(seed)
    if item_id == "boneana":
        return render_boneana(seed)

    # bowstrings
    if item_id == "bowstring":
        return render_string({"base": (232, 222, 198), "hi": (255, 252, 238),
                              "lo": (154, 138, 112)}, seed, kind="coil")
    if item_id == "enchanted_bowstring":
        return render_string({"base": (126, 86, 208), "hi": (224, 198, 255),
                              "lo": (54, 28, 108)}, seed, kind="coil")
    if item_id == "fiery_bowstring":
        return render_string({"base": (226, 106, 42), "hi": (255, 204, 116),
                              "lo": (112, 36, 14)}, seed, kind="coil")

    # tool parts
    if item_id in PART_KINDS or item_id in ("tough_rod", "tool_rod"):
        return render_part(item_id, pal, seed, src=pal)

    # material shapes by suffix
    if item_id.endswith("_ingot"):
        return render_ingot(pal, seed)
    if item_id.endswith("_nugget"):
        return render_nugget(pal, seed)
    if item_id.endswith("_dust"):
        return render_dust(pal, seed)

    # last resort: treat as a gem-like token
    return render_gem(pal, seed)
