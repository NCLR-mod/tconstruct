#!/usr/bin/env python3
"""Generate the Tinkers' Construct (匠魂) mod assets, data files, and pixel-art textures.

Run from the project root: python3 tools/gen_assets.py
"""
from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
NS = "tconstruct"

# ---------------------------------------------------------------------------
# Content tables
# ---------------------------------------------------------------------------

# id, zh, en, template, props, texture, model_parent
BLOCKS = [
    ("seared_bricks", "焦黑砖块", "Seared Bricks", "minecraft:stone",
     {"hardness": 3.5, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "seared_bricks", "minecraft:block/cube_all"),
    ("seared_stone", "焦黑石", "Seared Stone", "minecraft:stone",
     {"hardness": 3.0, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "seared_stone", "minecraft:block/cube_all"),
    ("seared_cracked_bricks", "裂纹焦黑砖块", "Cracked Seared Bricks", "minecraft:stone",
     {"hardness": 3.5, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "seared_cracked_bricks", "minecraft:block/cube_all"),
    ("seared_fancy_bricks", "精致焦黑砖块", "Fancy Seared Bricks", "minecraft:stone",
     {"hardness": 3.5, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "seared_fancy_bricks", "minecraft:block/cube_all"),
    ("seared_triangle_bricks", "三角焦黑砖块", "Triangle Seared Bricks", "minecraft:stone",
     {"hardness": 3.5, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "seared_triangle_bricks", "minecraft:block/cube_all"),
    ("seared_glass", "焦黑玻璃", "Seared Glass", "minecraft:glass",
     {"hardness": 0.4, "explosion_resistance": 0.3, "sounds": "minecraft:glass"},
     "seared_glass", "minecraft:block/cube_all"),
    ("seared_controller", "冶炼炉控制器", "Smeltery Controller", "minecraft:stone",
     {"hardness": 4.0, "explosion_resistance": 8.0, "light": 7, "requires_tool": True, "sounds": "minecraft:stone"},
     "seared_controller", "minecraft:block/cube_all"),
    ("seared_drain", "排液口", "Seared Drain", "minecraft:stone",
     {"hardness": 3.5, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "seared_drain", "minecraft:block/cube_all"),
    ("seared_tank", "焦黑储罐", "Seared Tank", "minecraft:stone",
     {"hardness": 3.5, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "seared_tank", "minecraft:block/cube_all"),
    ("casting_table", "铸造台", "Casting Table", "minecraft:stone",
     {"hardness": 3.5, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "casting_table", "minecraft:block/cube_all"),
    ("casting_basin", "铸造盆", "Casting Basin", "minecraft:stone",
     {"hardness": 3.5, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "casting_basin", "minecraft:block/cube_all"),
    ("part_builder", "部件制造台", "Part Builder", "minecraft:stone",
     {"hardness": 3.0, "explosion_resistance": 6.0, "sounds": "minecraft:oak_planks"},
     "part_builder", "minecraft:block/cube_all"),
    ("tinker_station", "工匠站", "Tinker Station", "minecraft:stone",
     {"hardness": 3.0, "explosion_resistance": 6.0, "sounds": "minecraft:oak_planks"},
     "tinker_station", "minecraft:block/cube_all"),
    ("tinker_anvil", "工匠砧", "Tinker Anvil", "minecraft:iron_block",
     {"hardness": 5.0, "explosion_resistance": 12.0, "requires_tool": True, "sounds": "minecraft:anvil"},
     "tinker_anvil", "minecraft:block/cube_all"),
    ("cobalt_ore", "钴矿石", "Cobalt Ore", "minecraft:stone",
     {"hardness": 3.0, "explosion_resistance": 3.0, "requires_tool": True, "sounds": "minecraft:stone"},
     "cobalt_ore", "minecraft:block/cube_all"),
    ("cobalt_block", "钴块", "Block of Cobalt", "minecraft:iron_block",
     {"hardness": 5.0, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:iron_block"},
     "cobalt_block", "minecraft:block/cube_all"),
    ("manyullyn_block", "玛玉灵块", "Block of Manyullyn", "minecraft:iron_block",
     {"hardness": 8.0, "explosion_resistance": 12.0, "requires_tool": True, "sounds": "minecraft:iron_block"},
     "manyullyn_block", "minecraft:block/cube_all"),
]
BLOCK_IDS = [b[0] for b in BLOCKS]

# id, zh, en, template, texture, parent, max_stack, extra components (JSON-able)
TOOLS = [
    ("pickaxe", "工匠镐", "Tinker Pickaxe", "minecraft:iron_pickaxe", "pickaxe", "minecraft:item/handheld", 1,
     {"minecraft:max_damage": 1250,
      "minecraft:attribute_modifiers": [
          {"type": "minecraft:attack_damage", "id": "minecraft:base_attack_damage", "amount": 2.0,
           "operation": "add_value", "slot": "mainhand"},
          {"type": "minecraft:attack_speed", "id": "minecraft:base_attack_speed", "amount": -2.8,
           "operation": "add_value", "slot": "mainhand"},
      ]}),
    ("shovel", "工匠铲", "Tinker Shovel", "minecraft:iron_shovel", "shovel", "minecraft:item/handheld", 1,
     {"minecraft:max_damage": 1250,
      "minecraft:attribute_modifiers": [
          {"type": "minecraft:attack_damage", "id": "minecraft:base_attack_damage", "amount": 1.5,
           "operation": "add_value", "slot": "mainhand"},
          {"type": "minecraft:attack_speed", "id": "minecraft:base_attack_speed", "amount": -3.0,
           "operation": "add_value", "slot": "mainhand"},
      ]}),
    ("axe", "工匠斧", "Tinker Axe", "minecraft:iron_axe", "axe", "minecraft:item/handheld", 1,
     {"minecraft:max_damage": 1250,
      "minecraft:attribute_modifiers": [
          {"type": "minecraft:attack_damage", "id": "minecraft:base_attack_damage", "amount": 6.0,
           "operation": "add_value", "slot": "mainhand"},
          {"type": "minecraft:attack_speed", "id": "minecraft:base_attack_speed", "amount": -3.1,
           "operation": "add_value", "slot": "mainhand"},
      ]}),
    ("broad_sword", "工匠宽剑", "Tinker Broadsword", "minecraft:iron_sword", "broad_sword", "minecraft:item/handheld", 1,
     {"minecraft:max_damage": 1400,
      "minecraft:attribute_modifiers": [
          {"type": "minecraft:attack_damage", "id": "minecraft:base_attack_damage", "amount": 7.0,
           "operation": "add_value", "slot": "mainhand"},
          {"type": "minecraft:attack_speed", "id": "minecraft:base_attack_speed", "amount": -2.4,
           "operation": "add_value", "slot": "mainhand"},
      ]}),
    ("sledge_hammer", "工匠锤", "Tinker Sledge Hammer", "minecraft:iron_pickaxe", "sledge_hammer", "minecraft:item/handheld", 1,
     {"minecraft:max_damage": 1600,
      "minecraft:attribute_modifiers": [
          {"type": "minecraft:attack_damage", "id": "minecraft:base_attack_damage", "amount": 8.0,
           "operation": "add_value", "slot": "mainhand"},
          {"type": "minecraft:attack_speed", "id": "minecraft:base_attack_speed", "amount": -3.3,
           "operation": "add_value", "slot": "mainhand"},
      ]}),
    ("excavator", "工匠大铲", "Tinker Excavator", "minecraft:iron_shovel", "excavator", "minecraft:item/handheld", 1,
     {"minecraft:max_damage": 1400,
      "minecraft:attribute_modifiers": [
          {"type": "minecraft:attack_damage", "id": "minecraft:base_attack_damage", "amount": 5.0,
           "operation": "add_value", "slot": "mainhand"},
          {"type": "minecraft:attack_speed", "id": "minecraft:base_attack_speed", "amount": -3.3,
           "operation": "add_value", "slot": "mainhand"},
      ]}),
]

# id, zh, en, template, parent ("minecraft:item/generated"/"handheld"), max_stack
ITEMS = [
    ("grout", "焦黑泥浆", "Grout", "minecraft:clay_ball", "minecraft:item/generated", 64),
    ("seared_brick", "焦黑砖", "Seared Brick", "minecraft:brick", "minecraft:item/generated", 64),
    ("cobalt_ingot", "钴锭", "Cobalt Ingot", "minecraft:iron_ingot", "minecraft:item/generated", 64),
    ("manyullyn_ingot", "玛玉灵锭", "Manyullyn Ingot", "minecraft:netherite_ingot", "minecraft:item/generated", 64),
    ("raw_cobalt", "粗钴", "Raw Cobalt", "minecraft:raw_iron", "minecraft:item/generated", 64),
    ("cobalt_nugget", "钴粒", "Cobalt Nugget", "minecraft:iron_nugget", "minecraft:item/generated", 64),
    ("manyullyn_nugget", "玛玉灵粒", "Manyullyn Nugget", "minecraft:iron_nugget", "minecraft:item/generated", 64),
    ("slag", "焦黑熔渣", "Slag", "minecraft:clay_ball", "minecraft:item/generated", 64),
    ("sky_slime_ball", "天蓝粘液球", "Sky Slimeball", "minecraft:slime_ball", "minecraft:item/generated", 64),
    ("earth_slime_ball", "大地粘液球", "Earth Slimeball", "minecraft:slime_ball", "minecraft:item/generated", 64),
    ("blank_pattern", "空白模具", "Blank Pattern", "minecraft:paper", "minecraft:item/generated", 64),
    ("pickaxe_head_cast", "镐头铸模", "Pickaxe Head Cast", "minecraft:gold_ingot", "minecraft:item/generated", 16),
    ("sword_blade_cast", "剑刃铸模", "Sword Blade Cast", "minecraft:gold_ingot", "minecraft:item/generated", 16),
    ("tool_handle_cast", "手柄铸模", "Tool Handle Cast", "minecraft:gold_ingot", "minecraft:item/generated", 16),
    ("pickaxe_head", "镐头", "Pickaxe Head", "minecraft:iron_ingot", "minecraft:item/generated", 64),
    ("shovel_head", "铲头", "Shovel Head", "minecraft:iron_ingot", "minecraft:item/generated", 64),
    ("axe_head", "斧头", "Axe Head", "minecraft:iron_ingot", "minecraft:item/generated", 64),
    ("sword_blade", "剑刃", "Sword Blade", "minecraft:iron_ingot", "minecraft:item/generated", 64),
    ("hammer_head", "锤头", "Hammer Head", "minecraft:iron_ingot", "minecraft:item/generated", 64),
    ("large_plate", "大板", "Large Plate", "minecraft:iron_ingot", "minecraft:item/generated", 64),
    ("tool_handle", "工具柄", "Tool Handle", "minecraft:stick", "minecraft:item/handheld", 64),
    ("tough_handle", "坚韧手柄", "Tough Handle", "minecraft:stick", "minecraft:item/handheld", 64),
    ("binding", "绑定结", "Binding", "minecraft:string", "minecraft:item/generated", 64),
    ("wide_guard", "宽护手", "Wide Guard", "minecraft:iron_ingot", "minecraft:item/generated", 64),
    ("tinker_manual", "匠魂手册", "Tinker's Manual", "minecraft:book", "minecraft:item/generated", 1),
]
ITEM_IDS = [i[0] for i in ITEMS] + [t[0] for t in TOOLS]
BLOCK_ITEM_SET = set(BLOCK_IDS)
TOOL_ITEM_SET = {t[0] for t in TOOLS}


# ---------------------------------------------------------------------------
# Pixel-art texture helpers
# ---------------------------------------------------------------------------

def hex_rgba(h: str, a: int = 255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def shade(c, delta):
    return (max(0, min(255, c[0] + delta)), max(0, min(255, c[1] + delta)),
            max(0, min(255, c[2] + delta)), c[3])


def img_new(fill=None):
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    if fill is not None:
        ImageDraw.Draw(im).rectangle([0, 0, 15, 15], fill=fill)
    return im


def put(px, x, y, c):
    if 0 <= x < 16 and 0 <= y < 16:
        px[x, y] = c


def noise(im, colors, seed=1, prob=0.35):
    rnd = random.Random(seed)
    px = im.load()
    for y in range(16):
        for x in range(16):
            if rnd.random() < prob:
                px[x, y] = rnd.choice(colors)


def bricks(seed=1, base="#3d2922", mortar="#1b1311", hi="#5a3c31", lo="#2a1c18"):
    im = img_new(hex_rgba(base))
    px = im.load()
    rnd = random.Random(seed)
    b, m, h, l = map(hex_rgba, (base, mortar, hi, lo))
    for y in range(16):
        # mortar horizontal every 4 rows
        if y % 4 == 3:
            for x in range(16):
                px[x, y] = m
            continue
        row = y // 4
        off = 0 if row % 2 == 0 else 4
        for x in range(16):
            if (x + off) % 8 == 7:
                px[x, y] = m
                continue
            n = rnd.random()
            if y % 4 == 0 and n < 0.5:
                px[x, y] = h
            elif y % 4 == 2 and n < 0.25:
                px[x, y] = l
            else:
                px[x, y] = shade(b, rnd.randint(-6, 6))
    return im


def tex_seared_bricks():
    return bricks(11)


def tex_seared_stone():
    im = img_new(hex_rgba("#36302c"))
    noise(im, [hex_rgba("#423a35"), hex_rgba("#2c2622"), hex_rgba("#3b332e")], seed=2, prob=0.6)
    px = im.load()
    for i in range(16):
        if i in (3, 7, 12):
            put(px, i, (i * 5) % 16, hex_rgba("#231e1b"))
        if i in (5, 10, 14):
            put(px, (i * 3) % 16, i, hex_rgba("#4b423c"))
    return im


def tex_seared_cracked_bricks():
    im = bricks(12)
    d = ImageDraw.Draw(im)
    crack = hex_rgba("#120d0c")
    pts = [(3, 1), (4, 2), (4, 4), (5, 5), (7, 6), (8, 8), (10, 9), (11, 11), (12, 14)]
    for a, b in zip(pts, pts[1:]):
        d.line([a, b], fill=crack)
    d.line([(8, 8), (6, 10), (5, 13)], fill=crack)
    d.line([(4, 4), (2, 5), (1, 8)], fill=crack)
    return im


def tex_seared_fancy_bricks():
    im = bricks(13, base="#3a2720", hi="#6b4a3c")
    d = ImageDraw.Draw(im)
    gold = hex_rgba("#c79a45")
    dark = hex_rgba("#1e1512")
    for cx, cy in [(3, 1), (11, 1), (7, 5), (3, 9), (11, 9), (7, 13)]:
        d.rectangle([cx, cy, cx + 1, cy + 1], fill=dark)
        d.point((cx, cy), fill=gold)
    for x in range(16):
        if x % 8 == 3:
            d.point((x, 14), fill=hex_rgba("#5d3f33"))
    return im


def tex_seared_triangle_bricks():
    im = bricks(14, base="#37251f")
    d = ImageDraw.Draw(im)
    hi = hex_rgba("#6e4d3e")
    lo = hex_rgba("#211714")
    for cx in (2, 10):
        for cy in (0, 8):
            d.polygon([(cx, cy + 2), (cx + 2, cy + 2), (cx + 1, cy)], fill=hi)
            d.polygon([(cx + 3, cy + 5), (cx + 5, cy + 5), (cx + 4, cy + 7)], fill=lo)
    for cx in (6, 14):
        d.polygon([(cx, 8), (cx + 2, 8), (cx + 1, 6)], fill=lo)
    return im


def tex_seared_glass():
    im = img_new((40, 68, 72, 185))
    px = im.load()
    rnd = random.Random(15)
    for y in range(16):
        for x in range(16):
            edge = x in (0, 15) or y in (0, 15)
            frame = x in (0, 1, 14, 15) or y in (0, 1, 14, 15)
            if frame:
                px[x, y] = (27, 19, 17, 255) if (x + y) % 3 else (61, 41, 34, 255)
            else:
                px[x, y] = (40 + rnd.randint(0, 8), 70 + rnd.randint(0, 10), 76 + rnd.randint(0, 10), 185)
    d = ImageDraw.Draw(im)
    d.line([(4, 11), (9, 4)], fill=(150, 220, 225, 210))
    d.line([(6, 12), (11, 5)], fill=(110, 190, 200, 170))
    return im


def tex_seared_controller():
    im = bricks(16)
    d = ImageDraw.Draw(im)
    d.rectangle([2, 2, 13, 13], fill=hex_rgba("#1c1513"), outline=hex_rgba("#6a5145"))
    d.rectangle([3, 3, 12, 12], outline=hex_rgba("#3d2c25"))
    # glowing furnace window
    d.rectangle([4, 5, 6, 11], fill=hex_rgba("#e07a1f"))
    d.rectangle([4, 9, 6, 11], fill=hex_rgba("#ffd35a"))
    d.point((5, 9), fill=hex_rgba("#fff2b0"))
    d.rectangle([8, 5, 8, 11], fill=hex_rgba("#8a4a18"))
    d.rectangle([10, 5, 11, 8], fill=hex_rgba("#c4611c"))
    d.point((11, 9), fill=hex_rgba("#ffcf55"))
    d.rectangle([10, 10, 11, 11], fill=hex_rgba("#5a3418"))
    return im


def tex_seared_drain():
    im = bricks(17)
    d = ImageDraw.Draw(im)
    d.ellipse([3, 3, 12, 12], fill=hex_rgba("#655349"), outline=hex_rgba("#241a16"))
    d.ellipse([5, 5, 10, 10], fill=hex_rgba("#17100e"))
    d.ellipse([6, 6, 9, 9], fill=hex_rgba("#0a0706"))
    d.arc([4, 4, 11, 11], 190, 300, fill=hex_rgba("#a38574"))
    d.rectangle([7, 12, 8, 14], fill=hex_rgba("#e07a1f"))
    return im


def tex_seared_tank():
    im = bricks(18)
    d = ImageDraw.Draw(im)
    d.rectangle([3, 2, 12, 13], fill=hex_rgba("#1a1311"), outline=hex_rgba("#6a5145"))
    for y in range(4, 12):
        for x in range(5, 11):
            t = (y - 4) / 8.0
            c = (int(50 + 30 * (1 - t)), int(150 + 40 * (1 - t)), int(190 + 35 * (1 - t)), 255)
            d.point((x, y), fill=c)
    d.line([(6, 9), (9, 5)], fill=(190, 235, 245, 255))
    d.rectangle([3, 4, 12, 4], fill=hex_rgba("#8a6b57"))
    d.rectangle([3, 11, 12, 11], fill=hex_rgba("#8a6b57"))
    return im


def tex_casting_table():
    im = bricks(19, base="#2c211d")
    d = ImageDraw.Draw(im)
    d.rectangle([1, 1, 14, 14], fill=hex_rgba("#4b3a31"), outline=hex_rgba("#1b1311"))
    d.rectangle([3, 3, 12, 12], fill=hex_rgba("#241b17"))
    d.rectangle([4, 4, 11, 11], fill=hex_rgba("#16100e"))
    d.line([(4, 4), (11, 4)], fill=hex_rgba("#0d0908"))
    d.line([(4, 11), (11, 11)], fill=hex_rgba("#6b5647"))
    d.point((4, 5), fill=hex_rgba("#8a6b57"))
    d.point((11, 10), fill=hex_rgba("#8a6b57"))
    return im


def tex_casting_basin():
    im = bricks(20, base="#33241f")
    d = ImageDraw.Draw(im)
    d.rectangle([2, 2, 13, 13], fill=hex_rgba("#4b3a31"), outline=hex_rgba("#1b1311"))
    d.ellipse([3, 3, 12, 12], fill=hex_rgba("#191210"), outline=hex_rgba("#8a6b57"))
    d.ellipse([5, 5, 10, 10], fill=hex_rgba("#0e0907"))
    d.arc([4, 4, 11, 11], 200, 320, fill=hex_rgba("#c79a45"))
    d.point((6, 5), fill=hex_rgba("#5fa9cf"))
    return im


def planks(seed=21, base="#8a6a3d", dark="#5d4323", hi="#a98a58"):
    im = img_new(hex_rgba(base))
    px = im.load()
    rnd = random.Random(seed)
    b, dk, h = map(hex_rgba, (base, dark, hi))
    for y in range(16):
        if y % 4 == 3:
            for x in range(16):
                px[x, y] = dk
        else:
            for x in range(16):
                if rnd.random() < 0.15:
                    px[x, y] = h if rnd.random() < 0.5 else shade(b, -10)
                elif (x + y * 3) % 11 == 0:
                    px[x, y] = shade(b, -18)
    return im


def tex_part_builder():
    im = planks(22, base="#7d6038")
    d = ImageDraw.Draw(im)
    d.rectangle([2, 2, 13, 13], fill=hex_rgba("#5a4226"), outline=hex_rgba("#2f2111"))
    d.rectangle([3, 3, 12, 12], fill=hex_rgba("#8e6d3f"))
    # a pickaxe pattern drawn on the table
    metal = hex_rgba("#b8c1c9")
    dark = hex_rgba("#5a626b")
    d.line([(5, 10), (9, 6)], fill=hex_rgba("#3b2a17"), width=2)
    d.arc([6, 3, 12, 9], 200, 330, fill=metal, width=2)
    d.line([(7, 9), (10, 6)], fill=dark)
    d.rectangle([3, 12, 12, 12], fill=hex_rgba("#c79a45"))
    return im


def tex_tinker_station():
    im = planks(23, base="#6f5634")
    d = ImageDraw.Draw(im)
    d.rectangle([1, 5, 14, 10], fill=hex_rgba("#2f3237"), outline=hex_rgba("#121416"))
    d.rectangle([2, 6, 13, 7], fill=hex_rgba("#5d636b"))
    d.rectangle([3, 3, 12, 5], fill=hex_rgba("#434850"))
    d.rectangle([4, 2, 11, 3], fill=hex_rgba("#707883"))
    # blue gem in a metal socket
    d.rectangle([7, 6, 8, 8], fill=hex_rgba("#2f7fd6"))
    d.point((7, 6), fill=hex_rgba("#a8e0ff"))
    d.rectangle([1, 12, 14, 12], fill=hex_rgba("#2a1c10"))
    d.rectangle([2, 13, 5, 14], fill=hex_rgba("#4a3520"))
    d.rectangle([10, 13, 13, 14], fill=hex_rgba("#4a3520"))
    return im


def tex_tinker_anvil():
    im = img_new(hex_rgba("#3b4047"))
    px = im.load()
    rnd = random.Random(24)
    for y in range(16):
        for x in range(16):
            px[x, y] = shade((59, 64, 71, 255), rnd.randint(-8, 8))
    d = ImageDraw.Draw(im)
    d.rectangle([1, 2, 14, 5], fill=hex_rgba("#5c636d"))
    d.line([(1, 2), (14, 2)], fill=hex_rgba("#98a2ad"))
    d.rectangle([4, 6, 11, 10], fill=hex_rgba("#2b2f35"))
    d.rectangle([5, 11, 10, 14], fill=hex_rgba("#4b525b"))
    d.rectangle([3, 14, 12, 15], fill=hex_rgba("#23272c"))
    d.point((3, 4), fill=hex_rgba("#c8d2dc"))
    d.rectangle([6, 12, 9, 12], fill=hex_rgba("#31363c"))
    return im


def ore_texture(seed=25, base="#6f6f6f", speck=("#2f7fd6", "#8fd0ff", "#1b4f92")):
    im = img_new(hex_rgba(base))
    px = im.load()
    rnd = random.Random(seed)
    for y in range(16):
        for x in range(16):
            px[x, y] = shade((111, 111, 111, 255), rnd.randint(-14, 12))
    blobs = [(3, 3), (10, 4), (5, 9), (11, 11), (8, 6), (2, 12), (13, 7)]
    for cx, cy in blobs:
        for dx, dy in [(0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)]:
            if rnd.random() < 0.75:
                px[(cx + dx) % 16, (cy + dy) % 16] = hex_rgba(rnd.choice(speck))
        px[cx % 16, cy % 16] = hex_rgba(speck[1])
    return im


def metal_block(seed=26, base=(32, 82, 156), hi=(110, 175, 240), lo=(18, 48, 98), glint=(120, 220, 240)):
    im = img_new((*base, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 15, 15], outline=(*lo, 255))
    d.rectangle([1, 1, 14, 14], outline=shade((*base, 255), 18))
    d.line([(2, 2), (13, 2)], fill=(*hi, 255))
    d.line([(2, 2), (2, 13)], fill=(*hi, 255))
    d.line([(3, 13), (13, 13)], fill=(*lo, 255))
    d.line([(13, 3), (13, 13)], fill=(*lo, 255))
    # inner bevel
    d.rectangle([4, 4, 11, 11], outline=shade((*base, 255), -25))
    d.line([(5, 5), (10, 5)], fill=shade((*base, 255), 30))
    # rivets
    for cx, cy in [(3, 3), (12, 3), (3, 12), (12, 12)]:
        d.point((cx, cy), fill=(*hi, 255))
        d.point((cx + 1, cy + 1), fill=(*lo, 255))
    # glint
    d.line([(6, 9), (9, 6)], fill=(*glint, 180))
    return im


def tex_cobalt_block():
    return metal_block(base=(30, 78, 156), hi=(112, 178, 244), lo=(16, 44, 96), glint=(140, 225, 255))


def tex_manyullyn_block():
    return metal_block(base=(74, 42, 122), hi=(168, 112, 225), lo=(40, 20, 72), glint=(120, 225, 235))


BLOCK_TEXTURES = {
    "seared_bricks": tex_seared_bricks,
    "seared_stone": tex_seared_stone,
    "seared_cracked_bricks": tex_seared_cracked_bricks,
    "seared_fancy_bricks": tex_seared_fancy_bricks,
    "seared_triangle_bricks": tex_seared_triangle_bricks,
    "seared_glass": tex_seared_glass,
    "seared_controller": tex_seared_controller,
    "seared_drain": tex_seared_drain,
    "seared_tank": tex_seared_tank,
    "casting_table": tex_casting_table,
    "casting_basin": tex_casting_basin,
    "part_builder": tex_part_builder,
    "tinker_station": tex_tinker_station,
    "tinker_anvil": tex_tinker_anvil,
    "cobalt_ore": lambda: ore_texture(25),
    "cobalt_block": tex_cobalt_block,
    "manyullyn_block": tex_manyullyn_block,
}


# ---- item textures ---------------------------------------------------------

def blob(colors, seed=1, radius=5.2, center=(7.8, 7.8), outline=None, highlight=True):
    im = img_new()
    px = im.load()
    rnd = random.Random(seed)
    cols = [hex_rgba(c) for c in colors]
    for y in range(16):
        for x in range(16):
            dx, dy = x + 0.5 - center[0], y + 0.5 - center[1]
            r = math.hypot(dx, dy)
            if r <= radius - 0.3:
                px[x, y] = rnd.choice(cols)
            elif r <= radius + 0.35:
                px[x, y] = hex_rgba(outline) if outline else shade(cols[0], -45)
    if highlight:
        for (x, y) in [(5, 4), (6, 3), (7, 3), (4, 6)]:
            if px[x, y][3] > 0:
                px[x, y] = shade(cols[0], 60)
    return im


def ingot(colors, hi, lo, seed=1):
    im = img_new()
    d = ImageDraw.Draw(im)
    base, light, dark = map(hex_rgba, (colors, hi, lo))
    # ingot polygon
    d.polygon([(3, 10), (11, 10), (13, 6), (5, 6)], fill=base)
    d.polygon([(3, 10), (11, 10), (11, 12), (3, 12)], fill=dark)
    d.line([(5, 6), (13, 6)], fill=light)
    d.line([(5, 6), (3, 10)], fill=light)
    d.point((7, 7), fill=shade(light, 40))
    d.line([(6, 8), (10, 8)], fill=light)
    rnd = random.Random(seed)
    px = im.load()
    for y in range(6, 12):
        for x in range(3, 13):
            if px[x, y][3] and rnd.random() < 0.12:
                px[x, y] = shade(px[x, y], rnd.choice([-18, 18]))
    return im


def nugget(colors, hi, lo, seed=1):
    im = img_new()
    d = ImageDraw.Draw(im)
    base, light, dark = map(hex_rgba, (colors, hi, lo))
    d.ellipse([5, 6, 11, 11], fill=base, outline=dark)
    d.point((6, 7), fill=light)
    d.point((7, 7), fill=light)
    d.point((6, 8), fill=shade(light, -20))
    return im


def brick_item(base="#4a2f27", hi="#7a5142", lo="#241613", seed=1):
    im = img_new()
    d = ImageDraw.Draw(im)
    d.polygon([(2, 8), (11, 8), (14, 5), (5, 5)], fill=hex_rgba(base))
    d.polygon([(2, 8), (11, 8), (11, 11), (2, 11)], fill=hex_rgba(lo))
    d.polygon([(11, 8), (14, 5), (14, 8), (11, 11)], fill=shade(hex_rgba(base), -25))
    d.line([(5, 5), (14, 5)], fill=hex_rgba(hi))
    d.line([(2, 8), (11, 8)], fill=hex_rgba(hi))
    return im


def slab_item(colors, hi, lo, w=10, h=3, y=8):
    im = img_new()
    d = ImageDraw.Draw(im)
    x0 = (16 - w) // 2
    d.rectangle([x0, y, x0 + w - 1, y + h - 1], fill=hex_rgba(colors), outline=hex_rgba(lo))
    d.line([(x0 + 1, y), (x0 + w - 2, y)], fill=hex_rgba(hi))
    return im


def stick_item(base="#8a6a3d", hi="#b08d58", lo="#4d3517", thick=False):
    im = img_new()
    d = ImageDraw.Draw(im)
    if thick:
        d.line([(3, 13), (12, 4)], fill=hex_rgba(lo), width=4)
        d.line([(3, 12), (11, 4)], fill=hex_rgba(base), width=2)
        d.line([(4, 10), (9, 5)], fill=hex_rgba(hi))
    else:
        d.line([(2, 14), (13, 3)], fill=hex_rgba(lo), width=3)
        d.line([(2, 13), (12, 3)], fill=hex_rgba(base), width=2)
        d.line([(3, 11), (10, 4)], fill=hex_rgba(hi))
    return im


def string_item():
    im = img_new()
    d = ImageDraw.Draw(im)
    d.ellipse([4, 4, 11, 11], outline=hex_rgba("#d8d2c4"), width=2)
    d.ellipse([6, 6, 9, 9], outline=hex_rgba("#9a917f"))
    d.line([(11, 11), (13, 13)], fill=hex_rgba("#d8d2c4"), width=2)
    return im


def paper_item():
    im = img_new()
    d = ImageDraw.Draw(im)
    d.polygon([(3, 2), (11, 2), (13, 4), (13, 14), (3, 14)], fill=hex_rgba("#e8e0cc"), outline=hex_rgba("#8d846f"))
    d.line([(4, 5), (11, 5)], fill=hex_rgba("#b8ae96"))
    d.line([(4, 7), (10, 7)], fill=hex_rgba("#b8ae96"))
    d.line([(4, 9), (11, 9)], fill=hex_rgba("#b8ae96"))
    d.line([(4, 11), (8, 11)], fill=hex_rgba("#b8ae96"))
    d.line([(11, 2), (11, 4), (13, 4)], fill=hex_rgba("#b8ae96"))
    return im


def pick_head(colors=("#2c74d0", "#9bd3ff", "#143b72"), scale=1.0):
    im = img_new()
    d = ImageDraw.Draw(im)
    base, hi, lo = map(hex_rgba, colors)
    d.arc([1, 2, 14, 14], 195, 345, fill=lo, width=4)
    d.arc([2, 3, 13, 13], 195, 345, fill=base, width=3)
    d.arc([3, 4, 12, 12], 200, 320, fill=hi, width=1)
    d.rectangle([7, 4, 8, 8], fill=lo)
    d.rectangle([7, 5, 8, 7], fill=base)
    return im


def shovel_head(colors=("#2c74d0", "#9bd3ff", "#143b72")):
    im = img_new()
    d = ImageDraw.Draw(im)
    base, hi, lo = map(hex_rgba, colors)
    d.polygon([(8, 2), (12, 4), (12, 10), (8, 13), (4, 10), (4, 4)], fill=base, outline=lo)
    d.polygon([(8, 3), (10, 5), (8, 6), (6, 5)], fill=hi)
    d.line([(8, 6), (8, 12)], fill=lo)
    d.rectangle([7, 12, 8, 14], fill=lo)
    return im


def axe_head(colors=("#2c74d0", "#9bd3ff", "#143b72")):
    im = img_new()
    d = ImageDraw.Draw(im)
    base, hi, lo = map(hex_rgba, colors)
    d.polygon([(4, 3), (9, 2), (12, 5), (11, 10), (6, 12), (4, 9), (6, 7)], fill=base, outline=lo)
    d.line([(5, 4), (8, 3)], fill=hi)
    d.line([(10, 5), (9, 9)], fill=hi)
    d.rectangle([7, 10, 8, 14], fill=lo)
    d.rectangle([7, 10, 7, 13], fill=base)
    return im


def sword_blade(colors=("#2c74d0", "#9bd3ff", "#143b72")):
    im = img_new()
    d = ImageDraw.Draw(im)
    base, hi, lo = map(hex_rgba, colors)
    d.polygon([(13, 2), (14, 3), (6, 11), (4, 9)], fill=base, outline=lo)
    d.line([(12, 3), (5, 10)], fill=hi)
    d.line([(4, 9), (3, 12)], fill=lo, width=2)
    d.line([(5, 12), (2, 13)], fill=hex_rgba("#8a6a3d"), width=2)
    return im


def hammer_head(colors=("#2c74d0", "#9bd3ff", "#143b72")):
    im = img_new()
    d = ImageDraw.Draw(im)
    base, hi, lo = map(hex_rgba, colors)
    d.rectangle([3, 4, 12, 9], fill=base, outline=lo)
    d.rectangle([4, 5, 11, 6], fill=hi)
    d.rectangle([3, 8, 12, 8], fill=shade(base, -25))
    d.rectangle([7, 9, 8, 13], fill=lo)
    d.point((4, 5), fill=shade(hi, 40))
    return im


def large_plate(colors=("#2c74d0", "#9bd3ff", "#143b72")):
    im = img_new()
    d = ImageDraw.Draw(im)
    base, hi, lo = map(hex_rgba, colors)
    d.polygon([(5, 2), (11, 2), (13, 5), (13, 11), (11, 13), (5, 13), (3, 11), (3, 5)], fill=base, outline=lo)
    d.line([(6, 4), (10, 4)], fill=hi)
    d.line([(6, 5), (5, 10)], fill=hi)
    d.line([(6, 11), (10, 11)], fill=lo)
    d.point((8, 7), fill=lo)
    d.point((9, 8), fill=lo)
    d.line([(8, 9), (10, 7)], fill=shade(base, 35))
    return im


def wide_guard(colors=("#2c74d0", "#9bd3ff", "#143b72")):
    im = img_new()
    d = ImageDraw.Draw(im)
    base, hi, lo = map(hex_rgba, colors)
    d.polygon([(2, 12), (12, 4), (14, 6), (4, 14)], fill=base, outline=lo)
    d.line([(5, 11), (11, 6)], fill=hi)
    d.line([(4, 13), (6, 12)], fill=lo)
    return im


def cast_base(shadow):
    im = img_new()
    d = ImageDraw.Draw(im)
    gold, hi, lo = hex_rgba("#c79a45"), hex_rgba("#f0d37f"), hex_rgba("#7c5a22")
    d.rectangle([2, 2, 13, 13], fill=gold, outline=lo)
    d.line([(3, 3), (12, 3)], fill=hi)
    d.line([(3, 3), (3, 12)], fill=hi)
    d.line([(4, 12), (12, 12)], fill=lo)
    shadow(d)
    return im


def tex_pickaxe_head_cast():
    def draw(d):
        dark = hex_rgba("#3a2a10")
        d.arc([4, 4, 11, 11], 195, 345, fill=dark, width=2)
        d.rectangle([7, 6, 8, 10], fill=dark)
    return cast_base(draw)


def tex_sword_blade_cast():
    def draw(d):
        dark = hex_rgba("#3a2a10")
        d.polygon([(11, 4), (12, 5), (7, 10), (6, 9)], fill=dark)
        d.line([(5, 10), (4, 12)], fill=dark, width=2)
    return cast_base(draw)


def tex_tool_handle_cast():
    def draw(d):
        dark = hex_rgba("#3a2a10")
        d.line([(4, 11), (11, 4)], fill=dark, width=2)
    return cast_base(draw)


def tex_grout():
    return blob(["#5a4a3d", "#6b5848", "#4a3b31"], seed=31, radius=5.4, outline="#2e241d")


def tex_slag():
    return blob(["#2c2522", "#3c302b", "#5b3a22", "#e07a1f"], seed=32, radius=5.2, outline="#15100e")


def tex_tinker_manual():
    im = img_new()
    d = ImageDraw.Draw(im)
    d.rectangle([3, 2, 12, 14], fill=hex_rgba("#3f2a1f"), outline=hex_rgba("#1c120d"))
    d.rectangle([3, 2, 4, 14], fill=hex_rgba("#2b1b12"))
    d.line([(5, 4), (11, 4)], fill=hex_rgba("#c79a45"))
    d.rectangle([6, 6, 10, 10], fill=hex_rgba("#5a3c2a"), outline=hex_rgba("#c79a45"))
    d.rectangle([7, 7, 9, 9], fill=hex_rgba("#2f7fd6"))
    d.point((7, 7), fill=hex_rgba("#a8e0ff"))
    d.rectangle([4, 14, 12, 14], fill=hex_rgba("#e8e0cc"))
    d.point((11, 12), fill=hex_rgba("#c79a45"))
    return im


def tool_texture(kind, head=("#2c74d0", "#9bd3ff", "#143b72"), handle=("#8a6a3d", "#b08d58", "#4d3517")):
    base, hi, lo = map(hex_rgba, head)
    hb, hh, hl = map(hex_rgba, handle)
    im = img_new()
    d = ImageDraw.Draw(im)
    # handle diagonal from bottom-left to top-right
    d.line([(3, 14), (11, 6)], fill=hl, width=3)
    d.line([(3, 13), (10, 6)], fill=hb, width=1)
    d.line([(4, 11), (9, 6)], fill=hh)
    if kind == "pickaxe":
        d.arc([3, 1, 14, 12], 190, 350, fill=lo, width=4)
        d.arc([4, 2, 13, 11], 195, 345, fill=base, width=2)
        d.arc([5, 3, 12, 9], 200, 320, fill=hi, width=1)
    elif kind == "shovel":
        d.polygon([(11, 2), (14, 3), (13, 7), (10, 8), (8, 5)], fill=base, outline=lo)
        d.line([(11, 3), (12, 5)], fill=hi)
    elif kind == "axe":
        d.polygon([(8, 2), (13, 2), (14, 6), (11, 8), (8, 5)], fill=base, outline=lo)
        d.line([(9, 3), (13, 3)], fill=hi)
        d.line([(12, 4), (11, 7)], fill=hi)
    elif kind == "broad_sword":
        d.polygon([(13, 1), (15, 2), (7, 10), (5, 8)], fill=base, outline=lo)
        d.line([(13, 2), (6, 9)], fill=hi)
        d.line([(4, 8), (8, 12)], fill=lo, width=2)
        d.line([(6, 11), (2, 14)], fill=hb, width=2)
    elif kind == "sledge_hammer":
        d.rectangle([7, 2, 14, 8], fill=base, outline=lo)
        d.rectangle([8, 3, 13, 4], fill=hi)
        d.rectangle([7, 7, 14, 8], fill=shade(base, -30))
    elif kind == "excavator":
        d.polygon([(9, 1), (14, 2), (15, 5), (12, 8), (8, 7), (7, 4)], fill=base, outline=lo)
        d.polygon([(9, 2), (12, 3), (10, 5), (8, 4)], fill=hi)
        d.line([(11, 4), (12, 6)], fill=shade(base, -35))
    return im


ITEM_TEXTURES = {
    "grout": tex_grout,
    "seared_brick": lambda: brick_item(),
    "cobalt_ingot": lambda: ingot("#2c74d0", "#a8dcff", "#123663", seed=41),
    "manyullyn_ingot": lambda: ingot("#5b3396", "#d0b0f5", "#2a1647", seed=42),
    "raw_cobalt": lambda: blob(["#2c74d0", "#3f8ae0", "#6f6b66", "#9bd3ff"], seed=43, radius=5.0, outline="#173a66"),
    "cobalt_nugget": lambda: nugget("#2c74d0", "#a8dcff", "#123663", seed=44),
    "manyullyn_nugget": lambda: nugget("#5b3396", "#d0b0f5", "#2a1647", seed=45),
    "slag": tex_slag,
    "sky_slime_ball": lambda: blob(["#59b7e8", "#7fd0f7", "#3f95c4"], seed=46, radius=5.4, outline="#25607f"),
    "earth_slime_ball": lambda: blob(["#7a8b4a", "#94a55c", "#5f6e38"], seed=47, radius=5.4, outline="#3c4722"),
    "blank_pattern": paper_item,
    "pickaxe_head_cast": tex_pickaxe_head_cast,
    "sword_blade_cast": tex_sword_blade_cast,
    "tool_handle_cast": tex_tool_handle_cast,
    "pickaxe_head": pick_head,
    "shovel_head": shovel_head,
    "axe_head": axe_head,
    "sword_blade": sword_blade,
    "hammer_head": hammer_head,
    "large_plate": large_plate,
    "tool_handle": lambda: stick_item(),
    "tough_handle": lambda: stick_item(base="#3f5f4a", hi="#7fae8f", lo="#1f3226", thick=True),
    "binding": string_item,
    "wide_guard": wide_guard,
    "tinker_manual": tex_tinker_manual,
    "pickaxe": lambda: tool_texture("pickaxe"),
    "shovel": lambda: tool_texture("shovel"),
    "axe": lambda: tool_texture("axe"),
    "broad_sword": lambda: tool_texture("broad_sword"),
    "sledge_hammer": lambda: tool_texture("sledge_hammer"),
    "excavator": lambda: tool_texture("excavator"),
}


def write_icon():
    """128x128 mod icon for the Mods screen."""
    size = 128
    im = Image.new("RGBA", (size, size), (24, 18, 16, 255))
    px = im.load()
    rnd = random.Random(99)
    for y in range(size):
        for x in range(size):
            if (x // 16 + y // 16) % 2 == 0:
                px[x, y] = shade((58, 39, 32, 255), rnd.randint(-4, 6))
            else:
                px[x, y] = shade((48, 32, 27, 255), rnd.randint(-4, 6))
    d = ImageDraw.Draw(im)
    d.rectangle([4, 4, 123, 123], outline=(199, 154, 69, 255), width=3)
    d.rectangle([10, 10, 117, 117], outline=(92, 66, 50, 255), width=2)
    # big cobalt pickaxe
    d.line([(38, 102), (86, 44)], fill=(77, 53, 23, 255), width=14)
    d.line([(38, 100), (84, 44)], fill=(176, 141, 88, 255), width=8)
    d.line([(42, 88), (72, 52)], fill=(138, 106, 61, 255), width=3)
    d.arc([36, 12, 112, 96], 195, 345, fill=(18, 54, 99, 255), width=16)
    d.arc([40, 16, 108, 92], 195, 345, fill=(44, 116, 208, 255), width=11)
    d.arc([44, 20, 100, 84], 200, 320, fill=(155, 211, 255, 255), width=4)
    d.rectangle([72, 44, 82, 62], fill=(18, 54, 99, 255))
    d.rectangle([74, 46, 80, 58], fill=(44, 116, 208, 255))
    # golden gem
    d.polygon([(64, 66), (76, 78), (64, 94), (52, 78)], fill=(199, 154, 69, 255), outline=(255, 224, 130, 255))
    d.polygon([(64, 72), (71, 79), (64, 88), (57, 79)], fill=(47, 127, 214, 255))
    im.save(ROOT / "icon.png")


# ---------------------------------------------------------------------------
# JSON writers
# ---------------------------------------------------------------------------

def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def gen_textures():
    for name, fn in BLOCK_TEXTURES.items():
        im = fn()
        assert im.size == (16, 16)
        p = ROOT / "assets" / NS / "textures" / "block" / f"{name}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p)
    for name, fn in ITEM_TEXTURES.items():
        im = fn()
        assert im.size == (16, 16)
        p = ROOT / "assets" / NS / "textures" / "item" / f"{name}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p)
    write_icon()


def gen_models():
    for (bid, zh, en, template, props, tex, parent) in BLOCKS:
        # blockstate
        write_json(ROOT / "assets" / NS / "blockstates" / f"{bid}.json",
                   {"variants": {"": {"model": f"{NS}:block/{bid}"}}})
        # block model
        write_json(ROOT / "assets" / NS / "models" / "block" / f"{bid}.json",
                   {"parent": "minecraft:block/cube_all", "textures": {"all": f"{NS}:block/{tex}"}})
        # block item model definition
        write_json(ROOT / "assets" / NS / "items" / f"{bid}.json",
                   {"model": {"type": "minecraft:model", "model": f"{NS}:block/{bid}"}})
    for (iid, zh, en, template, parent, max_stack) in ITEMS:
        write_json(ROOT / "assets" / NS / "models" / "item" / f"{iid}.json",
                   {"parent": parent, "textures": {"layer0": f"{NS}:item/{iid}"}})
        write_json(ROOT / "assets" / NS / "items" / f"{iid}.json",
                   {"model": {"type": "minecraft:model", "model": f"{NS}:item/{iid}"}})
    for (tid, zh, en, template, tex, parent, max_stack, comps) in TOOLS:
        write_json(ROOT / "assets" / NS / "models" / "item" / f"{tid}.json",
                   {"parent": parent, "textures": {"layer0": f"{NS}:item/{tid}"}})
        write_json(ROOT / "assets" / NS / "items" / f"{tid}.json",
                   {"model": {"type": "minecraft:model", "model": f"{NS}:item/{tid}"}})


def gen_lang():
    en = {}
    zh = {}
    for (bid, z, e, *_rest) in BLOCKS:
        en[f"block.{NS}.{bid}"] = e
        zh[f"block.{NS}.{bid}"] = z
    for (iid, z, e, *_rest) in ITEMS:
        en[f"item.{NS}.{iid}"] = e
        zh[f"item.{NS}.{iid}"] = z
    for (tid, z, e, *_rest) in TOOLS:
        en[f"item.{NS}.{tid}"] = e
        zh[f"item.{NS}.{tid}"] = z
    en["itemGroup.tconstruct"] = "Tinkers' Construct"
    zh["itemGroup.tconstruct"] = "匠魂"
    en["key.categories.tconstruct"] = "Tinkers' Construct"
    zh["key.categories.tconstruct"] = "匠魂"
    en["key.tconstruct.manual"] = "Open / close Tinker's Manual"
    zh["key.tconstruct.manual"] = "打开/关闭匠魂手册"
    write_json(ROOT / "assets" / NS / "lang" / "en_us.json", en)
    write_json(ROOT / "assets" / NS / "lang" / "zh_cn.json", zh)


def gen_loot():
    def simple_loot(bid, item=None, count=1):
        item = item or f"{NS}:{bid}"
        return {
            "type": "minecraft:block",
            "pools": [{
                "rolls": 1,
                "entries": [{"type": "minecraft:item", "name": item}],
                "conditions": [{"condition": "minecraft:survives_explosion"}],
            }],
            "random_sequence": f"{NS}:blocks/{bid}",
        }
    for bid in BLOCK_IDS:
        if bid == "cobalt_ore":
            loot = simple_loot(bid, f"{NS}:raw_cobalt", 1)
        else:
            loot = simple_loot(bid)
        write_json(ROOT / "data" / NS / "loot_table" / "blocks" / f"{bid}.json", loot)


def shaped(name, pattern, key, result, count=1, category="misc"):
    write_json(ROOT / "data" / NS / "recipe" / f"{name}.json", {
        "type": "minecraft:crafting_shaped",
        "category": category,
        "pattern": pattern,
        "key": {k: (v if isinstance(v, list) else v) for k, v in key.items()},
        "result": {"id": result, "count": count},
    })


def shapeless(name, ingredients, result, count=1, category="misc"):
    write_json(ROOT / "data" / NS / "recipe" / f"{name}.json", {
        "type": "minecraft:crafting_shapeless",
        "category": category,
        "ingredients": ingredients,
        "result": {"id": result, "count": count},
    })


def smelting(name, ingredient, result, xp=0.5, time=200, category="misc"):
    write_json(ROOT / "data" / NS / "recipe" / f"{name}.json", {
        "type": "minecraft:smelting",
        "category": category,
        "ingredient": ingredient,
        "result": {"id": result},
        "experience": xp,
        "cookingtime": time,
    })


def gen_recipes():
    I = lambda p: f"minecraft:{p}" if ":" not in p else p
    M = lambda p: f"{NS}:{p}"

    # Materials
    shapeless("grout", [I("clay_ball"), I("gravel"), I("sand")], M("grout"), 2)
    smelting("seared_brick_from_grout", M("grout"), M("seared_brick"), 0.5)
    shapeless("seared_bricks", [M("seared_brick"), M("seared_brick"), M("seared_brick"), M("seared_brick")], M("seared_bricks"), 4)
    shapeless("seared_stone", [M("seared_brick"), M("seared_brick"), I("cobblestone"), I("cobblestone")], M("seared_stone"), 4)
    shapeless("seared_cracked_bricks", [M("seared_bricks"), I("flint")], M("seared_cracked_bricks"))
    shapeless("seared_fancy_bricks", [M("seared_bricks"), I("gold_nugget")], M("seared_fancy_bricks"))
    shapeless("seared_triangle_bricks", [M("seared_bricks"), I("quartz")], M("seared_triangle_bricks"))
    shapeless("seared_glass", [M("seared_brick"), I("glass")], M("seared_glass"), 2)

    # Smeltery & stations
    shaped("seared_controller", ["BBB", "BFB", "BBB"], {"B": M("seared_bricks"), "F": I("furnace")}, M("seared_controller"))
    shapeless("seared_drain", [M("seared_bricks"), I("bucket"), I("iron_ingot")], M("seared_drain"))
    shapeless("seared_tank", [M("seared_bricks"), M("seared_brick"), I("glass"), I("glass")], M("seared_tank"))
    shapeless("casting_table", [M("seared_bricks"), M("seared_brick"), M("seared_brick"), I("oak_planks")], M("casting_table"))
    shapeless("casting_basin", [M("seared_bricks"), M("seared_brick"), M("seared_brick"), I("bucket")], M("casting_basin"))
    shapeless("part_builder", [I("oak_planks"), I("oak_planks"), I("stick"), M("seared_brick")], M("part_builder"))
    shapeless("tinker_station", [M("part_builder"), M("seared_brick"), M("seared_brick"), I("iron_ingot")], M("tinker_station"))
    shaped("tinker_anvil", ["III", "BBB", "BBB"], {"I": I("iron_ingot"), "B": M("seared_bricks")}, M("tinker_anvil"))

    # Cobalt / Manyullyn processing
    shaped("cobalt_block", ["CCC", "CCC", "CCC"], {"C": M("cobalt_ingot")}, M("cobalt_block"))
    shapeless("cobalt_ingot_from_block", [M("cobalt_block")], M("cobalt_ingot"), 9)
    shaped("manyullyn_block", ["MMM", "MMM", "MMM"], {"M": M("manyullyn_ingot")}, M("manyullyn_block"))
    shapeless("manyullyn_ingot_from_block", [M("manyullyn_block")], M("manyullyn_ingot"), 9)
    shapeless("cobalt_nuggets", [M("cobalt_ingot")], M("cobalt_nugget"), 9)
    shapeless("cobalt_ingot_from_nuggets", [M("cobalt_nugget")] * 9, M("cobalt_ingot"))
    shapeless("manyullyn_nuggets", [M("manyullyn_ingot")], M("manyullyn_nugget"), 9)
    shapeless("manyullyn_ingot_from_nuggets", [M("manyullyn_nugget")] * 9, M("manyullyn_ingot"))
    shapeless("manyullyn_ingot", [M("cobalt_ingot"), M("cobalt_ingot"), I("netherite_scrap")], M("manyullyn_ingot"))
    smelting("cobalt_ingot_from_raw", M("raw_cobalt"), M("cobalt_ingot"), 0.7)
    smelting("cobalt_ingot_from_ore", M("cobalt_ore"), M("cobalt_ingot"), 0.7)
    smelting("slag_from_gravel", I("gravel"), M("slag"), 0.1)

    # Slime & patterns & casts
    shapeless("sky_slime_ball", [I("slime_ball"), I("light_blue_dye")], M("sky_slime_ball"), 2)
    shapeless("earth_slime_ball", [I("slime_ball"), I("brown_dye")], M("earth_slime_ball"), 2)
    shapeless("blank_pattern", [I("paper"), I("paper"), I("stick")], M("blank_pattern"), 2)
    shapeless("pickaxe_head_cast", [M("blank_pattern"), I("gold_ingot"), M("pickaxe_head")], M("pickaxe_head_cast"))
    shapeless("sword_blade_cast", [M("blank_pattern"), I("gold_ingot"), M("sword_blade")], M("sword_blade_cast"))
    shapeless("tool_handle_cast", [M("blank_pattern"), I("gold_ingot"), M("tool_handle")], M("tool_handle_cast"))

    # Tool parts (part builder)
    shapeless("tool_handle", [M("blank_pattern"), I("oak_planks"), I("oak_planks")], M("tool_handle"))
    shapeless("tough_handle", [M("blank_pattern"), I("bone"), I("slime_ball")], M("tough_handle"))
    shapeless("binding", [M("blank_pattern"), I("string"), I("string")], M("binding"))
    shapeless("wide_guard", [M("blank_pattern"), I("iron_ingot")], M("wide_guard"))
    shapeless("pickaxe_head", [M("blank_pattern"), I("iron_ingot"), I("cobblestone")], M("pickaxe_head"))
    shapeless("shovel_head", [M("blank_pattern"), I("iron_ingot"), I("cobblestone")], M("shovel_head"))
    shapeless("axe_head", [M("blank_pattern"), I("iron_ingot"), I("cobblestone")], M("axe_head"))
    shapeless("sword_blade", [M("blank_pattern"), I("iron_ingot"), I("iron_ingot")], M("sword_blade"))
    shapeless("hammer_head", [M("blank_pattern"), I("iron_block")], M("hammer_head"))
    shapeless("large_plate", [M("blank_pattern"), I("iron_ingot"), I("iron_ingot")], M("large_plate"))

    # Cobalt parts (upgrade recipes, crafting table convenience)
    shapeless("cobalt_pickaxe_head", [M("blank_pattern"), M("cobalt_ingot"), M("cobalt_ingot")], M("pickaxe_head"), 1)
    shapeless("cobalt_sword_blade", [M("blank_pattern"), M("cobalt_ingot"), M("cobalt_ingot")], M("sword_blade"), 1)
    shapeless("cobalt_hammer_head", [M("blank_pattern"), M("cobalt_ingot"), M("cobalt_ingot"), M("cobalt_ingot"), M("cobalt_ingot")], M("hammer_head"), 1)
    shapeless("manyullyn_large_plate", [M("blank_pattern"), M("manyullyn_ingot"), M("manyullyn_ingot")], M("large_plate"), 1)

    # Tool assembly
    shapeless("pickaxe", [M("pickaxe_head"), M("tool_handle"), M("binding")], M("pickaxe"))
    shapeless("shovel", [M("shovel_head"), M("tool_handle"), M("binding")], M("shovel"))
    shapeless("axe", [M("axe_head"), M("tool_handle"), M("binding")], M("axe"))
    shapeless("broad_sword", [M("sword_blade"), M("wide_guard"), M("tool_handle")], M("broad_sword"))
    shapeless("sledge_hammer", [M("hammer_head"), M("tough_handle"), M("large_plate")], M("sledge_hammer"))
    shapeless("excavator", [M("large_plate"), M("tough_handle"), M("large_plate")], M("excavator"))
    shapeless("tinker_manual", [I("book"), M("seared_brick")], M("tinker_manual"))


def gen_tags_and_tab():
    pickaxe = {"replace": False, "values": [f"{NS}:{b}" for b in BLOCK_IDS if b not in ("seared_glass", "part_builder", "tinker_station")]}
    write_json(ROOT / "data" / "minecraft" / "tags" / "block" / "mineable" / "pickaxe.json", pickaxe)
    # keep decorative stations in mineable/axe too (union is fine)
    axe = {"replace": False, "values": [f"{NS}:part_builder", f"{NS}:tinker_station"]}
    write_json(ROOT / "data" / "minecraft" / "tags" / "block" / "mineable" / "axe.json", axe)
    tab_items = [f"{NS}:{b}" for b in BLOCK_IDS] + [f"{NS}:{i}" for i in ITEM_IDS if i not in TOOL_ITEM_SET]
    tab_items += [f"{NS}:{t[0]}" for t in TOOLS]
    # keep the stack order readable: manual first, tools next, parts, materials, blocks
    order_pref = ["tinker_manual", "pickaxe", "shovel", "axe", "broad_sword", "sledge_hammer", "excavator"]
    ordered = [f"{NS}:{x}" for x in order_pref if x in ITEM_IDS]
    ordered += [x for x in tab_items if x not in ordered]
    write_json(ROOT / "data" / NS / "horizon" / "creative_tab" / "main.json", {
        "title": "itemGroup.tconstruct",
        "icon": f"{NS}:pickaxe",
        "items": ordered,
    })


def main():
    gen_textures()
    gen_models()
    gen_lang()
    gen_loot()
    gen_recipes()
    gen_tags_and_tab()
    print("generated textures/models/lang/loot/recipes/tab")


if __name__ == "__main__":
    main()