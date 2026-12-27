# Tinkers' Construct 匠魂（Horizon/NCLR WASM 模组）

当前版本：`0.2.2`（NCLR V2.2.0 适配优化）

## 内容
- 冶炼炉控制器、铸造台/铸造盆、部件制造台、工匠站、风干架及全部焦黑/装饰方块。
- 钴、玛玉灵、青铜、铝黄铜、铝玛瑙、钢、阿迪特等材料与 30 种模具、31 种铸模、399 件材质工具。
- 20 项成就树、稀有度分层矿脉（主世界与下界 13 个已放置矿脉特征）。
- 物品贴图采用匠魂 1.7.10 原版 16×16 素材；手册面板按 K 开关。

## 0.2.2 优化点
- 使用 NCLR V2.2.0 同源 Horizon SDK 重新编译，通过 `nclr-wasm-verify` 生产加载器校验。
- 铸造盆材料不足 9 个时给出明确操作栏提示，不再静默无反馈。
- 修正手册面板文案（“原矿”）并补充关闭提示；焦黑玻璃加入镐类挖掘标签。
- 新增内容模组结构校验脚本 `tools/verify_mod.py`。

## 构建与校验
```bash
# 在 NCLR V2.2.0 的 Horizon 源码目录下（已编译 cargo-horizon-mod）
STAGE=/home/user/nclr220-horizon/target/mod-build/tconstruct
# 将 src/ data/ assets/ Cargo.toml Cargo.lock horizon-mod.toml icon.png 放入 $STAGE
cd "$STAGE"
PATH="$HOME/.cargo/bin:$PATH" CARGO_NET_OFFLINE=true \
  /home/user/nclr220-horizon/target/debug/cargo-horizon-mod build --wasm
/home/user/nclr220-horizon/target/fast/nclr-wasm-verify \
  /home/user/nclr220/ios/wasm-std target/horizon-mod/tconstruct.hmod
python3 tools/verify_mod.py tconstruct-0.2.2.hmod
```

说明：构建会更新 `horizon-mod.toml` 的 `[wasm] sha512`；最终包包含 `horizon-mod.toml`、`Cargo.toml`、`Cargo.lock`、`mod.wasm`、`src/*.rs` 以及 `data/`、`assets/`。