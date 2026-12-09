# neon-lyrics-subtitle

把 SRT / 歌词时间轴变成电影级动效字幕，直接压进成片。纯 ASS + ffmpeg libass，**零第三方依赖**，一条命令出片。

专治各种剪辑软件"字幕只能静态摆在中间"：逐行滚、卡拉OK点亮、MV 连滚、竖排左滚、左侧停靠放大——包括短视频那种「当前句最大、上下句缩小变灰」的歌词流。

![三行同屏](docs/preview/three_lines.jpg)

> 上句缩小变灰、当前句最大最亮、下句半透明预览，整组贴左；当前句停靠时还会放大到 112%。

---

## 为什么用它

- **不依赖剪辑软件**：生成 `.ass` + `ffmpeg` 压制，Toonflow / 剪映 / PR 里做不出的字幕动效，这里都是参数。
- **零依赖**：只要系统有带 `libass` 的 ffmpeg 和 Python 3。Windows 上路径转义、中文文件名这些坑脚本已经处理好了。
- **可批量**：一套样式跑多支视频，每支按自己最长句自动缩字号，不会溢出画面。
- **能量化验收**：自带抽帧命令和验收清单，不用靠"看着差不多"。

## 快速开始

```powershell
# 0. 环境自检：必须能看到 --enable-libass
ffmpeg -version | Select-String 'libass'

# 1. 生成 ASS（默认三层瀑布滚动）
python scripts/build_neon_ass.py --srt lyrics.srt --out sub.ass

# 2. 压进视频（删掉 20–22s 空镜、尾部 0.45s 黑场）
python scripts/burn_neon_subs.py --video in.mp4 --ass sub.ass --out out.mp4 --drop 20,22 --fade-out 0.45 --shortest

# 3. 抽帧验收
ffmpeg -y -ss 3 -i out.mp4 -frames:v 1 f3.jpg
```

## 五种样式

| `--style` | 效果 | 典型场景 |
|---|---|---|
| `waterfall`（默认） | 三层瀑布滚动，新句从下顶上来 | 剧情片、口播 |
| `single` | 单行弹入居中 | 短句、卡点 |
| `list` | MV 恒速列表连滚，一直往上流 | 音乐 MV |
| `vertical` | 左侧竖排，逐句滚入 | 竖屏歌词、港风 |
| `zoom` | 左侧横排 + 停靠放大（当前句最大，上下句缩小变灰） | 短视频歌词、参考图同款 |

### zoom：左侧横排 + 停靠放大

```powershell
python scripts\build_neon_ass.py --srt lyrics.srt --out sub.ass --style zoom `
  --left 0.055 --dock 0.46 --zoom-size 112 --small 62 --font "Microsoft YaHei"
```

单句拆 5 段事件：下方预览（70% 透明缓慢上浮）→ 滚入并放大到停靠线（0.34s）→ 停靠保持 → 缩小到 62% 降亮度上移（0.42s）→ 再上移一格淡出。

### 特粗笔画（参考图那种厚黑体）

```powershell
python scripts\build_neon_ass.py --srt lyrics.srt --out sub.ass --style zoom `
  --size 40 --left 0.032 --small 64 --font SimHei `
  --thick --thick-inner 4 --thick-edge 7
```

Windows 上 libass 走 `directwrite` 字体提供器，**改 ASS 里的 Fontname 选不到 Heavy 字重**（SimHei、思源黑 VF、msyhbd 渲出来的字重完全一样）。所以真粗字只能靠描边膨胀：底层只留黑色轮廓，上层白字用白色描边向外膨胀，笔画视觉加厚一倍。开 `--thick` 后字变宽，字号要比常规小 3–5 号。

## 参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `--style` | `waterfall` | `waterfall` / `single` / `list` / `vertical` / `zoom` |
| `--rows` | 3 | waterfall 可见层数 2–5 |
| `--speed` | 40 | list 上流速度 px/s，嫌稀调到 60–90 |
| `--x-ratio` | 0.12 | vertical 左侧 x 比例 |
| `--left` | 0.055 | zoom 左边距比例，短视频约 0.04–0.08 |
| `--dock` | 0.46 | zoom 停靠线 y 比例（大字所在高度） |
| `--zoom-size` | 112 | zoom 停靠行放大百分比 |
| `--small` | 74 | zoom 历史行/预览行缩小百分比（62–74 层次最清楚） |
| `--thick` | 关 | faux-heavy：黑轮廓 + 白字白描边膨胀 |
| `--thick-inner` | 4 | 白描边膨胀像素 3–6 |
| `--thick-edge` | 7 | 底层黑轮廓像素 5–9 |
| `--size` | 50 | 目标字号，脚本按最长句自动缩到不溢出 |
| `--width-ratio` | 0.94 | 最长句可占画面宽度比例 |
| `--primary` / `--secondary` | 暖白 / 暗青 | 已唱 / 未唱配色，`&HAABBGGRR` |
| `--glow` | 橙红 | 霓虹光晕色，独立 Glow 层 `\blur18` |
| `--no-karaoke` | 关 | 关掉逐字 `\kf` 点亮 |
| `--shift` | 0 | 整体时间偏移（秒） |
| `--tail` | 3 | 最后一句结束后继续显示的秒数 |

## 常见坑

| 现象 | 原因 / 修法 |
|---|---|
| 字幕左右被裁 | 字数 × 字号超画面宽；脚本已自动收缩，手写 ASS 必须先算 |
| 逐字高亮没变化 | `primary`/`secondary` 太接近，或 `\kf` 写到 `{}` 外层 |
| 整行发虚 | 光晕必须独立一层（`\blur16~20` + 半透明），压在字上只会糊 |
| 中文文件名读不到 | `ass=` 按 UTF-8 解析路径不稳；用 `burn_neon_subs.py` 自动转 ASCII 临时名 |
| 字幕比音频早/晚 2 秒 | 视频被 `-ss` 裁导致音频同时偏移；改用 `--drop` 只裁画面 |
| 字体显示方块 | 目标字体不存在；装 Noto Sans CJK，或用 `fontsdir`（冒号写成 `\:`） |
| 后几句停靠字幕半透明 | 同 layer 装同文本多段事件时 libass 会串 alpha；每个动画阶段用独立 layer（预览 1 / 入场 3 / 停靠 5 / 退出 1） |

## 安装成 Skill

把整个目录放进客户端支持的 skill 目录即可：

- 豆包 / WorkBuddy：`<workspace>/.user_skills/neon-lyrics-subtitle`
- Claude Code：`~/.claude/skills/neon-lyrics-subtitle`

`SKILL.md` 带 frontmatter（`name` / `description`），客户端会按描述自动命中「滚动字幕 / 卡拉OK / 歌词停靠放大」这类请求。

## 目录

```
neon-lyrics-subtitle/
├── SKILL.md                      # 给 Agent 的操作说明（5 种样式 + 坑）
├── scripts/
│   ├── build_neon_ass.py         # 时间轴 → ASS（含 zoom/thick 事件编排）
│   └── burn_neon_subs.py         # ffmpeg 压制（--drop 只裁画面、--fade-out 黑场）
├── references/
│   └── ass_effect_recipes.md     # ASS 特效配方（竖排、扫描线、赛博配色）
├── assets/
│   └── example_lyrics.json       # 时间轴示例
└── docs/preview/                 # 效果帧
```

## 效果

| 停靠放大 | 末句特写 |
|---|---|
| ![](docs/preview/dock_hold.jpg) | ![](docs/preview/last_line.jpg) |

## License

MIT © huangsetest
