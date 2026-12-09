#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate a neon / karaoke / scrolling subtitle .ass file.

Input  : SRT file or JSON lines ([{"start":0.16,"end":6.96,"text":"..."}, ...]) or plain text
Output : .ass file (UTF-8 with BOM) ready for ffmpeg libass burn-in

Examples
--------
python build_neon_ass.py --srt lyrics.srt --out sub.ass
python build_neon_ass.py --srt lyrics.srt --out sub.ass --style single --size 58
python build_neon_ass.py --srt lyrics.srt --out sub.ass --rows 5 --shift -2
"""

import argparse
import json
import os
import re
import sys

DEFAULTS = {
    "width": 720,
    "height": 1280,
    "font": "SimHei",
    "size": 50,
    "spacing": 1,
    "primary": "&H00D2F0FF",     # warm neon white  (BGR: B=D2 G=F0 R=FF)
    "secondary": "&H00463C30",   # un-sung dark teal (BGR: B=46 G=3C R=30)
    "outline": "&H00100C08",     # near-black outline
    "shadow": "&H8C000000",
    "glow": "&H004530FF",        # neon orange-red glow (BGR: B=45 G=30 R=FF)
    "glow_alpha": "50",
    "width_ratio": 0.94,
}


def fmt_time(t):
    if t < 0:
        t = 0.0
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int(round((t - int(t)) * 100))
    if cs >= 100:
        cs = 99
    return "%d:%02d:%02d.%02d" % (h, m, s, cs)


def parse_srt_time(s):
    s = s.strip().replace(",", ".")
    parts = s.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return float(parts[0])


def load_srt(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        raw = f.read()
    blocks = re.split(r"\n\s*\n", raw.strip())
    caps = []
    for b in blocks:
        lines = [x for x in b.splitlines() if x.strip()]
        tline = None
        for i, ln in enumerate(lines):
            if "-->" in ln:
                tline = i
                break
        if tline is None:
            continue
        left, right = lines[tline].split("-->")
        start = parse_srt_time(left)
        end = parse_srt_time(right)
        text = " ".join(x.strip() for x in lines[tline + 1:]).strip()
        if text:
            caps.append({"start": start, "end": end, "text": text})
    return caps


def load_json(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    caps = []
    for item in data:
        caps.append({
            "start": float(item["start"]),
            "end": float(item["end"]),
            "text": str(item["text"]).strip(),
        })
    return caps


def load_plain(path, slot):
    """Plain lyric file: one line per subtitle, evenly spaced over `slot` seconds."""
    with open(path, "r", encoding="utf-8-sig") as f:
        lines = [x.strip() for x in f.read().splitlines() if x.strip()]
    per = slot / max(1, len(lines))
    return [{"start": i * per, "end": (i + 1) * per, "text": t} for i, t in enumerate(lines)]


def normalize(caps):
    """Clamp overlapping / out-of-order timings coming from ASR."""
    caps = sorted(caps, key=lambda c: c["start"])
    prev_end = -1.0
    for c in caps:
        if c["start"] < prev_end - 0.02:
            c["start"] = prev_end + 0.02
        if c["end"] <= c["start"]:
            c["end"] = c["start"] + 1.0
        prev_end = c["end"]
    return caps


def karaoke(text, dur):
    n = len(text)
    if n == 0:
        return text
    per = max(1, int(round(dur * 100 / n)))
    return "".join("{\\kf%d}%s" % (per, ch) for ch in text)


def karaoke_vertical(text, dur):
    """Vertical writing: one glyph per line, each glyph carrying its own \\kf."""
    n = len(text)
    if n == 0:
        return text
    per = max(1, int(round(dur * 100 / n)))
    return "\\N".join("{\\kf%d}%s" % (per, ch) for ch in text)


def build(caps, a):
    width, height = a.width, a.height
    font = a.font
    size = a.size
    spacing = a.spacing

    # auto shrink so the longest line never overflows the frame
    max_chars = max(len(c["text"]) for c in caps) if caps else 1
    if a.style == "vertical":
        avail = height * 0.80
        size = int(min(size, avail / max_chars - spacing, 40))
    elif a.style == "zoom":
        avail = width * (1.0 - a.left) - 26
        per_char = avail / max_chars / max(1.0, a.zoom_size / 100.0)
        size = int(min(size, per_char - spacing))
    else:
        avail = width * a.width_ratio
        per_char = avail / max_chars
        size = int(min(size, per_char - spacing))
    size = max(24, size)

    if a.style == "single":
        glow_alpha = "70"
    else:
        glow_alpha = a.glow_alpha

    lines = []
    lines.append("[Script Info]")
    lines.append("ScriptType: v4.00+")
    lines.append("PlayResX: %d" % width)
    lines.append("PlayResY: %d" % height)
    lines.append("WrapStyle: 2")
    lines.append("ScaledBorderAndShadow: yes")
    lines.append("YCbCr Matrix: TV.709")
    lines.append("")
    lines.append("[V4+ Styles]")
    lines.append(
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
    )
    lines.append(
        "Style: HK,%s,%d,%s,%s,%s,%s,-1,0,0,0,100,100,%d,0,1,4,2,5,30,30,120,1"
        % (font, size, a.primary, a.secondary, a.outline, a.shadow, spacing)
    )
    lines.append(
        "Style: HKGlow,%s,%d,%s,%s,%s,&H00000000,-1,0,0,0,100,100,%d,0,1,2,0,5,30,30,120,1"
        % (font, size, a.glow, a.glow, a.glow, spacing)
    )
    lines.append("")
    lines.append("[Events]")
    lines.append("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text")

    cx = width // 2
    y0 = int(height * 0.75) if a.style == "waterfall" else int(height * 0.78)
    step = int(height * 0.1016)
    y_in = height - int(height * 0.028)
    ys = [y0 + step * 0] if a.style == "single" else [y0 - step * k for k in range(a.rows)]
    levels = len(ys)

    shadows = []
    for k in range(max(1, levels - 1)):
        sc = int(100 - 12 * (k + 1))
        al = "42" if k == 0 else ("70" if k == 1 else "80")
        shadows.append((sc, al))

    def emit(st, en, style, head, text, layer=0):
        if en <= st:
            return
        lines.append("Dialogue: %d,%s,%s,%s,,0,0,0,,%s%s"
                     % (layer, fmt_time(st + a.shift), fmt_time(en + a.shift), style, head, text))

    # ---- list: continuous upward flow, MV style ----
    if a.style == "list":
        t0 = caps[0]["start"]
        speed = a.speed if a.speed > 0 else 40.0
        for cap in caps:
            txt = cap["text"].replace("{", "（").replace("}", "）")
            y_start = height + 20 + int(speed * (cap["start"] - t0))
            y_end = -int(height * 0.30)
            dur = (y_start - y_end) / speed
            mv = "\\move(%d,%d,%d,%d,0,%d)" % (cx, y_start, cx, y_end, int(dur * 1000))
            dim = "\\t(2600,6200,\\alpha&H5A&)"
            head_g = "{\\an5%s\\fad(260,0)%s\\blur14\\bord4\\alpha&H%s&}" % (mv, dim, glow_alpha)
            head_m = "{\\an5%s\\fad(260,0)%s\\blur1}" % (mv, dim)
            body = karaoke(txt, cap["end"] - cap["start"]) if a.karaoke else txt
            emit(cap["start"], cap["start"] + dur, "HKGlow", head_g, txt)
            emit(cap["start"], cap["start"] + dur, "HK", head_m, body)
        return "\n".join(lines) + "\n", size

    # ---- vertical: vertical writing docked on the left, rolls in and out per line ----
    if a.style == "vertical":
        xv = int(width * a.x_ratio)
        y_dock = int(height * 0.52)
        y_in2 = height + 10
        for cap in caps:
            raw = cap["text"].replace(" ", "").replace("{", "（").replace("}", "）")
            txt_v = "\\N".join(list(raw))
            mv_in = "\\move(%d,%d,%d,%d,0,320)" % (xv, y_in2, xv, y_dock)
            head_g = "{\\an1%s\\fad(200,0)\\blur14\\bord4\\alpha&H%s&}" % (mv_in, glow_alpha)
            head_m = "{\\an1%s\\fad(200,0)\\blur1}" % mv_in
            body_v = karaoke_vertical(raw, cap["end"] - cap["start"]) if a.karaoke else txt_v
            emit(cap["start"], cap["end"], "HKGlow", head_g, txt_v)
            emit(cap["start"], cap["end"], "HK", head_m, body_v)

            mv_out = "\\move(%d,%d,%d,%d,0,540)" % (xv, y_dock, xv, y_dock - 160)
            head_g2 = "{\\an1%s\\fad(0,340)\\blur12\\bord3\\alpha&H96&}" % mv_out
            head_m2 = "{\\an1%s\\fad(0,340)\\blur1\\1c%s}" % (mv_out, a.primary)
            emit(cap["end"], cap["end"] + 0.56, "HKGlow", head_g2, txt_v)
            emit(cap["end"], cap["end"] + 0.56, "HK", head_m2, txt_v)
        return "\n".join(lines) + "\n", size

    # ---- zoom: horizontal, left-aligned, dock line enlarges, history shrinks upward ----
    if a.style == "zoom":
        xl = int(width * a.left)
        y_dock = int(height * a.dock)
        gap = int(size * 1.15)
        zbig = a.zoom_size
        zsmall = a.small

        def emit_z(st, en, head, text, base=1):
            """Optional faux-heavy: black rim layer under a white-fattened fill.

            Each animation stage gets its own layer pair, otherwise libass mixes
            same-text events that share a layer and the fill turns translucent.
            """
            if a.thick:
                dk = "\\1a&HFF&\\3c%s&\\bord%d" % (a.outline, a.thick_edge)
                emit(st, en, "HK", head.replace("{", "{" + dk, 1), text, base)
                wt = "\\3c&H00FFFFFF&\\bord%d" % a.thick_inner
                emit(st, en, "HK", head.replace("{", "{" + wt, 1), text, base + 1)
            else:
                emit(st, en, "HK", head, text)

        for i, cap in enumerate(caps):
            raw = cap["text"].replace("{", "（").replace("}", "）")
            st, en = cap["start"], cap["end"]
            nxt = caps[i + 1]["start"] if i + 1 < len(caps) else en + a.tail
            nxt2 = caps[i + 2]["start"] if i + 2 < len(caps) else nxt + a.tail

            # pre-roll: next line waits below the dock line, drifting up slowly
            if i > 0:
                p0 = max(0.0, st - 4.2)
                span = max(0.4, st - p0)
                y_pre = y_dock + int(gap * 2.6)
                y_pre2 = y_dock + int(gap * 0.9)
                mv = "\\move(%d,%d,%d,%d,0,%d)" % (xl, y_pre, xl, y_pre2, int(span * 1000))
                head = "{\\an4%s\\fscx%d\\fscy%d\\alpha&H70&\\blur1}" % (mv, zsmall + 12, zsmall + 12)
                emit_z(p0, st, head, raw, 1)

            # roll in and enlarge onto the dock line
            din = 0.34 if i > 0 else 0.5
            y_from = y_dock + int(gap * 0.9) if i > 0 else height + int(size * 0.8)
            mv = "\\move(%d,%d,%d,%d,0,%d)" % (xl, y_from, xl, y_dock, int(din * 1000))
            pop = "\\fscx%d\\fscy%d\\t(0,%d,\\fscx%d\\fscy%d)" % (zsmall + 12, zsmall + 12, int(din * 1000), zbig, zbig)
            head = "{\\an4%s%s\\fad(160,0)\\blur1}" % (mv, pop)
            emit_z(st, st + din, head, raw, 3)

            # hold on the dock line, karaoke while singing
            h_end = max(st + din + 0.05, nxt)
            head = "{\\an4\\pos(%d,%d)\\fscx%d\\fscy%d}" % (xl, y_dock, zbig, zbig)
            body = karaoke(raw, h_end - (st + din)) if a.karaoke else raw
            emit_z(st + din, h_end, head, body, 5)

            # shrink and float upward, dimming to 55%
            mv = "\\move(%d,%d,%d,%d,0,420)" % (xl, y_dock, xl, y_dock - int(gap * 1.05))
            tw = "\\t(0,420,\\fscx%d\\fscy%d\\alpha&H8C&)" % (zsmall, zsmall)
            head = "{\\an4%s\\fscx%d\\fscy%d%s}" % (mv, zbig, zbig, tw)
            emit_z(nxt, nxt + 0.42, head, raw, 1)

            # keep drifting up one notch, staying faintly visible until two lines later
            o2a = max(nxt + 0.42, nxt2 - 0.28)
            mv = "\\move(%d,%d,%d,%d,0,%d)" % (
                xl, y_dock - int(gap * 1.05), xl, y_dock - int(gap * 1.45), int(max(300, (o2a - nxt - 0.42) * 1000)))
            tw = "\\t(0,%d,\\alpha&HA0&)" % int(max(300, (o2a - nxt - 0.42) * 1000))
            head = "{\\an4%s\\fscx%d\\fscy%d\\alpha&H8C&%s}" % (mv, zsmall, zsmall, tw)
            emit_z(nxt + 0.42, o2a, head, raw, 1)

            # fade out completely
            mv = "\\move(%d,%d,%d,%d,0,380)" % (xl, y_dock - int(gap * 1.45), xl, y_dock - int(gap * 1.6))
            head = "{\\an4%s\\fscx%d\\fscy%d\\alpha&HA0&\\fad(0,380)}" % (mv, zsmall, zsmall)
            emit_z(o2a, o2a + 0.38, head, raw, 1)
        return "\n".join(lines) + "\n", size

    for i, cap in enumerate(caps):
        txt = cap["text"].replace("{", "（").replace("}", "）")
        st = cap["start"]
        en = cap["end"]
        nxt = caps[i + 1]["start"] if i + 1 < len(caps) else cap["end"] + a.tail
        nxt2 = caps[i + 2]["start"] if i + 2 < len(caps) else nxt + a.tail
        dur = en - st

        if a.style == "single":
            mv = "\\move(%d,%d,%d,%d,0,300)" % (cx, y_in, cx, ys[0])
            head_g = "{\\an5%s\\fad(220,0)\\fscx116\\fscy116\\t(0,140,\\fscx102\\fscy102)\\t(140,280,\\fscx100\\fscy100)\\blur18\\bord4\\alpha&H%s&}" % (mv, glow_alpha)
            head_m = "{\\an5%s\\fad(220,0)\\fscx116\\fscy116\\t(0,140,\\fscx102\\fscy102)\\t(140,280,\\fscx100\\fscy100)\\blur1}" % mv
            body = karaoke(txt, dur) if a.karaoke else txt
            emit(st, en, "HKGlow", head_g, txt)
            emit(st, en, "HK", head_m, body)
            continue

        mv = "\\move(%d,%d,%d,%d,0,270)" % (cx, y_in, cx, ys[0])
        pop = "\\fscx116\\fscy116\\t(0,130,\\fscx102\\fscy102)\\t(130,260,\\fscx100\\fscy100)"
        head_g = "{\\an5%s\\fad(180,0)%s\\blur18\\bord4\\alpha&H%s&}" % (mv, pop, glow_alpha)
        head_m = "{\\an5%s\\fad(180,0)%s\\blur1}" % (mv, pop)
        body = karaoke(txt, dur) if a.karaoke else txt
        emit(st, en, "HKGlow", head_g, txt)
        emit(st, en, "HK", head_m, body)

        for k in range(len(shadows)):
            if i + 1 + k >= len(caps) + 1:
                break
            sc, al = shadows[k]
            s_start = caps[i + 1 + k]["start"] if i + 1 + k < len(caps) else nxt
            s_end = caps[i + 2 + k]["start"] if i + 2 + k < len(caps) else nxt2
            y_from = ys[k]
            y_to = ys[k + 1]
            mv2 = "\\move(%d,%d,%d,%d,0,280)" % (cx, y_from, cx, y_to)
            tween = "\\t(0,280,\\fscx%d\\fscy%d)" % (sc, sc)
            head_g2 = "{\\an5%s%s\\alpha&HB4&\\blur12\\bord3}" % (mv2, tween)
            head_m2 = "{\\an5%s%s\\alpha&H%s&\\blur1}" % (mv2, tween, al)
            emit(s_start, s_end, "HKGlow", head_g2, txt)
            emit(s_start, s_end, "HK", head_m2, txt)

    return "\n".join(lines) + "\n", size


def main():
    ap = argparse.ArgumentParser(description="Build neon/karaoke scrolling ASS subtitles")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--srt", help="input .srt file")
    src.add_argument("--json", help='input .json: [{"start":0,"end":3,"text":"..."}]')
    src.add_argument("--text", help="plain lyric file, one line per subtitle")
    ap.add_argument("--out", required=True, help="output .ass path")
    ap.add_argument("--style", choices=["waterfall", "single", "list", "vertical", "zoom"], default="waterfall")
    ap.add_argument("--speed", type=float, default=0.0, help="list mode scroll speed px/s (0 = auto 55)")
    ap.add_argument("--x-ratio", type=float, default=0.12, help="vertical mode x position ratio (0.08-0.2)")
    ap.add_argument("--left", type=float, default=0.055, help="zoom mode left margin ratio (0.03-0.12)")
    ap.add_argument("--dock", type=float, default=0.46, help="zoom mode dock line y ratio (0.3-0.6)")
    ap.add_argument("--zoom-size", type=float, default=112.0, help="zoom mode docked line scale %% (105-125)")
    ap.add_argument("--small", type=float, default=74.0, help="zoom mode shrunk history line scale %% (60-90)")
    ap.add_argument("--thick", action="store_true", help="faux-heavy glyphs: white fatten layer over a black rim")
    ap.add_argument("--thick-inner", type=int, default=4, help="white fatten outline px (3-6)")
    ap.add_argument("--thick-edge", type=int, default=7, help="black rim outline px (5-9)")
    ap.add_argument("--rows", type=int, default=3, help="visible rows in waterfall mode (2-5)")
    ap.add_argument("--slot", type=float, default=28.0, help="total seconds for --text mode")
    ap.add_argument("--shift", type=float, default=0.0, help="global time offset in seconds")
    ap.add_argument("--tail", type=float, default=3.0, help="extra seconds kept after last lyric")
    ap.add_argument("--width", type=int, default=DEFAULTS["width"])
    ap.add_argument("--height", type=int, default=DEFAULTS["height"])
    ap.add_argument("--font", default=DEFAULTS["font"])
    ap.add_argument("--size", type=int, default=DEFAULTS["size"])
    ap.add_argument("--spacing", type=int, default=DEFAULTS["spacing"])
    ap.add_argument("--primary", default=DEFAULTS["primary"], help="sung colour, &HAABBGGRR")
    ap.add_argument("--secondary", default=DEFAULTS["secondary"], help="un-sung colour")
    ap.add_argument("--outline", default=DEFAULTS["outline"])
    ap.add_argument("--shadow", default=DEFAULTS["shadow"])
    ap.add_argument("--glow", default=DEFAULTS["glow"])
    ap.add_argument("--glow-alpha", default=DEFAULTS["glow_alpha"])
    ap.add_argument("--width-ratio", type=float, default=DEFAULTS["width_ratio"],
                    help="fraction of frame width the longest line may use")
    ap.add_argument("--no-karaoke", dest="karaoke", action="store_false")
    a = ap.parse_args()

    if a.srt:
        caps = load_srt(a.srt)
    elif a.json:
        caps = load_json(a.json)
    else:
        caps = load_plain(a.text, a.slot)

    if not caps:
        sys.exit("no subtitle entries parsed")

    caps = normalize(caps)
    content, size = build(caps, a)

    out = a.out
    with open(out, "w", encoding="utf-8-sig", newline="\n") as f:
        f.write(content)

    print("ASS written: %s" % os.path.abspath(out))
    print("entries: %d  font size: %d  style: %s  rows: %d" % (len(caps), size, a.style, a.rows))


if __name__ == "__main__":
    main()
