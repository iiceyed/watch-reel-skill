#!/usr/bin/env python3
"""Watch ONE short video (local file or a single URL): transcript + frames -> report folder.

No account crawling, no cookies unless you pass --cookies explicitly.
"""
import argparse, json, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path


def run(cmd, timeout=600):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)


def probe(path):
    r = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)], 60)
    if r.returncode:
        raise SystemExit(f"ffprobe could not read the file: {r.stderr.strip()[-300:]}")
    d = json.loads(r.stdout)
    streams = d.get("streams", [])
    dur = float(d.get("format", {}).get("duration") or 0)
    return dur, any(s.get("codec_type") == "audio" for s in streams), any(s.get("codec_type") == "video" for s in streams)


def fetch(url, tmp, cookies=None):
    """One yt-dlp call for one URL. Tries plain, then browser impersonation."""
    exe = shutil.which("yt-dlp") or None
    base = [exe] if exe else [sys.executable, "-m", "yt_dlp"]
    last = ""
    for extra in ([], ["--impersonate", "chrome"]):
        cmd = base + ["--no-playlist", "-f", "b[height<=1080]/b", "-o", f"{tmp}/video.%(ext)s", *extra]
        if cookies:
            cmd += ["--cookies", str(Path(cookies).expanduser())]
        r = run(cmd + ["--", url], 300)
        files = [p for p in Path(tmp).glob("video.*") if p.suffix not in (".part", ".json")]
        if r.returncode == 0 and files:
            return files[0]
        last = r.stderr.strip()[-400:]
    raise SystemExit(
        "Could not download this video.\n" + last +
        "\nEasiest fix: open the reel on your phone, screen-record it, send the file to your Mac "
        "(AirDrop), then run this script on that file instead.")


def slug_for(src):
    m = re.search(r"instagram\.com/(?:reel|reels|p|tv)/([\w-]+)", src)
    base = m.group(1) if m else re.sub(r"\W+", "-", Path(src).stem)[:40] or "video"
    return f"{base}-{time.strftime('%Y%m%d-%H%M%S')}"


def transcribe(video, work, model_name, language):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None, "unavailable: run  python3 -m pip install faster-whisper"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video), "-vn", "-ac", "1",
                        "-ar", "16000", "-f", "f32le", "pipe:1"], capture_output=True, timeout=300)
    if r.returncode or not r.stdout:
        return None, "failed: could not extract audio: " + r.stderr.decode(errors="replace")[-200:]
    try:
        import numpy as np
        audio = np.frombuffer(r.stdout, dtype=np.float32)
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
        segs, info = model.transcribe(audio, language=language, vad_filter=True, beam_size=5)
        out = [(s.start, s.text.strip()) for s in segs if s.text.strip()]
        return out, f"faster-whisper {model_name}, language {info.language} ({info.language_probability:.2f})"
    except Exception as e:  # model download or inference failure
        return None, f"failed: {type(e).__name__}: {str(e)[:200]}"


def frames(video, out_dir, duration, cap):
    out_dir.mkdir(parents=True, exist_ok=True)
    n = max(6, min(cap, round(duration / 2.5)))
    times = {0.3, 1.0, 2.0} | {duration * (i + 0.5) / n for i in range(n)}
    times = sorted(t for t in times if t < max(duration - 0.1, 0.4))
    keep = []
    for t in times:  # drop near-duplicates (hook frames vs evenly spaced ones)
        if not keep or t - keep[-1] >= 0.8:
            keep.append(t)
    times = keep[: cap + 3]
    got = []
    for i, t in enumerate(times):
        p = out_dir / f"frame_{i:02d}_{int(t // 60):02d}m{int(t % 60):02d}s.jpg"
        r = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video),
                 "-frames:v", "1", "-vf", "scale=768:-2", "-q:v", "4", str(p)], 60)
        if r.returncode == 0 and p.exists() and p.stat().st_size:
            got.append((t, p))
    return got


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", help="local video file, or ONE video URL")
    ap.add_argument("--out", default="~/instagram-library")
    ap.add_argument("--model", default="small")
    ap.add_argument("--language", default=None, help="e.g. de or en; default auto-detect")
    ap.add_argument("--max-frames", type=int, default=14)
    ap.add_argument("--cookies", default=None, help="explicit cookies.txt (only if you accept the account risk)")
    ap.add_argument("--keep-video", action="store_true")
    a = ap.parse_args()
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} is missing. Install it first (brew install ffmpeg).")
    out = Path(a.out).expanduser() / slug_for(a.source)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if re.match(r"https?://", a.source):
            if a.cookies:
                print("NOTE: using cookies from your account. Instagram may restrict accounts it sees automating access.", file=sys.stderr)
            video = fetch(a.source, tmp, a.cookies)
        else:
            video = Path(a.source).expanduser()
            if not video.is_file():
                raise SystemExit(f"File not found: {video}")
        dur, has_audio, has_video = probe(video)
        if not has_video:
            raise SystemExit("No video stream in this file.")
        if dur > 300:
            print(f"WARNING: {dur / 60:.0f} min video. This tool is for short clips; frames will be sparse.", file=sys.stderr)
        segs, tstate = (None, "no audio stream") if not has_audio else transcribe(video, tmp, a.model, a.language)
        out.mkdir(parents=True, exist_ok=True)  # only after the video was read successfully
        fr = frames(video, out / "frames", dur, a.max_frames)
        if a.keep_video:
            shutil.copy(video, out / f"video{video.suffix}")
    lines = [f"# Video report", "", f"- Source: {a.source}", f"- Length: {int(dur // 60)}:{int(dur % 60):02d}",
             f"- Transcript: {tstate}", f"- Frames: {len(fr)} in `{out / 'frames'}`", "", "## Transcript", ""]
    if segs:
        lines += [f"[{int(s // 60):02d}:{int(s % 60):02d}] {t}" for s, t in segs]
    elif segs == []:
        lines.append("_No speech detected._")
    else:
        lines.append(f"_Not available ({tstate})._")
    lines += ["", "## Frames (read each with the Read tool, in order)", ""]
    lines += [f"- `{p}` (t={int(t // 60):02d}:{int(t % 60):02d})" for t, p in fr]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nSaved: {out / 'report.md'}")


if __name__ == "__main__":
    main()
