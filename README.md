# 门店忙碌解压vlog（Agent Skill）

面向餐饮门店一线实拍解压短视频与老板/店员一线帮忙 Vlog 的端到端剪辑 Agent Skill，沉淀自真实 4K 门店素材多轮实测、抖音爆款拆解以及多 Agent（Codex / Grok / Muse / Antigravity）联合审片与 90 秒三方实战迭代经验。

## 核心能力与硬门禁

- **精准小框脱敏（禁半屏糊墙、禁误糊老板/员工）**：哈希核对生成候选去重清单（不自动删原片）；**老板本人与穿工服员工白名单放行**，只对顾客与未成年人正脸、二维码/收款码、敏感屏幕做精准动态小框虚化（单帧模糊面积严控 `≤ 15%`，大面积难避开则直接换镜或微裁切）。
- **动作完成落点切镜 & 零水镜原则**：绝不在盘子未入筐/垃圾未进桶/餐具未落位时腰斩切镜，动作完成后顺延 `0.15–0.30s` 确认结果再切；剔除一切水时长过场空镜；高峰幕必保同桌「脏乱→动作→整洁」完整闭环。
- **抖音爆款标题 + 网感老板 OS + 渲染前全案文案校对**：禁用内部黑话/汇报式标题，1 秒抛出强身份反差/人气数字/强迫症解压钩子；90 秒片配 5–8 条三大黄金句型 OS（手艺干货种草 / 强迫症解压共鸣 / 场外人气补充）；**渲染前将标题、全片 OS（附实物说明）、全片真声字幕与结尾金句一次性发用户校对确认**。
- **全片语音防漏检 + 从容收尾硬门禁**：全片所有镜头统一扫语音，严禁有声无字；有口播结尾必晚于末字结束 `≥ 0.60s` 才进黑尾（严禁话音未落切黑）；无口播尾幕留 `3.5–5.5s` 呼吸与音乐渐弱收势。
- **4K 两遍 2D FFT 物理防抖（含红绿单测）**：内置 `scripts/stabilizer_50fps.py`（`1296×2304 → 1080×1920 50fps`，0 边缘镜像畸变），带 PSR 置信度、暗帧冻结、mux 后视频流强校验及 `h264_videotoolbox` → `libx264` 自动回退。
- **不间断精准闪避混音 & 禁二次 AAC 重编码**：BGM 仅随 Whisper 真实开口区间（`±0.35s`）平滑闪避，严禁 `> 2.0s` 音乐冷场断档；母带经 4x 过采样限幅达标后，合成阶段强制 `-c:a copy`，最终实测 `-9.5 ~ -11.5 LUFS`、`True Peak ≤ -1.0 dBTP`、`LRA 2.5–4.5 LU`、三段响度差 `≤ 2.0 dB`。
- **双语综艺字幕 & 安全区/防重叠双硬断言**：方正兰亭特黑简体（`FZLTTHK--GBK1-0`）+ 固定译法表；Swift 渲染器扫描整层像素校验 `x ∈ [206, 874]`、`y ∈ [300, 1432]`，合成前断言各文字层时间轴互斥（间隔 `≥ 0.15s`）零重叠。
- **双交付 + 双验收**：按时长自适应码率导出桌面 `< 95 MB` 微信直发 MP4 + `blackdetect` 纯黑尾 `0.20–0.35s` + 30fps 累计切点同步重映射的 Easy 剪映草稿（禁 `rmtree` 直接覆盖）+ 一页表格化验收记录。

## 目录结构

```text
store-busy-satisfying-vlog/
├── SKILL.md                          # Agent 核心技能说明、硬门禁与验收清单
├── agents/
│   └── openai.yaml                   # Codex 显示名与默认提示词元数据
├── scripts/
│   └── stabilizer_50fps.py           # 4K 两遍 2D FFT 无畸变物理防抖脚本（支持 --self-test）
├── references/
│   └── typography_and_fx.md          # 双语 Token、固定译法表、安全区/防重叠断言与剪映同步公式
└── README.md
```

## 环境与依赖清单

| 依赖项 | 用途 | 备注 |
| :--- | :--- | :--- |
| `ffmpeg` / `ffprobe` | 切片、防抖编解码、混音、响度与 `blackdetect` 验收 | macOS 优先 `h264_videotoolbox`，其他平台自动回退 `libx264` |
| `python3` + `numpy` | 运行 `scripts/stabilizer_50fps.py` | 可跑 `python3 scripts/stabilizer_50fps.py --self-test` 校验 |
| `FZLTTHK--GBK1-0`（方正兰亭特黑简体）+ `AvenirNext-Bold` | Swift CoreGraphics 字幕渲染 | 仅 macOS 渲染管线必需；Linux VM 需安装对应简体特粗字库 |
| `swift`（Xcode Command Line Tools） | 透明字幕序列帧、Vision 精准脱敏与安全区硬断言 | 仅 macOS 原生管线需要 |
| `openai-whisper`（可选） | 全片语音防漏检与真声 `word_timestamps` 转写 | 须配合渲染前全案文案人工校对 |
| `jyr` + 剪映专业版（可选） | 生成与回放验收 Easy 剪映草稿 | 仅 macOS 本机剪映交付环节需要 |
| `/Applications/抖音.app`（可选） | 抖音餐饮解压爆款样片对标分析 | 仅 macOS 本机已登录环境需要 |

## 四端安装与更新方式

- **Antigravity**：`~/.gemini/config/skills/store-busy-satisfying-vlog/`
- **Codex（小杰）**：`~/.codex/skills/store-busy-satisfying-vlog/`
- **Grok Bot（小顾） / Muse（小美）**：导入或拉取最新 GitHub 仓库：`https://github.com/jollyworkspace/store-busy-satisfying-vlog`
