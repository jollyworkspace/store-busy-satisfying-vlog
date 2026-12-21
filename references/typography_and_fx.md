# 门店忙碌解压vlog — 视觉字幕、Swift 渲染与 Easy 剪映参考

## 1. 视觉规范 Token（1080×1920 竖屏）

- **中文主字体**：`FZLTTHK--GBK1-0`（方正兰亭特黑简体）—— 100% GBK 简体全覆盖，无缺字回退。
- **英文辅助字体**：`AvenirNext-Bold`。
- **配色体系**：
  - 常规字幕白：`#FFFFFF`
  - 重点强调黄：`#FFE340`（`rgb(1.00, 0.89, 0.25)`）
  - 品牌/金句活力橙：`#FF6E1F`（`rgb(1.00, 0.43, 0.12)`）
  - 深咖重描边与立体投影：`#1A120F`（`rgb(0.10, 0.07, 0.06)`），外描边 `11–14px` + 立体挤压 `popY=5px` + 柔阴影。
- **抖音安全区边界**：
  - 水平中心：`x = 540px`
  - 最大行宽：`668px`（`x ∈ [206, 874]`，完全避开右侧点赞/评论/收藏竖栏）
  - 纵向安全带：`y ∈ [270, 1432]`（露脸口播常规底部字幕建议 `yTop = 1320–1390`，绝不挡脸）

## 2. Swift CoreGraphics 字幕渲染铁律

当本机 FFmpeg 未编译 `libass`/`drawtext` 时，用 Swift（`AppKit` + `CoreGraphics` + `CoreText`）渲染透明 RGBA PNG 或 50fps 透明序列帧，再用 FFmpeg `overlay` 合成。

- **强制字形覆盖断言**（彻底杜绝单字静默回退细字体）：
  ```swift
  func assertSC(_ text: String) {
      let f = NSFont(name: "FZLTTHK--GBK1-0", size: 48)!
      let u = Array(text.utf16)
      var g = [CGGlyph](repeating: 0, count: u.count)
      precondition(CTFontGetGlyphsForCharacters(f as CTFont, u, &g, u.count), "Fallback detected: \(text)")
  }
  ```
- **描边与标点字距打磨**：
  - 必须设置 `ctx.setLineJoin(.round)` 与 `ctx.setMiterLimit(2.0)`，避免笔画尖角刺出。
  - 收紧中文全角标点空隙：`，` / `：` / `？` → `-size * 0.26`；`！` → `-size * 0.14`。
  - 核心结尾金句叠加 `5px` 白色内贴纸描边（`whiteRim: true`），配合 50fps 弹性缩放弹出（`0.78 → 1.07 → 1.00`）与轻星芒放射线，增强综艺记忆点。

## 3. Easy 剪映（`jyr`）草稿 0 警告导出规则

- 生成草稿前，所有切片时长必须按 30fps 向下留余量取整，防止剪映报源素材越界警告：
  ```python
  safe_dur = math.floor((min(target_dur, actual_probe_dur) - 0.015) * 30) / 30.0
  ```
- 导出后校验 `jyr` 输出结果确认为 `warnings: []`。
