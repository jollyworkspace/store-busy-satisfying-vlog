# 门店忙碌解压vlog（Agent Skill）

面向餐饮门店一线实拍解压短视频与老板/店员帮忙 Vlog 的端到端剪辑 Agent Skill，沉淀自真实 4K 门店素材多轮实测与抖音爆款拆解经验。

## 核心能力与规范

- **解压向素材筛选 & 去重**：安全清理 `_副本` 重复文件，切除手机锁屏等隐私画面；把每一组“脏乱 → 整洁”动作作为独立解压弹药，按 DJI 4K 整秒关键帧无损快切（`-c copy`）。
- **单班次连贯叙事**：5 幕自然推进（进店满座 → 高峰分块打仗 → 人情真声 → 扫尾回血 → 功成身退），**渲染前强制与用户确认结尾文案**。
- **4K 两遍 2D FFT 物理防抖**：内置 `scripts/stabilizer_50fps.py`，使用 4K 真实像素余量（`1296×2304 → 1080×1920 50fps`），彻底杜绝 `deshake=edge=mirror` 的左右边缘折射竖条。
- **0% AI 配音 & 中文节奏混音**：真声提亮 + 自动压低中文 DJ BGM + 提亮碗碟擦台 ASMR 高频脆响，目标响度 `-9.5 ~ -11.5 LUFS`。
- **专属综艺字幕 & 抖音安全区**：方正兰亭特黑简体（`FZLTTHK--GBK1-0`）+ 字形覆盖断言杜绝缺字变细，`x=540` 绝对居中限宽 `≤668px`，Whisper `--word_timestamps True` 逐词对齐至 `0.05s`。
- **双交付 + 抽帧目检**：桌面 `<100MB` 微信直发 MP4（`11.5M`）+ `0 warning` Easy 剪映草稿 + 手盖镜头纯黑结尾逐帧检查。

## 目录结构

```text
store-busy-satisfying-vlog/
├── SKILL.md                          # Agent 核心技能说明与红线规范
├── agents/
│   └── openai.yaml                   # Codex 显示名与默认提示词元数据
├── scripts/
│   └── stabilizer_50fps.py           # 4K 两遍 2D FFT 无畸变物理防抖脚本
├── references/
│   └── typography_and_fx.md          # 字体/配色/抖音安全区/Swift渲染/剪映参数
└── README.md
```

## 安装方式

- **Antigravity**：放至 `~/.gemini/config/skills/store-busy-satisfying-vlog/`
- **Codex**：放至 `~/.codex/skills/store-busy-satisfying-vlog/`
- **Muse / Grok Bot**：直接导入本 GitHub 仓库 URL：`https://github.com/jollyworkspace/store-busy-satisfying-vlog`
