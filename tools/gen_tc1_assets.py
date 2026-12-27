#!/usr/bin/env python3
"""Add the full Tinkers' Construct 1 (1.7.10) content catalogue on top of gen_assets.py.

Run from the project root: python3 tools/gen_tc1_assets.py
"""
from __future__ import annotations

import importlib.util
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
BASE_PATH = Path(__file__).resolve().parent / "gen_assets.py"
spec = importlib.util.spec_from_file_location("gen_base", BASE_PATH)
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

# Keep the original tables, then append all TC1 entries.
base.BLOCKS = list(base.BLOCKS)
base.ITEMS = list(base.ITEMS)
base.TOOLS = list(base.TOOLS)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def hx(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def mix(c1, c2, t):
    a, b = hx(c1), hx(c2)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (a[3],)


def image(fill=(0, 0, 0, 0)):
    return Image.new("RGBA", (16, 16), fill)


def shade(c, d):
    return tuple(max(0, min(255, c[i] + d)) for i in range(3)) + (c[3],)


def _clamp8(v):
    return max(0, min(255, int(round(v))))


def enhance_item_sprite(im):
    """Upscale a 16x16 item sprite to 32x32 pixel art with a dark contour,
    top-left bevel light and bottom-right bevel shadow for inventory clarity."""
    src = im.convert("RGBA")
    S = 2
    w, h = src.size
    W, H = w * S, h * S
    up = src.resize((W, H), Image.Resampling.NEAREST)
    sp = up.load()
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    op = out.load()
    # Per-texel micro bevel + gentle diagonal sheen, still crisp pixel art.
    for y in range(H):
        for x in range(W):
            r, g, b, a = sp[x, y]
            if not a:
                continue
            tx, ty = x % S, y % S
            d = 8 if (tx == 0 and ty == 0) else (-8 if (tx == 1 and ty == 1) else 0)
            sheen = (1.0 - (x / W) * 0.6 - (y / H) * 0.6 - 0.4) * 6.0
            op[x, y] = (_clamp8(r + d + sheen), _clamp8(g + d + sheen),
                        _clamp8(b + d + sheen), a)
    solid = [[sp[x, y][3] > 32 for y in range(H)] for x in range(W)]
    # 1px outer contour tinted from the adjacent sprite colour.
    for y in range(H):
        for x in range(W):
            if solid[x][y]:
                continue
            near = []
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < W and 0 <= ny < H and solid[nx][ny]:
                    near.append(sp[nx, ny])
            if near:
                rr = sum(c[0] for c in near) / len(near)
                gg = sum(c[1] for c in near) / len(near)
                bb = sum(c[2] for c in near) / len(near)
                k = 0.42
                op[x, y] = (_clamp8(rr * k + 14 * (1 - k)),
                            _clamp8(gg * k + 10 * (1 - k)),
                            _clamp8(bb * k + 8 * (1 - k)), 242)
    # Inner bevel: lit top/left rim, shaded bottom/right rim.
    for y in range(H):
        for x in range(W):
            if not solid[x][y]:
                continue
            r, g, b, a = op[x, y]
            def on(nx, ny):
                return 0 <= nx < W and 0 <= ny < H and solid[nx][ny]
            if (not on(x - 1, y)) or (not on(x, y - 1)):
                r, g, b = r + 16, g + 16, b + 16
            elif (not on(x + 1, y)) or (not on(x, y + 1)):
                r, g, b = r - 18, g - 18, b - 18
            op[x, y] = (_clamp8(r), _clamp8(g), _clamp8(b), a)
    return out


def enhance_item_textures():
    """Re-draw every 16x16 item sprite as a hand-shaded 64x64 icon."""
    import sys
    tools_dir = str(Path(__file__).resolve().parent)
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import item_art
    item_dir = ROOT / "assets" / base.NS / "textures" / "item"
    count = 0
    for path in sorted(item_dir.glob("*.png")):
        with Image.open(path) as im:
            src = im.convert("RGBA")
        if src.size != (16, 16):
            continue
        out = item_art.render_item(path.stem, src)
        if out.size != (64, 64):
            raise RuntimeError(f"unexpected art size for {path.name}: {out.size}")
        out.save(path, optimize=True)
        count += 1
    print(f"High-resolution item art: {count} sprites at 64x64")
    return count

def block_tex(base_c, hi_c, lo_c, style, seed):
    rnd = random.Random(seed)
    b, hi, lo = hx(base_c), hx(hi_c), hx(lo_c)
    im = Image.new("RGBA", (16, 16), b)
    px = im.load()
    d = ImageDraw.Draw(im)
    if style == "bricks":
        d.rectangle([0, 0, 15, 15], fill=lo)
        for row in range(4):
            yy = row * 4
            off = 0 if row % 2 == 0 else 4
            for bx in range(-8, 20, 8):
                d.rectangle([bx + off + 1, yy + 1, bx + off + 6, yy + 3], fill=b)
                d.line([(bx + off + 1, yy + 1), (bx + off + 5, yy + 1)], fill=hi)
        for y in range(16):
            for x in range(16):
                if rnd.random() < 0.12:
                    px[x, y] = shade(px[x, y], rnd.randint(-10, 10))
    elif style == "metal":
        d.rectangle([0, 0, 15, 15], fill=lo)
        d.rectangle([1, 1, 14, 14], fill=b)
        d.line([(1, 1), (14, 1)], fill=hi)
        d.line([(1, 1), (1, 14)], fill=hi)
        d.line([(2, 14), (14, 14)], fill=shade(b, -25))
        for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
            d.point((x, y), fill=hi)
        d.line([(4, 5), (10, 11)], fill=shade(b, 25))
        for y in range(16):
            for x in range(16):
                if rnd.random() < 0.08:
                    px[x, y] = shade(px[x, y], rnd.randint(-14, 14))
    elif style == "glass":
        d.rectangle([0, 0, 15, 15], fill=(*b[:3], 185))
        d.rectangle([0, 0, 15, 15], outline=lo)
        d.line([(2, 3), (6, 2)], fill=hi)
        d.line([(2, 4), (3, 4)], fill=hi)
        d.line([(10, 12), (13, 11)], fill=hi)
        px[5, 5] = (255, 255, 255, 235)
    elif style == "leaves":
        d.rectangle([0, 0, 15, 15], fill=lo)
        for _ in range(55):
            x, y = rnd.randrange(16), rnd.randrange(16)
            d.point((x, y), fill=rnd.choice([b, hi, shade(b, -12)]))
        for _ in range(8):
            x, y = rnd.randrange(15), rnd.randrange(15)
            d.line([(x, y), (x + 1, y + 1)], fill=hi)
    elif style == "planks":
        d.rectangle([0, 0, 15, 15], fill=b)
        for row in range(4):
            yy = row * 4
            d.line([(0, yy), (15, yy)], fill=lo)
            d.line([(0, yy + 1), (15, yy + 1)], fill=shade(b, 22))
            d.line([((row * 5) % 12 + 2, yy + 2), ((row * 5) % 12 + 2, yy + 4)], fill=lo)
        for y in range(16):
            for x in range(16):
                if rnd.random() < 0.12:
                    px[x, y] = shade(px[x, y], rnd.randint(-12, 12))
    elif style == "slime":
        d.rectangle([0, 0, 15, 15], fill=(*shade(b, -20)[:3], 235))
        d.ellipse([1, 1, 14, 14], fill=(*b[:3], 245), outline=lo)
        d.arc([3, 3, 12, 12], 200, 300, fill=hi, width=2)
        d.ellipse([4, 4, 6, 6], fill=(255, 255, 255, 240))
        px[10, 11] = shade(b, 30)
    elif style == "ore":
        d.rectangle([0, 0, 15, 15], fill=hx("#6d6b68"))
        for y in range(16):
            for x in range(16):
                px[x, y] = shade(px[x, y], rnd.randint(-18, 18))
        for _ in range(7):
            x, y = rnd.randrange(1, 14), rnd.randrange(1, 14)
            d.rectangle([x, y, x + 1, y + 1], fill=b)
            px[x, y] = hi
        d.line([(1, 2), (14, 2)], fill=hx("#878481"))
    elif style == "berry":
        d.rectangle([0, 0, 15, 15], fill=hx("#2b3a24"))
        for _ in range(40):
            x, y = rnd.randrange(16), rnd.randrange(16)
            d.point((x, y), fill=rnd.choice([hx("#3c5231"), hx("#5d7844"), hx("#1f2c1b")]))
        for _ in range(6):
            x, y = rnd.randrange(2, 13), rnd.randrange(2, 13)
            d.ellipse([x, y, x + 2, y + 2], fill=b, outline=lo)
            d.point((x + 1, y), fill=hi)
    elif style == "wool":
        d.rectangle([0, 0, 15, 15], fill=b)
        for y in range(16):
            for x in range(16):
                if (x + y * 2) % 4 == 0:
                    px[x, y] = shade(b, 14)
                elif (x * 2 + y) % 7 == 0:
                    px[x, y] = shade(b, -12)
        d.rectangle([0, 0, 15, 15], outline=lo)
    elif style == "soil":
        d.rectangle([0, 0, 15, 15], fill=b)
        for y in range(16):
            for x in range(16):
                if rnd.random() < 0.45:
                    px[x, y] = shade(px[x, y], rnd.randint(-20, 18))
        d.line([(0, 2), (15, 2)], fill=hi)
        d.line([(0, 3), (15, 3)], fill=shade(b, -15))
    elif style == "channel":
        d.rectangle([0, 0, 15, 15], fill=lo)
        d.rectangle([2, 2, 13, 13], fill=b)
        for y in (4, 8, 12):
            d.line([(2, y), (13, y)], fill=hi)
        d.line([(4, 2), (2, 13)], fill=shade(b, 25))
    else:  # stone / generic speckled
        d.rectangle([1, 1, 14, 14], fill=b)
        for y in range(16):
            for x in range(16):
                if rnd.random() < 0.32:
                    px[x, y] = shade(px[x, y], rnd.randint(-22, 20))
        d.line([(1, 1), (14, 1)], fill=hi)
        d.line([(1, 15), (14, 15)], fill=lo)
        d.line([(15, 1), (15, 15)], fill=lo)
    return im


def pattern_tex(kind="blank", seed=1):
    im = image()
    d = ImageDraw.Draw(im)
    b, hi, lo = hx("#d8c59a"), hx("#f4e8c8"), hx("#947c4f")
    d.rectangle([3, 2, 12, 13], fill=b, outline=lo)
    d.line([(5, 4), (10, 4)], fill=hi)
    if kind != "blank":
        # small tool silhouette on the paper
        col = hx("#51402d")
        if kind in ("pickaxe", "hammer", "excavator", "shovel"):
            d.line([(6, 10), (10, 6)], fill=col)
            d.arc([5, 4, 12, 10], 190, 330, fill=col, width=2)
        elif kind in ("sword", "knife", "cleaver", "scythe"):
            d.line([(5, 11), (11, 5)], fill=col, width=2)
            d.line([(5, 9), (7, 11)], fill=col)
        else:
            d.rectangle([6, 5, 10, 9], outline=col)
            d.point((8, 7), fill=col)
    rnd = random.Random(seed)
    px = im.load()
    for _ in range(12):
        x, y = rnd.randrange(4, 12), rnd.randrange(3, 12)
        if px[x, y][3]:
            px[x, y] = shade(px[x, y], rnd.randint(-10, 8))
    return im


def cast_tex(seed=1, inner="rod"):
    im = image()
    d = ImageDraw.Draw(im)
    g, hi, lo = hx("#c69a45"), hx("#ffe28f"), hx("#7b5825")
    d.rectangle([2, 2, 13, 13], fill=g, outline=lo)
    d.line([(3, 3), (12, 3)], fill=hi)
    d.line([(3, 3), (3, 12)], fill=hi)
    d.rectangle([5, 5, 10, 10], fill=hx("#5a4426"), outline=lo)
    if inner == "ingot":
        d.polygon([(6, 9), (10, 9), (11, 7), (7, 7)], fill=lo)
    elif inner == "gem":
        d.polygon([(7, 6), (10, 8), (7, 10), (5, 8)], fill=lo)
    elif inner == "nugget":
        d.ellipse([7, 7, 9, 9], fill=lo)
    else:
        d.line([(6, 10), (10, 6)], fill=lo, width=2)
    rnd = random.Random(seed)
    px = im.load()
    for _ in range(8):
        x, y = rnd.randrange(3, 12), rnd.randrange(3, 12)
        px[x, y] = shade(px[x, y], rnd.randint(-12, 12))
    return im


def part_tex(kind, pal=("#2c74d0", "#a8dcff", "#123663"), seed=1):
    colors = pal
    hi_lo = (pal[0], pal[1], pal[2])
    if kind == "pickaxe":
        return base.pick_head(hi_lo)
    if kind == "shovel":
        return base.shovel_head(hi_lo)
    if kind == "axe":
        return base.axe_head(hi_lo)
    if kind == "sword":
        return base.sword_blade(hi_lo)
    if kind == "hammer":
        return base.hammer_head(hi_lo)
    if kind == "plate":
        return base.large_plate(hi_lo)
    if kind == "guard":
        return base.wide_guard(hi_lo)
    if kind == "rod":
        return base.stick_item(base=pal[0], hi=pal[1], lo=pal[2], thick=True)
    if kind == "binding":
        return base.string_item()
    im = image()
    d = ImageDraw.Draw(im)
    b, hi, lo = hx(pal[0]), hx(pal[1]), hx(pal[2])
    if kind == "shard":
        d.polygon([(5, 11), (8, 3), (11, 9), (8, 13)], fill=b, outline=lo)
        d.line([(8, 4), (9, 8)], fill=hi)
    elif kind == "guard_medium":
        d.polygon([(4, 8), (11, 5), (12, 9), (5, 11)], fill=b, outline=lo)
        d.line([(5, 8), (11, 6)], fill=hi)
    elif kind == "crossbar":
        d.line([(3, 11), (12, 4)], fill=lo, width=3)
        d.line([(3, 10), (12, 3)], fill=b, width=2)
        d.line([(4, 9), (10, 5)], fill=hi)
    elif kind == "knife":
        d.polygon([(10, 2), (14, 3), (7, 10), (5, 8)], fill=b, outline=lo)
        d.line([(10, 3), (6, 8)], fill=hi)
        d.line([(4, 9), (6, 11)], fill=lo, width=2)
    elif kind == "chisel":
        d.line([(4, 12), (10, 5)], fill=lo, width=3)
        d.line([(4, 11), (10, 4)], fill=b, width=1)
        d.polygon([(10, 2), (13, 3), (12, 6), (9, 6)], fill=b, outline=lo)
    elif kind == "scythe":
        d.arc([2, 1, 14, 11], 195, 330, fill=lo, width=4)
        d.arc([3, 2, 13, 10], 200, 325, fill=b, width=2)
        d.arc([5, 3, 12, 8], 210, 300, fill=hi, width=1)
    elif kind == "frypan":
        d.ellipse([3, 3, 11, 11], fill=b, outline=lo)
        d.ellipse([5, 5, 9, 9], fill=shade(b, -20))
        d.line([(10, 10), (14, 14)], fill=lo, width=2)
        d.arc([4, 4, 10, 10], 200, 280, fill=hi)
    elif kind == "sign":
        d.rectangle([3, 3, 12, 10], fill=b, outline=lo)
        d.line([(4, 4), (11, 4)], fill=hi)
        d.line([(5, 6), (10, 6)], fill=shade(b, -25))
        d.line([(8, 10), (8, 14)], fill=lo, width=2)
    elif kind == "tough_binding":
        d.rectangle([4, 4, 11, 11], outline=lo)
        for i in range(3):
            d.line([(5 + i * 2, 4), (4 + i * 2, 11)], fill=b, width=1)
            d.line([(5 + i * 2, 4), (6 + i * 2, 11)], fill=hi, width=1)
    elif kind == "arrowhead":
        d.polygon([(8, 2), (12, 7), (8, 10), (4, 7)], fill=b, outline=lo)
        d.line([(8, 3), (8, 9)], fill=hi)
    elif kind == "limb":
        d.arc([2, 2, 13, 12], 180, 330, fill=lo, width=4)
        d.arc([3, 3, 12, 11], 185, 325, fill=b, width=2)
        d.line([(3, 9), (12, 6)], fill=hi)
    elif kind == "body":
        d.line([(3, 11), (12, 4)], fill=lo, width=3)
        d.line([(3, 10), (12, 3)], fill=b, width=2)
        d.line([(5, 7), (5, 13)], fill=lo, width=2)
    return im


def tool_icon(kind, pal, handle=("#8a6a3d", "#b08d58", "#4d3517")):
    """16x16 material-coloured tool silhouette."""
    hb, hh, hl = map(hx, handle)
    b, hi, lo = map(hx, pal)
    im = image()
    d = ImageDraw.Draw(im)
    # diagonal handle
    d.line([(3, 14), (10, 7)], fill=hl, width=3)
    d.line([(3, 13), (10, 7)], fill=hb, width=1)
    d.line([(4, 12), (9, 7)], fill=hh, width=1)
    if kind == "pickaxe":
        d.arc([3, 1, 14, 12], 190, 350, fill=lo, width=4)
        d.arc([4, 2, 13, 11], 195, 345, fill=b, width=2)
        d.arc([5, 3, 12, 9], 200, 320, fill=hi, width=1)
    elif kind == "shovel":
        d.polygon([(11, 2), (14, 3), (13, 7), (10, 8), (8, 5)], fill=b, outline=lo)
        d.line([(11, 3), (12, 5)], fill=hi)
    elif kind in ("hatchet", "lumberaxe", "battleaxe"):
        d.polygon([(8, 2), (13, 2), (14, 6), (11, 8), (8, 5)], fill=b, outline=lo)
        d.line([(9, 3), (13, 3)], fill=hi)
        if kind != "hatchet":
            d.polygon([(7, 3), (4, 3), (3, 7), (6, 8), (8, 6)], fill=b, outline=lo)
            d.line([(4, 4), (6, 4)], fill=hi)
    elif kind in ("broadsword", "longsword", "rapier", "dagger", "cutlass", "cleaver"):
        if kind == "daggger":
            pass
        width = 4 if kind in ("broadsword", "cleaver") else 3
        x0, y0 = (8, 2) if kind not in ("dagger", "rapier") else ((9, 4) if kind == "dagger" else (10, 2))
        d.polygon([(x0 + 3, 1), (x0 + 5, 2), (7, 9 if kind != "dagger" else 11), (5, 8)], fill=b, outline=lo)
        d.line([(x0 + 3, 2), (6, 8)], fill=hi)
        d.line([(4, 8), (8, 12)], fill=lo, width=2)
    elif kind == "frypan":
        d.ellipse([2, 1, 10, 9], fill=b, outline=lo)
        d.ellipse([4, 3, 8, 7], fill=shade(b, -25))
        d.arc([2, 1, 10, 9], 200, 300, fill=hi, width=1)
        d.line([(9, 8), (13, 12)], fill=hl, width=2)
    elif kind == "battlesign":
        d.rectangle([2, 2, 10, 9], fill=b, outline=lo)
        d.line([(3, 3), (9, 3)], fill=hi)
        d.line([(4, 5), (8, 5)], fill=shade(b, -25))
        d.line([(6, 9), (9, 14)], fill=hl, width=2)
    elif kind == "mattock":
        d.arc([7, 1, 14, 9], 200, 355, fill=b, width=3)
        d.polygon([(3, 4), (7, 2), (6, 7), (3, 7)], fill=b, outline=lo)
        d.line([(4, 4), (6, 3)], fill=hi)
    elif kind == "chisel":
        d.line([(10, 2), (13, 3)], fill=lo, width=4)
        d.line([(10, 2), (12, 3)], fill=b, width=2)
        d.line([(8, 5), (9, 5)], fill=hi)
    elif kind == "scythe":
        d.arc([2, 1, 14, 11], 195, 330, fill=lo, width=4)
        d.arc([3, 2, 13, 10], 200, 325, fill=b, width=2)
        d.arc([5, 3, 12, 8], 210, 300, fill=hi, width=1)
    elif kind == "excavator":
        d.polygon([(9, 1), (14, 2), (15, 5), (12, 8), (8, 7), (7, 4)], fill=b, outline=lo)
        d.polygon([(9, 2), (12, 3), (10, 5), (8, 4)], fill=hi)
        d.line([(11, 4), (12, 6)], fill=shade(b, -35))
    elif kind == "hammer":
        d.rectangle([7, 2, 14, 8], fill=b, outline=lo)
        d.rectangle([8, 3, 13, 4], fill=hi)
        d.rectangle([7, 7, 14, 8], fill=shade(b, -30))
    elif kind in ("shortbow", "longbow"):
        d.arc([2, 1, 14, 15], 185, 355, fill=lo, width=4)
        d.arc([3, 2, 13, 14], 190, 350, fill=b, width=2)
        d.arc([5, 4, 11, 11], 200, 320, fill=hi, width=1)
        d.line([(3, 2), (3, 14)], fill=hx("#d8d0c0"))
    elif kind == "crossbow":
        d.arc([2, 2, 14, 12], 190, 350, fill=lo, width=4)
        d.arc([3, 3, 13, 11], 195, 345, fill=b, width=2)
        d.line([(2, 13), (12, 4)], fill=hl, width=2)
        d.line([(2, 12), (11, 4)], fill=hi)
    return im


COLORS = [
    ("white", "白色", "White", "#eeeeee", "#ffffff"),
    ("orange", "橙色", "Orange", "#e07b28", "#ffb05c"),
    ("magenta", "品红色", "Magenta", "#c354a8", "#f08bd8"),
    ("light_blue", "浅蓝色", "Light Blue", "#5ca6d8", "#9bd9ff"),
    ("yellow", "黄色", "Yellow", "#e3d24c", "#fff28c"),
    ("lime", "黄绿色", "Lime", "#72c04a", "#a8ec76"),
    ("pink", "粉色", "Pink", "#e48ca7", "#ffc0d4"),
    ("gray", "灰色", "Gray", "#555a5e", "#878d91"),
    ("light_gray", "浅灰色", "Light Gray", "#9b9f9f", "#c8cccc"),
    ("cyan", "青色", "Cyan", "#2d9aa1", "#6bd5db"),
    ("purple", "紫色", "Purple", "#7a45b5", "#b486eb"),
    ("blue", "蓝色", "Blue", "#3b5dbb", "#7898f2"),
    ("brown", "棕色", "Brown", "#7b5638", "#ab805c"),
    ("green", "绿色", "Green", "#3e7d32", "#74b866"),
    ("red", "红色", "Red", "#b23939", "#e87272"),
    ("black", "黑色", "Black", "#24262a", "#50535a"),
]

# ---------------------------------------------------------------------------
# Blocks
# ---------------------------------------------------------------------------

def add_block(bid, zh, en, base_c, hi_c, lo_c, style="stone", template="minecraft:stone",
              hardness=3.5, blast=6.0, light=0, req=True, sound="minecraft:stone"):
    assert bid not in {b[0] for b in base.BLOCKS}, f"duplicate block {bid}"
    props = {"hardness": hardness, "explosion_resistance": blast, "sounds": sound}
    if light:
        props["light"] = light
    if req:
        props["requires_tool"] = True
    base.BLOCKS.append((bid, zh, en, template, props, bid, "minecraft:block/cube_all"))
    seed = 1000 + sum(ord(ch) for ch in bid)
    base.BLOCK_TEXTURES[bid] = lambda b=base_c, h=hi_c, l=lo_c, s=style, sd=seed: block_tex(b, h, l, s, sd)


# Smeltery construction and stations
for bid, zh, en, bc, hc, lc, st, tm, sd in [
    ("seared_cobblestone", "焦黑圆石", "Seared Cobblestone", "#4a3630", "#73564a", "#271c18", "stone", "minecraft:stone", "minecraft:stone"),
    ("seared_paver", "焦黑盖板石", "Seared Paver", "#52372d", "#7d5a4a", "#2b1c17", "bricks", "minecraft:stone", "minecraft:stone"),
    ("seared_road", "焦黑铺路石", "Seared Road", "#3c2b26", "#645046", "#201613", "stone", "minecraft:stone", "minecraft:stone"),
    ("seared_square_bricks", "方纹焦黑砖块", "Seared Square Bricks", "#5b2a21", "#8b4b3e", "#2d1410", "bricks", "minecraft:stone", "minecraft:stone"),
    ("seared_creeper_bricks", "雕琢焦黑砖块", "Chiseled Seared Bricks", "#482b24", "#735046", "#24140f", "bricks", "minecraft:stone", "minecraft:stone"),
    ("casting_channel", "浇注道", "Casting Channel", "#704637", "#a56e56", "#381f17", "channel", "minecraft:stone", "minecraft:stone"),
    ("seared_faucet", "浇注口", "Seared Faucet", "#9c6a2c", "#e0aa55", "#4d3110", "metal", "minecraft:iron_block", "minecraft:iron_block"),
    ("tool_forge", "工具装配台", "Tool Forge", "#5c4338", "#8a6a5a", "#2e1f19", "metal", "minecraft:iron_block", "minecraft:iron_block"),
    ("crafting_station", "合成站", "Crafting Station", "#8a6a3d", "#b8935d", "#4c351c", "planks", "minecraft:stone", "minecraft:oak_planks"),
    ("pattern_chest", "模具箱", "Pattern Chest", "#80603a", "#b18a56", "#45301a", "planks", "minecraft:stone", "minecraft:oak_planks"),
    ("stencil_table", "模板台", "Stencil Table", "#98774b", "#c9a36a", "#52391d", "planks", "minecraft:stone", "minecraft:oak_planks"),
    ("drying_rack", "晾干架", "Drying Rack", "#7b5a35", "#b48c60", "#3f2b16", "planks", "minecraft:stone", "minecraft:oak_planks"),
]:
    add_block(bid, zh, en, bc, hc, lc, st, tm, 3.5, 6.0, 0, True, sd)

add_block("seared_window", "焦黑视窗", "Seared Window", "#d9a45f", "#ffe1a3", "#8a5a24", "glass", "minecraft:glass", 0.5, 0.5, 0, False, "minecraft:glass")
add_block("seared_gauge", "焦黑玻璃", "Seared Gauge", "#d9a45f", "#ffe1a3", "#8a5a24", "glass", "minecraft:glass", 0.5, 0.5, 0, False, "minecraft:glass")

for bid, zh, en, bc, hc, lc, st, tm, sd in [
    ("seared_brick_slab", "焦黑石砖台阶", "Seared Brick Slab", "#4a2c25", "#785045", "#27140f", "bricks", "minecraft:stone", "minecraft:stone"),
    ("seared_stone_slab", "焦黑石头台阶", "Seared Stone Slab", "#46332d", "#70574a", "#261a17", "stone", "minecraft:stone", "minecraft:stone"),
    ("seared_cobble_slab", "焦黑圆石台阶", "Seared Cobble Slab", "#4a3630", "#73564a", "#271c18", "stone", "minecraft:stone", "minecraft:stone"),
    ("seared_paver_slab", "焦黑盖板石台阶", "Seared Paver Slab", "#52372d", "#7d5a4a", "#2b1c17", "bricks", "minecraft:stone", "minecraft:stone"),
    ("seared_road_slab", "焦黑铺路石台阶", "Seared Road Slab", "#3c2b26", "#645046", "#201613", "stone", "minecraft:stone", "minecraft:stone"),
    ("seared_fancy_slab", "平滑焦黑石台阶", "Fancy Seared Brick Slab", "#5f3a2e", "#93664f", "#341c14", "bricks", "minecraft:stone", "minecraft:stone"),
    ("seared_square_slab", "方纹焦黑石台阶", "Square Seared Brick Slab", "#5b2a21", "#8b4b3e", "#2d1410", "bricks", "minecraft:stone", "minecraft:stone"),
    ("seared_creeper_slab", "雕琢焦黑石台阶", "Creeper Seared Brick Slab", "#482b24", "#735046", "#24140f", "bricks", "minecraft:stone", "minecraft:stone"),
    ("dirt_slab", "泥土台阶", "Dirt Slab", "#79553a", "#a57752", "#3f2b1b", "soil", "minecraft:stone", "minecraft:stone"),
    ("mycelium_slab", "菌丝台阶", "Mycelium Slab", "#6d5c68", "#9a8994", "#3a2f38", "soil", "minecraft:stone", "minecraft:stone"),
    ("slime_slab", "史莱姆台阶", "Slime Slab", "#6cb566", "#b0e8a8", "#346b31", "slime", "minecraft:stone", "minecraft:stone"),
    ("grout_slab", "水泥台阶", "Grout Slab", "#7a7268", "#aaa196", "#443e38", "soil", "minecraft:stone", "minecraft:stone"),
    ("blue_slime_slab", "蓝史莱姆台阶", "Blue Slime Slab", "#55a8ae", "#9be1e5", "#276065", "slime", "minecraft:stone", "minecraft:stone"),
    ("graveyard_soil_slab", "黄泉土台阶", "Graveyard Soil Slab", "#4f453b", "#81735f", "#28221d", "soil", "minecraft:stone", "minecraft:stone"),
    ("consecrated_soil_slab", "圣化土台阶", "Consecrated Soil Slab", "#7e6c56", "#b39e83", "#42372c", "soil", "minecraft:stone", "minecraft:stone"),
]:
    add_block(bid, zh, en, bc, hc, lc, st, tm, 2.2, 6.0, 0, True, sd)

add_block("clear_glass", "通透玻璃", "Clear Glass", "#cfe8ee", "#ffffff", "#86b5c2", "glass", "minecraft:glass", 0.4, 0.3, 0, False, "minecraft:glass")
add_block("soul_glass", "灵魂玻璃", "Soul Glass", "#5b8f8a", "#a6dbd2", "#294c48", "glass", "minecraft:glass", 0.4, 0.3, 0, False, "minecraft:glass")
add_block("soul_glass_pure", "通透灵魂玻璃", "Pure Soul Glass", "#8ec9c0", "#d4f5ef", "#4d817a", "glass", "minecraft:glass", 0.4, 0.3, 0, False, "minecraft:glass")
add_block("pure_glass_pane", "通透玻璃板", "Clear Glass Pane", "#cfe8ee", "#ffffff", "#86b5c2", "glass", "minecraft:glass", 0.3, 0.3, 0, False, "minecraft:glass")
add_block("soul_glass_pane", "灵魂玻璃板", "Soul Glass Pane", "#5b8f8a", "#a6dbd2", "#294c48", "glass", "minecraft:glass", 0.3, 0.3, 0, False, "minecraft:glass")
add_block("soul_glass_pane_pure", "通透灵魂玻璃板", "Pure Soul Glass Pane", "#8ec9c0", "#d4f5ef", "#4d817a", "glass", "minecraft:glass", 0.3, 0.3, 0, False, "minecraft:glass")

for cid, zhc, enc, bc, hc in COLORS:
    add_block(f"stained_glass_{cid}", f"{zhc}玻璃", f"{enc} Stained Glass", bc, hc, "#333333", "glass", "minecraft:glass", 0.3, 0.3, 0, False, "minecraft:glass")
    add_block(f"stained_glass_pane_{cid}", f"{zhc}玻璃板", f"{enc} Stained Glass Pane", bc, hc, "#333333", "glass", "minecraft:glass", 0.3, 0.3, 0, False, "minecraft:glass")

add_block("glue_block", "凝胶方块", "Glue Block", "#d3ba79", "#f5e4ad", "#7e6a38", "slime", "minecraft:stone", 0.8, 1.0, 0, False, "minecraft:stone")
add_block("meat_block", "火腿块", "Ham Block", "#b95856", "#e88f85", "#6e2e2d", "soil", "minecraft:stone", 1.0, 1.0, 0, False, "minecraft:stone")
add_block("blue_congealed_slime", "蓝色凝固史莱姆块", "Blue Congealed Slime", "#4a9ca4", "#8edce2", "#23585e", "slime", "minecraft:stone", 0.6, 0.5, 0, False, "minecraft:stone")
add_block("green_congealed_slime", "绿色凝固史莱姆块", "Green Congealed Slime", "#5fae58", "#a4e49d", "#2d5e2a", "slime", "minecraft:stone", 0.6, 0.5, 0, False, "minecraft:stone")
add_block("purple_congealed_slime", "紫色凝固史莱姆块", "Purple Congealed Slime", "#8956b6", "#c296eb", "#472a65", "slime", "minecraft:stone", 0.6, 0.5, 0, False, "minecraft:stone")
add_block("slime_dirt", "史莱姆土", "Slime Dirt", "#5b7d56", "#8cbb86", "#2c4329", "soil", "minecraft:stone", 0.8, 0.8, 0, False, "minecraft:stone")
add_block("slime_grass_blue", "蓝史莱姆草方块", "Blue Slime Grass", "#4f9fa4", "#92dce0", "#286064", "slime", "minecraft:stone", 0.8, 0.8, 0, False, "minecraft:stone")
add_block("slime_grass_green", "史莱姆草方块", "Slime Grass", "#5fa55a", "#a0df9b", "#30652e", "slime", "minecraft:stone", 0.8, 0.8, 0, False, "minecraft:stone")
add_block("slime_leaves_blue", "史莱姆树叶", "Slime Leaves", "#4b9a6f", "#8bd9ad", "#255a3e", "leaves", "minecraft:stone", 0.4, 0.3, 0, False, "minecraft:stone")
add_block("slime_sapling_blue", "史莱姆树苗", "Slime Sapling", "#65be6e", "#abebb0", "#34753d", "leaves", "minecraft:stone", 0.2, 0.2, 0, False, "minecraft:stone")
add_block("slime_channel", "史莱姆通道", "Slime Channel", "#61b964", "#a7f0aa", "#2f6e32", "channel", "minecraft:stone", 0.4, 0.3, 0, False, "minecraft:stone")
add_block("blood_channel", "血通道", "Blood Channel", "#8a292e", "#c95b60", "#4b1417", "channel", "minecraft:stone", 0.4, 0.3, 0, False, "minecraft:stone")
add_block("slime_pad", "弹跳板", "Slime Pad", "#65b86a", "#a6eba9", "#326f36", "slime", "minecraft:stone", 0.4, 0.3, 0, False, "minecraft:stone")
add_block("graveyard_soil", "黄泉土", "Graveyard Soil", "#4f453b", "#81735f", "#28221d", "soil", "minecraft:stone", 1.0, 0.8, 0, True, "minecraft:stone")
add_block("consecrated_soil", "圣化土", "Consecrated Soil", "#7e6c56", "#b39e83", "#42372c", "soil", "minecraft:stone", 1.0, 0.8, 0, True, "minecraft:stone")
add_block("punji", "尖竹钉", "Punji Sticks", "#8c7a36", "#c7b25c", "#4a3f18", "leaves", "minecraft:stone", 0.4, 0.3, 0, False, "minecraft:stone")
for wood, zhw in [("oak", "橡木"), ("spruce", "云杉木"), ("birch", "白桦木"), ("jungle", "丛林木")]:
    add_block(f"barricade_{wood}", f"{zhw}篱笆", f"{wood.title()} Barricade", "#8a6a3d", "#b8935d", "#4c351c", "planks", "minecraft:stone", 1.0, 1.0, 0, False, "minecraft:oak_planks")
add_block("slime_explosive", "粘性炸药", "Slime Explosive", "#5aaa5d", "#a1e5a4", "#2f6a31", "slime", "minecraft:stone", 0.2, 0.2, 0, False, "minecraft:stone")
add_block("landmine", "地雷", "Landmine", "#5b5b5b", "#949494", "#303030", "metal", "minecraft:iron_block", 1.5, 3.0, 0, True, "minecraft:iron_block")
add_block("stone_torch", "石柄火把", "Stone Torch", "#7d6e62", "#c9b49f", "#3b322b", "stone", "minecraft:stone", 1.0, 1.0, 12, False, "minecraft:stone")
add_block("stone_ladder", "石头梯子", "Stone Ladder", "#777777", "#b5b5b5", "#3e3e3e", "stone", "minecraft:stone", 1.0, 1.0, 0, True, "minecraft:stone")
add_block("wooden_rail", "木轨道", "Wooden Rail", "#8f6b3d", "#c29a64", "#4b341b", "planks", "minecraft:stone", 0.7, 0.8, 0, False, "minecraft:oak_planks")
add_block("frypan_block", "煎锅块", "Frying Pan Block", "#575b62", "#9299a2", "#282b30", "metal", "minecraft:iron_block", 2.0, 4.0, 0, True, "minecraft:iron_block")
add_block("battlesign_block", "战斗牌块", "Battle Sign Block", "#8b6b3f", "#bc9664", "#4b341b", "planks", "minecraft:stone", 1.5, 2.0, 0, False, "minecraft:oak_planks")
add_block("crafting_slab", "合成台阶", "Crafting Slab", "#8a6a3d", "#b8935d", "#4c351c", "planks", "minecraft:stone", 2.0, 4.0, 0, True, "minecraft:oak_planks")
add_block("furnace_slab", "熔炉台阶", "Furnace Slab", "#696969", "#a3a3a3", "#323232", "stone", "minecraft:stone", 2.0, 6.0, 0, True, "minecraft:stone")

for bid, zh, en, bc, hc, lc, st in [
    ("obsidian_brick", "黑曜石砖", "Obsidian Brick", "#34254f", "#7554ad", "#170f29", "bricks"),
    ("sandstone_brick", "砂岩砖", "Sandstone Brick", "#cbb37a", "#f0dca7", "#80704a", "bricks"),
    ("netherrack_brick", "地狱岩砖", "Netherrack Brick", "#6e2828", "#ab5050", "#3c1313", "bricks"),
    ("iron_brick", "铁砖", "Iron Brick", "#bcbcbc", "#f2f2f2", "#6e6e6e", "metal"),
    ("gold_brick", "金砖", "Gold Brick", "#d9b038", "#ffe37a", "#7d5f19", "metal"),
    ("lapis_brick", "青金石砖", "Lapis Brick", "#2846a2", "#5f86e8", "#12235c", "bricks"),
    ("diamond_brick", "钻石砖", "Diamond Brick", "#4ca8aa", "#9be9ea", "#236568", "bricks"),
    ("redstone_brick", "红石砖", "Redstone Brick", "#8f2323", "#d75b5b", "#4d1010", "bricks"),
    ("bone_brick", "骨砖", "Bone Brick", "#d8d2b1", "#f6f2d7", "#8e886d", "stone"),
    ("slime_brick", "史莱姆砖", "Slime Brick", "#62b45f", "#a9e6a4", "#316630", "bricks"),
]:
    add_block(bid, zh, en, bc, hc, lc, st, "minecraft:stone", 2.5, 6.0, 0, True, "minecraft:stone")

for bid, zh, en, bc, hc, lc, st in [
    ("ardite_ore", "阿迪特矿石", "Ardite Ore", "#c87237", "#f3aa6d", "#6c3616", "ore"),
    ("copper_ore", "铜矿石", "Copper Ore", "#c67b3d", "#efb37b", "#743d1a", "ore"),
    ("tin_ore", "锡矿石", "Tin Ore", "#aab5b9", "#e8f0f2", "#5e696d", "ore"),
    ("aluminum_ore", "铝矿石", "Aluminum Ore", "#c7ced1", "#ffffff", "#727a7e", "ore"),
    ("nether_slag", "下界熔渣", "Nether Slag", "#823a35", "#be6b61", "#471715", "ore"),
    ("nether_cobalt", "下界钴矿石", "Nether Cobalt Ore", "#2c74d0", "#9bd3ff", "#163b67", "ore"),
    ("nether_ardite", "下界阿迪特矿石", "Nether Ardite Ore", "#b4461b", "#ea814d", "#69250d", "ore"),
]:
    add_block(bid, zh, en, bc, hc, lc, st, "minecraft:stone", 3.0, 3.0, 0, True, "minecraft:stone")

for bid, zh, en, col in [
    ("iron_gravel_ore", "铁砂砾", "Iron Gravel Ore", "#b9a48f"),
    ("gold_gravel_ore", "金砂砾", "Gold Gravel Ore", "#d8b64d"),
    ("copper_gravel_ore", "铜砂砾", "Copper Gravel Ore", "#c37c45"),
    ("tin_gravel_ore", "锡砂砾", "Tin Gravel Ore", "#b7c2c6"),
    ("aluminum_gravel_ore", "铝砂砾", "Aluminum Gravel Ore", "#d0d7da"),
    ("cobalt_gravel_ore", "钴砂砾", "Cobalt Gravel Ore", "#4d8ed8"),
]:
    add_block(bid, zh, en, col, "#f0e5d2", "#5a5044", "ore", "minecraft:stone", 0.8, 0.8, 0, False, "minecraft:stone")

for bid, zh, en, col in [
    ("iron_oreberry_bush", "铁矿莓丛", "Iron Oreberry Bush", "#c2a36d"),
    ("gold_oreberry_bush", "金矿莓丛", "Gold Oreberry Bush", "#d8b64d"),
    ("copper_oreberry_bush", "铜矿莓丛", "Copper Oreberry Bush", "#c37c45"),
    ("tin_oreberry_bush", "锡矿莓丛", "Tin Oreberry Bush", "#b7c2c6"),
    ("aluminum_oreberry_bush", "铝矿莓丛", "Aluminum Oreberry Bush", "#d0d7da"),
    ("essence_oreberry_bush", "精华莓丛", "Essence Oreberry Bush", "#8d63c9"),
]:
    add_block(bid, zh, en, col, "#e9dcc0", "#443a28", "berry", "minecraft:stone", 0.5, 0.5, 0, False, "minecraft:stone")

for bid, zh, en, bc, hc, lc in [
    ("ardite_block", "阿迪特块", "Block of Ardite", "#a53b16", "#e07a44", "#5e1e0b"),
    ("copper_block", "铜块", "Block of Copper", "#c56a2b", "#f0a35f", "#713914"),
    ("tin_block", "锡块", "Block of Tin", "#a4b0b4", "#e3edef", "#596367"),
    ("aluminum_block", "铝块", "Block of Aluminum", "#cdd5d8", "#ffffff", "#727b7e"),
    ("bronze_block", "青铜块", "Block of Bronze", "#b98247", "#e6b87a", "#6d4822"),
    ("aluminum_brass_block", "铝黄铜块", "Block of Aluminum Brass", "#c6a84e", "#f5dc84", "#706025"),
    ("alumite_block", "耐酸铝块", "Block of Alumite", "#c783b6", "#ffc5ec", "#734568"),
    ("steel_block", "钢块", "Block of Steel", "#8d949c", "#d6dce3", "#4e555c"),
    ("ender_block", "末影块", "Block of Ender", "#246b5a", "#64baa1", "#103c31"),
]:
    add_block(bid, zh, en, bc, hc, lc, "metal", "minecraft:iron_block", 5.0, 6.0, 0, True, "minecraft:iron_block")

for cid, zhc, enc, bc, hc in COLORS:
    add_block(f"wool_slab_{cid}", f"{zhc}羊毛台阶", f"{enc} Wool Slab", bc, hc, "#463f3a", "wool", "minecraft:stone", 0.8, 0.8, 0, False, "minecraft:stone")

# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------

def add_item(iid, zh, en, template="minecraft:paper", stack=64, texfn=None, parent="minecraft:item/generated"):
    assert iid not in {i[0] for i in base.ITEMS}, f"duplicate item {iid}"
    assert iid not in {b[0] for b in base.BLOCKS}, f"item/block collision {iid}"
    base.ITEMS.append((iid, zh, en, template, parent, stack))
    base.ITEM_TEXTURES[iid] = texfn or (lambda iid=iid: pattern_tex("blank", sum(ord(c) for c in iid)))


def generic_item_tex(style, base_c="#b8a88f", hi_c="#e8e0cc", lo_c="#5f5548", seed=1):
    if style == "ingot":
        return lambda: base.ingot(base_c, hi_c, lo_c, seed=seed)
    if style == "nugget":
        return lambda: base.nugget(base_c, hi_c, lo_c, seed=seed)
    if style == "dust":
        def f():
            return base.blob([base_c, hi_c, lo_c], seed=seed, radius=4.8, outline=lo_c)
        return f
    if style == "gem":
        def f():
            im = image(); d = ImageDraw.Draw(im)
            b, h, l = hx(base_c), hx(hi_c), hx(lo_c)
            d.polygon([(8, 2), (13, 7), (8, 14), (3, 7)], fill=b, outline=l)
            d.line([(8, 3), (8, 13)], fill=h)
            d.line([(4, 7), (12, 7)], fill=h)
            d.polygon([(6, 5), (8, 3), (9, 5), (7, 7)], fill=shade(h, 25))
            return im
        return f
    if style == "ball":
        return lambda: base.blob([base_c, hi_c, lo_c], seed=seed, radius=5.2, outline=lo_c)
    if style == "cloth":
        def f():
            im = image(); d = ImageDraw.Draw(im)
            b, h, l = hx(base_c), hx(hi_c), hx(lo_c)
            d.polygon([(3, 4), (12, 3), (13, 11), (4, 12)], fill=b, outline=l)
            d.line([(4, 6), (12, 5)], fill=h); d.line([(4, 8), (12, 7)], fill=l)
            return im
        return f
    if style == "berry":
        return lambda: base.blob([base_c, hi_c, lo_c], seed=seed, radius=4.0, outline=lo_c)
    return lambda: pattern_tex("blank", seed)


def book_tex(col="#8a3b31", mark="#e0c26a", seed=1):
    def f():
        im = image(); d = ImageDraw.Draw(im)
        b, h, l = hx(col), hx(mark), hx("#2b1c16")
        d.rectangle([3, 2, 12, 14], fill=b, outline=l)
        d.line([(4, 2), (4, 14)], fill=shade(b, -25))
        d.rectangle([6, 4, 11, 8], fill=h, outline=l)
        d.line([(7, 10), (11, 10)], fill=h)
        return im
    return f


def armor_tex(kind, col="#7a5a38", seed=1):
    def f():
        im = image(); d = ImageDraw.Draw(im)
        b, h, l = hx(col), hx("#d6b47f"), hx("#3d2b1b")
        if kind == "helmet":
            d.arc([3, 3, 12, 12], 180, 360, fill=b, width=4)
            d.rectangle([3, 8, 12, 11], fill=b, outline=l)
            d.line([(4, 5), (7, 3)], fill=h)
        elif kind == "chest":
            d.polygon([(4, 3), (12, 3), (13, 12), (3, 12)], fill=b, outline=l)
            d.line([(5, 4), (11, 4)], fill=h)
            d.line([(8, 4), (8, 11)], fill=l)
        elif kind == "legs":
            d.rectangle([4, 3, 12, 6], fill=b, outline=l)
            d.polygon([(4, 6), (7, 6), (7, 14), (4, 14)], fill=b, outline=l)
            d.polygon([(9, 6), (12, 6), (12, 14), (9, 14)], fill=b, outline=l)
            d.line([(5, 4), (11, 4)], fill=h)
        elif kind == "boots":
            d.polygon([(4, 5), (7, 5), (7, 12), (12, 12), (12, 14), (4, 14)], fill=b, outline=l)
            d.line([(5, 6), (6, 6)], fill=h)
        elif kind == "wings":
            d.polygon([(2, 4), (8, 7), (7, 12), (3, 10)], fill=b, outline=l)
            d.polygon([(14, 4), (8, 7), (9, 12), (13, 10)], fill=b, outline=l)
            d.line([(8, 4), (8, 13)], fill=h)
        elif kind == "belt":
            d.rectangle([2, 6, 13, 9], fill=b, outline=l)
            d.rectangle([7, 5, 9, 10], fill=h, outline=l)
        elif kind == "gloves":
            d.rectangle([4, 6, 12, 12], fill=b, outline=l)
            for x in (5, 7, 9, 11): d.line([(x, 3), (x, 7)], fill=b)
            d.line([(5, 7), (11, 7)], fill=h)
        elif kind == "goggles":
            d.rectangle([3, 5, 13, 10], fill=b, outline=l)
            d.ellipse([5, 6, 8, 9], fill=h, outline=l)
            d.ellipse([9, 6, 12, 9], fill=h, outline=l)
        else:  # vest
            d.polygon([(4, 3), (12, 3), (12, 12), (4, 12)], fill=b, outline=l)
            d.line([(6, 4), (6, 11)], fill=h)
        return im
    return f


def manual_tex(col):
    return book_tex(col, "#f0d68a", 61)


def bowl_tex(col, seed=1):
    def f():
        im = image(); d = ImageDraw.Draw(im)
        b, h, l = hx(col), hx("#ffffff"), hx("#3c2a20")
        d.pieslice([2, 3, 13, 14], 0, 180, fill=b, outline=l)
        d.ellipse([3, 4, 12, 9], fill=shade(b, 30), outline=l)
        d.arc([3, 4, 12, 9], 200, 300, fill=h)
        return im
    return f


def canister_tex(col, heart=True):
    def f():
        im = image(); d = ImageDraw.Draw(im)
        b, h, l = hx(col), hx("#ffe9a8"), hx("#392b22")
        d.rectangle([4, 5, 11, 13], fill=b, outline=l)
        d.rectangle([6, 3, 9, 5], fill=h, outline=l)
        if heart:
            d.polygon([(7, 10), (5, 8), (6, 7), (7, 8), (8, 7), (9, 8)], fill=h)
        else:
            d.rectangle([6, 7, 9, 10], fill=h, outline=l)
        return im
    return f


def manual_item(iid, zh, en, col):
    add_item(iid, zh, en, "minecraft:book", 1, manual_tex(col))


# --- Materials / ingots / nuggets / dusts ---
MAT_ITEMS = [
    ("paper_stack", "纸叠", "Paper Stack", "paper", "#cbb88e", "#f4e8c8", "#7d6c4c", 64),
    ("slime_crystal", "史莱姆水晶", "Slime Crystal", "gem", "#62b65e", "#b5efb0", "#2c6829", 64),
    ("blue_slime_crystal", "蓝色史莱姆水晶", "Blue Slime Crystal", "gem", "#49a7ad", "#a6e8ec", "#205a5f", 64),
    ("moss_ball", "苔藓球", "Moss Ball", "ball", "#4d8a3e", "#8ac575", "#264720", 64),
    ("lava_crystal", "熔岩水晶", "Lava Crystal", "gem", "#d35b21", "#ffb35c", "#6d290a", 64),
    ("necrotic_bone", "凋零之骨", "Necrotic Bone", "ball", "#6a5c68", "#a8949e", "#332a33", 64),
    ("copper_ingot", "铜锭", "Copper Ingot", "ingot", "#c56a2b", "#f0a35f", "#713914", 64),
    ("tin_ingot", "锡锭", "Tin Ingot", "ingot", "#a4b0b4", "#e3edef", "#596367", 64),
    ("aluminum_ingot", "铝锭", "Aluminum Ingot", "ingot", "#cdd5d8", "#ffffff", "#727b7e", 64),
    ("raw_aluminum", "生铝", "Raw Aluminum", "ball", "#aeb8bb", "#eef3f4", "#667074", 64),
    ("bronze_ingot", "青铜锭", "Bronze Ingot", "ingot", "#b98247", "#e6b87a", "#6d4822", 64),
    ("aluminum_brass_ingot", "铝黄铜锭", "Aluminum Brass Ingot", "ingot", "#c6a84e", "#f5dc84", "#706025", 64),
    ("alumite_ingot", "耐酸铝锭", "Alumite Ingot", "ingot", "#c783b6", "#ffc5ec", "#734568", 64),
    ("steel_ingot", "钢锭", "Steel Ingot", "ingot", "#8d949c", "#d6dce3", "#4e555c", 64),
    ("obsidian_ingot", "黑曜石锭", "Obsidian Ingot", "ingot", "#3b2a5e", "#a987e0", "#1d1238", 64),
    ("pig_iron_ingot", "生铁锭", "Pig Iron Ingot", "ingot", "#c98582", "#f2b3ae", "#7a4a48", 64),
    ("ardite_ingot", "阿迪特锭", "Ardite Ingot", "ingot", "#a53b16", "#e07a44", "#5e1e0b", 64),
    ("iron_nugget", "铁粒", "Iron Nugget", "nugget", "#c9c9c9", "#ffffff", "#7c7c7c", 64),
    ("copper_nugget", "铜粒", "Copper Nugget", "nugget", "#c56a2b", "#f0a35f", "#713914", 64),
    ("tin_nugget", "锡粒", "Tin Nugget", "nugget", "#a4b0b4", "#e3edef", "#596367", 64),
    ("aluminum_nugget", "铝粒", "Aluminum Nugget", "nugget", "#cdd5d8", "#ffffff", "#727b7e", 64),
    ("silver_nugget", "银粒", "Silver Nugget", "nugget", "#c8d4db", "#ffffff", "#75848d", 64),
    ("aluminum_brass_nugget", "铝黄铜粒", "Aluminum Brass Nugget", "nugget", "#c6a84e", "#f5dc84", "#706025", 64),
    ("obsidian_nugget", "黑曜石粒", "Obsidian Nugget", "nugget", "#4a326f", "#a987e0", "#241839", 64),
    ("ardite_nugget", "阿迪特粒", "Ardite Nugget", "nugget", "#a53b16", "#e07a44", "#5e1e0b", 64),
    ("bronze_nugget", "青铜粒", "Bronze Nugget", "nugget", "#b98247", "#e6b87a", "#6d4822", 64),
    ("alumite_nugget", "耐酸铝粒", "Alumite Nugget", "nugget", "#c783b6", "#ffc5ec", "#734568", 64),
    ("steel_nugget", "钢粒", "Steel Nugget", "nugget", "#8d949c", "#d6dce3", "#4e555c", 64),
    ("pig_iron_nugget", "生铁粒", "Pig Iron Nugget", "nugget", "#c98582", "#f2b3ae", "#7a4a48", 64),
    ("cobalt_dust", "钴粉", "Cobalt Dust", "dust", "#2c74d0", "#a8dcff", "#123663", 64),
    ("ardite_dust", "阿迪特粉", "Ardite Dust", "dust", "#a53b16", "#e07a44", "#5e1e0b", 64),
    ("aluminum_dust", "铝粉", "Aluminum Dust", "dust", "#cdd5d8", "#ffffff", "#727b7e", 64),
    ("manyullyn_dust", "玛玉灵粉", "Manyullyn Dust", "dust", "#5b3396", "#d0b0f5", "#2a1647", 64),
    ("aluminum_brass_dust", "铝黄铜粉", "Aluminum Brass Dust", "dust", "#c6a84e", "#f5dc84", "#706025", 64),
    ("silky_cloth", "绢布", "Silky Cloth", "cloth", "#d9cfbb", "#fff8e6", "#817561", 64),
    ("silky_jewel", "精致珠宝", "Silky Jewel", "gem", "#d9b44c", "#fff0a1", "#7e6420", 64),
    ("glue_ball", "凝胶球", "Glue Ball", "ball", "#d3ba79", "#f5e4ad", "#7e6a38", 64),
]
for i, (iid, zh, en, style, bc, hc, lc, st) in enumerate(MAT_ITEMS):
    add_item(iid, zh, en,
             "minecraft:iron_ingot" if style in ("ingot", "nugget") else
             ("minecraft:slime_ball" if style in ("ball", "dust") else
              ("minecraft:paper" if style == "paper" else ("minecraft:amethyst_shard" if style == "gem" else "minecraft:string"))),
             st, generic_item_tex(style, bc, hc, lc, seed=100 + i))

# --- Patterns (29) ---
PATTERNS = [
    ("tool_rod", "手柄模具", "Tool Rod Pattern", "rod"),
    ("pickaxe_head", "镐头模具", "Pickaxe Head Pattern", "pickaxe"),
    ("shovel_head", "铲头模具", "Shovel Head Pattern", "shovel"),
    ("axe_head", "斧刃模具", "Axe Head Pattern", "axe"),
    ("sword_blade", "剑刃模具", "Sword Blade Pattern", "sword"),
    ("large_guard", "宽护手模具", "Large Guard Pattern", "binding"),
    ("medium_guard", "护手模具", "Medium Guard Pattern", "binding"),
    ("crossbar", "十字柄模具", "Crossbar Pattern", "binding"),
    ("binding", "绑定结模具", "Binding Pattern", "binding"),
    ("frypan_head", "盘模具", "Frying Pan Pattern", "frypan"),
    ("sign_head", "牌板模具", "Sign Head Pattern", "binding"),
    ("knife_blade", "刀刃模具", "Knife Blade Pattern", "knife"),
    ("chisel_head", "凿刃模具", "Chisel Head Pattern", "knife"),
    ("tough_rod", "坚韧手柄模具", "Tough Rod Pattern", "rod"),
    ("tough_binding", "坚韧绑定结模具", "Tough Binding Pattern", "binding"),
    ("large_plate", "大板模具", "Large Plate Pattern", "hammer"),
    ("broad_axe_head", "宽斧刃模具", "Broad Axe Head Pattern", "axe"),
    ("scythe_blade", "镰刀刀刃模具", "Scythe Blade Pattern", "scythe"),
    ("excavator_head", "开掘铲头模具", "Excavator Head Pattern", "excavator"),
    ("large_sword_blade", "宽剑刃模具", "Large Sword Blade Pattern", "cleaver"),
    ("hammer_head", "锤头模具", "Hammer Head Pattern", "hammer"),
    ("full_guard", "大型护手模具", "Full Guard Pattern", "binding"),
    ("bowstring", "弓弦模具", "Bowstring Pattern", "binding"),
    ("fletching", "箭羽模具", "Fletching Pattern", "binding"),
    ("arrowhead", "箭头模具", "Arrowhead Pattern", "knife"),
    ("shuriken_part", "回旋镖模具", "Shuriken Pattern", "binding"),
    ("crossbow_limb", "弩臂模具", "Crossbow Limb Pattern", "axe"),
    ("crossbow_body", "弩身模具", "Crossbow Body Pattern", "rod"),
    ("bow_limb", "弓臂模具", "Bow Limb Pattern", "axe"),
    ("gear", "齿轮模具", "Gear Pattern", "binding"),
]
for i, (pid, zh, en, kind) in enumerate(PATTERNS):
    add_item(f"pattern_{pid}", zh, en, "minecraft:paper", 64, lambda k=kind, i=i: pattern_tex(k, 200 + i))

# --- Casts (32) ---
CASTS = [
    ("blank_cast", "空白铸模", "Blank Cast", "rod"),
    ("shovel_head_cast", "铲头铸模", "Shovel Head Cast", "rod"),
    ("axe_head_cast", "斧刃铸模", "Axe Head Cast", "rod"),
    ("large_guard_cast", "宽护手铸模", "Large Guard Cast", "rod"),
    ("medium_guard_cast", "护手铸模", "Medium Guard Cast", "rod"),
    ("crossbar_cast", "十字柄铸模", "Crossbar Cast", "rod"),
    ("binding_cast", "绑定结铸模", "Binding Cast", "rod"),
    ("frypan_head_cast", "盘铸模", "Frying Pan Cast", "rod"),
    ("sign_head_cast", "牌板铸模", "Sign Head Cast", "rod"),
    ("knife_blade_cast", "刀刃铸模", "Knife Blade Cast", "rod"),
    ("chisel_head_cast", "凿刃铸模", "Chisel Head Cast", "rod"),
    ("tough_rod_cast", "坚韧手柄铸模", "Tough Rod Cast", "rod"),
    ("tough_binding_cast", "坚韧绑定结铸模", "Tough Binding Cast", "rod"),
    ("large_plate_cast", "大板铸模", "Large Plate Cast", "rod"),
    ("broad_axe_head_cast", "宽斧刃铸模", "Broad Axe Head Cast", "rod"),
    ("scythe_blade_cast", "镰刀刀刃铸模", "Scythe Blade Cast", "rod"),
    ("excavator_head_cast", "开掘铲头铸模", "Excavator Head Cast", "rod"),
    ("large_sword_blade_cast", "宽剑刃铸模", "Large Sword Blade Cast", "rod"),
    ("hammer_head_cast", "锤头铸模", "Hammer Head Cast", "rod"),
    ("full_guard_cast", "大型护手铸模", "Full Guard Cast", "rod"),
    ("bowstring_cast", "弓弦铸模", "Bowstring Cast", "rod"),
    ("fletching_cast", "箭羽铸模", "Fletching Cast", "rod"),
    ("arrowhead_cast", "箭头铸模", "Arrowhead Cast", "rod"),
    ("ingot_cast", "锭铸模", "Ingot Cast", "ingot"),
    ("gem_cast", "宝石铸模", "Gem Cast", "gem"),
    ("nugget_cast", "粒铸模", "Nugget Cast", "nugget"),
    ("shuriken_cast", "回旋镖铸模", "Shuriken Cast", "rod"),
    ("crossbow_limb_cast", "弩臂铸模", "Crossbow Limb Cast", "rod"),
    ("crossbow_body_cast", "弩身铸模", "Crossbow Body Cast", "rod"),
    ("bow_limb_cast", "弓臂铸模", "Bow Limb Cast", "rod"),
    ("gear_cast", "齿轮铸模", "Gear Cast", "rod"),
]
for i, (cid, zh, en, inner) in enumerate(CASTS):
    add_item(cid, zh, en, "minecraft:gold_ingot", 16, lambda inn=inner, i=i: cast_tex(300 + i, inn))

# --- Generic tool parts and weapon parts ---
PARTS = [
    ("medium_guard", "护手", "Medium Guard", "guard_medium"),
    ("crossbar", "十字柄", "Crossbar", "crossbar"),
    ("knife_blade", "刀刃", "Knife Blade", "knife"),
    ("chisel_head", "凿刃", "Chisel Head", "chisel"),
    ("scythe_blade", "镰刀刀刃", "Scythe Blade", "scythe"),
    ("broad_axe_head", "宽斧刃", "Broad Axe Head", "axe"),
    ("excavator_head", "开掘铲头", "Excavator Head", "shovel"),
    ("large_sword_blade", "大剑刃", "Large Sword Blade", "sword"),
    ("full_guard", "大型护手", "Full Guard", "guard"),
    ("frypan_head", "盘", "Frying Pan Head", "frypan"),
    ("sign_head", "牌板", "Sign Head", "sign"),
    ("tough_binding", "坚韧绑定结", "Tough Binding", "tough_binding"),
    ("tool_shard", "工具碎片", "Tool Shard", "shard"),
    ("arrowhead", "箭头", "Arrowhead", "arrowhead"),
    ("shuriken_part", "回旋镖", "Shuriken Part", "shard"),
    ("bow_limb_part", "弓臂", "Bow Limb Part", "limb"),
    ("crossbow_limb_part", "弩臂", "Crossbow Limb Part", "limb"),
    ("crossbow_body_part", "弩身", "Crossbow Body Part", "body"),
    ("bolt_part", "弩箭", "Bolt Part", "arrowhead"),
]
for i, (pid, zh, en, kind) in enumerate(PARTS):
    add_item(pid, zh, en, "minecraft:iron_ingot", 64, lambda k=kind, i=i: part_tex(k, seed=400 + i))

# --- Books / journals ---
manual_item("materials_and_you", "匠魂宝典Ⅰ", "Materials and You", "#8f3a31")
manual_item("materials_and_you_2", "匠魂宝典Ⅱ", "Materials and You, Vol. 2", "#2f6f8a")
manual_item("smeltery_secrets", "冶炼秘术", "Smeltery Secrets", "#b5652b")
manual_item("tinkers_diary", "匠人日记", "Tinker's Diary", "#5c7a3d")
manual_item("tinkers_weaponry", "工匠武器", "Tinker's Weaponry", "#6d3b8c")

# --- Food / strange food / jerky ---
for i, (fid, zh, en, style, col) in enumerate([
    ("blue_slime_gel", "胶状黏液", "Edible Slime", "ball", "#56aeb3"),
    ("coagulated_blood", "凝血", "Coagulated Blood", "ball", "#902f35"),
    ("bacon", "培根", "Bacon", "ingot", "#b8644f"),
]):
    add_item(fid, zh, en, "minecraft:apple", 64, generic_item_tex(style, col, "#f2d0bd", "#4d2c25", 500 + i))
for i, (jid, zh, en, col) in enumerate([
    ("jerky_beef", "牛肉干", "Beef Jerky", "#8c3d31"),
    ("jerky_pork", "猪肉干", "Pork Jerky", "#c17c68"),
    ("jerky_chicken", "鸡肉干", "Chicken Jerky", "#c9a37b"),
    ("jerky_mutton", "羊肉干", "Mutton Jerky", "#a54e4e"),
    ("jerky_fish", "鱼干", "Fish Jerky", "#6f9a9d"),
    ("jerky_zombie", "僵尸肉干", "Zombie Jerky", "#5c7a4d"),
    ("jerky_blueslime", "黏胶液滴", "Blue Slime Jerky", "#4a9ea3"),
    ("jerky_blood", "凝固血滴", "Blood Jerky", "#7e2e31"),
]):
    add_item(jid, zh, en, "minecraft:beef", 64, bowl_tex(col, 520 + i), "minecraft:item/generated")
add_item("diamond_apple", "钻石苹果", "Diamond Apple", "minecraft:apple", 64, generic_item_tex("gem", "#4ca8aa", "#c6f3f4", "#236568", 530))
add_item("golden_head", "黄金头颅", "Golden Head", "minecraft:golden_apple", 64, armor_tex("helmet", "#d9b038", 531))

# --- Curios, armor, traveler gear ---
add_item("knapsack", "背包", "Knapsack", "minecraft:bundle", 1, generic_item_tex("cloth", "#8a6a4a", "#d1ae82", "#3e2a18", 540))
add_item("potion_launcher", "药水发射器", "Potion Launcher", "minecraft:crossbow", 1, lambda: tool_icon("crossbow", ("#5d646c", "#aab2ba", "#2c3036")), "minecraft:item/handheld")
add_item("creative_modifier", "创造工具强化槽", "Creative Modifier", "minecraft:nether_star", 64, generic_item_tex("gem", "#7ad1ff", "#ffffff", "#2d6c99", 541))
for iid, zh, en, kind, col in [
    ("wood_helmet", "木头盔", "Wooden Helmet", "helmet", "#8a6a3d"),
    ("wood_chestplate", "木胸甲", "Wooden Chestplate", "chest", "#8a6a3d"),
    ("wood_leggings", "木护腿", "Wooden Leggings", "legs", "#8a6a3d"),
    ("wood_boots", "木靴子", "Wooden Boots", "boots", "#8a6a3d"),
    ("travel_goggles", "旅行者护目镜", "Traveller's Goggles", "goggles", "#b58a3f"),
    ("travel_vest", "旅行者马甲", "Traveller's Vest", "vest", "#6f5a3e"),
    ("travel_wings", "旅行者之翼", "Traveller's Wings", "wings", "#c7b08a"),
    ("travel_boots", "旅行者靴子", "Traveller's Boots", "boots", "#6d563b"),
    ("travel_gloves", "旅行者手套", "Traveller's Gloves", "gloves", "#7f6245"),
    ("travel_belt", "旅行者腰带", "Traveller's Belt", "belt", "#6e4e2f"),
]:
    tmpl = {"helmet":"minecraft:leather_helmet","chest":"minecraft:leather_chestplate","legs":"minecraft:leather_leggings",
            "boots":"minecraft:leather_boots"}.get(kind, "minecraft:paper")
    add_item(iid, zh, en, tmpl, 1, armor_tex(kind, col, 550))

# --- Heart canisters, oreberries, bowstrings, fletchings, ammo ---
add_item("heart_canister_empty", "心之容器外壳", "Empty Heart Canister", "minecraft:glass_bottle", 64, canister_tex("#a8a8a8", False))
for cid, zh, en, col in [
    ("red", "红心容器", "Red Heart Canister", "#b53d3d"),
    ("yellow", "黄心容器", "Yellow Heart Canister", "#d6b23e"),
    ("green", "绿心容器", "Green Heart Canister", "#4a9a4a"),
]:
    add_item(f"{cid}_heart_canister", zh, en, "minecraft:glass_bottle", 64, canister_tex(col, True))
for i, (oid, zh, en, col) in enumerate([
    ("iron_oreberry", "铁矿莓", "Iron Oreberry", "#c2a36d"),
    ("gold_oreberry", "金矿莓", "Gold Oreberry", "#d8b64d"),
    ("copper_oreberry", "铜矿莓", "Copper Oreberry", "#c37c45"),
    ("tin_oreberry", "锡矿莓", "Tin Oreberry", "#b7c2c6"),
    ("aluminum_oreberry", "铝矿莓", "Aluminum Oreberry", "#d0d7da"),
    ("essence_oreberry", "浓缩精华莓", "Essence Berry", "#8d63c9"),
]):
    add_item(oid, zh, en, "minecraft:sweet_berries", 64, generic_item_tex("berry", col, "#f0e2c2", "#3d3328", 570 + i))
for bid, zh, en, col in [
    ("bowstring", "弓弦", "Bowstring", "#d8d0c0"),
    ("enchanted_bowstring", "附魔弓弦", "Enchanted Bowstring", "#9b7ad8"),
    ("fiery_bowstring", "火焰弓弦", "Fiery Bowstring", "#e07832"),
]:
    add_item(bid, zh, en, "minecraft:string", 64, generic_item_tex("cloth", col, "#ffffff", "#5e5548", 580))
for fid, zh, en, col in [
    ("fletching_feather", "羽毛箭羽", "Feather Fletching", "#e8e4da"),
    ("fletching_leaf", "树叶箭羽", "Leaf Fletching", "#5d9649"),
    ("fletching_slime", "史莱姆箭羽", "Slime Fletching", "#6ab565"),
    ("fletching_blueslime", "蓝史莱姆箭羽", "Blue Slime Fletching", "#4da9ae"),
    ("fletching_slimeleaf", "史莱姆树叶箭羽", "Slimeleaf Fletching", "#4f9a78"),
]:
    add_item(fid, zh, en, "minecraft:feather", 64, generic_item_tex("cloth", col, "#f2f2e8", "#3c4a30", 590))
for aid, zh, en, kind in [
    ("arrow_ammo", "箭矢", "Arrow", "arrow"),
    ("bolt_ammo", "弩箭", "Bolt", "bolt"),
    ("glass_arrows", "玻璃箭", "Glass Arrow", "arrow"),
    ("shuriken", "回旋镖", "Shuriken", "shuriken"),
    ("throwing_knife", "飞刀", "Throwing Knife", "knife"),
    ("javelin", "标枪", "Javelin", "spear"),
    ("boneana", "骨香蕉", "Boneana", "boomerang"),
]:
    add_item(aid, zh, en, "minecraft:arrow" if "arrow" in aid or aid in ("bolt_ammo",) else "minecraft:iron_ingot", 64,
             lambda k=kind: part_tex("arrowhead" if k in ("arrow","bolt") else ("knife" if k=="knife" else "shard"), ("#c7c7c7","#ffffff","#6a6a6a"), 610))

# ---------------------------------------------------------------------------
# Material-specific tools (19 TC1 materials x 21 tool types)
# ---------------------------------------------------------------------------
MATERIALS = [
    ("wood", "木", "Wood", "#9c7a48", "#d8b47b", "#5d4224", 97, 0.0, 350, 350, 0),
    ("stone", "石", "Stone", "#7f7f7f", "#bdbdbd", "#4a4a4a", 131, 1.0, 400, 400, 1),
    ("iron", "铁", "Iron", "#d6d6d6", "#ffffff", "#8b8b8b", 250, 2.0, 600, 600, 2),
    ("flint", "燧石", "Flint", "#4b4b4f", "#8a8a92", "#26262a", 171, 2.0, 525, 525, 1),
    ("cactus", "仙人掌", "Cactus", "#2f7d32", "#6ec16f", "#17441a", 150, 2.0, 500, 500, 1),
    ("bone", "骨头", "Bone", "#dfd9bd", "#fbf7e2", "#9b9475", 200, 1.0, 400, 400, 1),
    ("obsidian", "黑曜石", "Obsidian", "#3a2660", "#916bd6", "#1d1233", 89, 2.0, 700, 700, 3),
    ("netherrack", "地狱岩", "Netherrack", "#7a2b2b", "#b54d4d", "#451616", 131, 1.0, 400, 400, 2),
    ("slime", "史莱姆", "Slime", "#62b15e", "#a8e3a1", "#2f6d2d", 500, 0.0, 150, 150, 0),
    ("paper", "纸", "Paper", "#ede8d6", "#ffffff", "#b2aa90", 30, 0.0, 200, 200, 0),
    ("cobalt", "钴", "Cobalt", "#2c74d0", "#a8dcff", "#123663", 800, 3.0, 1400, 1400, 4),
    ("ardite", "阿迪特", "Ardite", "#a53b16", "#e07a44", "#5e1e0b", 500, 3.0, 800, 800, 4),
    ("manyullyn", "玛玉灵", "Manyullyn", "#5b3396", "#d0b0f5", "#2a1647", 1200, 4.0, 900, 900, 5),
    ("copper", "铜", "Copper", "#c56a2b", "#f0a35f", "#713914", 180, 2.0, 500, 500, 1),
    ("bronze", "青铜", "Bronze", "#b98247", "#e6b87a", "#6d4822", 550, 2.0, 800, 800, 2),
    ("alumite", "耐酸铝", "Alumite", "#c783b6", "#ffc5ec", "#734568", 700, 3.0, 800, 800, 4),
    ("steel", "钢", "Steel", "#8d949c", "#d6dce3", "#4e555c", 750, 4.0, 1000, 1000, 4),
    ("blueslime", "蓝史莱姆", "Blue Slime", "#4ba9ae", "#97e2e4", "#246267", 1200, 0.0, 150, 150, 0),
    ("pigiron", "生铁", "Pig Iron", "#c98582", "#f2b3ae", "#7a4a48", 250, 2.0, 600, 600, 3),
]

TOOL_TYPES = [
    ("pickaxe", "镐", "Pickaxe", "minecraft:iron_pickaxe", "pickaxe", 1.0, 1.0, -2.8),
    ("shovel", "铲", "Shovel", "minecraft:iron_shovel", "shovel", 1.0, 0.5, -3.0),
    ("hatchet", "手斧", "Hatchet", "minecraft:iron_axe", "hatchet", 1.0, 3.0, -3.1),
    ("broadsword", "大剑", "Broadsword", "minecraft:iron_sword", "broadsword", 1.15, 4.0, -2.4),
    ("longsword", "长剑", "Longsword", "minecraft:iron_sword", "longsword", 1.1, 4.5, -2.6),
    ("rapier", "西洋剑", "Rapier", "minecraft:iron_sword", "rapier", 0.9, 2.5, -2.2),
    ("dagger", "匕首", "Dagger", "minecraft:iron_sword", "dagger", 0.85, 1.5, -1.9),
    ("cutlass", "弯刀", "Cutlass", "minecraft:iron_sword", "cutlass", 1.05, 3.5, -2.6),
    ("frypan", "煎锅", "Frying Pan", "minecraft:iron_shovel", "frypan", 1.2, 3.0, -3.0),
    ("battlesign", "战斗牌子", "Battle Sign", "minecraft:iron_sword", "battlesign", 1.0, 2.0, -2.8),
    ("mattock", "鹤嘴锄", "Mattock", "minecraft:iron_axe", "mattock", 1.0, 2.0, -2.8),
    ("chisel", "凿子", "Chisel", "minecraft:iron_hoe", "chisel", 0.9, 1.0, -2.6),
    ("lumberaxe", "伐木斧", "Lumber Axe", "minecraft:iron_axe", "lumberaxe", 1.4, 5.0, -3.3),
    ("cleaver", "劈刀", "Cleaver", "minecraft:iron_sword", "cleaver", 1.3, 5.0, -3.0),
    ("scythe", "镰刀", "Scythe", "minecraft:iron_hoe", "scythe", 1.1, 3.0, -3.0),
    ("excavator", "开掘铲", "Excavator", "minecraft:iron_shovel", "excavator", 1.5, 2.0, -3.3),
    ("hammer", "锤", "Hammer", "minecraft:iron_pickaxe", "hammer", 1.7, 5.0, -3.3),
    ("battleaxe", "战斧", "Battle Axe", "minecraft:iron_axe", "battleaxe", 1.35, 4.5, -3.2),
    ("shortbow", "短弓", "Shortbow", "minecraft:bow", "shortbow", 0.8, 0.0, -1.8),
    ("longbow", "长弓", "Longbow", "minecraft:bow", "longbow", 0.9, 0.0, -1.8),
    ("crossbow", "弩", "Crossbow", "minecraft:crossbow", "crossbow", 0.95, 0.0, -1.8),
]

RUST_TOOLS = []
for mat in MATERIALS:
    mid, zh, en, bc, hc, lc, dur, dmg, speed, _sp, harvest = mat
    handle = ("#8a6a3d", "#b08d58", "#4d3517")
    pal = (bc, hc, lc)
    for t in TOOL_TYPES:
        tid, zh_t, en_t, template, kind, durf, atk_add, atk_speed = t
        iid = f"{mid}_{tid}"
        assert iid not in {i[0] for i in base.ITEMS}, f"duplicate item {iid}"
        assert iid not in {x[0] for x in base.TOOLS}, f"duplicate tool {iid}"
        max_damage = max(16, int(round(dur * durf)))
        attack = round(dmg + atk_add, 2)
        comps = {
            "minecraft:max_damage": max_damage,
            "minecraft:attribute_modifiers": [
                {"type": "minecraft:attack_damage", "id": "minecraft:base_attack_damage", "amount": attack,
                 "operation": "add_value", "slot": "mainhand"},
                {"type": "minecraft:attack_speed", "id": "minecraft:base_attack_speed", "amount": atk_speed,
                 "operation": "add_value", "slot": "mainhand"},
            ],
        }
        base.TOOLS.append((iid, f"{zh}{zh_t}", f"{en} {en_t}", template, iid, "minecraft:item/handheld", 1, comps))
        base.ITEM_TEXTURES[iid] = lambda k=kind, p=pal, h=handle: tool_icon(k, p, h)
        RUST_TOOLS.append((iid, template, max_damage, attack, atk_speed))

# ---------------------------------------------------------------------------
# Rebuild derived tables and generate all assets
# ---------------------------------------------------------------------------
base.BLOCK_IDS = [b[0] for b in base.BLOCKS]
base.ITEM_IDS = [i[0] for i in base.ITEMS] + [t[0] for t in base.TOOLS]
base.BLOCK_ITEM_SET = set(base.BLOCK_IDS)
base.TOOL_ITEM_SET = {t[0] for t in base.TOOLS}

# Make sure every block/item has a texture function
for bid, *_ in base.BLOCKS:
    assert bid in base.BLOCK_TEXTURES, f"missing block texture {bid}"
for iid, *_ in base.ITEMS:
    assert iid in base.ITEM_TEXTURES, f"missing item texture {iid}"
for t in base.TOOLS:
    assert t[0] in base.ITEM_TEXTURES, f"missing tool texture {t[0]}"

# Generate Rust content tables consumed by lib.rs
def rust_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'

rust = []
rust.append("// Generated by tools/gen_tc1_assets.py. Do not edit by hand.\n")
rust.append("pub const TC1_BLOCKS: &[(&str, &str, f32, f32, u8, bool, &str)] = &[\n")
for bid, zh, en, template, props, tex, parent in base.BLOCKS[17:]:
    if bid.endswith("_slab") or bid.startswith("wool_slab_"):
        template = "minecraft:stone_slab"
    rust.append("    (%s, %s, %.1f, %.1f, %d, %s, %s),\n" % (
        rust_str(bid), rust_str(template), props.get("hardness", 3.0), props.get("explosion_resistance", 6.0),
        props.get("light", 0), "true" if props.get("requires_tool") else "false", rust_str(props["sounds"])))
rust.append("];\n\n")
rust.append("pub const TC1_ITEMS: &[(&str, &str, u8)] = &[\n")
for iid, zh, en, template, parent, stack in base.ITEMS[25:]:
    rust.append("    (%s, %s, %d),\n" % (rust_str(iid), rust_str(template), stack))
rust.append("];\n\n")
rust.append("pub const TC1_TOOLS: &[(&str, &str, i32, f64, f64)] = &[\n")
for iid, template, dur, attack, speed in RUST_TOOLS:
    rust.append("    (%s, %s, %d, %.2f, %.2f),\n" % (rust_str(iid), rust_str(template), dur, attack, speed))
rust.append("];\n")
(ROOT / "src" / "tc1_content.rs").write_text("".join(rust), encoding="utf-8")


# ---------------------------------------------------------------------------
# Enhanced vanilla-style models and extra gameplay
# ---------------------------------------------------------------------------

def _face_all(tex):
    return {d: {"texture": tex} for d in ("north", "south", "east", "west", "up", "down")}


def _el(frm, to, tex):
    return {"from": list(frm), "to": list(to), "faces": _face_all(tex)}


def _cube(tex):
    return _el((0, 0, 0), (16, 16, 16), tex)


def machine_model(bid):
    """Custom voxel models for the core Tinkers machines, built from vanilla cuboids."""
    t = f"{base.NS}:block/{bid}"
    b = f"{base.NS}:block/seared_bricks"
    st = f"{base.NS}:block/seared_stone"
    gl = f"{base.NS}:block/seared_glass"
    wood = f"{base.NS}:block/part_builder"
    iron = f"{base.NS}:block/tinker_anvil"
    tex = {"particle": t, "main": t, "brick": b, "stone": st, "glass": gl, "wood": wood, "iron": iron}
    els = []
    if bid == "seared_controller":
        els = [
            _el((0, 0, 0), (16, 16, 16), "#brick"),
            _el((-0.12, -0.12, -0.12), (16.12, 2.2, 16.12), "#stone"),
            _el((-0.12, 13.8, -0.12), (16.12, 16.12, 16.12), "#stone"),
            _el((2, 2.6, -0.18), (14, 13.4, 0.8), "#main"),
            _el((5.5, 5.5, -0.34), (10.5, 10.5, -0.15), "#stone"),
            _el((5.2, 5.2, -0.42), (10.8, 10.8, -0.3), "#main"),
        ]
    elif bid == "seared_tank":
        els = [
            _el((0, 0, 0), (16, 2, 16), "#brick"),
            _el((0, 14, 0), (16, 16, 16), "#brick"),
            _el((0, 2, 0), (2, 14, 2), "#brick"), _el((14, 2, 0), (16, 14, 2), "#brick"),
            _el((0, 2, 14), (2, 14, 16), "#brick"), _el((14, 2, 14), (16, 14, 16), "#brick"),
            _el((2, 3, 2), (14, 13, 14), "#glass"),
            _el((3, 4, 3), (13, 12, 13), "#main"),
        ]
    elif bid == "seared_drain":
        els = [
            _el((0, 0, 0), (16, 16, 16), "#brick"),
            _el((2, 2, -0.18), (14, 14, 0.8), "#main"),
            _el((4.5, 4.5, -0.36), (11.5, 11.5, -0.15), "#stone"),
            _el((5.5, 5.5, -0.46), (10.5, 10.5, -0.34), "#main"),
            _el((6, 0.4, -0.36), (10, 4.6, -0.15), "#stone"),
            _el((-0.4, 6, 5), (0.9, 10, 11), "#stone"),
            _el((15.1, 6, 5), (16.4, 10, 11), "#stone"),
        ]
    elif bid == "seared_faucet":
        els = [
            _el((2, 10, 2), (14, 16, 14), "#brick"),
            _el((5, 12, 0), (11, 15, 2), "#main"),
            _el((6, 6, 0), (10, 12, 4), "#stone"),
            _el((7, 3, 0), (9, 7, 2), "#main"),
        ]
    elif bid == "casting_table":
        els = [
            _el((0, 7, 0), (16, 10, 16), "#main"),
            _el((1, 0, 1), (4, 7, 4), "#brick"), _el((12, 0, 1), (15, 7, 4), "#brick"),
            _el((1, 0, 12), (4, 7, 15), "#brick"), _el((12, 0, 12), (15, 7, 15), "#brick"),
            _el((3, 10, 3), (13, 11, 13), "#stone"),
        ]
    elif bid == "casting_basin":
        els = [
            _el((1, 0, 1), (15, 5, 15), "#brick"),
            _el((1, 5, 1), (15, 9, 3), "#main"), _el((1, 5, 13), (15, 9, 15), "#main"),
            _el((1, 5, 3), (3, 9, 13), "#main"), _el((13, 5, 3), (15, 9, 13), "#main"),
            _el((3, 5, 3), (13, 6, 13), "#main"),
        ]
    elif bid in ("part_builder", "tinker_station", "crafting_station", "stencil_table"):
        h = 11 if bid == "tinker_station" else 7
        els = [
            _el((0, h, 0), (16, h + 3, 16), "#main"),
            _el((1, 0, 1), (4, h, 4), "#wood"), _el((12, 0, 1), (15, h, 4), "#wood"),
            _el((1, 0, 12), (4, h, 15), "#wood"), _el((12, 0, 12), (15, h, 15), "#wood"),
            _el((3, h + 3, 3), (13, h + 3.6, 13), "#wood"),
            _el((2, h + 3.6, 2), (14, h + 4.2, 14), "#main"),
        ]
    elif bid == "tinker_anvil":
        els = [
            _el((2, 0, 2), (14, 4, 14), "#iron"),
            _el((5, 4, 5), (11, 10, 11), "#iron"),
            _el((1, 10, 1), (15, 14, 15), "#main"),
            _el((0, 14, 0), (16, 16, 16), "#iron"),
        ]
    elif bid == "tool_forge":
        els = [
            _el((0, 10, 0), (16, 14, 16), "#main"),
            _el((0, 0, 0), (3, 10, 3), "#brick"), _el((13, 0, 0), (16, 10, 3), "#brick"),
            _el((0, 0, 13), (3, 10, 16), "#brick"), _el((13, 0, 13), (16, 10, 16), "#brick"),
            _el((2, 14, 2), (14, 15, 14), "#iron"),
            _el((3, 8, 3), (13, 10, 13), "#stone"),
        ]
    elif bid == "pattern_chest":
        els = [
            _el((1, 0, 1), (15, 8, 15), "#main"),
            _el((1, 8, 1), (15, 13, 15), "#main"),
            _el((2, 13, 2), (14, 14, 14), "#wood"),
            _el((6, 7, 0), (10, 10, 1), "#iron"),
        ]
    elif bid == "drying_rack":
        els = [
            _el((1, 0, 3), (3, 12, 5), "#wood"), _el((13, 0, 3), (15, 12, 5), "#wood"),
            _el((1, 0, 11), (3, 12, 13), "#wood"), _el((13, 0, 11), (15, 12, 13), "#wood"),
            _el((0, 11, 2), (16, 12.5, 14), "#main"),
            _el((2, 6, 7), (14, 7, 9), "#wood"),
        ]
    elif bid in ("casting_channel", "slime_channel", "blood_channel"):
        els = [
            _el((0, 0, 0), (16, 2, 16), "#main"),
            _el((0, 2, 0), (16, 5, 2), "#stone"), _el((0, 2, 14), (16, 5, 16), "#stone"),
            _el((0, 2, 2), (2, 5, 14), "#stone"), _el((14, 2, 2), (16, 5, 14), "#stone"),
            _el((2, 2, 2), (14, 2.5, 14), "#main"),
        ]
    elif bid == "slime_pad":
        els = [_el((0, 0, 0), (16, 4, 16), "#main"), _el((2, 4, 2), (14, 4.5, 14), "#main")]
    elif bid in ("seared_window", "seared_gauge", "seared_glass"):
        els = [
            _el((0, 0, 0), (16, 16, 16), "#brick"),
            _el((2, 2, -0.18), (14, 14, 0.6), "#main"),
            _el((2, 2, 15.4), (14, 14, 16.18), "#main"),
        ]
    elif bid in ("seared_cobblestone", "seared_paver", "seared_road", "seared_square_bricks",
                 "seared_creeper_bricks", "clear_glass", "soul_glass", "soul_glass_pure"):
        return None
    else:
        return None
    return {"textures": tex, "elements": els}


def gen_models_enhanced():
    def is_slab_block(bid):
        return bid.endswith("_slab") or bid.startswith("wool_slab_")

    for (bid, zh, en, template, props, tex, parent) in base.BLOCKS:
        if is_slab_block(bid):
            base.write_json(base.ROOT / "assets" / base.NS / "blockstates" / f"{bid}.json", {
                "variants": {
                    "type=bottom": {"model": f"{base.NS}:block/{bid}"},
                    "type=top": {"model": f"{base.NS}:block/{bid}", "x": 180},
                    "type=double": {"model": f"{base.NS}:block/{bid}_double"},
                }
            })
            t = f"{base.NS}:block/{tex}"
            base.write_json(base.ROOT / "assets" / base.NS / "models" / "block" / f"{bid}.json",
                            {"parent": "minecraft:block/slab",
                             "textures": {"bottom": t, "top": t, "side": t, "particle": t}})
            base.write_json(base.ROOT / "assets" / base.NS / "models" / "block" / f"{bid}_double.json",
                            {"parent": "minecraft:block/cube_all", "textures": {"all": t}})
            base.write_json(base.ROOT / "assets" / base.NS / "items" / f"{bid}.json",
                            {"model": {"type": "minecraft:model", "model": f"{base.NS}:block/{bid}"}})
            continue
        base.write_json(base.ROOT / "assets" / base.NS / "blockstates" / f"{bid}.json",
                        {"variants": {"": {"model": f"{base.NS}:block/{bid}"}}})
        model = machine_model(bid)
        if model is None:
            t = f"{base.NS}:block/{tex}"
            if bid.startswith("slime_sapling"):
                model = {"parent": "minecraft:block/cross", "textures": {"cross": t}, "render_type": "minecraft:cutout"}
            else:
                model = {"parent": "minecraft:block/cube_all", "textures": {"all": t}}
                if ("glass" in bid) or template == "minecraft:glass":
                    model["render_type"] = "minecraft:translucent"
                elif bid.startswith("slime_leaves") or bid == "punji" or bid.endswith("_oreberry_bush"):
                    model["render_type"] = "minecraft:cutout_mipped"
        base.write_json(base.ROOT / "assets" / base.NS / "models" / "block" / f"{bid}.json", model)
        base.write_json(base.ROOT / "assets" / base.NS / "items" / f"{bid}.json",
                        {"model": {"type": "minecraft:model", "model": f"{base.NS}:block/{bid}"}})
    for (iid, zh, en, template, parent, max_stack) in base.ITEMS:
        base.write_json(base.ROOT / "assets" / base.NS / "models" / "item" / f"{iid}.json",
                        {"parent": parent, "textures": {"layer0": f"{base.NS}:item/{iid}"}})
        base.write_json(base.ROOT / "assets" / base.NS / "items" / f"{iid}.json",
                        {"model": {"type": "minecraft:model", "model": f"{base.NS}:item/{iid}"}})
    for (tid, zh, en, template, tex, parent, max_stack, comps) in base.TOOLS:
        base.write_json(base.ROOT / "assets" / base.NS / "models" / "item" / f"{tid}.json",
                        {"parent": parent, "textures": {"layer0": f"{base.NS}:item/{tid}"}})
        base.write_json(base.ROOT / "assets" / base.NS / "items" / f"{tid}.json",
                        {"model": {"type": "minecraft:model", "model": f"{base.NS}:item/{tid}"}})


def gen_worldgen():
    """Natural ore generation with rarity tiers: rarer ores spawn at lower layers."""
    NS = base.NS

    def write(path, obj):
        base.write_json(base.ROOT / "data" / path, obj)

    # Each rarity owns a strictly lower height band than the tier below it.
    OW_BANDS = {
        "common": (32, 128),
        "uncommon": (0, 64),
        "rare": (-32, 32),
        "epic": (-64, 0),
    }
    NETHER_BANDS = {
        "common": (32, 112),
        "uncommon": (16, 64),
        "rare": (0, 32),
        "epic": (0, 16),
    }
    # (ore, rarity, count, size, discard_chance)
    overworld = [
        ("copper_ore", "common", 12, 28, 0.0),
        ("tin_ore", "common", 10, 24, 0.0),
        ("aluminum_ore", "common", 10, 22, 0.0),
        ("iron_gravel_ore", "common", 9, 18, 0.15),
        ("copper_gravel_ore", "common", 9, 18, 0.15),
        ("tin_gravel_ore", "common", 9, 16, 0.15),
        ("aluminum_gravel_ore", "common", 9, 16, 0.15),
        ("gold_gravel_ore", "uncommon", 7, 14, 0.15),
        ("ardite_ore", "rare", 6, 14, 0.0),
        ("cobalt_ore", "epic", 5, 12, 0.0),
    ]
    nether = [
        ("nether_slag", "common", 10, 16, 0.0),
        ("nether_cobalt", "uncommon", 8, 18, 0.0),
        ("nether_ardite", "rare", 5, 14, 0.0),
    ]

    def add_overworld(name, rarity, size, count, discard):
        ymin, ymax = OW_BANDS[rarity]
        feat = {
            "type": "minecraft:ore", "size": size,
            "discard_chance_on_air_exposure": discard,
            "targets": [
                {"target": {"predicate_type": "minecraft:tag_match", "tag": "minecraft:stone_ore_replaceables"},
                 "state": f"{NS}:{name}"},
                {"target": {"predicate_type": "minecraft:tag_match", "tag": "minecraft:deepslate_ore_replaceables"},
                 "state": f"{NS}:{name}"},
            ],
        }
        write(f"{NS}/worldgen/feature/ore_{name.replace('_ore', '')}.json", feat)
        placed = {
            "feature": f"{NS}:ore_{name.replace('_ore', '')}",
            "placement": [
                {"type": "minecraft:count", "count": count},
                {"type": "minecraft:in_square"},
                {"type": "minecraft:height_range", "height": {"type": "minecraft:uniform",
                    "min_inclusive": {"absolute": ymin}, "max_inclusive": {"absolute": ymax}}},
                {"type": "minecraft:biome"},
            ],
        }
        write(f"{NS}/worldgen/placed_feature/ore_{name.replace('_ore', '')}.json", placed)
        write(f"{NS}/neoforge/biome_modifier/add_{name.replace('_ore', '')}.json", {
            "type": "neoforge:add_features",
            "biomes": "#minecraft:is_overworld",
            "features": f"{NS}:ore_{name.replace('_ore', '')}",
            "step": "underground_ores",
        })

    def add_nether(name, rarity, size, count):
        ymin, ymax = NETHER_BANDS[rarity]
        key = name.replace("nether_", "")
        feat = {
            "type": "minecraft:ore", "size": size, "discard_chance_on_air_exposure": 0.0,
            "targets": [{"target": {"predicate_type": "minecraft:block_match", "block": "minecraft:netherrack"},
                         "state": f"{NS}:{name}"}],
        }
        write(f"{NS}/worldgen/feature/ore_{key}_nether.json", feat)
        placed = {
            "feature": f"{NS}:ore_{key}_nether",
            "placement": [
                {"type": "minecraft:count", "count": count},
                {"type": "minecraft:in_square"},
                {"type": "minecraft:height_range", "height": {"type": "minecraft:uniform",
                    "min_inclusive": {"absolute": ymin}, "max_inclusive": {"absolute": ymax}}},
                {"type": "minecraft:biome"},
            ],
        }
        write(f"{NS}/worldgen/placed_feature/ore_{key}_nether.json", placed)
        write(f"{NS}/neoforge/biome_modifier/add_{name}.json", {
            "type": "neoforge:add_features", "biomes": "#minecraft:is_nether",
            "features": f"{NS}:ore_{key}_nether", "step": "underground_ores",
        })

    for name, rarity, count, size, discard in overworld:
        add_overworld(name, rarity, size, count, discard)
    for name, rarity, count, size, discard in nether:
        add_nether(name, rarity, size, count)


def gen_advancements():
    """Generate the Tinkers advancement tree (JSON data + Rust data-pack hook table)."""
    NS = base.NS

    def inv(items):
        return {
            "trigger": "minecraft:inventory_changed",
            "conditions": {"items": [{"items": items}]},
        }

    def action(trigger):
        return {"trigger": f"{NS}:{trigger}"}

    def node(icon, parent, criteria, requirements=None, frame="task",
             toast=True, announce=True, background=None):
        adv = {
            "parent": f"{NS}:{parent}" if parent else None,
            "display": {
                "icon": {"id": f"{NS}:{icon}"},
                "title": {"translate": ""},
                "description": {"translate": ""},
                "frame": frame,
                "show_toast": toast,
                "announce_to_chat": announce,
            },
            "criteria": criteria,
        }
        if requirements is not None:
            adv["requirements"] = requirements
        if background:
            adv["display"]["background"] = background
        if not parent:
            adv.pop("parent")
        return adv

    specs = [
        ("root", None, "seared_bricks", "task", [
            ("joined", {"trigger": "minecraft:tick"}),
        ], None, "匠魂", "从一块焦黑砖开始，打造属于你的冶炼炉与工匠武器。",
         "Tinkers' Construct", "Start with a seared brick and forge your own smeltery and tinker tools.",
         False, False, f"{NS}:gui/advancements/backgrounds/seared"),
        ("seared_brick", "root", "seared_brick", "task", [
            ("has_brick", inv(f"{NS}:seared_brick")),
        ], None, "焦黑第一砖", "烧制或调合出第一块焦黑砖。",
         "First Seared Brick", "Smelt your first seared brick.", True, True, None),
        ("smeltery_controller", "seared_brick", "seared_controller", "goal", [
            ("has_controller", inv(f"{NS}:seared_controller")),
        ], None, "点燃熔炉", "合成冶炼炉控制器，开始搭建冶炼炉。",
         "Fired Up", "Craft a Smeltery Controller.", True, True, None),
        ("first_smelt", "smeltery_controller", "cobalt_ingot", "task", [
            ("smelted", action("smelt")),
        ], None, "第一炉熔炼", "用冶炼炉控制器把矿石或粗矿熔成金属锭。",
         "First Smelt", "Smelt an ore or raw ore into an ingot at a Smeltery Controller.", True, True, None),
        ("first_alloy", "first_smelt", "bronze_ingot", "goal", [
            ("has_alloy", inv([f"{NS}:bronze_ingot", f"{NS}:steel_ingot",
                               f"{NS}:alumite_ingot", f"{NS}:aluminum_brass_ingot"])),
        ], None, "合金的奥秘", "合成一种匠魂合金锭（青铜、钢、铝黄铜或耐酸铝）。",
         "Alloy Alchemy", "Craft a Tinkers alloy ingot: bronze, steel, aluminum brass or alumite.",
         True, True, None),
        ("casting_table", "smeltery_controller", "casting_table", "task", [
            ("has_casting", inv([f"{NS}:casting_table", f"{NS}:casting_basin"])),
        ], None, "铸造工坊", "获得铸造台或铸造盆。",
         "Casting Works", "Obtain a Casting Table or Casting Basin.", True, True, None),
        ("first_cast", "casting_table", "pickaxe_head_cast", "task", [
            ("casted", action("cast")),
        ], None, "灌注成型", "在铸造台或铸造盆中完成一次浇注。",
         "Pour and Cast", "Finish a cast in a Casting Table or Casting Basin.", True, True, None),
        ("part_builder", "root", "blank_pattern", "task", [
            ("part_crafted", action("part_builder")),
        ], None, "模具巧手", "用部件制造台加工出第一件工具部件。",
         "Pattern Crafting", "Craft your first tool part at a Part Builder.", True, True, None),
        ("toolsmith", "first_cast", "cobalt_pickaxe", "goal", [
            ("assembled", action("assemble")),
        ], None, "匠造成型", "在工匠站把工具头、手柄与配件组装成一件工具。",
         "Toolsmith", "Assemble a tool at a Tinker Station.", True, True, None),
        ("master_toolsmith", "toolsmith", "manyullyn_pickaxe", "challenge", [
            ("manyullyn_tool", inv([f"{NS}:manyullyn_{tid[0]}" for tid in TOOL_TYPES])),
        ], None, "玛玉灵宗师", "用玛玉灵打造任意一件工具。",
         "Manyullyn Master", "Forge any tool from Manyullyn.", True, True, None),
        ("mine_ore", "root", "copper_ore", "task", [
            ("mined_ore", action("mine_ore")),
        ], None, "矿脉回声", "在生存模式下开采任意一种匠魂矿石。",
         "Ore Echo", "Mine any Tinkers ore in survival.", True, True, None),
        ("cobalt_ore", "mine_ore", "raw_cobalt", "goal", [
            ("has_cobalt", inv([f"{NS}:raw_cobalt", f"{NS}:cobalt_ore", f"{NS}:cobalt_ingot"])),
        ], None, "钴蓝深处", "找到钴矿石、粗钴或钴锭。",
         "Cobalt Blue", "Find cobalt ore, raw cobalt, or a cobalt ingot.", True, True, None),
        ("nether_ore", "cobalt_ore", "nether_cobalt", "goal", [
            ("has_nether", inv([f"{NS}:nether_cobalt", f"{NS}:nether_ardite",
                                f"{NS}:nether_slag", f"{NS}:ardite_ore"])),
        ], None, "下界矿工", "在下界找到下界钴矿、下界阿迪特矿或下界熔渣。",
         "Nether Miner", "Find nether cobalt, ardite, or slag ore in the Nether.", True, True, None),
        ("manyullyn_ingot", "first_alloy", "manyullyn_ingot", "challenge", [
            ("has_manyullyn", inv(f"{NS}:manyullyn_ingot")),
        ], None, "玛玉灵之辉", "将钴与下界合金碎片熔合，炼成玛玉灵锭。",
         "Manyullyn Shine", "Forge a Manyullyn ingot from cobalt and netherite scrap.", True, True, None),
        ("heart_canister", "root", "red_heart_canister", "goal", [
            ("has_canister", inv([f"{NS}:heart_canister_empty", f"{NS}:red_heart_canister",
                                  f"{NS}:yellow_heart_canister", f"{NS}:green_heart_canister"])),
        ], None, "不灭之心", "获得任意一个心之容器。",
         "Undying Heart", "Obtain any heart canister.", True, True, None),
        ("traveler", "root", "travel_wings", "goal", [
            ("has_travel", inv([f"{NS}:travel_goggles", f"{NS}:travel_vest", f"{NS}:travel_wings",
                                f"{NS}:travel_boots", f"{NS}:travel_gloves", f"{NS}:travel_belt"])),
        ], None, "远行必备", "获得任意一件旅行者装备。",
         "Traveller's Kit", "Obtain any Traveller's gear.", True, True, None),
        ("tinker_manual", "root", "tinker_manual", "task", [
            ("has_manual", inv([f"{NS}:tinker_manual", f"{NS}:materials_and_you"])),
        ], None, "翻开匠魂手册", "获得匠魂手册或《匠宝典Ⅰ》。",
         "Open the Manual", "Obtain the Tinker's Manual or Materials and You.", True, True, None),
        ("bookworm", "tinker_manual", "materials_and_you_2", "challenge", [
            ("book_manual", inv(f"{NS}:tinker_manual")),
            ("book_materials", inv(f"{NS}:materials_and_you")),
            ("book_materials2", inv(f"{NS}:materials_and_you_2")),
            ("book_secrets", inv(f"{NS}:smeltery_secrets")),
            ("book_diary", inv(f"{NS}:tinkers_diary")),
            ("book_weaponry", inv(f"{NS}:tinkers_weaponry")),
        ], None, "博学匠人", "集齐全部六本匠魂书籍。",
         "Tinker Scholar", "Collect all six Tinkers books.", True, True, None),
        ("drying_rack", "root", "drying_rack", "task", [
            ("has_rack", inv(f"{NS}:drying_rack")),
        ], None, "风干架", "合成一个风干架。",
         "Drying Rack", "Craft a Drying Rack.", True, True, None),
        ("jerky", "drying_rack", "jerky_beef", "task", [
            ("dried", action("dry_food")),
            ("jerky_items", inv([f"{NS}:jerky_beef", f"{NS}:jerky_pork", f"{NS}:jerky_chicken",
                                 f"{NS}:jerky_mutton", f"{NS}:jerky_fish", f"{NS}:jerky_zombie",
                                 f"{NS}:jerky_blueslime", f"{NS}:jerky_blood"])),
        ], [["dried", "jerky_items"]], "风干风味", "用风干架把生肉、鱼或凝血制成肉干。",
         "Dried Delicacy", "Dry meat, fish, or blood into jerky on a Drying Rack.", True, True, None),
    ]

    lang_paths = {
        "zh": base.ROOT / "assets" / NS / "lang" / "zh_cn.json",
        "en": base.ROOT / "assets" / NS / "lang" / "en_us.json",
    }
    langs = {k: json.loads(v.read_text(encoding="utf-8")) for k, v in lang_paths.items()}
    adv_files = []
    for (key, parent, icon, frame, criteria, requirements, zh_t, zh_d, en_t, en_d,
         toast, announce, bg) in specs:
        items = dict(criteria)
        adv = node(icon, parent, items, requirements=requirements, frame=frame,
                   toast=toast, announce=announce, background=bg)
        adv["display"]["title"] = {"translate": f"advancements.{NS}.{key}.title"}
        adv["display"]["description"] = {"translate": f"advancements.{NS}.{key}.description"}
        out = base.ROOT / "data" / NS / "advancement" / f"{key}.json"
        base.write_json(out, adv)
        adv_files.append((f"advancement/{NS}:{key}", json.dumps(adv, ensure_ascii=False, separators=(",", ":"))))
        langs["zh"][f"advancements.{NS}.{key}.title"] = zh_t
        langs["zh"][f"advancements.{NS}.{key}.description"] = zh_d
        langs["en"][f"advancements.{NS}.{key}.title"] = en_t
        langs["en"][f"advancements.{NS}.{key}.description"] = en_d
    for k, path in lang_paths.items():
        base.write_json(path, langs[k])

    # Custom advancement-tree background tiled from the seared brick texture.
    brick = base.ROOT / "assets" / NS / "textures" / "block" / "seared_bricks.png"
    bg_path = base.ROOT / "assets" / NS / "textures" / "gui" / "advancements" / "backgrounds" / "seared.png"
    bg_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(brick) as im:
        tile = im.convert("RGBA").resize((16, 16), Image.Resampling.NEAREST)
        tile.save(bg_path)

    # Embed the same files for the data_pack_files hook (the runtime data tree
    # does not pick ordinary mod data/ files from the virtual resource layer).
    rust = ["// Generated by tools/gen_tc1_assets.py. Do not edit by hand.\n",
            "pub const ADVANCEMENT_FILES: &[(&str, &str)] = &[\n"]
    for path, text in adv_files:
        rust.append(f"    ({rust_str(path)}, r####\"{text}\"####),\n")
    rust.append("];\n")
    (base.ROOT / "src" / "tc_advancements.rs").write_text("".join(rust), encoding="utf-8")
    return len(adv_files)


def gen_extra_loot():
    def write_loot(bid, entries):
        base.write_json(base.ROOT / "data" / base.NS / "loot_table" / "blocks" / f"{bid}.json", {
            "type": "minecraft:block",
            "pools": [{"rolls": 1, "entries": entries,
                       "conditions": [{"condition": "minecraft:survives_explosion"}]}],
            "random_sequence": f"{base.NS}:blocks/{bid}",
        })
    for berry, bush in [
        ("iron_oreberry", "iron_oreberry_bush"), ("gold_oreberry", "gold_oreberry_bush"),
        ("copper_oreberry", "copper_oreberry_bush"), ("tin_oreberry", "tin_oreberry_bush"),
        ("aluminum_oreberry", "aluminum_oreberry_bush"), ("essence_oreberry", "essence_oreberry_bush"),
    ]:
        write_loot(bush, [{"type": "minecraft:item", "name": f"{base.NS}:{berry}", "functions": [
            {"function": "minecraft:set_count", "count": {"type": "minecraft:uniform", "min": 1, "max": 2}}]}])
    write_loot("slime_leaves_blue", [
        {"type": "minecraft:alternatives", "children": [
            {"type": "minecraft:item", "name": f"{base.NS}:slime_sapling_blue",
             "conditions": [{"condition": "minecraft:random_chance", "chance": 0.05}]},
            {"type": "minecraft:item", "name": f"{base.NS}:slime_leaves_blue"},
        ]}
    ])


def gen_extra_recipes():
    NS = base.NS
    I = lambda p: f"minecraft:{p}" if ":" not in p else p
    M = lambda p: f"{NS}:{p}"
    shaped, shapeless, smelting = base.shaped, base.shapeless, base.smelting

    # Ores -> ingots / nuggets
    for ore, out, xp in [
        ("copper_ore", "copper_ingot", 0.6), ("tin_ore", "tin_ingot", 0.5),
        ("aluminum_ore", "aluminum_ingot", 0.5), ("ardite_ore", "ardite_ingot", 0.8),
        ("nether_cobalt", "cobalt_ingot", 0.8), ("nether_ardite", "ardite_ingot", 0.8),
        ("copper_gravel_ore", "copper_ingot", 0.3), ("tin_gravel_ore", "tin_ingot", 0.3),
        ("aluminum_gravel_ore", "aluminum_ingot", 0.3), ("iron_gravel_ore", "iron_ingot", 0.3),
        ("gold_gravel_ore", "gold_ingot", 0.3),
    ]:
        smelting(f"tc1_smelt_{ore}", M(ore), I(out) if out in ("iron_ingot", "gold_ingot") else M(out), xp)
    smelting("tc1_smelt_nether_slag", M("nether_slag"), M("slag"), 0.2)

    # Ingot / nugget / block conversions
    metal = {
        "cobalt": ("cobalt_ingot", "cobalt_nugget", "cobalt_block"),
        "manyullyn": ("manyullyn_ingot", "manyullyn_nugget", "manyullyn_block"),
        "ardite": ("ardite_ingot", "ardite_nugget", "ardite_block"),
        "copper": ("copper_ingot", "copper_nugget", "copper_block"),
        "tin": ("tin_ingot", "tin_nugget", "tin_block"),
        "aluminum": ("aluminum_ingot", "aluminum_nugget", "aluminum_block"),
        "bronze": ("bronze_ingot", "bronze_nugget", "bronze_block"),
        "aluminum_brass": ("aluminum_brass_ingot", "aluminum_brass_nugget", "aluminum_brass_block"),
        "alumite": ("alumite_ingot", "alumite_nugget", "alumite_block"),
        "steel": ("steel_ingot", "steel_nugget", "steel_block"),
        "obsidian": ("obsidian_ingot", "obsidian_nugget", None),
        "pig_iron": ("pig_iron_ingot", "pig_iron_nugget", None),
    }
    for key, (ingot, nugget, block) in metal.items():
        if block:
            shaped(f"tc1_block_{key}", ["III", "III", "III"], {"I": M(ingot)}, M(block))
            shapeless(f"tc1_{key}_from_block", [M(block)], M(ingot), 9)
        shapeless(f"tc1_{key}_nuggets", [M(ingot)], M(nugget), 9)
        shapeless(f"tc1_{key}_ingot_from_nuggets", [M(nugget)] * 9, M(ingot))

    # Alloys / material crafts
    shapeless("tc1_bronze_alloy", [M("copper_ingot"), M("copper_ingot"), M("tin_ingot")], M("bronze_ingot"), 3)
    shapeless("tc1_aluminum_brass_alloy", [M("aluminum_ingot"), M("copper_ingot")], M("aluminum_brass_ingot"), 2)
    shapeless("tc1_alumite_alloy", [M("aluminum_ingot"), M("aluminum_ingot"), M("obsidian_ingot")], M("alumite_ingot"), 2)
    shapeless("tc1_steel_alloy", [I("iron_ingot"), I("coal")], M("steel_ingot"), 1)
    shapeless("tc1_pig_iron_alloy", [I("iron_ingot"), I("porkchop")], M("pig_iron_ingot"), 1)
    shapeless("tc1_ardite_from_nether", [M("nether_ardite")], M("ardite_ingot"), 2)
    shapeless("tc1_cobalt_from_nether", [M("nether_cobalt")], M("cobalt_ingot"), 2)

    # Books / manuals
    for bid, ing in [
        ("materials_and_you", "seared_brick"), ("materials_and_you_2", "paper_stack"),
        ("smeltery_secrets", "seared_bricks"), ("tinkers_diary", "blank_pattern"),
        ("tinkers_weaponry", "arrowhead"),
    ]:
        shapeless(f"tc1_{bid}", [I("book"), M(ing)] if ing != "paper_stack" else [I("book"), M("paper_stack")], M(bid))

    # Smeltery / stations / glass / slime blocks
    shapeless("tc1_seared_cobblestone", [M("seared_stone"), I("cobblestone")], M("seared_cobblestone"), 2)
    shapeless("tc1_seared_paver", [M("seared_bricks"), I("stone")], M("seared_paver"), 2)
    shapeless("tc1_seared_road", [M("seared_stone"), I("gravel")], M("seared_road"), 2)
    shapeless("tc1_seared_square", [M("seared_bricks"), I("stone_bricks")], M("seared_square_bricks"), 2)
    shapeless("tc1_seared_creeper", [M("seared_bricks"), I("gunpowder")], M("seared_creeper_bricks"), 2)
    shapeless("tc1_seared_window", [M("seared_glass"), M("seared_bricks")], M("seared_window"))
    shapeless("tc1_seared_gauge", [M("seared_glass"), M("seared_brick")], M("seared_gauge"))
    shapeless("tc1_casting_channel", [M("seared_bricks"), I("bucket")], M("casting_channel"), 2)
    shapeless("tc1_seared_faucet", [M("seared_brick"), I("iron_ingot")], M("seared_faucet"), 2)
    shapeless("tc1_tool_forge", [M("tinker_station"), I("iron_block")], M("tool_forge"))
    shapeless("tc1_crafting_station", [I("crafting_table"), I("oak_planks")], M("crafting_station"))
    shapeless("tc1_pattern_chest", [I("chest"), I("oak_planks")], M("pattern_chest"))
    shapeless("tc1_stencil_table", [M("part_builder"), I("oak_planks")], M("stencil_table"))
    shapeless("tc1_drying_rack", [I("stick"), I("stick"), I("stick")], M("drying_rack"))
    shapeless("tc1_clear_glass", [I("glass"), M("seared_brick")], M("clear_glass"), 2)
    shapeless("tc1_soul_glass", [M("clear_glass"), I("soul_sand")], M("soul_glass"), 2)
    shapeless("tc1_soul_glass_pure", [M("soul_glass"), I("glass")], M("soul_glass_pure"), 2)
    shapeless("tc1_glue_block", [M("glue_ball")] * 9, M("glue_block"))
    shapeless("tc1_meat_block", [M("bacon")] * 9, M("meat_block"))
    for key, ball in [("blue", "blue_slime_crystal"), ("green", "slime_crystal")]:
        shapeless(f"tc1_{key}_congealed", [M(ball)] * 9, M(f"{key}_congealed_slime"))
    shapeless("tc1_purple_congealed", [M("blue_slime_crystal"), M("slime_crystal"), I("amethyst_shard")], M("purple_congealed_slime"))
    shapeless("tc1_slime_channel", [M("green_congealed_slime"), M("green_congealed_slime"), I("bucket")], M("slime_channel"))
    shapeless("tc1_blood_channel", [M("coagulated_blood"), M("coagulated_blood"), I("bucket")], M("blood_channel"))
    shapeless("tc1_slime_pad", [M("green_congealed_slime"), I("slime_ball")], M("slime_pad"), 2)
    base.shaped("tc1_slime_explosive", ["SSS", "SGS", "SSS"], {"S": M("blue_slime_crystal"), "G": I("gunpowder")}, M("slime_explosive"))
    shapeless("tc1_punji", [I("bamboo"), I("bamboo"), I("stick")], M("punji"), 2)
    shaped("tc1_stone_torch", ["C", "S"], {"C": I("coal"), "S": M("seared_stone")}, M("stone_torch"), 2)
    shaped("tc1_wooden_rail", ["S S", "SSS", "S S"], {"S": I("stick")}, M("wooden_rail"), 4)
    shapeless("tc1_stone_ladder", [M("seared_stone"), I("stick"), I("stick")], M("stone_ladder"), 2)
    shaped("tc1_landmine", [" S ", "SRS", "SSS"], {"S": M("seared_bricks"), "R": I("redstone")}, M("landmine"))

    # Stained glass + panes from glass and dye
    dyes = {"white": "white_dye", "orange": "orange_dye", "magenta": "magenta_dye",
            "light_blue": "light_blue_dye", "yellow": "yellow_dye", "lime": "lime_dye",
            "pink": "pink_dye", "gray": "gray_dye", "light_gray": "light_gray_dye",
            "cyan": "cyan_dye", "purple": "purple_dye", "blue": "blue_dye",
            "brown": "brown_dye", "green": "green_dye", "red": "red_dye", "black": "black_dye"}
    for cid, dye in dyes.items():
        shapeless(f"tc1_stained_glass_{cid}", [M("clear_glass"), I(dye)], M(f"stained_glass_{cid}"), 2)
        shaped(f"tc1_stained_pane_{cid}", ["GGG", "GGG"], {"G": M(f"stained_glass_{cid}")}, M(f"stained_glass_pane_{cid}"), 16)

    # Patterns: blank pattern + representative material
    pattern_mats = {
        "tool_rod": "stick", "pickaxe_head": "iron_ingot", "shovel_head": "iron_ingot", "axe_head": "iron_ingot",
        "sword_blade": "iron_ingot", "large_guard": "iron_ingot", "medium_guard": "iron_ingot",
        "crossbar": "iron_ingot", "binding": "string", "frypan_head": "iron_ingot", "sign_head": "iron_ingot",
        "knife_blade": "iron_ingot", "chisel_head": "iron_ingot", "tough_rod": "bone",
        "tough_binding": "string", "large_plate": "iron_ingot", "broad_axe_head": "iron_ingot",
        "scythe_blade": "iron_ingot", "excavator_head": "iron_ingot", "large_sword_blade": "iron_ingot",
        "hammer_head": "iron_ingot", "full_guard": "iron_ingot", "bowstring": "string",
        "fletching": "feather", "arrowhead": "flint", "shuriken_part": "iron_ingot",
        "crossbow_limb": "stick", "crossbow_body": "stick", "bow_limb": "stick", "gear": "iron_ingot",
    }
    for pname, mat in pattern_mats.items():
        shapeless(f"tc1_pattern_{pname}", [M("blank_pattern"), I(mat)], M(f"pattern_{pname}"))

    # Casts: blank cast + part
    part_for = {"pickaxe_head": "pickaxe_head", "shovel_head": "shovel_head", "axe_head": "axe_head",
                "sword_blade": "sword_blade", "large_guard": "wide_guard", "medium_guard": "medium_guard",
                "crossbar": "crossbar", "binding": "binding", "frypan_head": "frypan_head",
                "sign_head": "sign_head", "knife_blade": "knife_blade", "chisel_head": "chisel_head",
                "tough_rod": "tough_handle", "tough_binding": "tough_binding", "large_plate": "large_plate",
                "broad_axe_head": "broad_axe_head", "scythe_blade": "scythe_blade",
                "excavator_head": "excavator_head", "large_sword_blade": "large_sword_blade",
                "hammer_head": "hammer_head", "full_guard": "full_guard", "bowstring": "bowstring",
                "fletching": "fletching_feather", "arrowhead": "arrowhead", "shuriken_part": "shuriken_cast",
                "crossbow_limb": "crossbow_limb_part", "crossbow_body": "crossbow_body_part",
                "bow_limb": "bow_limb_part", "gear": "tool_shard"}
    shapeless("tc1_blank_cast", [M("blank_pattern"), I("clay_ball")], M("blank_cast"))
    for cname, part in part_for.items():
        cast_item = "shuriken_cast" if cname == "shuriken_part" else f"{cname}_cast"
        shapeless(f"tc1_cast_{cname}", [M("blank_cast"), I("gold_ingot"), M(part)], M(cast_item))
    for cname, part in [("ingot", "copper_ingot"), ("gem", "silky_jewel"), ("nugget", "copper_nugget")]:
        shapeless(f"tc1_cast_{cname}", [M("blank_cast"), I("gold_ingot"), M(part)], M(f"{cname}_cast"))

    # All 399 material tools -> shapeless crafting-table recipes (parts + material token)
    mat_token = {
        "wood": I("oak_planks"), "stone": I("cobblestone"), "iron": I("iron_ingot"),
        "flint": I("flint"), "cactus": I("cactus"), "bone": I("bone"),
        "obsidian": M("obsidian_ingot"), "netherrack": I("netherrack"),
        "slime": M("slime_crystal"), "paper": M("paper_stack"),
        "cobalt": M("cobalt_ingot"), "ardite": M("ardite_ingot"), "manyullyn": M("manyullyn_ingot"),
        "copper": M("copper_ingot"), "bronze": M("bronze_ingot"), "alumite": M("alumite_ingot"),
        "steel": M("steel_ingot"), "blueslime": M("blue_slime_crystal"), "pigiron": M("pig_iron_ingot"),
    }
    tool_parts = {
        "pickaxe": ["pickaxe_head", "tool_handle", "binding"],
        "shovel": ["shovel_head", "tool_handle"],
        "hatchet": ["axe_head", "tool_handle"],
        "broadsword": ["sword_blade", "wide_guard", "tool_handle"],
        "longsword": ["sword_blade", "medium_guard", "tool_handle"],
        "rapier": ["sword_blade", "crossbar", "tool_handle"],
        "dagger": ["knife_blade", "crossbar", "tool_handle"],
        "cutlass": ["sword_blade", "wide_guard", "tool_handle"],
        "frypan": ["frypan_head", "tool_handle"],
        "battlesign": ["sign_head", "tool_handle"],
        "mattock": ["axe_head", "shovel_head", "tool_handle"],
        "chisel": ["chisel_head", "tool_handle"],
        "lumberaxe": ["broad_axe_head", "tough_handle", "large_plate"],
        "cleaver": ["large_sword_blade", "full_guard", "tough_handle"],
        "scythe": ["scythe_blade", "tough_handle", "large_plate"],
        "excavator": ["excavator_head", "tough_handle", "large_plate"],
        "hammer": ["hammer_head", "tough_handle", "large_plate"],
        "battleaxe": ["broad_axe_head", "tough_handle", "wide_guard"],
        "shortbow": ["bow_limb_part", "bowstring", "tool_handle"],
        "longbow": ["bow_limb_part", "bow_limb_part", "bowstring", "large_plate"],
        "crossbow": ["crossbow_limb_part", "crossbow_body_part", "bowstring", "tool_handle"],
    }
    for mat in MATERIALS:
        mid = mat[0]
        for kind, parts in tool_parts.items():
            ings = [M(p) for p in parts] + [mat_token[mid]]
            if kind in ("shortbow", "longbow", "crossbow"):
                ing = [I("stick"), M("bowstring"), mat_token[mid]]
            else:
                ing = ings[:5]
            shapeless(f"tc1_{mid}_{kind}", ing, M(f"{mid}_{kind}"))

    # Functional misc recipes
    shapeless("tc1_diamond_apple", [I("apple"), I("diamond"), I("diamond"), I("diamond"), I("diamond")], M("diamond_apple"))
    shapeless("tc1_heart_canister_empty", [I("glass"), I("iron_ingot"), I("iron_ingot")], M("heart_canister_empty"))
    shapeless("tc1_red_heart", [M("heart_canister_empty"), I("redstone_block"), I("apple")], M("red_heart_canister"))
    shapeless("tc1_yellow_heart", [M("red_heart_canister"), I("gold_block"), I("apple")], M("yellow_heart_canister"))
    shapeless("tc1_green_heart", [M("yellow_heart_canister"), I("diamond_block"), I("apple")], M("green_heart_canister"))
    shapeless("tc1_knapsack", [I("leather"), I("leather"), I("string")], M("knapsack"))
    shapeless("tc1_potion_launcher", [I("crossbow"), M("crossbar"), I("iron_ingot")], M("potion_launcher"))
    shapeless("tc1_creative_modifier", [I("nether_star"), M("creative_modifier")], M("creative_modifier"))
# Generate textures/models/lang/loot/tab
base.gen_textures()
# Use the genuine Tinkers' Construct 1.7.10 item artwork (16x16/32x32 originals)
# instead of the hand-drawn placeholders: see tools/apply_original_textures.py.
from apply_original_textures import apply_all as apply_original_item_textures
apply_original_item_textures()
gen_models_enhanced()
base.gen_lang()
base.gen_loot()
gen_extra_loot()
base.gen_tags_and_tab()
gen_extra_recipes()
gen_worldgen()
ADV_COUNT = gen_advancements()
print(f"TC1 content generated: {len(base.BLOCKS)} blocks, {len(base.ITEMS)} items, {len(base.TOOLS)} tools")
