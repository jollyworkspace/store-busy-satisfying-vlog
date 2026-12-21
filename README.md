# 门店忙碌解压vlog（Agent Skill）

面向餐饮门店一线实拍解压短视频与老板/店员一线帮忙 Vlog 的端到端剪辑 Agent Skill，沉淀自真实 4K 门店素材多轮实测、抖音爆款拆解以及多 Agent（Codex / Grok / Muse / Antigravity）联合审片迭代经验。

## 核心能力与硬门禁

- **安全哈希去重 & 全员顾客隐私脱敏**：按文件哈希核对生成候选清理清单（不自动删原片）；**未成年人与成年顾客正脸一律虚化或切除/避开**，门店二维码/收款码/手机屏幕/单据一并脱敏；内置餐饮减分画面清单与关键帧实测切片规则。
- **单班次叙事 & 分幕节拍标准**：首 `0.5–1.0s` 动作前置 + 整句标题快出；5 幕推进分幕定标（高峰 `1.1–2.2s` 且必保至少一组同一桌「乱→净」闭环、回血 `2.5–4.0s`、大位移 POV 加速限 `1.20x–1.35x`）；**渲染前强制与用户确认结尾文案**。
- **4K 两遍 2D FFT 物理防抖（含红绿单测）**：内置 `scripts/stabilizer_50fps.py`（`1296×2304 → 1080×1920 50fps`，左右 `108px` / 上下 `192px` 真实像素余量，0 边缘镜像畸变），带 PSR 置信度、暗帧冻结、稳前/稳后残差诊断、无音轨与多级 `atempo` 防崩、macOS `h264_videotoolbox` → `libx264` 自动回退。
- **0% AI 配音 & 分幕平滑混音**：真声起止 `120–500ms` 平滑闪避斜坡、动作/真声/结尾三段响度差 `≤ 2.0 dB`、最终解码实测 **`-9.5 ~ -11.5 LUFS` 且 `True Peak ≤ -1.0 dBTP`**。
- **双语综艺字幕 & 像素级安全区硬断言**：方正兰亭特黑简体（`FZLTTHK--GBK1-0`）+ 字形覆盖断言；真声与结尾固化中英双语 Token 与品牌固定译法表，顶部 OS 纯中文；Swift 渲染器扫描整层实际非透明像素强制校验 `x ∈ [206, 874]`、`y ∈ [300, 1432]`（顶部 OS `yTop ∈ [320, 460]`，底部露脸 `yTop ∈ [1320, 1390]`）。
- **双交付 + 数值/目检双验收**：桌面 `< 95 MB` 微信直发 MP4 + `blackdetect` 量化纯黑收尾（`0.20–0.35s`）+ 30fps 累计切点同步重映射的 Easy 剪映草稿（禁直接 `rmtree` 覆盖）+ 一页表格化验收记录留档。

## 目录结构

```text
store-busy-satisfying-vlog/
├── SKILL.md                          # Agent 核心技能说明、硬门禁与验收清单
├── agents/
│   └── openai.yaml                   # Codex 显示名与默认提示词元数据
├── scripts/
│   └── stabilizer_50fps.py           # 4K 两遍 2D FFT 无畸变物理防抖脚本（支持 --self-test）
├── references/
│   └── typography_and_fx.md          # 双语 Token、固定译法表、安全区硬断言与剪映同步公式
└── README.md
```

## 环境与依赖清单

跨 Agent / 跨机器复用前请确认以下依赖：

| 依赖项 | 用途 | 备注 |
| :--- | :--- | :--- |
| `ffmpeg` / `ffprobe` | 切片、防抖编解码、混音、响度与 `blackdetect` 验收 | macOS 优先 `h264_videotoolbox`，其他平台自动回退 `libx264` |
| `python3` + `numpy` | 运行 `scripts/stabilizer_50fps.py` | 可跑 `python3 scripts/stabilizer_50fps.py --self-test` 校验环境 |
| `FZLTTHK--GBK1-0`（方正兰亭特黑简体）+ `AvenirNext-Bold` | Swift CoreGraphics 字幕渲染 | 仅 macOS 渲染管线必需；Linux VM 需安装对应简体特粗字库 |
| `swift`（Xcode Command Line Tools） | 渲染透明 PNG / 50fps 动效序列帧与安全区硬断言 | 仅 macOS 原生字幕渲染需要 |
| `openai-whisper`（可选） | 真声片段 `word_timestamps` 字幕初稿对齐 | 需配合人工复核专名与关键句 |
| `jyr` + 剪映专业版（可选） | 生成与回放验收 Easy 剪映草稿 | 仅 macOS 本机剪映交付环节需要 |
| `/Applications/抖音.app`（可选） | 抖音餐饮解压爆款样片对标分析 | 仅 macOS 本机已登录环境需要 |

## 四端安装与更新方式

- **Antigravity**：`~/.gemini/config/skills/store-busy-satisfying-vlog/`
- **Codex（小杰）**：`~/.codex/skills/store-busy-satisfying-vlog/`
- **Grok Bot（小顾） / Muse（小美）**：导入或拉取最新 GitHub 仓库：`https://github.com/jollyworkspace/store-busy-satisfying-vlog`
