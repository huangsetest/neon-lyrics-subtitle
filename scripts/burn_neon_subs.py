#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Burn an .ass subtitle file into a video with ffmpeg (libass).

Handles the two annoying Windows issues for you:
  * the `ass=` filter path/colon escaping (works inside a temp ASCII dir)
  * non-ASCII file names

Examples
--------
# plain burn
python burn_neon_subs.py --video in.mp4 --ass sub.ass --out out.mp4

# remove a 20s-22s video-only segment (e.g. a 2s empty opening shot) keeping the music
python burn_neon_subs.py --video in.mp4 --ass sub.ass --out out.mp4 --drop 20,22 --fade-out 0.45 --shortest

# trim video+audio together before burning
python burn_neon_subs.py --video in.mp4 --ass sub.ass --out out.mp4 --ss 2 --to 28
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        sys.stderr.write(p.stderr[-4000:])
        raise SystemExit("ffmpeg failed with code %d" % p.returncode)
    return p.stderr


def probe_duration(path):
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True,
    )
    try:
        return float(p.stdout.strip())
    except ValueError:
        raise SystemExit("cannot probe duration of %s" % path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--ass", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ss", type=float, default=None, help="start time (cuts video+audio)")
    ap.add_argument("--to", type=float, default=None, help="end time (cuts video+audio)")
    ap.add_argument("--drop", default=None,
                    help="START,END - delete this video-only span, audio stays intact")
    ap.add_argument("--fade-out", type=float, default=0.0, help="fade picture+audio to black/off")
    ap.add_argument("--shortest", action="store_true", help="cut output to the shortest stream")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--audio-bitrate", default="192k")
    a = ap.parse_args()

    workdir = tempfile.mkdtemp(prefix="neonsub_")
    ass_local = os.path.join(workdir, "sub.ass")
    shutil.copyfile(a.ass, ass_local)

    vf_extra = ""
    af_extra = ""

    vlen = probe_duration(a.video)
    if a.drop:
        d0, d1 = [float(x) for x in a.drop.split(",")]
        out_len = vlen - (d1 - d0)
    else:
        out_len = vlen
        if a.ss:
            out_len -= a.ss
        if a.to:
            out_len = min(out_len, (a.to - (a.ss or 0)))

    fade_len = 0.0
    if a.fade_out > 0:
        fade_len = a.fade_out
        vf_extra = ",fade=t=out:st=%.3f:d=%.3f" % (max(0.0, out_len - fade_len - 0.02), fade_len)
        af_extra = ",afade=t=out:st=%.3f:d=%.3f" % (max(0.0, out_len - fade_len - 0.02), fade_len)

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning"]
    if a.drop:
        d0, d1 = [float(x) for x in a.drop.split(",")]
        fc = (
            "[0:v]trim=start=0:end=%.3f,setpts=PTS-STARTPTS[v0];" % d0 +
            "[0:v]trim=start=%.3f,setpts=PTS-STARTPTS[v1];" % d1 +
            "[v0][v1]concat=n=2:v=1:a=0[vc];" +
            "[vc]ass=sub.ass%s[v];" % vf_extra +
            "[0:a]asetpts=PTS-STARTPTS%s[a]" % af_extra
        )
        cmd += ["-i", a.video, "-filter_complex", fc, "-map", "[v]", "-map", "[a]"]
    else:
        if a.ss:
            cmd += ["-ss", str(a.ss)]
        cmd += ["-i", a.video]
        if a.to:
            cmd += ["-to", str(a.to - (a.ss or 0))]
        vf = "ass=sub.ass" + vf_extra
        cmd += ["-vf", vf]
        if af_extra:
            cmd += ["-af", af_extra.lstrip(",")]

    if a.shortest:
        cmd += ["-shortest"]
    cmd += [
        "-c:v", "libx264", "-crf", str(a.crf), "-preset", a.preset, "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", a.audio_bitrate,
        os.path.abspath(a.out),
    ]

    cwd = os.getcwd()
    os.chdir(workdir)
    try:
        run(cmd)
    finally:
        os.chdir(cwd)
        shutil.rmtree(workdir, ignore_errors=True)

    final_len = probe_duration(a.out)
    size_mb = os.path.getsize(a.out) / 1024.0 / 1024.0
    print("done: %s" % os.path.abspath(a.out))
    print("duration: %.3fs  size: %.2f MB" % (final_len, size_mb))


if __name__ == "__main__":
    main()
