# ASS 动效字幕配方

## 1. 文件骨架

```ass
[Script Info]
ScriptType: v4.00+
PlayResX: 720          ; 必须等于视频宽
PlayResY: 1280
WrapStyle: 2           ; 2 = 只有 \N 换行，不自动折行（防止长句被拆）
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: HK,SimHei,50,&H00D2F0FF,&H00463C30,&H00100C08,&H8C000000,-1,0,0,0,100,100,1,0,1,4,2,5,30,30,120,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.16,0:00:06.96,HK,,0,0,0,,{\an5\move(360,1245,360,960,0,260)\fad(180,0)}{\kf52}难{\kf52}忘
```

- 时间格式 `h:mm:ss.cc`，**厘秒**（1/100 秒）。
- `Layer` 决定叠放顺序：数字大的在上。光晕层放 0，文字层也放 0 时按事件顺序叠加，更稳的做法是给光晕层单独 Style 并放 0、文字层放 1。

## 2. 颜色

`&HAABBGGRR`，注意是 **BGR 倒序**，不是 RGB。

| 目标色 | 值 |
|---|---|
| 暖霓虹白 | `&H00D2F0FF` |
| 纯白 | `&H00FFFFFF` |
| 霓虹橙红 | `&H004530FF` |
| 霓虹青 | `&H00FFF0C0` |
| 暗青（未唱） | `&H00463C30` |
| 近黑描边 | `&H00100C08` |

透明度：`&HAA000000` 中 AA 是 alpha，`00` 不透明，`FF` 全透明。`\alpha&H60&` ≈ 38% 不透明。

## 3. 标签速查

| 标签 | 作用 | 常见写法 |
|---|---|---|
| `\move(x1,y1,x2,y2,t1,t2)` | 位移，t1/t2 是相对事件开始的毫秒 | `\move(360,1245,360,960,0,260)` |
| `\t(t1,t2,tags)` | 属性缓动，可嵌套多层做回弹 | `\t(0,130,\fscx102\fscy102)\t(130,260,\fscx100\fscy100)` |
| `\fad(in,out)` | 淡入淡出毫秒 | `\fad(180,0)` |
| `\fade(a1,a2,a3,t1,t2,t3,t4)` | 三段式透明度 | 复杂遮罩用 |
| `\kf` / `\k` / `\ko` | 卡拉OK填充 / 瞬时 / 描边，单位厘秒 | `{\kf52}字` |
| `\blur` | 高斯模糊，做光晕 | `\blur16` |
| `\bord` / `\3c` | 描边宽度 / 描边色 | `\bord4\3c&H004530FF` |
| `\fscx\fscy` | 缩放（百分比） | `\fscx88\fscy88` |
| `\fsp` | 字距 | `\fsp2` |
| `\an` | 对齐（5 = 居中锚点，位移围绕中心） | `\an5` |
| `\alpha` | 整层透明度 | `\alpha&H42&` |
| `\p1` | 进入绘图模式（画条、框、装饰线） | `\p1\bord0` |
| `\clip` | 裁剪区域，可做字幕进出画面遮罩 | `\clip(0,0,720,1280)` |
| `\frz` | 旋转 | `\frz-2` |

## 4. 配方

### 三层瀑布滚动（默认）
当前句 `\move` 从画面下方 1245 弹到 960（260ms）+ `\fscx116→100` 回弹 + `\kf` 逐字；上一句升到 830、缩 88%、`\alpha&H42&`；上上句升到 700、缩 78%、`\alpha&H70&`。行距按画面高 10% 递减。

### 单行弹入居中
`y = height * 0.78`，只做入场 + `\fad(0,300)` 退场，不做上移。适合口播、字幕条。

### 整屏歌词列表（MV 感）
`--rows 5` + `--size` 降至 36–40，字号脚本自动收缩。5 层同时可见，最上层几乎透明，形成持续上流。

### 竖排（港片字幕）
`\an7` + `\frz90` 或直接把每字用 `\N` 竖排；`PlayRes` 不变，y 从 200 起。竖排时字距靠 `\fsp4~6`。

### 描边卡拉OK（`\ko`）
未唱字只有描边、唱过字被填充。适合细字重的霓虹风格，比 `\kf` 更轻。写法 `{\ko30}字`。

### 扫描线 / 故障感
两层同文本：底层正常，上层加 `\clip` 横条 + `\t` 随机偏移 1–2px，每 2–3 帧切一次（用多条短事件模拟）。成本高，慎用。

### 霓虹灯老化闪烁
`\t(0,80,\alpha&H30&)\t(80,160,\alpha&H00&)\t(160,240,\alpha&H30&)`，只在入场 240ms 内做，人眼读作"灯管启动"。

### 尾部黑场
字幕淡出靠事件本身 `\fad` 或 `\alpha`；画面黑场靠 ffmpeg `fade=t=out:st=X:d=Y`，两者时间要同源，否则字幕会比画面多停半秒。

## 5. 精度与坑

- `\move` 与 `\pos` 互斥，同一事件只能用一个。
- `\kf` 必须紧贴字符（`{\kf52}字`），写成 `{\kf52} 字` 会把空格算进去。
- 一个事件的 `\kf` 累计时长应等于事件时长，否则最后几个字点不亮或提前亮完。
- `\t` 的 t1/t2 从**事件开始**计，不是从上个标签结束计。
- 行宽估算：中文字宽 ≈ 字号，`字数 × (size + spacing) ≤ 画面宽 × 0.94`。
- libass 对 `WrapStyle 0` 会自动折行，滚动字幕里会造成上下跳动，统一用 `WrapStyle 2`。
- 字体缺失时不报错，只是换成默认字体或方块，压制后必须抽帧确认。
