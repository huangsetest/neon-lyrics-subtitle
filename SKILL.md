---
name: neon-lyrics-subtitle
description: 给视频加动效歌词/字幕（逐行滚动、逐字卡拉OK点亮、霓虹发光、左停靠放大、MV 列表连滚、竖排左滚、尾部淡出黑场），基于 ASS 字幕 + ffmpeg libass 压制，可批量出片。当用户要求「滚动字幕/歌词上滚/卡拉OK字幕/酷炫字幕/MV 字幕/字幕动效/歌词停靠放大」，或剪辑软件（Toonflow、剪映等）的字幕只有静态位置与颜色、做不出动效，或已有 SRT/ASR 歌词时间轴但需要产出带动态字幕的成片时使用。
---

# Neon Lyrics Subtitle

把静态时间轴（SRT / JSON / 纯歌词）变成电影感动效字幕并压进成片。三个动作：**生成 ASS → 压制 → 抽帧验收**。

参数化逻辑已封装在脚本里，不要重新手写 ASS 模板。

## 0. 环境自检

```powershell
ffmpeg -version | Select-String 'libass'
```

必须出现 `--enable-libass`，否则 `ass=` 滤镜不可用。字体：Windows 用 `SimHei`（黑体，硬朗港味）/ `Microsoft YaHei`（柔和）；macOS 用 `PingFang SC`；Linux 先 `fc-list | grep -i noto` 确认有 CJK 字体，否则渲染成方块。

## 1. 拿到时间轴

1. 已有 SRT（最省事）→ 直接进第 2 步。
2. 只有音频 → ASR（首选 mediakit `video asr-subtitles`，唱歌加 `--content-type singing`，语言 `cmn-Hans-CN`），把结果转成 `[{"start":0.16,"end":6.96,"text":"..."}]`。
3. 只有歌词、没时间轴 → `--text` 模式按句均分（`--slot` 给总时长），再人工微调 JSON。

时间轴要校准到**音频真实起点**。视频比音频长（常见：多出开场空镜）时，用第 3 步 `--drop` 裁画面，不要用 `-ss` 整体裁剪——`-ss` 会把音频一起切掉，字幕整体错位。

ASR 出的粤语/方言歌词常有音近错字，交付前提示用户校对。

## 2. 生成 ASS

```powershell
python scripts\build_neon_ass.py --srt lyrics.srt --out sub.ass
python scripts\build_neon_ass.py --srt lyrics.srt --out sub.ass --style single --size 58
python scripts\build_neon_ass.py --srt lyrics.srt --out sub.ass --rows 5 --shift -2 --font SimHei
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `--style` | `waterfall` | `waterfall` 三层瀑布滚动；`single` 单行弹入居中；`list` MV 恒速列表连滚；`vertical` 左侧竖排逐句滚入；`zoom` 左侧横排 + 停靠放大（最像短视频歌词） |
| `--rows` | 3 | waterfall 可见层数 2–5，5 层接近 MV 歌词流 |
| `--speed` | 40 | list 模式上流速度 px/s，嫌稀就调到 60–90 |
| `--x-ratio` | 0.12 | vertical 模式左侧 x 比例 |
| `--left` | 0.055 | zoom 模式左边距比例，参考短视频约 0.04–0.08 |
| `--dock` | 0.46 | zoom 模式停靠线 y 比例（大字所在高度） |
| `--zoom-size` | 112 | zoom 停靠行放大到字号的百分比 |
| `--small` | 74 | zoom 历史行/预览行缩小的百分比（62–74 层次最清楚） |
| `--thick` | 关 | faux-heavy：黑轮廓打底 + 白字白描边膨胀，做"笔画特粗"的参考图同款 |
| `--thick-inner` | 4 | 白描边膨胀像素 3–6，越大笔画越厚（别超 6，糊字） |
| `--thick-edge` | 7 | 底层黑轮廓像素 5–9，包住膨胀后的白边 |
| `--shift` | 0 | 整体时间偏移（秒），视频裁剪后对齐用 |
| `--size` | 50 | 目标字号；脚本按最长句自动缩到不溢出 |
| `--width-ratio` | 0.94 | 最长句可占画面宽度比例 |
| `--primary` / `--secondary` | 暖白 / 暗青 | 已唱 / 未唱配色，格式 `&HAABBGGRR` |
| `--glow` | 橙红 | 霓虹光晕色，独立 Glow 层 `\blur18` 铺底 |
| `--no-karaoke` | 关 | 关掉逐字 `\kf` 点亮 |
| `--tail` | 3 | 最后一句结束后继续显示的秒数 |

每句生成三段事件：**入场（下滚 + 回弹 + 逐字点亮）→ 上移（缩放 88% + 半透明）→ 再上移（缩放 78% + 淡出）**，形成连续台词流。

### zoom：左侧横排 + 停靠放大（短视频歌词同款）

大字固定在左侧停靠线上，上一句缩小变灰往上飘，下一句从下方慢慢顶上来，三层同屏变大小：

```powershell
python scripts\build_neon_ass.py --srt lyrics.srt --out sub.ass --style zoom `
  --left 0.055 --dock 0.46 --zoom-size 112 --small 62 `
  --primary "&H00FFFFFF" --outline "&H00101010" --font "Microsoft YaHei" --no-karaoke
```

单句拆 5 段事件：**下方预览（70% 透明，慢慢上浮）→ 滚入并放大到上停靠线（0.34s）→ 停靠保持（可开 karaoke 逐字点亮）→ 缩小到 62% 并降亮度上移（0.42s）→ 再上移一格保持暗淡 → 末尾淡出**。要更"网红"就把 `--zoom-size` 提到 120、`--small` 降到 58；要更含蓄就把 `--dock` 下移到 0.5。

要**特粗笔画**（参考图那种厚黑体）加 `--thick`：

```powershell
python scripts\build_neon_ass.py --srt lyrics.srt --out sub.ass --style zoom `
  --size 40 --left 0.032 --small 64 --font SimHei `
  --thick --thick-inner 4 --thick-edge 7
```

libass 在 Windows 走 directwrite 字体提供器，**改 ASS 里的 Fontname 选不到 Heavy 字重**（Noto Sans SC VF / msyhbd 渲染出的字重和 Regular 一样）。所以真粗字只能靠"描边膨胀"：底层 `\1a&HFF&` 只留黑色轮廓（`--thick-edge` 宽），上层白字用白色描边 `--thick-inner` 向外膨胀，视觉上笔画加厚一倍。开 `--thick` 后字宽变大，`--size` 要比常规小 3–5 号（40 配 `--small 64`）。

**每个动画阶段必须用不同 layer**（预览 1、入场 3、停靠 5、退出 1），`emit_z` 的 `base` 参数控制。同 layer 装同文本的多段事件时 libass 会串 alpha，压出来的后几句停靠段会半透明——单帧直渲看不出来，只有 `--drop` 压整片才暴露。

更多特效（竖排、描边卡拉OK、整屏列表、扫描线、赛博配色）见 [references/ass_effect_recipes.md](references/ass_effect_recipes.md)。

## 3. 压制

```powershell
# 基础
python scripts\burn_neon_subs.py --video in.mp4 --ass sub.ass --out out.mp4

# 删掉 20–22s 的纯画面空镜（音频不动），尾部 0.45s 黑场淡出
python scripts\burn_neon_subs.py --video in.mp4 --ass sub.ass --out out.mp4 --drop 20,22 --fade-out 0.45 --shortest

# 音视频一起裁
python scripts\burn_neon_subs.py --video in.mp4 --ass sub.ass --out out.mp4 --ss 2 --to 28
```

脚本内部处理两个 Windows 陷阱：`ass=` 滤镜的冒号/反斜杠转义（复制到临时 ASCII 目录再 chdir）、中文文件名。

`--drop` 与 `--ss` 互斥；`--fade-out` 同时淡出画面与音频；`--shortest` 让成片对齐较短的流（通常是音频）。

## 4. 验收（必做）

```powershell
ffmpeg -y -ss 3 -i out.mp4 -frames:v 1 -pix_fmt yuvj420p f3.jpg
```

抽 3–4 帧看，不能只确认"有字"：

- 最长一句左右**没被裁切**，离边缘有留白（溢出就降 `--size` 或加 `--width-ratio 0.9`）
- 三层层次可辨：当前句亮、上一句灰、上上句几乎消失
- 逐字点亮可见：未唱区明显暗于已唱区（对比不足就拉大 `--primary/--secondary` 明度差）
- 字幕**不压人物脸**（人物在上 2/3 时把 `y0` 基准下移，代码里是 `height * 0.75` 那一行）
- 尾部字幕随黑场一起消失

## 5. 常见坑

| 现象 | 原因 / 修法 |
|---|---|
| 字幕左右被裁 | 字数 × (size + spacing) 超画面宽；脚本已自动收缩，手写 ASS 时务必先算 |
| 逐字高亮没变化 | `primary`/`secondary` 太接近；或 `\kf` 写在 `{}` 外层 |
| 整行发虚、没霓虹感 | 光晕必须独立一层（Glow style + `\blur16~20` + 半透明），压在字上只会糊 |
| 中文文件名读不到 | `ass=` 按 UTF-8 解析路径不稳；用 `burn_neon_subs.py` 自动转 ASCII 临时名 |
| 字幕比音频早/晚 2 秒 | 视频被 `-ss` 裁导致音频同时偏移；改用 `--drop` 只裁画面 |
| 字体变方块 | 目标字体不存在；装 Noto Sans CJK，或用 `fontsdir`（滤镜里冒号写成 `\:`） |
| 与烧死的旧字幕重叠 | 换未烧字幕的源片；擦字幕用 mediakit `video erase-subtitle` |

## 6. 批量

同一套样式跑多支视频：出一份 ASS 当模板，为每个 SRT 生成各自 ASS，循环调 `burn_neon_subs.py`。字号按各自最长句自动适配，无需人工干预。
