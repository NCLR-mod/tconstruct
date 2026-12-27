#!/usr/bin/env python3
"""Replace every item texture with the genuine Tinkers' Construct 1.7.10 artwork.

The official 16x16 (some 32x32) item sprites from the 1.7.10 source tree are
vendored under tools/tc1_original/. Multi-part tools are composed the same way
the original mod renders them (handle > head > accessory > extra); materials
without dedicated bow textures use the original generic layer tinted with the
material's primary color, exactly like TC1 did for custom materials.

Run from the project root: python3 tools/apply_original_textures.py
Vendor/refresh the sources: python3 tools/apply_original_textures.py --vendor <tinker/textures dir>
"""
from pathlib import Path
from PIL import Image
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
ORIG = Path(__file__).resolve().parent / "tc1_original"
OUT = ROOT / "assets" / "tconstruct" / "textures" / "item"
TEX = ORIG

# TC1 material primary colors (TinkerTools.addToolMaterial ... primaryColor)
MATS = {
    'wood': (0x75,0x58,0x21), 'stone': (0x7f,0x7f,0x7f), 'iron': (0xda,0xda,0xda),
    'flint': (0x48,0x48,0x48), 'cactus': (0x12,0x69,0x0b), 'bone': (0xed,0xeb,0xca),
    'obsidian': (0xaa,0x7f,0xf5), 'netherrack': (0x83,0x32,0x38), 'slime': (0x6e,0xb0,0x65),
    'paper': (0xff,0xff,0xff), 'cobalt': (0x23,0x76,0xdd), 'ardite': (0xa5,0x30,0x00),
    'manyullyn': (0x73,0x38,0xa5), 'copper': (0xcc,0x64,0x10), 'bronze': (0xca,0x99,0x56),
    'alumite': (0xff,0xa7,0xe9), 'steel': (0xa0,0xa0,0xa0), 'blueslime': (0x66,0xae,0xb0),
    'pigiron': (0xf0,0xa8,0xa4),
}

# tool -> (folder, [layer specs in render order: handle, head, accessory, extra])
# mat: material-prefixed layer, falls back to generic '_' layer tinted with material color
# fix: fixed file relative to folder (no tint)
TOOL_SPECS = {
 'pickaxe': ('pickaxe', [('mat','_pickaxe_handle'),('mat','_pickaxe_head'),('mat','_pickaxe_accessory')]),
 'shovel': ('shovel', [('mat','_shovel_handle'),('mat','_shovel_head')]),
 'hatchet': ('axe', [('mat','_axe_handle'),('mat','_axe_head')]),
 'broadsword': ('broadsword', [('mat','_sword_handle'),('mat','_sword_blade'),('mat','_sword_accessory')]),
 'longsword': ('longsword', [('mat','_longsword_handle'),('mat','_longsword_blade'),('mat','_longsword_accessory')]),
 'rapier': ('rapier', [('mat','_rapier_handle'),('mat','_rapier_blade'),('mat','_rapier_accessory')]),
 'dagger': ('dagger', [('mat','_dagger_handle'),('mat','_dagger_blade'),('mat','_dagger_accessory')]),
 'cutlass': ('cutlass', [('mat','_cutlass_handle'),('mat','_cutlass_blade'),('mat','_cutlass_guard')]),
 'frypan': ('frypan', [('mat','_frypan_handle'),('mat','_frypan_head')]),
 'battlesign': ('battlesign', [('mat','_battlesign_handle'),('mat','_battlesign_head')]),
 'mattock': ('mattock', [('mat','_mattock_handle'),('mat','_mattock_head'),('mat','_mattock_back')]),
 'chisel': ('chisel', [('mat','_chisel_handle'),('mat','_chisel_head')]),
 'lumberaxe': ('lumberaxe', [('mat','_lumberaxe_handle'),('mat','_lumberaxe_head'),('mat','_lumberaxe_shield'),('mat','_lumberaxe_binding')]),
 'cleaver': ('cleaver', [('mat','_cleaver_handle'),('mat','_cleaver_head'),('mat','_cleaver_shield'),('mat','_cleaver_guard')]),
 'scythe': ('scythe', [('mat','_scythe_handle'),('mat','_scythe_head'),('mat','_scythe_binding'),('mat','_scythe_accessory')]),
 'excavator': ('excavator', [('mat','_excavator_handle'),('mat','_excavator_head'),('mat','_excavator_binding'),('mat','_excavator_grip')]),
 'hammer': ('hammer', [('mat','_hammer_handle'),('mat','_hammer_head'),('mat','_hammer_front'),('mat','_hammer_back')]),
 'battleaxe': ('battleaxe', [('mat','_battleaxe_handle'),('mat','_battleaxe_fronthead'),('mat','_battleaxe_backhead'),('mat','_battleaxe_binding')]),
 'shortbow': ('shortbow', [('fix','string_bowstring.png'),('mat','_bow_top'),('mat','_bow_bottom')]),
 'longbow': ('longbow', [('fix','_bowstring.png'),('mat','_bow_top'),('mat','_bow_bottom'),('mat','_bow_grip')]),
 'crossbow': ('crossbow', [('mat','_crossbow_body'),('mat','_crossbow_bow'),('fix','_crossbow_string.png'),('mat','_crossbow_binding')]),
}

# generic tools -> list of (material, folder, filename)
GENERIC_TOOLS = {
 'pickaxe': [('wood','pickaxe','wood_pickaxe_handle.png'),('iron','pickaxe','iron_pickaxe_head.png'),('iron','pickaxe','iron_pickaxe_accessory.png')],
 'shovel': [('wood','shovel','wood_shovel_handle.png'),('iron','shovel','iron_shovel_head.png')],
 'axe': [('wood','axe','wood_axe_handle.png'),('iron','axe','iron_axe_head.png')],
 'broad_sword': [('wood','broadsword','wood_sword_handle.png'),('iron','broadsword','iron_sword_blade.png'),('iron','broadsword','iron_sword_accessory.png')],
 'sledge_hammer': [('wood','hammer','wood_hammer_handle.png'),('iron','hammer','iron_hammer_head.png'),('iron','hammer','iron_hammer_front.png'),('iron','hammer','iron_hammer_back.png')],
 'excavator': [('wood','excavator','wood_excavator_handle.png'),('iron','excavator','iron_excavator_head.png'),('iron','excavator','iron_excavator_binding.png'),('iron','excavator','iron_excavator_grip.png')],
}

# direct one-file mappings, relative to textures/
DIRECT = {}
def d(our, rel): DIRECT[our] = rel

# --- base materials / misc ---
d('grout', 'items/materials/grout.png')
d('seared_brick', 'items/materials/material_searedbrick.png')
d('cobalt_ingot', 'items/materials/material_cobaltingot.png')
d('manyullyn_ingot', 'items/materials/material_manyullyningot.png')
d('raw_cobalt', 'items/parts/cobalt_chunk.png')
d('cobalt_nugget', 'items/materials/material_nugget_cobalt.png')
d('manyullyn_nugget', 'items/materials/material_nugget_manyullyn.png')
d('slag', 'blocks/ore_slag.png')
d('sky_slime_ball', 'items/materials/material_blueslimecrystal.png')
d('earth_slime_ball', 'items/materials/material_slimecrystal.png')
d('blank_pattern', 'items/materials/blank_pattern.png')
d('pickaxe_head_cast', 'items/materials/cast_pickaxe.png')
d('sword_blade_cast', 'items/materials/cast_swordblade.png')
d('tool_handle_cast', 'items/materials/cast_rod.png')
d('tinker_manual', 'items/tinkerbook_diary.png')
# --- generic parts (official default/blank part sprites; wood rods as the classic tool rods) ---
for our, rel in {
 'pickaxe_head':'items/parts/_pickaxe_head.png', 'shovel_head':'items/parts/_shovel_head.png',
 'axe_head':'items/parts/_axe_head.png', 'sword_blade':'items/parts/_sword_blade.png',
 'hammer_head':'items/parts/_hammer_head.png', 'large_plate':'items/parts/_largeplate.png',
 'tool_handle':'items/parts/wood_rod.png', 'tough_handle':'items/parts/wood_toughrod.png',
 'binding':'items/parts/_binding.png', 'wide_guard':'items/parts/_large_guard.png',
 'medium_guard':'items/parts/_medium_guard.png', 'crossbar':'items/parts/_crossbar.png',
 'knife_blade':'items/parts/_knife_blade.png', 'chisel_head':'items/parts/_chisel_head.png',
 'scythe_blade':'items/parts/_scythe_head.png', 'broad_axe_head':'items/parts/_lumberaxe_head.png',
 'excavator_head':'items/parts/_excavator_head.png', 'large_sword_blade':'items/parts/_large_sword_blade.png',
 'full_guard':'items/parts/_full_guard.png', 'frypan_head':'items/parts/_frypan_head.png',
 'sign_head':'items/parts/_battlesign_head.png', 'tough_binding':'items/parts/_toughbind.png',
 'tool_shard':'items/parts/_chunk.png', 'arrowhead':'items/parts/_arrowhead.png',
 'shuriken_part':'items/parts/_shuriken.png', 'bow_limb_part':'items/parts/_bow_limb.png',
 'crossbow_limb_part':'items/parts/_crossbow_limb.png', 'crossbow_body_part':'items/parts/_crossbow_body.png',
 'bolt_part':'items/parts/_bolt.png',
}.items(): d(our, rel)
# --- MAT_ITEMS ---
for our, rel in {
 'paper_stack':'material_paperstack.png','slime_crystal':'material_slimecrystal.png',
 'blue_slime_crystal':'material_blueslimecrystal.png','moss_ball':'material_mossball.png',
 'lava_crystal':'material_lavacrystal.png','necrotic_bone':'material_necroticbone.png',
 'copper_ingot':'material_copperingot.png','tin_ingot':'material_tiningot.png',
 'aluminum_ingot':'material_aluminumingot.png','raw_aluminum':'material_aluminumraw.png',
 'bronze_ingot':'material_bronzeingot.png','aluminum_brass_ingot':'material_alubrassingot.png',
 'alumite_ingot':'material_alumiteingot.png','steel_ingot':'material_steelingot.png',
 'obsidian_ingot':'material_obsidianingot.png','pig_iron_ingot':'material_pigironingot.png',
 'ardite_ingot':'material_arditeingot.png','iron_nugget':'material_nugget_iron.png',
 'copper_nugget':'material_nugget_copper.png','tin_nugget':'material_nugget_tin.png',
 'aluminum_nugget':'material_nugget_aluminum.png','silver_nugget':'material_nugget_silver.png',
 'aluminum_brass_nugget':'material_nugget_alubrass.png','obsidian_nugget':'material_nugget_obsidian.png',
 'ardite_nugget':'material_nugget_ardite.png','bronze_nugget':'material_nugget_bronze.png',
 'alumite_nugget':'material_nugget_alumite.png','steel_nugget':'material_nugget_steel.png',
 'pig_iron_nugget':'material_nugget_pigiron.png','cobalt_dust':'material_cobalt_dust.png',
 'ardite_dust':'material_ardite_dust.png','aluminum_dust':'material_aluminum_dust.png',
 'manyullyn_dust':'material_manyullyn_dust.png','aluminum_brass_dust':'material_alubrass_dust.png',
 'silky_cloth':'material_silkycloth.png','silky_jewel':'material_silkyjewel.png','glue_ball':'material_glueball.png',
}.items(): d(our, 'items/materials/' + rel)
# --- PATTERNS ---
for our, fn in {
 'pattern_tool_rod':'pattern_rod.png','pattern_pickaxe_head':'pattern_pickaxe.png',
 'pattern_shovel_head':'pattern_shovel.png','pattern_axe_head':'pattern_axe.png',
 'pattern_sword_blade':'pattern_swordblade.png','pattern_large_guard':'pattern_largeguard.png',
 'pattern_medium_guard':'pattern_mediumguard.png','pattern_crossbar':'pattern_crossbar.png',
 'pattern_binding':'pattern_binding.png','pattern_frypan_head':'pattern_frypan.png',
 'pattern_sign_head':'pattern_sign.png','pattern_knife_blade':'pattern_knifeblade.png',
 'pattern_chisel_head':'pattern_chisel.png','pattern_tough_rod':'pattern_largerod.png',
 'pattern_tough_binding':'pattern_toughbinding.png','pattern_large_plate':'pattern_largeplate.png',
 'pattern_broad_axe_head':'pattern_broadaxe.png','pattern_scythe_blade':'pattern_scythe.png',
 'pattern_excavator_head':'pattern_excavator.png','pattern_large_sword_blade':'pattern_largeblade.png',
 'pattern_hammer_head':'pattern_hammerhead.png','pattern_full_guard':'pattern_fullguard.png',
 'pattern_bowstring':'pattern_bowstring.png','pattern_fletching':'pattern_fletching.png',
 'pattern_arrowhead':'pattern_arrowhead.png','pattern_gear':'gear_cast.png',
}.items(): d(our, 'items/materials/' + fn)
d('pattern_shuriken_part', 'items/patterns/pattern_shuriken.png')
d('pattern_crossbow_limb', 'items/patterns/pattern_crossbowlimb.png')
d('pattern_crossbow_body', 'items/patterns/pattern_crossbowbody.png')
d('pattern_bow_limb', 'items/patterns/pattern_bowlimb.png')
# --- CASTS ---
for our, fn in {
 'blank_cast':'blank_cast.png','shovel_head_cast':'cast_shovel.png','axe_head_cast':'cast_axe.png',
 'large_guard_cast':'cast_largeguard.png','medium_guard_cast':'cast_mediumguard.png',
 'crossbar_cast':'cast_crossbar.png','binding_cast':'cast_binding.png','frypan_head_cast':'cast_frypan.png',
 'sign_head_cast':'cast_sign.png','knife_blade_cast':'cast_knifeblade.png','chisel_head_cast':'cast_chisel.png',
 'tough_rod_cast':'cast_largerod.png','tough_binding_cast':'cast_toughbinding.png',
 'large_plate_cast':'cast_largeplate.png','broad_axe_head_cast':'cast_broadaxe.png',
 'scythe_blade_cast':'cast_scythe.png','excavator_head_cast':'cast_excavator.png',
 'large_sword_blade_cast':'cast_largeblade.png','hammer_head_cast':'cast_hammerhead.png',
 'full_guard_cast':'cast_fullguard.png','bowstring_cast':'cast_bowstring.png','fletching_cast':'cast_fletching.png',
 'arrowhead_cast':'cast_arrowhead.png','ingot_cast':'cast_ingot.png','gem_cast':'cast_gem.png',
 'nugget_cast':'cast_nugget.png','gear_cast':'gear_cast.png',
}.items(): d(our, 'items/materials/' + fn)
d('shuriken_cast', 'items/patterns/cast_shuriken.png')
d('crossbow_limb_cast', 'items/patterns/cast_crossbowlimb.png')
d('crossbow_body_cast', 'items/patterns/cast_crossbowbody.png')
d('bow_limb_cast', 'items/patterns/cast_bowlimb.png')
# --- books ---
d('materials_and_you', 'items/tinkerbook_diary.png')
d('materials_and_you_2', 'items/tinkerbook_toolstation.png')
d('smeltery_secrets', 'items/tinkerbook_smeltery.png')
d('tinkers_diary', 'items/tinkerbook_blue.png')
d('tinkers_weaponry', 'items/tinkerbook_green.png')
# --- food ---
d('blue_slime_gel', 'items/food/edibleslime.png')
d('coagulated_blood', 'items/food/edibleblood.png')
d('bacon', 'items/food/bacon.png')
d('jerky_beef', 'items/food/jerky_beef.png')
d('jerky_pork', 'items/food/jerky_pork.png')
d('jerky_chicken', 'items/food/jerky_chicken.png')
d('jerky_mutton', 'items/food/jerky_mutton.png')
d('jerky_fish', 'items/food/jerky_fish.png')
d('jerky_zombie', 'items/food/jerky_monster.png')
d('jerky_blueslime', 'items/food/jerky_blueslime.png')
d('jerky_blood', 'items/food/jerky_blood.png')
d('diamond_apple', 'items/food/apple_diamond.png')
d('golden_head', 'items/skull_char_gold.png')
# --- armor / curios / travel gear ---
d('knapsack', 'items/armor/knapsack.png')
d('potion_launcher', 'items/potionlauncher.png')
d('creative_modifier', 'items/skull_char_gold.png')
for c in ('helmet','chestplate','leggings','boots'):
    d('wood_'+c, 'items/armor/wood_'+c+'.png')
for g in ('goggles','vest','wings','boots','gloves','belt'):
    d('travel_'+g, 'items/travelgear/travel_'+g+'.png')
d('heart_canister_empty', 'items/canister_empty.png')
d('red_heart_canister', 'items/canister_red.png')
d('yellow_heart_canister', 'items/canister_yellow.png')
d('green_heart_canister', 'items/canister_green.png')
# --- oreberries ---
for o in ('iron','gold','copper','tin','aluminum','essence'):
    d(o+'_oreberry', 'items/oreberries/oreberry_'+o+'.png')
# --- bowstrings / fletchings ---
d('bowstring', 'items/parts/string_bowstring.png')
d('enchanted_bowstring', 'items/parts/magicfabric_bowstring.png')
d('fiery_bowstring', 'items/parts/flamestring_bowstring.png')
d('fletching_feather', 'items/parts/feather_fletching.png')
d('fletching_leaf', 'items/parts/leaf_fletching.png')
d('fletching_slime', 'items/parts/slime_fletching.png')
d('fletching_blueslime', 'items/parts/blueslime_fletching.png')
d('fletching_slimeleaf', 'items/parts/slimeleaf_fletching.png')
d('boneana', 'items/broadsword/boneana.png')

# --- composed ammo ---
COMPOSED = {
 'arrow_ammo': ['items/arrow/wood_arrow_shaft.png','items/arrow/iron_arrow_head.png','items/arrow/feather_arrow_fletching.png'],
 'glass_arrows': ['items/arrow/wood_arrow_shaft.png','items/arrow/_arrow_head.png','items/arrow/_arrow_fletching.png'],
 'bolt_ammo': ['items/bolt/_bolt_shaft.png','items/bolt/_bolt_head.png','items/bolt/_bolt_fletching.png'],
 'shuriken': ['items/shuriken/_shuriken.png'],
 'throwing_knife': ['items/throwingknife/_knife_handle.png','items/throwingknife/_knife_blade.png'],
 'javelin': ['items/javelin/_javelin_handle.png','items/javelin/_javelin_head.png','items/javelin/_javelin_accessory.png'],
}

def tint(im, col):
    r,g,b,a = im.split()
    r = r.point(lambda v: v*col[0]//255)
    g = g.point(lambda v: v*col[1]//255)
    b = b.point(lambda v: v*col[2]//255)
    return Image.merge('RGBA',(r,g,b,a))

def load(rel):
    p = TEX / rel
    if not p.exists(): raise FileNotFoundError(rel)
    im = Image.open(p).convert('RGBA')
    if im.size[0] != im.size[1]:
        # animated strip (essence oreberry is 16x128 in TC1): use its first frame
        im = im.crop((0, 0, im.size[0], im.size[0]))
    return im

def build_all():
    out = {}   # our item -> (PIL image, set(source rels))
    srcs = set()
    # material tools
    for mat, col in MATS.items():
        for tool, (folder, layers) in TOOL_SPECS.items():
            canvas = Image.new('RGBA',(16,16),(0,0,0,0))
            used = []
            for kind, spec in layers:
                if kind == 'fix':
                    rel = f'items/{folder}/{spec}'
                    im = load(rel); used.append(rel)
                else:
                    relm = f'items/{folder}/{mat}{spec}.png'
                    p = TEX / relm
                    if p.exists():
                        im = load(relm); used.append(relm)
                    else:
                        relg = f'items/{folder}/_{spec.lstrip("_")}.png'
                        im = tint(load(relg), col); used.append(relg)
                canvas = Image.alpha_composite(canvas, im)
            out[f'{mat}_{tool}'] = (canvas, used)
    # generic tools
    for tool, layers in GENERIC_TOOLS.items():
        canvas = Image.new('RGBA',(16,16),(0,0,0,0)); used=[]
        for mat,folder,fn in layers:
            rel = f'items/{folder}/{fn}'
            # tint if filename starts with '_'
            im = load(rel); used.append(rel)
            canvas = Image.alpha_composite(canvas, im)
        out[tool] = (canvas, used)
    # direct
    for our, rel in DIRECT.items():
        out[our] = (load(rel), [rel])
    # composed
    for our, rels in COMPOSED.items():
        canvas = Image.new('RGBA',(16,16),(0,0,0,0)); used=[]
        for rel in rels:
            canvas = Image.alpha_composite(canvas, load(rel)); used.append(rel)
        out[our] = (canvas, used)
    return out

def apply_all():
    out = build_all()
    ours = {p.stem for p in OUT.glob('*.png')}
    missing = sorted(ours - set(out))
    extra = sorted(set(out) - ours)
    if missing or extra:
        raise SystemExit(f"texture set mismatch: missing={missing[:10]} extra={extra[:10]}")
    for our, (im, used) in out.items():
        im.save(OUT / (our + '.png'))
    return len(out)


def vendor(src_dir):
    global TEX
    src_dir = Path(src_dir)
    TEX = src_dir
    out = build_all()
    rels = sorted({s for _, us in out.values() for s in us})
    for rel in rels:
        dst = ORIG / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_dir / rel, dst)
    return len(rels)


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == '--vendor':
        n = vendor(sys.argv[2])
        print(f"vendored {n} official textures into {ORIG}")
    n = apply_all()
    print(f"applied original TC1 item textures: {n} files")
