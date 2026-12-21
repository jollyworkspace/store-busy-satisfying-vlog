# 门店忙碌解压vlog — 双语视觉字幕、渲染与防重叠硬门禁及 Easy 剪映参考

## 1. 视觉规范 Token 与双语策略（1080×1920 竖屏）

### 1.1 字体与配色体系
- **中文主字体**：`FZLTTHK--GBK1-0`（方正兰亭特黑简体）—— 100% GBK 简体全覆盖，无缺字回退。
- **英文辅助字体**：`AvenirNext-Bold`。
- **配色体系**：
  - 常规字幕白：`#FFFFFF`
  - 英文副行柔白 / 暖淡黄：`#F2F2F2`（常规真声句）/ `#FFF3B0`（金句副行）
  - 重点强调黄：`#FFE340`（`rgb(1.00, 0.89, 0.25)`）
  - 品牌/金句活力橙：`#FF6E1F`（`rgb(1.00, 0.43, 0.12)`）
  - 深咖重描边与立体投影：`#1A120F`（`rgb(0.10, 0.07, 0.06)`），外描边 `11–14px` + 立体挤压 `popY=5px` + 柔阴影。
  - 亮白背景兜底（白台面/白传送带/白墙）：文字层叠加柔深底影（`blur 10px, alpha 0.65`，**必须裁剪在 `[220, 860]` 安全区内**）或微透明圆角底条（`rgba(20, 14, 12, 0.42)`）。

### 1.2 固化双语分工与字号 Token
| 字幕类型 | 是否配英文 | 中文字号 | 英文字号（下限 `≥24px`） | 行间距 | 配色、限宽与动效 |
| :--- | :---: | :--- | :--- | :--- | :--- |
| 开场大标题 | 否（纯中文） | `64–74px` | — | `12px` | `#FFFFFF` / `#FFE340`；文字限宽 `≤ 580px`（防 `1.07x` 弹跳峰值超 `874px`）；整行弹性弹出或 `≤0.3s` 整句显现（**禁慢速逐字打字机**）；**须为路人 1 秒看懂的爆款钩子，禁内部汇报腔** |
| 顶部老板 OS | 否（纯中文） | `46–52px` | — | `8px` | `#FFFFFF` / `#FFE340`；60s 配 3–5 条、90s 配 5–8 条（手艺干货 / 强迫症解压共鸣 / 场外人气补充）；`0.12s` 淡入 |
| 中段/全片真声口播 | **是（双语）** | `46–52px` | **`24–26px`** | `6px` | 中文 `#FFFFFF`（关键词 `#FFE340`），英文 `#F2F2F2` 配深描边 `5–6px`；**仅淡入不弹性**（不抢话） |
| 结尾常规口播 | **是（双语）** | `46–52px` | **`24–26px`** | `6px` | 中文 `#FFFFFF`，英文 `#F2F2F2` 配深描边 `5–6px`；仅淡入不弹性 |
| 结尾核心金句 | **是（双语）** | `62–74px` | **`26–28px`** | `8px` | `#FFE340` / `#FF6E1F` + `5px` 白色内贴纸描边 + 50fps 弹性弹出（`0.78→1.07→1.00`）与轻星芒；文字限宽 `≤ 580px`；**停留 `≥ 2.2s`** |

### 1.3 品牌与高频门店词条固定译法表（避免每条现译与实物误识）
| 中文原句 / 品牌与门店专名 | 固定英文译法（首选） | 备注 |
| :--- | :--- | :--- |
| 环食旋转小火锅 | `Huanshi Revolving Hotpot` | 品牌全称统一拼写 `Huanshi` |
| 宝龙店 / 远洋店 | `Baolong Store` / `Yuanyang Store` | 门店名统一 `<Pinyin> Store` |
| 二八酱（麻酱） | `sesame-peanut paste` | 餐饮干货常用（OS 默认纯中文，双语口播参考） |
| 烤蜜薯 | `roasted sweet potato` | 门店高频实物，**严禁听错成「烤饼」** |
| 冰淇淋勺碗 | `ice cream scoop holder` | 门店高频器具，写 OS 前须确认实物 |
| 我是环食一块砖 | `I'm Huanshi's all-rounder` | 意译自然，避免生硬直译 `brick for` |
| 哪里需要哪里搬！ | `Wherever I'm needed, I'm there!` | 承接上一句成完整口号 |
| 宝龙忙完，接下来去远洋忙去了 | `All set at Baolong — off to Yuanyang next!` | 口语紧凑，适配竖屏单行 |
| 拜拜咯宝子们！ | `Catch you guys later!` | 亦可用 `Bye-bye everyone!` |
| 刚刚锅底熬干了 | `The broth just boiled dry` | 用 `boiled dry`（禁用直译 `boiled down`） |
| 然后我给加过水了 | `I've topped it up with water` | 餐饮服务地道表达 |
| 你给他火调大点 | `Turn the heat up a bit` | 简短清晰 |
| 等会儿锅开了，面就能吃了 | `Once it boils, the noodles are ready` | 适配短镜头阅读速度 |

### 1.4 抖音 UI 遮挡尺寸参考与分层安全区（@1080×1920）
- **平台 UI 遮挡参考**：
  - 顶部状态栏 + 顶栏（推荐/关注/搜索）：`y ∈ [0, 240]`（留 `60px` 缓冲 → 硬边界 **`y ≥ 300`**）
  - 右侧交互栏（头像/点赞/评论/收藏/分享）：`x ∈ [890, 1080]`（留 `16px` 缓冲 → 硬边界 **`x ≤ 874`**）
  - 底部账号/文案/定位/进度条：`y ∈ [1440, 1920]`（底部约 `480px` → 硬边界 **`y ≤ 1432`**）
- **锚点命名约定**：统一区分 `yTop`（渲染视觉顶边）与 `yCenter`（视觉中心），**严禁把中心坐标命名为 `yTop`**。
- **分层安全坐标**：
  - 水平中心：`x = 540px`，整层视觉包围盒严格在 **`x ∈ [206, 874]`**（最大净宽 `668px`；弹性缩放峰值帧须预留 `1.07x` + 描边阴影余量）。
  - **顶部老板 OS**：`yTop ∈ [320, 460]`（绝不高于 `y = 300px`）。
  - **底部露脸 / 真声双语字幕**：`yTop ∈ [1320, 1390]`，含英文副行与描边投影后的整层视觉下沿严格 **`≤ 1432px`**。

---

## 2. Swift CoreGraphics 渲染、安全区与防重叠硬门禁模板

### 2.1 强制字形覆盖断言（杜绝单字静默回退细字体）
```swift
func assertSC(_ text: String) {
    let f = NSFont(name: "FZLTTHK--GBK1-0", size: 48)!
    let u = Array(text.utf16)
    var g = [CGGlyph](repeating: 0, count: u.count)
    precondition(CTFontGetGlyphsForCharacters(f as CTFont, u, &g, u.count), "Fallback detected: \(text)")
}
```

### 2.2 整层实际像素安全区硬断言（含描边、投影、星芒与弹跳峰值）
```swift
func assertSafeBounds(
    _ img: CGImage,
    label: String,
    minXLimit: Int = 206,
    maxXLimit: Int = 874,
    minYLimit: Int = 300,
    maxYLimit: Int = 1432
) {
    let w = img.width, h = img.height
    var rgba = [UInt8](repeating: 0, count: w * h * 4)
    let cs = CGColorSpaceCreateDeviceRGB()
    let ctx = CGContext(
        data: &rgba, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
        space: cs, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
    )!
    ctx.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))

    var minX = w, maxX = -1, minY = h, maxY = -1
    for y in 0..<h {
        for x in 0..<w {
            if rgba[(y * w + x) * 4 + 3] > 8 {
                if x < minX { minX = x }
                if x > maxX { maxX = x }
                if y < minY { minY = y }
                if y > maxY { maxY = y }
            }
        }
    }
    precondition(maxX >= 0, "Empty overlay image: \(label)")
    precondition(
        minX >= minXLimit && maxX <= maxXLimit && minY >= minYLimit && maxY <= maxYLimit,
        "Safe-zone violated for \(label): bbox=[\(minX),\(maxX)]x[\(minY),\(maxY)] vs [\(minXLimit),\(maxXLimit)]x[\(minYLimit),\(maxYLimit)]"
    )
}
```

### 2.3 时间轴互斥防重叠硬断言（合成前必跑）
所有文字层（开场标题、顶部 OS、底部字幕、结尾金句）在送入 FFmpeg `overlay` 前，必须通过时间轴碰撞检测（相邻层间隔 **`≥ 0.15s`**，绝不允许 `0:02` 标题与 OS 重叠）：
```python
def assert_no_overlay_overlap(events, min_gap=0.15):
    """events: list of (label, start_sec, end_sec, zone) where zone in {'title','os','sub','outro'}"""
    ordered = sorted(events, key=lambda e: (e[1], e[2]))
    for i in range(len(ordered) - 1):
        l1, s1, e1, z1 = ordered[i]
        l2, s2, e2, z2 = ordered[i + 1]
        assert e1 > s1, f"Non-positive overlay duration: {l1} [{s1}, {e1}]"
        # Title/outro occupy central/full attention; same-zone or title-adjacent events must not overlap
        if z1 == z2 or "title" in (z1, z2) or "outro" in (z1, z2):
            assert s2 >= e1 + min_gap - 1e-6, (
                f"Overlay overlap/too-close: {l1}({z1}) ends {e1:.3f}s vs {l2}({z2}) starts {s2:.3f}s (need >= {min_gap}s gap)"
            )
```

### 2.4 描边与标点字距打磨
- 必须设置 `ctx.setLineJoin(.round)` 与 `ctx.setMiterLimit(2.0)`，避免笔画尖角刺出。
- 收紧中文全角标点空隙：`，` / `：` / `？` → `-size * 0.26`；`！` → `-size * 0.14`。
- 核心结尾金句叠加 `5px` 白色内贴纸描边（`whiteRim: true`），配合 50fps 弹性缩放弹出（`0.78 → 1.07 → 1.00`）与轻星芒放射线；弹跳最大缩放帧（`1.07x`）同样必须通过 `assertSafeBounds`。

---

## 3. Easy 剪映（`jyr`）统一时间轴与安全导出规则

1. **禁止逐段向下取整导致累计偏移**：
   - 成片（50fps）与剪映草稿（30fps）共用同一时间轴定义，按**累计起止时刻**量化至 30fps 整数帧，边界误差恒 `≤ 1/30s`：
     ```python
     FPS_DRAFT = 30
     prev_f = 0
     jy_clips = []
     for s_sec, e_sec, src_path, probe_dur in canonical_shots:
         end_f = max(prev_f + 1, int(round(e_sec * FPS_DRAFT)))
         clip_dur = (end_f - prev_f) / FPS_DRAFT
         if clip_dur > probe_dur + 0.05:
             raise ValueError(f"Source too short for {src_path}: need {clip_dur:.3f}s, have {probe_dur:.3f}s")
         jy_clips.append({
             "src": src_path,
             "start": round(prev_f / FPS_DRAFT, 6),
             "duration": round(min(clip_dur, probe_dur), 6),
             "in": 0.0,
             "volume": 1.0,
         })
         prev_f = end_f
     ```
   - 字幕轨、BGM 避让分段/对照混音母带与黑尾长度均使用同一 `round(t * 30) / 30` 映射，确保任意切点对齐误差 `≤ 1` 帧。
2. **保护已有草稿（禁直接 `rmtree` 覆盖）**：目标目录已存在时自动重命名备份（`<name>_bak_<YYYYMMDD_HHMMSS>`）或递增版本后缀。
3. **保留可编辑分轨 + 实开回放签收**：保留可编辑分轨与对照母带；确认 `jyr` 输出 `warnings: []` 后，**必须实际在剪映中打开草稿并回放检查开场、中段真声、结尾黑尾三处锚点**，未实开回放须如实标注「未验证」。
