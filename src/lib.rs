mod tc1_content;
mod tc_advancements;

use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex, MutexGuard};

use mod_api::{
    BlockPart, BlocksEvent, CanHarvestBlockEvent, ClientHost, ClientTickPreEvent, CriterionContext,
    CriterionTest, CriterionTestError, DataPackFilesEvent, GuiRenderPostEvent, Hand, Hooks,
    HostSide, HostTransaction, Identifier, InteractionResult, ItemPart, ItemPlace, ItemResource,
    ItemStack, ItemTooltipEvent, ItemsEvent, KeyRegistration, OnDestroyedByPlayerEvent, Registrar,
    RegistrationContext, ScreenRenderPostEvent, ServerHost, Tag, Text, UseItemEvent,
    UseItemOnEvent, UseWithoutItemEvent,
};

// ---------------------------------------------------------------------------
// Advancement triggers
// ---------------------------------------------------------------------------

struct AlwaysPass;

impl CriterionTest for AlwaysPass {
    fn test(&self, _criterion: &dyn CriterionContext) -> Result<bool, CriterionTestError> {
        Ok(true)
    }
}

/// Fires one of the mod's own advancement triggers for a server player.
fn grant_action(host: &mut dyn ServerHost, player: u128, trigger: &str) {
    let Some(p) = host.player(player) else {
        return;
    };
    let Ok(id) = Identifier::parse(trigger) else {
        return;
    };
    let _ = p.trigger_criterion(host, &id, Arc::new(AlwaysPass));
}

// ---------------------------------------------------------------------------
// Content declarations
// ---------------------------------------------------------------------------

/// id, template, hardness, explosion resistance, light, requires_tool, sounds
const BLOCK_DEFS: &[(&str, &str, f32, f32, u8, bool, &str)] = &[
    ("seared_bricks", "minecraft:stone", 3.5, 6.0, 0, true, "minecraft:stone"),
    ("seared_stone", "minecraft:stone", 3.0, 6.0, 0, true, "minecraft:stone"),
    ("seared_cracked_bricks", "minecraft:stone", 3.5, 6.0, 0, true, "minecraft:stone"),
    ("seared_fancy_bricks", "minecraft:stone", 3.5, 6.0, 0, true, "minecraft:stone"),
    ("seared_triangle_bricks", "minecraft:stone", 3.5, 6.0, 0, true, "minecraft:stone"),
    ("seared_glass", "minecraft:glass", 0.4, 0.3, 0, false, "minecraft:glass"),
    ("seared_controller", "minecraft:stone", 4.0, 8.0, 7, true, "minecraft:stone"),
    ("seared_drain", "minecraft:stone", 3.5, 6.0, 0, true, "minecraft:stone"),
    ("seared_tank", "minecraft:stone", 3.5, 6.0, 0, true, "minecraft:stone"),
    ("casting_table", "minecraft:stone", 3.5, 6.0, 0, true, "minecraft:stone"),
    ("casting_basin", "minecraft:stone", 3.5, 6.0, 0, true, "minecraft:stone"),
    ("part_builder", "minecraft:stone", 3.0, 6.0, 0, false, "minecraft:oak_planks"),
    ("tinker_station", "minecraft:stone", 3.0, 6.0, 0, false, "minecraft:oak_planks"),
    ("tinker_anvil", "minecraft:iron_block", 5.0, 12.0, 0, true, "minecraft:anvil"),
    ("cobalt_ore", "minecraft:stone", 3.0, 3.0, 0, true, "minecraft:stone"),
    ("cobalt_block", "minecraft:iron_block", 5.0, 6.0, 0, true, "minecraft:iron_block"),
    ("manyullyn_block", "minecraft:iron_block", 8.0, 12.0, 0, true, "minecraft:iron_block"),
];

/// id, template, max stack size
const ITEM_DEFS: &[(&str, &str, u8)] = &[
    ("grout", "minecraft:clay_ball", 64),
    ("seared_brick", "minecraft:brick", 64),
    ("cobalt_ingot", "minecraft:iron_ingot", 64),
    ("manyullyn_ingot", "minecraft:netherite_ingot", 64),
    ("raw_cobalt", "minecraft:raw_iron", 64),
    ("cobalt_nugget", "minecraft:iron_nugget", 64),
    ("manyullyn_nugget", "minecraft:iron_nugget", 64),
    ("slag", "minecraft:clay_ball", 64),
    ("sky_slime_ball", "minecraft:slime_ball", 64),
    ("earth_slime_ball", "minecraft:slime_ball", 64),
    ("blank_pattern", "minecraft:paper", 64),
    ("pickaxe_head_cast", "minecraft:gold_ingot", 16),
    ("sword_blade_cast", "minecraft:gold_ingot", 16),
    ("tool_handle_cast", "minecraft:gold_ingot", 16),
    ("pickaxe_head", "minecraft:iron_ingot", 64),
    ("shovel_head", "minecraft:iron_ingot", 64),
    ("axe_head", "minecraft:iron_ingot", 64),
    ("sword_blade", "minecraft:iron_ingot", 64),
    ("hammer_head", "minecraft:iron_ingot", 64),
    ("large_plate", "minecraft:iron_ingot", 64),
    ("tool_handle", "minecraft:stick", 64),
    ("tough_handle", "minecraft:stick", 64),
    ("binding", "minecraft:string", 64),
    ("wide_guard", "minecraft:iron_ingot", 64),
    ("tinker_manual", "minecraft:book", 1),
];

/// id, template, max damage, attack damage, attack speed
const TOOL_DEFS: &[(&str, &str, i32, f64, f64)] = &[
    ("pickaxe", "minecraft:iron_pickaxe", 1250, 2.0, -2.8),
    ("shovel", "minecraft:iron_shovel", 1250, 1.5, -3.0),
    ("axe", "minecraft:iron_axe", 1250, 6.0, -3.1),
    ("broad_sword", "minecraft:iron_sword", 1400, 7.0, -2.4),
    ("sledge_hammer", "minecraft:iron_pickaxe", 1600, 8.0, -3.3),
    ("excavator", "minecraft:iron_shovel", 1400, 5.0, -3.3),
];

// ---------------------------------------------------------------------------
// Component helpers (attribute modifiers)
// ---------------------------------------------------------------------------

enum C {
    Double(f64),
    Str(&'static str),
    List(Vec<C>),
    Obj(Vec<(&'static str, C)>),
}

fn tag_of(c: C) -> Tag {
    match c {
        C::Double(v) => Tag::Double(v.to_bits()),
        C::Str(s) => Tag::String(s.into()),
        C::List(items) => Tag::List(items.into_iter().map(tag_of).collect()),
        C::Obj(entries) => {
            Tag::compound(entries.into_iter().map(|(k, v)| (k, tag_of(v))).collect::<Vec<_>>())
        }
    }
}

fn attribute_modifiers(damage: f64, speed: f64) -> Tag {
    tag_of(C::List(vec![
        C::Obj(vec![
            ("type", C::Str("minecraft:attack_damage")),
            ("id", C::Str("minecraft:base_attack_damage")),
            ("amount", C::Double(damage)),
            ("operation", C::Str("add_value")),
            ("slot", C::Str("mainhand")),
        ]),
        C::Obj(vec![
            ("type", C::Str("minecraft:attack_speed")),
            ("id", C::Str("minecraft:base_attack_speed")),
            ("amount", C::Double(speed)),
            ("operation", C::Str("add_value")),
            ("slot", C::Str("mainhand")),
        ]),
    ]))
}

// ---------------------------------------------------------------------------
// Gameplay tables
// ---------------------------------------------------------------------------

/// input item id -> output item id (smeltery controller)
const SMELT_TABLE: &[(&str, &str)] = &[
    ("minecraft:raw_iron", "minecraft:iron_ingot"),
    ("minecraft:raw_copper", "minecraft:copper_ingot"),
    ("minecraft:raw_gold", "minecraft:gold_ingot"),
    ("minecraft:iron_ore", "minecraft:iron_ingot"),
    ("minecraft:deepslate_iron_ore", "minecraft:iron_ingot"),
    ("minecraft:gold_ore", "minecraft:gold_ingot"),
    ("minecraft:deepslate_gold_ore", "minecraft:gold_ingot"),
    ("minecraft:copper_ore", "minecraft:copper_ingot"),
    ("minecraft:deepslate_copper_ore", "minecraft:copper_ingot"),
    ("tconstruct:raw_cobalt", "tconstruct:cobalt_ingot"),
    ("tconstruct:cobalt_ore", "tconstruct:cobalt_ingot"),
    ("minecraft:cobblestone", "tconstruct:seared_stone"),
    ("minecraft:sand", "minecraft:glass"),
    ("tconstruct:copper_ore", "tconstruct:copper_ingot"),
    ("tconstruct:tin_ore", "tconstruct:tin_ingot"),
    ("tconstruct:aluminum_ore", "tconstruct:aluminum_ingot"),
    ("tconstruct:ardite_ore", "tconstruct:ardite_ingot"),
    ("tconstruct:nether_cobalt", "tconstruct:cobalt_ingot"),
    ("tconstruct:nether_ardite", "tconstruct:ardite_ingot"),
    ("tconstruct:nether_slag", "tconstruct:slag"),
    ("tconstruct:copper_gravel_ore", "tconstruct:copper_ingot"),
    ("tconstruct:tin_gravel_ore", "tconstruct:tin_ingot"),
    ("tconstruct:aluminum_gravel_ore", "tconstruct:aluminum_ingot"),
    ("tconstruct:iron_gravel_ore", "minecraft:iron_ingot"),
    ("tconstruct:gold_gravel_ore", "minecraft:gold_ingot"),
    ("tconstruct:blue_slime_crystal", "tconstruct:blue_slime_ball"),
    ("tconstruct:slime_crystal", "tconstruct:earth_slime_ball"),
];

const PART_TABLE: &[(&str, &str)] = &[
    ("tconstruct:blank_pattern", "tconstruct:tool_handle"),
    ("minecraft:cobblestone", "tconstruct:pickaxe_head"),
    ("minecraft:iron_ingot", "tconstruct:shovel_head"),
    ("tconstruct:cobalt_ingot", "tconstruct:axe_head"),
    ("tconstruct:manyullyn_ingot", "tconstruct:hammer_head"),
    ("tconstruct:copper_ingot", "tconstruct:knife_blade"),
    ("tconstruct:bronze_ingot", "tconstruct:medium_guard"),
    ("tconstruct:steel_ingot", "tconstruct:large_sword_blade"),
    ("tconstruct:alumite_ingot", "tconstruct:scythe_blade"),
    ("tconstruct:ardite_ingot", "tconstruct:excavator_head"),
    ("tconstruct:aluminum_ingot", "tconstruct:crossbar"),
    ("tconstruct:tin_ingot", "tconstruct:chisel_head"),
    ("minecraft:bone", "tconstruct:tough_handle"),
    ("minecraft:string", "tconstruct:binding"),
    ("minecraft:stick", "tconstruct:tool_handle"),
];

const CAST_TABLE: &[(&str, &str)] = &[
    ("tconstruct:cobalt_ingot", "tconstruct:pickaxe_head"),
    ("tconstruct:manyullyn_ingot", "tconstruct:sword_blade"),
    ("minecraft:iron_ingot", "tconstruct:wide_guard"),
    ("tconstruct:copper_ingot", "tconstruct:knife_blade"),
    ("tconstruct:tin_ingot", "tconstruct:chisel_head"),
    ("tconstruct:aluminum_ingot", "tconstruct:crossbar"),
    ("tconstruct:bronze_ingot", "tconstruct:medium_guard"),
    ("tconstruct:alumite_ingot", "tconstruct:scythe_blade"),
    ("tconstruct:steel_ingot", "tconstruct:large_sword_blade"),
    ("tconstruct:ardite_ingot", "tconstruct:excavator_head"),
    ("minecraft:gold_ingot", "tconstruct:tough_handle"),
];

const CAST_BASIN: &[(&str, &str)] = &[
    ("minecraft:iron_ingot", "minecraft:iron_block"),
    ("minecraft:gold_ingot", "minecraft:gold_block"),
    ("minecraft:copper_ingot", "minecraft:copper_block"),
    ("tconstruct:cobalt_ingot", "tconstruct:cobalt_block"),
    ("tconstruct:manyullyn_ingot", "tconstruct:manyullyn_block"),
    ("tconstruct:ardite_ingot", "tconstruct:ardite_block"),
    ("tconstruct:tin_ingot", "tconstruct:tin_block"),
    ("tconstruct:aluminum_ingot", "tconstruct:aluminum_block"),
    ("tconstruct:bronze_ingot", "tconstruct:bronze_block"),
    ("tconstruct:aluminum_brass_ingot", "tconstruct:aluminum_brass_block"),
    ("tconstruct:alumite_ingot", "tconstruct:alumite_block"),
    ("tconstruct:steel_ingot", "tconstruct:steel_block"),
];


/// input item id -> dried jerky item (drying rack)
const DRY_TABLE: &[(&str, &str)] = &[
    ("minecraft:beef", "tconstruct:jerky_beef"),
    ("minecraft:porkchop", "tconstruct:jerky_pork"),
    ("minecraft:chicken", "tconstruct:jerky_chicken"),
    ("minecraft:mutton", "tconstruct:jerky_mutton"),
    ("minecraft:cod", "tconstruct:jerky_fish"),
    ("minecraft:salmon", "tconstruct:jerky_fish"),
    ("minecraft:rotten_flesh", "tconstruct:jerky_zombie"),
    ("tconstruct:blue_slime_gel", "tconstruct:jerky_blueslime"),
    ("tconstruct:coagulated_blood", "tconstruct:jerky_blood"),
];

/// head item id -> (finished tool id, extra parts consumed from the inventory)
const ASSEMBLY: &[(&str, &str, &[&str])] = &[
    ("tconstruct:pickaxe_head", "tconstruct:pickaxe", &["tconstruct:tool_handle", "tconstruct:binding"]),
    ("tconstruct:shovel_head", "tconstruct:shovel", &["tconstruct:tool_handle", "tconstruct:binding"]),
    ("tconstruct:axe_head", "tconstruct:axe", &["tconstruct:tool_handle", "tconstruct:binding"]),
    ("tconstruct:sword_blade", "tconstruct:broad_sword", &["tconstruct:wide_guard", "tconstruct:tool_handle"]),
    ("tconstruct:hammer_head", "tconstruct:sledge_hammer", &["tconstruct:tough_handle", "tconstruct:large_plate"]),
    ("tconstruct:large_plate", "tconstruct:excavator", &["tconstruct:tough_handle", "tconstruct:large_plate"]),
];

// ---------------------------------------------------------------------------
// Server-side helpers
// ---------------------------------------------------------------------------

fn zh_name(id: &str) -> &'static str {
    match id {
        "minecraft:raw_iron" => "粗铁",
        "minecraft:raw_copper" => "粗铜",
        "minecraft:raw_gold" => "粗金",
        "minecraft:iron_ingot" => "铁锭",
        "minecraft:copper_ingot" => "铜锭",
        "minecraft:gold_ingot" => "金锭",
        "minecraft:iron_ore" => "铁矿石",
        "minecraft:deepslate_iron_ore" => "深板岩铁矿石",
        "minecraft:gold_ore" => "金矿石",
        "minecraft:deepslate_gold_ore" => "深板岩金矿石",
        "minecraft:copper_ore" => "铜矿石",
        "minecraft:deepslate_copper_ore" => "深板岩铜矿石",
        "minecraft:cobblestone" => "圆石",
        "minecraft:sand" => "沙子",
        "minecraft:glass" => "玻璃",
        "minecraft:iron_block" => "铁块",
        "minecraft:gold_block" => "金块",
        "minecraft:copper_block" => "铜块",
        "tconstruct:grout" => "焦黑泥浆",
        "tconstruct:seared_brick" => "焦黑砖",
        "tconstruct:seared_bricks" => "焦黑砖块",
        "tconstruct:seared_stone" => "焦黑石",
        "tconstruct:cobalt_ingot" => "钴锭",
        "tconstruct:cobalt_nugget" => "钴粒",
        "tconstruct:manyullyn_ingot" => "玛玉灵锭",
        "tconstruct:manyullyn_nugget" => "玛玉灵粒",
        "tconstruct:raw_cobalt" => "粗钴",
        "tconstruct:cobalt_ore" => "钴矿石",
        "tconstruct:cobalt_block" => "钴块",
        "tconstruct:manyullyn_block" => "玛玉灵块",
        "tconstruct:slag" => "焦黑熔渣",
        "tconstruct:sky_slime_ball" => "天蓝粘液球",
        "tconstruct:earth_slime_ball" => "大地粘液球",
        "tconstruct:blank_pattern" => "空白模具",
        "tconstruct:pickaxe_head_cast" => "镐头铸模",
        "tconstruct:sword_blade_cast" => "剑刃铸模",
        "tconstruct:tool_handle_cast" => "手柄铸模",
        "tconstruct:pickaxe_head" => "镐头",
        "tconstruct:shovel_head" => "铲头",
        "tconstruct:axe_head" => "斧头",
        "tconstruct:sword_blade" => "剑刃",
        "tconstruct:hammer_head" => "锤头",
        "tconstruct:large_plate" => "大板",
        "tconstruct:tool_handle" => "工具柄",
        "tconstruct:tough_handle" => "坚韧手柄",
        "tconstruct:binding" => "绑定结",
        "tconstruct:wide_guard" => "宽护手",
        "tconstruct:tinker_manual" => "匠魂手册",
        "tconstruct:pickaxe" => "工匠镐",
        "tconstruct:shovel" => "工匠铲",
        "tconstruct:axe" => "工匠斧",
        "tconstruct:broad_sword" => "工匠宽剑",
        "tconstruct:sledge_hammer" => "工匠锤",
        "tconstruct:excavator" => "工匠大铲",
        "tconstruct:copper_ore" => "铜矿石",
        "tconstruct:tin_ore" => "锡矿石",
        "tconstruct:aluminum_ore" => "铝矿石",
        "tconstruct:ardite_ore" => "阿迪特矿石",
        "tconstruct:nether_cobalt" => "下界钴矿石",
        "tconstruct:nether_ardite" => "下界阿迪特矿石",
        "tconstruct:nether_slag" => "下界熔渣",
        "tconstruct:copper_gravel_ore" => "铜矿砾",
        "tconstruct:tin_gravel_ore" => "锡矿砾",
        "tconstruct:aluminum_gravel_ore" => "铝矿砾",
        "tconstruct:iron_gravel_ore" => "铁矿砾",
        "tconstruct:gold_gravel_ore" => "金矿砾",
        "tconstruct:copper_ingot" => "铜锭",
        "tconstruct:tin_ingot" => "锡锭",
        "tconstruct:aluminum_ingot" => "铝锭",
        "tconstruct:ardite_ingot" => "阿迪特锭",
        "tconstruct:bronze_ingot" => "青铜锭",
        "tconstruct:aluminum_brass_ingot" => "铝黄铜锭",
        "tconstruct:alumite_ingot" => "铝玛瑙锭",
        "tconstruct:steel_ingot" => "钢锭",
        "tconstruct:obsidian_ingot" => "黑曜石锭",
        "tconstruct:pig_iron_ingot" => "生铁锭",
        "tconstruct:blue_slime_crystal" => "天蓝粘液水晶",
        "tconstruct:slime_crystal" => "大地粘液水晶",
        "tconstruct:blue_slime_ball" => "天蓝粘液球",
        "tconstruct:knife_blade" => "小刀刀刃",
        "tconstruct:chisel_head" => "凿头",
        "tconstruct:crossbar" => "弩臂",
        "tconstruct:medium_guard" => "中护手",
        "tconstruct:large_sword_blade" => "大剑刃",
        "tconstruct:scythe_blade" => "镰刀刀刃",
        "tconstruct:excavator_head" => "大铲头",
        "tconstruct:jerky_beef" => "牛肉干",
        "tconstruct:jerky_pork" => "猪肉干",
        "tconstruct:jerky_chicken" => "鸡肉干",
        "tconstruct:jerky_mutton" => "羊肉干",
        "tconstruct:jerky_fish" => "鱼干",
        "tconstruct:jerky_zombie" => "僵尸肉干",
        "tconstruct:jerky_blueslime" => "蓝粘液肉干",
        "tconstruct:jerky_blood" => "血滴肉干",
        "tconstruct:materials_and_you" => "匠魂宝典Ⅰ",
        "tconstruct:materials_and_you_2" => "匠魂宝典Ⅱ",
        "tconstruct:smeltery_secrets" => "冶炼秘术",
        "tconstruct:tinkers_diary" => "匠人日记",
        "tconstruct:tinkers_weaponry" => "工匠武器",
        _ => "物品",
    }
}

fn action_bar(host: &mut dyn ServerHost, player: u128, msg: &str) {
    if let Some(p) = host.player(player) {
        let _ = p.action_bar(host, Text::literal(msg));
    }
}

/// Takes `n` of the held stack and puts one `out_id` in its place (rest rolls into the inventory).
fn convert_items(
    host: &mut dyn ServerHost,
    player: u128,
    hand: Hand,
    stack: &ItemStack,
    out_id: &str,
    n: u32,
) -> bool {
    if stack.count() < n {
        return false;
    }
    let Ok(out_ident) = Identifier::parse(out_id) else {
        return false;
    };
    let Some(out_key) = host.item_key(&out_ident) else {
        return false;
    };
    let Some(out_stack) = ItemStack::new(out_key, 1) else {
        return false;
    };
    let old_res = ItemResource::of(stack);
    let out_res = ItemResource::of(&out_stack);
    let place = ItemPlace::PlayerHand { player, hand };
    host.transaction(|host, tx| -> Result<(), ()> {
        if place.extract(&mut *host, tx, &old_res, n) != n {
            return Err(());
        }
        if place.insert(&mut *host, tx, &out_res, 1) != 1 {
            return Err(());
        }
        Ok(())
    })
    .is_ok()
}

fn missing_msg(head: &str, out: &str, extras: &[&str]) -> String {
    let mut s = format!("工匠站：合成{}需要 {} + ", zh_name(out), zh_name(head));
    for (i, e) in extras.iter().enumerate() {
        if i > 0 {
            s.push_str(" + ");
        }
        s.push_str(zh_name(e));
    }
    s
}

/// Tries to assemble a finished tool from the held tool head plus parts in the inventory.
fn station_assemble(
    host: &mut dyn ServerHost,
    player: u128,
    hand: Hand,
    stack: &ItemStack,
) -> Result<String, String> {
    let head_id = stack.item().id(host);
    let Some(row) = ASSEMBLY.iter().find(|r| r.0 == head_id) else {
        return Err(String::new());
    };
    let (head, out, extras) = *row;
    if stack.count() == 0 {
        return Err(String::new());
    }
    let mut planned: Vec<(i32, u32)> = Vec::new();
    let mut picks: Vec<(i32, ItemResource)> = Vec::new();
    for extra in extras {
        let Ok(extra_ident) = Identifier::parse(extra) else {
            return Err(missing_msg(head, out, extras));
        };
        let Some(extra_key) = host.item_key(&extra_ident) else {
            return Err(missing_msg(head, out, extras));
        };
        let mut found: Option<(i32, ItemResource)> = None;
        for slot in 0..36i32 {
            let place = ItemPlace::PlayerSlot { player, slot };
            let Some(st) = place.stack(host) else {
                continue;
            };
            if st.item() != extra_key {
                continue;
            }
            let used: u32 = planned
                .iter()
                .filter(|(s, _)| *s == slot)
                .map(|(_, c)| *c)
                .sum();
            if st.count() > used {
                found = Some((slot, ItemResource::of(&st)));
                break;
            }
        }
        let Some((slot, res)) = found else {
            return Err(missing_msg(head, out, extras));
        };
        planned.push((slot, 1));
        picks.push((slot, res));
    }
    let Ok(out_ident) = Identifier::parse(out) else {
        return Err(String::new());
    };
    let Some(out_key) = host.item_key(&out_ident) else {
        return Err(String::new());
    };
    let Some(out_stack) = ItemStack::new(out_key, 1) else {
        return Err(String::new());
    };
    let head_res = ItemResource::of(stack);
    let out_res = ItemResource::of(&out_stack);
    let hand_place = ItemPlace::PlayerHand { player, hand };
    let result = host.transaction(|host, tx| -> Result<(), ()> {
        if hand_place.extract(&mut *host, tx, &head_res, 1) != 1 {
            return Err(());
        }
        for (slot, eres) in &picks {
            let p = ItemPlace::PlayerSlot { player, slot: *slot };
            if p.extract(&mut *host, tx, eres, 1) != 1 {
                return Err(());
            }
        }
        if hand_place.insert(&mut *host, tx, &out_res, 1) != 1 {
            return Err(());
        }
        Ok(())
    });
    match result {
        Ok(()) => Ok(format!("工匠站：{} + 配件 → {}", zh_name(head), zh_name(out))),
        Err(()) => Err(missing_msg(head, out, extras)),
    }
}

/// Generic conversion block: looks up the held item in `table` and converts `n` to one output.
fn convert_from_table(
    host: &mut dyn ServerHost,
    player: u128,
    hand: Hand,
    stack: &ItemStack,
    table: &[(&str, &str)],
    n: u32,
    label: &str,
    trigger: Option<&str>,
) -> Option<InteractionResult> {
    if stack.count() == 0 {
        return None;
    }
    let in_id = stack.item().id(host);
    let (_, out) = table.iter().find(|(inp, _)| *inp == in_id.as_str())?;
    if convert_items(host, player, hand, stack, out, n) {
        if let Some(trigger) = trigger {
            grant_action(host, player, trigger);
        }
        let msg = format!("{}：{} → {}", label, zh_name(&in_id), zh_name(out));
        action_bar(host, player, &msg);
        Some(InteractionResult::SuccessServer)
    } else if stack.count() < n {
        let msg = format!(
            "{}：需要 {} 个{}（当前 {} 个）",
            label,
            n,
            zh_name(&in_id),
            stack.count()
        );
        action_bar(host, player, &msg);
        Some(InteractionResult::SuccessServer)
    } else {
        None
    }
}

// ---------------------------------------------------------------------------
// Block parts
// ---------------------------------------------------------------------------

#[derive(Default)]
struct SmelteryController;

#[mod_api::horizon_part]
impl BlockPart for SmelteryController {
    fn use_item_on(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseItemOnEvent<'_>,
    ) -> Option<InteractionResult> {
        let click = event.click;
        let stack = click.stack?;
        convert_from_table(host, click.player, click.hand, stack, SMELT_TABLE, 1, "冶炼炉", Some("tconstruct:smelt"))
    }

    fn use_without_item(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseWithoutItemEvent<'_>,
    ) -> Option<InteractionResult> {
        action_bar(
            host,
            event.click.player,
            "冶炼炉控制器：手持粗矿/原矿/矿砾/圆石/沙子/粘液水晶右键即可冶炼",
        );
        None
    }
}

#[derive(Default)]
struct PartBuilder;

#[mod_api::horizon_part]
impl BlockPart for PartBuilder {
    fn use_item_on(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseItemOnEvent<'_>,
    ) -> Option<InteractionResult> {
        let click = event.click;
        let stack = click.stack?;
        convert_from_table(
            host,
            click.player,
            click.hand,
            stack,
            PART_TABLE,
            1,
            "部件制造台",
            Some("tconstruct:part_builder"),
        )
    }

    fn use_without_item(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseWithoutItemEvent<'_>,
    ) -> Option<InteractionResult> {
        action_bar(
            host,
            event.click.player,
            "部件制造台：空白模具/圆石/金属锭/骨头/线/木棍右键加工成工具部件",
        );
        None
    }
}

#[derive(Default)]
struct CastingTable;

#[mod_api::horizon_part]
impl BlockPart for CastingTable {
    fn use_item_on(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseItemOnEvent<'_>,
    ) -> Option<InteractionResult> {
        let click = event.click;
        let stack = click.stack?;
        convert_from_table(
            host,
            click.player,
            click.hand,
            stack,
            CAST_TABLE,
            1,
            "铸造台",
            Some("tconstruct:cast"),
        )
    }

    fn use_without_item(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseWithoutItemEvent<'_>,
    ) -> Option<InteractionResult> {
        action_bar(
            host,
            event.click.player,
            "铸造台：钴锭→镐头，玛玉灵锭→剑刃，铁锭→宽护手，铜锡铝青铜钢等→更多部件",
        );
        None
    }
}

#[derive(Default)]
struct CastingBasin;

#[mod_api::horizon_part]
impl BlockPart for CastingBasin {
    fn use_item_on(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseItemOnEvent<'_>,
    ) -> Option<InteractionResult> {
        let click = event.click;
        let stack = click.stack?;
        convert_from_table(
            host,
            click.player,
            click.hand,
            stack,
            CAST_BASIN,
            9,
            "铸造盆",
            Some("tconstruct:cast"),
        )
    }

    fn use_without_item(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseWithoutItemEvent<'_>,
    ) -> Option<InteractionResult> {
        action_bar(
            host,
            event.click.player,
            "铸造盆：手持 9 个金属锭右键 → 对应金属块",
        );
        None
    }
}

#[derive(Default)]
struct TinkerStation;

#[mod_api::horizon_part]
impl BlockPart for TinkerStation {
    fn use_item_on(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseItemOnEvent<'_>,
    ) -> Option<InteractionResult> {
        let click = event.click;
        let stack = click.stack?;
        if stack.count() == 0 {
            return None;
        }
        match station_assemble(host, click.player, click.hand, stack) {
            Ok(msg) => {
                grant_action(host, click.player, "tconstruct:assemble");
                action_bar(host, click.player, &msg);
                Some(InteractionResult::SuccessServer)
            }
            Err(msg) => {
                if !msg.is_empty() {
                    action_bar(host, click.player, &msg);
                }
                None
            }
        }
    }

    fn use_without_item(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseWithoutItemEvent<'_>,
    ) -> Option<InteractionResult> {
        action_bar(
            host,
            event.click.player,
            "工匠站：手持工具头右键，自动消耗背包中的手柄与配件",
        );
        None
    }
}

#[derive(Default)]
struct DryingRack;

#[mod_api::horizon_part]
impl BlockPart for DryingRack {
    fn use_item_on(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseItemOnEvent<'_>,
    ) -> Option<InteractionResult> {
        let click = event.click;
        let stack = click.stack?;
        convert_from_table(host, click.player, click.hand, stack, DRY_TABLE, 1, "风干架", Some("tconstruct:dry_food"))
    }

    fn use_without_item(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseWithoutItemEvent<'_>,
    ) -> Option<InteractionResult> {
        action_bar(
            host,
            event.click.player,
            "风干架：手持生肉/鱼/腐肉/凝血右键，风干成美味肉干",
        );
        None
    }
}

struct HintBlock(&'static str);

/// Ore blocks: pop their drop directly. Their loot tables live in the mod's virtual data
/// layer and are not seen by the engine's loot loader, so vanilla-style breaking would
/// destroy the block without an item. Creative mode still removes the block silently.
struct OreDrops(&'static str);

#[mod_api::horizon_part]
impl BlockPart for OreDrops {
    fn can_harvest_block(&self, _host: HostSide<'_>, event: &mut CanHarvestBlockEvent) {
        event.can_harvest = true;
    }

    fn on_destroyed_by_player(
        &self,
        host: &mut dyn ServerHost,
        event: &mut OnDestroyedByPlayerEvent<'_>,
    ) -> Option<bool> {
        let creative = host
            .player(event.player)
            .and_then(|p| p.is_creative(host))
            .unwrap_or(false);
        let stack = {
            let ident = Identifier::parse(self.0).ok()?;
            let key = host.item_key(&ident)?;
            ItemStack::new(key, 1)?
        };
        for dim in [
            "minecraft:overworld",
            "minecraft:the_nether",
            "minecraft:the_end",
        ] {
            let Some(level) = host.level(dim) else {
                continue;
            };
            if level.block(host, event.pos) != Some(event.state.block()) {
                continue;
            }
            if level.remove_block(host, event.pos, false) {
                if !creative {
                    let _ = level.pop_resource(host, event.pos, stack);
                    grant_action(host, event.player, "tconstruct:mine_ore");
                }
                return Some(true);
            }
        }
        None
    }
}

#[mod_api::horizon_part]
impl BlockPart for HintBlock {
    fn use_without_item(
        &self,
        host: &mut dyn ServerHost,
        event: &mut UseWithoutItemEvent<'_>,
    ) -> Option<InteractionResult> {
        action_bar(host, event.click.player, self.0);
        None
    }
}

// ---------------------------------------------------------------------------
// Item part: Tinker's Manual
// ---------------------------------------------------------------------------

#[derive(Default)]
struct TinkerManual;

const MANUAL_CHAT: &[&str] = &[
    "══ 匠魂手册 · Tinkers' Construct ══",
    "【冶炼炉】焦黑砖块 + 控制器可搭出冶炼炉；手持粗矿/原矿/圆石右键控制器：粗矿→锭，圆石→焦黑石，沙子→玻璃。",
    "【铸模】空白模具 + 金锭 + 部件 → 对应铸模（镐头/剑刃/手柄）。",
    "【部件制造台】空白模具→工具柄；圆石→镐头；铁锭→铲头；钴锭→斧头；玛玉灵锭→锤头；铜/锡/铝/青铜/钢/铝玛瑙/阿迪特锭也能加工成对应部件。",
    "【铸造台】钴锭→镐头；玛玉灵锭→剑刃；铁锭→宽护手；铜/锡/铝/青铜/钢/铝玛瑙/阿迪特锭和金锭可铸出更多部件。",
    "【铸造盆】手持 9 个金属锭右键 → 对应金属块（铁/金/铜/钴/玛玉灵/阿迪特/锡/铝/青铜/铝黄铜/铝玛瑙/钢）。",
    "【工匠站】手持工具头右键，消耗背包中的手柄/绑定/配件，直接组装成品工具。",
    "【世界矿石】稀有度越高层数越低：常见 32~128、少见 0~64、稀有 -32~32、史诗 -64~0（下界 32~112 / 16~64 / 0~32）；主世界生成铜/锡/铝/金矿砾与钴/阿迪特矿，下界生成钴/阿迪特/熔渣矿。",
    "【成就】在进度界面（默认 L 键）查看匠魂成就树，共 20 项，从焦黑第一砖到玛玉灵宗师。",
    "【风干架】手持生肉/鱼/腐肉/蓝粘液/凝血右键，风干成牛肉干、鱼干、僵尸肉干等即食食物。",
    "【合成】工作台配方可合成全部 399 件材质工具、30 种模具、31 种铸模、合金、金属粒/块、染色玻璃与装饰方块。",
    "【材料】粗钴/钴矿石/下界钴矿→钴锭；2 钴锭 + 下界合金碎片 → 玛玉灵锭；铜+锡→青铜；2 铝+黑曜石锭→铝玛瑙；铁+煤→钢；9 粒 ↔ 1 锭，9 锭 ↔ 1 块。",
    "【工具】工匠镐、工匠铲、工匠斧、工匠宽剑（伤害 7）、工匠锤（伤害 8）、工匠大铲。",
    "【按键】按 K 可随时打开/关闭匠魂手册面板（可在按键设置中修改）。",
];

#[mod_api::horizon_part]
impl ItemPart for TinkerManual {
    fn use_item(
        &self,
        host: HostSide<'_>,
        event: &mut UseItemEvent<'_>,
    ) -> Option<InteractionResult> {
        match host {
            HostSide::Client(_) => {
                lock(&UI).open = true;
                Some(InteractionResult::Success)
            }
            HostSide::Server(host) => {
                if let Some(p) = host.player(event.player) {
                    for line in MANUAL_CHAT {
                        let _ = p.tell(host, Text::literal(*line));
                    }
                    let _ = p.action_bar(
                        host,
                        Text::literal("已翻开《匠魂手册》 · 按 K 可随时开关手册面板"),
                    );
                    Some(InteractionResult::SuccessServer)
                } else {
                    None
                }
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Client HUD (Tinker's Manual panel)
// ---------------------------------------------------------------------------

struct Ui {
    open: bool,
}

impl Ui {
    const fn new() -> Self {
        Self { open: false }
    }
}

static UI: Mutex<Ui> = Mutex::new(Ui::new());
static SCREEN_SEEN: AtomicU64 = AtomicU64::new(0);
const SCREEN_MS: u64 = 350;

fn lock<T>(m: &Mutex<T>) -> MutexGuard<'_, T> {
    m.lock().unwrap_or_else(|e| e.into_inner())
}

fn screen_up(host: &dyn ClientHost) -> bool {
    host.millis()
        .saturating_sub(SCREEN_SEEN.load(Ordering::Relaxed))
        < SCREEN_MS
}

const MANUAL_LINES: &[(&str, &str)] = &[
    ("冶炼", "控制器：粗矿/原矿右键 → 对应锭"),
    ("", "焦黑砖块 + 控制器 = 冶炼炉"),
    ("铸造", "铸造台：钴锭→镐头，玛玉灵锭→剑刃"),
    ("", "铸造盆：9 锭 → 金属块"),
    ("部件", "部件制造台：模具/材料 → 工具部件"),
    ("工匠站", "工具头 + 背包手柄/绑定 → 成品工具"),
    ("材料", "粗钴烧炼；2 钴 + 下界合金碎片 = 玛玉灵"),
    ("按键", "K 或右键手册 开关此面板"),
    ("关闭", "再次按 K 关闭此面板"),
];

fn draw_manual(host: &dyn ClientHost, event: &mut GuiRenderPostEvent<'_>) {
    if event.gui_hidden || !host.playing() || screen_up(host) {
        return;
    }
    if !lock(&UI).open {
        return;
    }
    let size = event.batch.size();
    if !(size[0] > 0.0 && size[1] > 0.0) {
        return;
    }
    let title = "匠魂手册  Tinkers' Construct";
    let mut w = (event.batch.text_width(title) + 28.0).max(200.0);
    for (label, body) in MANUAL_LINES {
        let lw = if label.is_empty() {
            14.0
        } else {
            event.batch.text_width(label) + 10.0
        };
        w = w.max(lw + event.batch.text_width(body) + 24.0);
    }
    let line_h = 12.0;
    let h = 26.0 + MANUAL_LINES.len() as f32 * line_h + 8.0;
    let x = (size[0] - w - 8.0).max(4.0);
    let y = ((size[1] - h) * 0.5).max(4.0);
    event.batch.fill([x + 2.0, y + 2.0, w, h], 0x80_00_00_00);
    event.batch.fill([x, y, w, h], 0xEE_1E_18_16);
    event.batch.fill([x, y, w, 2.0], 0xFF_C7_9A_45);
    event.batch.fill([x, y + h - 2.0, w, 2.0], 0xFF_C7_9A_45);
    event.batch.fill([x, y, 2.0, h], 0xFF_C7_9A_45);
    event.batch.fill([x + w - 2.0, y, 2.0, h], 0xFF_C7_9A_45);
    event.batch.fill([x + 2.0, y + 2.0, w - 4.0, 18.0], 0xFF_3A_27_20);
    event.batch.text(title, [x + 10.0, y + 6.0], 0xFF_FF_E0_82, false);
    let mut ty = y + 26.0;
    for (label, body) in MANUAL_LINES {
        if label.is_empty() {
            event.batch.text(body, [x + 14.0, ty], 0xFF_E8_E0_CC, false);
        } else {
            event.batch.text(label, [x + 8.0, ty], 0xFF_8F_D0_FF, false);
            let bx = x + 8.0 + event.batch.text_width(label) + 6.0;
            event.batch.text(body, [bx, ty], 0xFF_E8_E0_CC, false);
        }
        ty += line_h;
    }
}

// ---------------------------------------------------------------------------
// Tooltips
// ---------------------------------------------------------------------------

const fn col(r: u8, g: u8, b: u8) -> u32 {
    0xFF00_0000 | ((b as u32) << 16) | ((g as u32) << 8) | (r as u32)
}
const C_GOLD: u32 = col(255, 200, 96);
const C_AZURE: u32 = col(130, 200, 255);
const C_CREAM: u32 = col(232, 224, 204);
const C_PURPLE: u32 = col(190, 150, 255);
const C_DIM: u32 = col(150, 146, 138);

/// header, body lines, body colour
fn tips_for(id: &str) -> Option<(&'static str, &'static [&'static str], u32)> {
    match id {
        // Finished tools
        "tconstruct:pickaxe" => Some((
            "◆ 匠魂工具 · 工匠镐",
            &["耐久 1250 · 攻击伤害 +2", "镐头：可快速开采石头与矿石"],
            C_AZURE,
        )),
        "tconstruct:shovel" => Some((
            "◆ 匠魂工具 · 工匠铲",
            &["耐久 1250 · 攻击伤害 +1.5", "铲头：挖掘泥土、沙子与沙砾更快"],
            C_AZURE,
        )),
        "tconstruct:axe" => Some((
            "◆ 匠魂工具 · 工匠斧",
            &["耐久 1250 · 攻击伤害 +6", "斧头：劈砍原木与木质方块"],
            C_AZURE,
        )),
        "tconstruct:broad_sword" => Some((
            "◆ 匠魂工具 · 工匠宽剑",
            &["耐久 1400 · 攻击伤害 +7", "宽护手：宽阔的剑刃，近战利器"],
            C_AZURE,
        )),
        "tconstruct:sledge_hammer" => Some((
            "◆ 匠魂工具 · 工匠锤",
            &["耐久 1600 · 攻击伤害 +8", "重武器：攻速较慢，一击势大力沉"],
            C_AZURE,
        )),
        "tconstruct:excavator" => Some((
            "◆ 匠魂工具 · 工匠大铲",
            &["耐久 1400 · 攻击伤害 +5", "大板铲头：适合大面积开掘"],
            C_AZURE,
        )),
        // Tool parts
        "tconstruct:pickaxe_head" => Some((
            "◆ 匠魂部件 · 镐头",
            &["工匠站：镐头 + 工具柄 + 绑定结 → 工匠镐", "铸造台：钴锭可铸出镐头"],
            C_CREAM,
        )),
        "tconstruct:shovel_head" => Some((
            "◆ 匠魂部件 · 铲头",
            &["工匠站：铲头 + 工具柄 + 绑定结 → 工匠铲", "部件制造台：铁锭可加工成铲头"],
            C_CREAM,
        )),
        "tconstruct:axe_head" => Some((
            "◆ 匠魂部件 · 斧头",
            &["工匠站：斧头 + 工具柄 + 绑定结 → 工匠斧", "部件制造台：钴锭可加工成斧头"],
            C_CREAM,
        )),
        "tconstruct:sword_blade" => Some((
            "◆ 匠魂部件 · 剑刃",
            &["工匠站：剑刃 + 宽护手 + 工具柄 → 工匠宽剑", "铸造台：玛玉灵锭可铸出剑刃"],
            C_CREAM,
        )),
        "tconstruct:hammer_head" => Some((
            "◆ 匠魂部件 · 锤头",
            &["工匠站：锤头 + 坚韧手柄 + 大板 → 工匠锤", "部件制造台：玛玉灵锭可加工成锤头"],
            C_CREAM,
        )),
        "tconstruct:large_plate" => Some((
            "◆ 匠魂部件 · 大板",
            &["工匠站：大板×2 + 坚韧手柄 → 工匠大铲", "也用于组装工匠锤"],
            C_CREAM,
        )),
        "tconstruct:tool_handle" => Some((
            "◆ 匠魂部件 · 工具柄",
            &["用于组装镐、铲、斧、宽剑", "部件制造台：空白模具可雕出工具柄"],
            C_CREAM,
        )),
        "tconstruct:tough_handle" => Some((
            "◆ 匠魂部件 · 坚韧手柄",
            &["用于组装工匠锤与工匠大铲", "合成：空白模具 + 骨头 + 粘液球"],
            C_CREAM,
        )),
        "tconstruct:binding" => Some((
            "◆ 匠魂部件 · 绑定结",
            &["把工具头与手柄牢牢绑在一起", "合成：空白模具 + 线×2"],
            C_CREAM,
        )),
        "tconstruct:wide_guard" => Some((
            "◆ 匠魂部件 · 宽护手",
            &["工匠宽剑的护手", "铸造台：铁锭可铸出宽护手"],
            C_CREAM,
        )),
        // Casts
        "tconstruct:pickaxe_head_cast" => Some((
            "◆ 铸模 · 镐头铸模",
            &["合成：空白模具 + 金锭 + 镐头"],
            C_GOLD,
        )),
        "tconstruct:sword_blade_cast" => Some((
            "◆ 铸模 · 剑刃铸模",
            &["合成：空白模具 + 金锭 + 剑刃"],
            C_GOLD,
        )),
        "tconstruct:tool_handle_cast" => Some((
            "◆ 铸模 · 手柄铸模",
            &["合成：空白模具 + 金锭 + 工具柄"],
            C_GOLD,
        )),
        "tconstruct:blank_pattern" => Some((
            "◆ 匠魂模具 · 空白模具",
            &["合成：纸×2 + 木棍 → 2 个空白模具", "部件制造台：空白模具 → 工具柄"],
            C_CREAM,
        )),
        // Materials
        "tconstruct:grout" => Some((
            "◆ 匠魂材料 · 焦黑泥浆",
            &["烧炼成焦黑砖，是冶炼炉的起点", "合成：黏土球 + 沙砾 + 沙子 → 2 焦黑泥浆"],
            C_CREAM,
        )),
        "tconstruct:seared_brick" => Some((
            "◆ 匠魂材料 · 焦黑砖",
            &["烧炼焦黑泥浆得到；4 个合成焦黑砖块"],
            C_CREAM,
        )),
        "tconstruct:cobalt_ingot" => Some((
            "◆ 匠魂材料 · 钴锭",
            &["烧炼粗钴或钴矿石获得", "2 钴锭 + 下界合金碎片 → 玛玉灵锭", "9 个可合成钴块；也用于铸造台"],
            C_AZURE,
        )),
        "tconstruct:manyullyn_ingot" => Some((
            "◆ 匠魂材料 · 玛玉灵锭",
            &["合成：钴锭×2 + 下界合金碎片", "9 个可合成玛玉灵块；也用于铸造台"],
            C_PURPLE,
        )),
        "tconstruct:raw_cobalt" => Some((
            "◆ 匠魂材料 · 粗钴",
            &["钴矿石掉落；烧炼后得到钴锭", "也可在冶炼炉控制器上直接冶炼"],
            C_AZURE,
        )),
        "tconstruct:cobalt_nugget" => Some((
            "◆ 匠魂材料 · 钴粒",
            &["9 个钴粒合成 1 个钴锭"],
            C_AZURE,
        )),
        "tconstruct:manyullyn_nugget" => Some((
            "◆ 匠魂材料 · 玛玉灵粒",
            &["9 个玛玉灵粒合成 1 个玛玉灵锭"],
            C_PURPLE,
        )),
        "tconstruct:slag" => Some((
            "◆ 匠魂材料 · 焦黑熔渣",
            &["烧炼沙砾得到；冶炼后剩下的残渣"],
            C_CREAM,
        )),
        "tconstruct:sky_slime_ball" => Some((
            "◆ 匠魂材料 · 天蓝粘液球",
            &["合成：粘液球 + 淡蓝色染料 → 2 个"],
            C_AZURE,
        )),
        "tconstruct:earth_slime_ball" => Some((
            "◆ 匠魂材料 · 大地粘液球",
            &["合成：粘液球 + 棕色染料 → 2 个"],
            C_CREAM,
        )),
        "tconstruct:tinker_manual" => Some((
            "◆ 匠魂手册",
            &["右键：在聊天栏阅读匠魂要点", "按 K：打开/关闭手册面板（可改键）"],
            C_GOLD,
        )),
        // Blocks
        "tconstruct:seared_bricks" => Some((
            "◆ 冶炼炉建材",
            &["搭建冶炼炉与焦黑构件的基础", "合成：4 个焦黑砖 → 4 个焦黑砖块"],
            C_CREAM,
        )),
        "tconstruct:seared_stone" => Some((
            "◆ 冶炼炉建材 · 焦黑石",
            &["冶炼炉控制器：圆石 → 焦黑石", "合成：2 焦黑砖 + 2 圆石 → 4 焦黑石"],
            C_CREAM,
        )),
        "tconstruct:seared_controller" => Some((
            "◆ 冶炼炉核心",
            &["手持粗矿、原矿或圆石右键：直接冶炼", "圆石 → 焦黑石；粗矿/原矿 → 对应锭", "沙子 → 玻璃"],
            C_GOLD,
        )),
        "tconstruct:seared_drain" => Some((
            "◆ 冶炼炉部件 · 排液口",
            &["用于导出熔融金属的出口（装饰方块）"],
            C_CREAM,
        )),
        "tconstruct:seared_tank" => Some((
            "◆ 冶炼炉部件 · 焦黑储罐",
            &["可储存岩浆等高温流体（装饰方块）"],
            C_CREAM,
        )),
        "tconstruct:casting_table" => Some((
            "◆ 铸造台",
            &["右键钴锭 → 镐头", "右键玛玉灵锭 → 剑刃", "右键铁锭 → 宽护手"],
            C_GOLD,
        )),
        "tconstruct:casting_basin" => Some((
            "◆ 铸造盆",
            &["右键 9 个金属锭 → 对应金属块", "支持铁、金、铜、钴、玛玉灵"],
            C_GOLD,
        )),
        "tconstruct:part_builder" => Some((
            "◆ 部件制造台",
            &["右键空白模具 → 工具柄", "圆石 → 镐头；铁锭 → 铲头", "钴锭 → 斧头；玛玉灵锭 → 锤头"],
            C_GOLD,
        )),
        "tconstruct:tinker_station" => Some((
            "◆ 工匠站",
            &["手持工具头右键：自动消耗背包中的", "手柄与配件，组装出成品匠魂工具"],
            C_GOLD,
        )),
        "tconstruct:tinker_anvil" => Some((
            "◆ 工匠砧",
            &["重型金属加工台（装饰方块）", "合成：3 铁锭 + 6 焦黑砖块"],
            C_CREAM,
        )),
        "tconstruct:cobalt_ore" => Some((
            "◆ 钴矿石",
            &["用镐挖掘掉落粗钴", "可烧炼或冶炼成钴锭"],
            C_AZURE,
        )),
        "tconstruct:cobalt_block" => Some((
            "◆ 钴块",
            &["9 个钴锭合成；可拆回 9 个钴锭"],
            C_AZURE,
        )),
        "tconstruct:manyullyn_block" => Some((
            "◆ 玛玉灵块",
            &["9 个玛玉灵锭合成；可拆回 9 个玛玉灵锭"],
            C_PURPLE,
        )),
        // Vanilla hints
        "minecraft:cobblestone" => Some((
            "匠魂提示",
            &["手持圆石右键冶炼炉控制器 → 焦黑石", "部件制造台：圆石 → 镐头"],
            C_DIM,
        )),
        "minecraft:raw_iron" | "minecraft:raw_copper" | "minecraft:raw_gold"
        | "minecraft:iron_ore" | "minecraft:deepslate_iron_ore"
        | "minecraft:gold_ore" | "minecraft:deepslate_gold_ore"
        | "minecraft:copper_ore" | "minecraft:deepslate_copper_ore" => Some((
            "匠魂提示",
            &["可在冶炼炉控制器上直接冶炼成对应金属锭"],
            C_DIM,
        )),
        "minecraft:iron_ingot" => Some((
            "匠魂提示",
            &["铸造盆：9 铁锭 → 铁块", "部件制造台：铁锭 → 铲头", "铸造台：铁锭 → 宽护手"],
            C_DIM,
        )),
        "minecraft:gold_ingot" => Some((
            "匠魂提示",
            &["制作铸模：空白模具 + 金锭 + 部件", "铸造盆：9 金锭 → 金块"],
            C_DIM,
        )),
        "minecraft:copper_ingot" => Some((
            "匠魂提示",
            &["铸造盆：9 铜锭 → 铜块"],
            C_DIM,
        )),
        "minecraft:sand" => Some((
            "匠魂提示",
            &["冶炼炉控制器：沙子 → 玻璃"],
            C_DIM,
        )),
        "minecraft:netherite_scrap" => Some((
            "匠魂提示",
            &["2 钴锭 + 1 下界合金碎片 → 玛玉灵锭"],
            C_DIM,
        )),
        "minecraft:paper" => Some((
            "匠魂提示",
            &["纸×2 + 木棍 → 2 空白模具"],
            C_DIM,
        )),
        _ => None,
    }
}

// ---------------------------------------------------------------------------
// The mod
// ---------------------------------------------------------------------------

#[derive(Default)]
struct Tinkers;

#[mod_api::horizon_mod]
impl Hooks for Tinkers {
    fn register(&self, r: &mut dyn Registrar, _cx: &RegistrationContext) {
        let controller = r.block_key("tconstruct:seared_controller");
        r.block_part(controller, SmelteryController);
        let builder = r.block_key("tconstruct:part_builder");
        r.block_part(builder, PartBuilder);
        let table = r.block_key("tconstruct:casting_table");
        r.block_part(table, CastingTable);
        let basin = r.block_key("tconstruct:casting_basin");
        r.block_part(basin, CastingBasin);
        let station = r.block_key("tconstruct:tinker_station");
        r.block_part(station, TinkerStation);
        let drain = r.block_key("tconstruct:seared_drain");
        r.block_part(drain, HintBlock("排液口：冶炼炉的排液出口（装饰方块）"));
        let tank = r.block_key("tconstruct:seared_tank");
        r.block_part(tank, HintBlock("焦黑储罐：储存高温流体（装饰方块）"));
        let anvil = r.block_key("tconstruct:tinker_anvil");
        r.block_part(anvil, HintBlock("工匠砧：重型金属加工台（装饰方块）"));
        let manual = r.item_key("tconstruct:tinker_manual");
        r.item_part(manual, TinkerManual);
        for id in [
            "tconstruct:materials_and_you",
            "tconstruct:materials_and_you_2",
            "tconstruct:smeltery_secrets",
            "tconstruct:tinkers_diary",
            "tconstruct:tinkers_weaponry",
        ] {
            let k = r.item_key(id);
            r.item_part(k, TinkerManual);
        }
        let forge = r.block_key("tconstruct:tool_forge");
        r.block_part(forge, TinkerStation);
        let rack = r.block_key("tconstruct:drying_rack");
        r.block_part(rack, DryingRack);
        let ps_chest = r.block_key("tconstruct:pattern_chest");
        r.block_part(ps_chest, HintBlock("模具箱：存放模具与铸模（装饰方块）"));
        let stencil = r.block_key("tconstruct:stencil_table");
        r.block_part(stencil, HintBlock("铸模台：制作与复制铸模（装饰方块）"));
        let craft = r.block_key("tconstruct:crafting_station");
        r.block_part(craft, HintBlock("工匠工作台：普通合成站（装饰方块）"));
        let faucet = r.block_key("tconstruct:seared_faucet");
        r.block_part(faucet, HintBlock("焦黑水龙头：冶炼炉出液口（装饰方块）"));
        let ch = r.block_key("tconstruct:casting_channel");
        r.block_part(ch, HintBlock("浇注道：引导高温流体（装饰方块）"));
        let pad = r.block_key("tconstruct:slime_pad");
        r.block_part(pad, HintBlock("粘液弹跳板：弹性十足（装饰方块）"));
        for (block, drop) in [
            ("tconstruct:copper_ore", "tconstruct:copper_ore"),
            ("tconstruct:tin_ore", "tconstruct:tin_ore"),
            ("tconstruct:aluminum_ore", "tconstruct:aluminum_ore"),
            ("tconstruct:cobalt_ore", "tconstruct:raw_cobalt"),
            ("tconstruct:ardite_ore", "tconstruct:ardite_ore"),
            ("tconstruct:nether_cobalt", "tconstruct:nether_cobalt"),
            ("tconstruct:nether_ardite", "tconstruct:nether_ardite"),
            ("tconstruct:nether_slag", "tconstruct:nether_slag"),
            ("tconstruct:copper_gravel_ore", "tconstruct:copper_gravel_ore"),
            ("tconstruct:tin_gravel_ore", "tconstruct:tin_gravel_ore"),
            ("tconstruct:aluminum_gravel_ore", "tconstruct:aluminum_gravel_ore"),
            ("tconstruct:iron_gravel_ore", "tconstruct:iron_gravel_ore"),
            ("tconstruct:gold_gravel_ore", "tconstruct:gold_gravel_ore"),
        ] {
            let key = r.block_key(block);
            r.block_part(key, OreDrops(drop));
        }
        let _ = r.register_key_mapping(
            KeyRegistration::new("manual", "key.keyboard.k")
                .label("key.tconstruct.manual")
                .category("key.categories.tconstruct"),
        );
    }

    fn data_pack_files(
        &self,
        _host: &mut dyn ServerHost,
        event: &mut DataPackFilesEvent<'_>,
    ) {
        for (path, json) in tc_advancements::ADVANCEMENT_FILES {
            event.files.push(((*path).to_owned(), json.as_bytes().to_vec()));
        }
    }

    fn blocks(&self, _context: &RegistrationContext, event: &mut BlocksEvent<'_>) {
        for def in BLOCK_DEFS.iter().chain(tc1_content::TC1_BLOCKS.iter()) {
            let &(id, template, hardness, blast, light, requires_tool, sounds) = def;
            let mut b = mod_api::Block::new(format!("tconstruct:{id}"), template);
            b.properties.hardness = Some(hardness);
            b.properties.explosion_resistance = Some(blast);
            if light > 0 {
                b.properties.light = Some(light);
            }
            if requires_tool {
                b.properties.requires_tool = Some(true);
            }
            b.properties.sounds = Some(sounds.to_owned());
            event.blocks.push(b);
        }
    }

    fn items(&self, _context: &RegistrationContext, event: &mut ItemsEvent<'_>) {
        for def in ITEM_DEFS.iter().chain(tc1_content::TC1_ITEMS.iter()) {
            let &(id, template, max_stack) = def;
            let mut item = mod_api::Item::new(format!("tconstruct:{id}"), template);
            item.max_stack_size = Some(max_stack);
            event.items.push(item);
        }
        for def in TOOL_DEFS.iter().chain(tc1_content::TC1_TOOLS.iter()) {
            let &(id, template, max_damage, attack, speed) = def;
            let mut item = mod_api::Item::new(format!("tconstruct:{id}"), template);
            item.max_stack_size = Some(1);
            item.components.push((
                "minecraft:max_damage".to_owned(),
                Some(Tag::Int(max_damage)),
            ));
            item.components.push((
                "minecraft:attribute_modifiers".to_owned(),
                Some(attribute_modifiers(attack, speed)),
            ));
            event.items.push(item);
        }
    }

    fn client_tick_pre(&self, host: &mut dyn ClientHost, _event: &mut ClientTickPreEvent) {
        let mut presses = 0u32;
        while host.consume_click("tconstruct", "manual") {
            presses += 1;
            if presses > 8 {
                break;
            }
        }
        if presses % 2 == 1 && host.playing() {
            let mut ui = lock(&UI);
            ui.open = !ui.open;
        }
    }

    fn gui_render_post(&self, host: &dyn ClientHost, event: &mut GuiRenderPostEvent<'_>) {
        draw_manual(host, event);
    }

    fn screen_render_post(&self, host: &dyn ClientHost, _event: &mut ScreenRenderPostEvent<'_>) {
        SCREEN_SEEN.store(host.millis(), Ordering::Relaxed);
    }

    fn item_tooltip(&self, host: &dyn ClientHost, event: &mut ItemTooltipEvent<'_>) {
        let id = event.stack.item().id(host);
        if let Some((header, body, color)) = tips_for(id.as_str()) {
            if !event.lines.is_empty() {
                event.lines.push((Text::literal(""), u32::MAX));
            }
            event.lines.push((Text::literal(header), C_GOLD));
            for line in body {
                event.lines.push((Text::literal(*line), color));
            }
        }
    }
}