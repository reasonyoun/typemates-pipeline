"""Typemates production, two stages around the PC Blender render.

    python -m tm.produce audio episodes/<id> [--tts espeak]   # voices + timing + captions data
    python -m tm.produce final episodes/<id>                  # picture.mp4 + audio + captions -> <id>.mp4

audio  : policy gate -> per-character TTS (beat `voice:`) -> out/timing.json (beat start/duration for the
         Blender shot script) -> Whisper word timing -> out/lines.json (HyperFrames phrase captions), srt
final  : needs out/picture.mp4 (silent cast render from PC Blender, 1080x1920) and out/captions_hf.webm
         (HyperFrames render of lines.json, optional) -> mix voices + sfx, -14 LUFS -> out/<id>.mp4 + description.txt
Nothing is uploaded; upload only after the user approves (tm/upload.py).
"""
from __future__ import annotations

import argparse
import hashlib
import json, re
import shutil
import sys
import subprocess
from pathlib import Path

import yaml

from . import captions, policy, sfx, tts

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config" / "channel.yaml").read_text(encoding="utf-8"))


def run(cmd):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(cmd, check=True)


def _prosody(sx):
    """(speed, pitch ratio) per sentence for a bit of acting: questions lift, exclamations punch, trailing-off slows."""
    w = len(sx.split())
    if sx.endswith("..."): return 0.85, 0.97
    if sx.endswith("!"): return (0.95 if w <= 2 else 1.0), 1.07
    if sx.endswith("?"): return 0.95, 1.05
    return (0.95 if w <= 2 else 1.0), 1.0


def _pitch(wav, r):
    if abs(r - 1.0) < 0.01: return
    tmp = wav.with_suffix(".p.wav")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", f"asetrate=24000*{r},aresample=24000,atempo={1/r:.4f}", tmp])
    tmp.replace(wav)


def load(ep: Path):
    return yaml.safe_load((ep / "episode.yaml").read_text(encoding="utf-8"))


def stage_audio(ep: Path, tts_override):
    errs = policy.check(ep)
    if errs:
        raise SystemExit("policy gate failed:\n  - " + "\n  - ".join(errs))
    spec = load(ep)
    fmt = CFG["formats"]["short"]
    out = ep / "out"; audio = out / "audio"
    audio.mkdir(parents=True, exist_ok=True)
    beats, t = [], 0.0
    for b in spec["beats"]:
        who = b.get("voice")
        who = who[0] if isinstance(who, list) else who      # chorus lines: first speaker's voice
        tcfg = CFG["tts"]
        cv = tcfg.get("kokoro", {}).get("cast_voices", {}).get(who)
        if cv:
            tcfg = {**tcfg, "kokoro": {**tcfg["kokoro"], "voice": cv}}
        wav = audio / f"{b['id']}.wav"
        pc = CFG.get("pacing", {})
        sents = [x for x in re.split(r"(?<=[.!?…])\s+", b["say"].strip()) if x]
        if len(sents) <= 1:
            sx = b["say"].strip()
            cbf = ep / "cb" / f"{b['id']}.s0.wav"
            if cbf.exists():
                run(["ffmpeg", "-y", "-loglevel", "error", "-i", cbf, "-af", "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,areverse,loudnorm=I=-20:TP=-2:LRA=7,aresample=24000", "-ac", "1", wav])
            else:
                tts.synth(sx, wav, {**tcfg, "kokoro": {**tcfg["kokoro"], "speed": _prosody(sx)[0]}}, tts_override)
                _pitch(wav, _prosody(sx)[1])
        else:
            parts = []
            for i, sx in enumerate(sents):
                sp = audio / f"{b['id']}.s{i}.wav"
                cbf = ep / "cb" / f"{b['id']}.s{i}.wav"
                if cbf.exists():
                    run(["ffmpeg", "-y", "-loglevel", "error", "-i", cbf, "-af", "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,areverse,loudnorm=I=-20:TP=-2:LRA=7,aresample=24000", "-ac", "1", sp]); sc = None
                else:
                    sc = {**tcfg, "kokoro": {**tcfg["kokoro"], "speed": _prosody(sx)[0]}}
                if sc:
                    tts.synth(sx, sp, sc, tts_override)
                    _pitch(sp, _prosody(sx)[1])
                if i < len(sents) - 1:
                    gap = float(pc.get("sentence_gap", 0.35)) + (float(pc.get("sentence_q_extra", 0.25)) if sx.endswith(("?", "!")) else 0.0)
                    sg = audio / f"{b['id']}.s{i}g.wav"
                    run(["ffmpeg", "-y", "-loglevel", "error", "-i", sp, "-af", f"apad=pad_dur={gap}", sg])
                    sg.replace(sp)
                parts.append(sp)
            lst2 = audio / f"{b['id']}.sl.txt"
            lst2.write_text("".join(f"file '{x.as_posix()}'\n" for x in parts))
            run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst2, "-c", "copy", wav])
        pad = max(float(b.get("pad", 0.25)), float(pc.get("min_pad", 0.0)))
        if b["say"].strip().endswith(("?", "!")):
            pad += float(pc.get("question_extra", 0.0))
        if pad:
            p = audio / f"{b['id']}.pad.wav"
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", f"apad=pad_dur={pad}", p])
            p.replace(wav)
        d = tts.duration(wav)
        beats.append({"id": b["id"], "voice": who, "say": b["say"].strip(), "start": round(t, 3), "dur": round(d, 3),
                      "screen": b.get("screen", "")})
        t += d
    if t > fmt["max_seconds"]:
        raise SystemExit(f"too long: {t:.1f}s > {fmt['max_seconds']}s — tighten the script")
    (out / "timing.json").write_text(json.dumps({"total": round(t, 3), "beats": beats}, indent=1, ensure_ascii=False), encoding="utf-8")
    lst = out / "concat.txt"
    lst.write_text("".join(f"file '{(audio / (b['id'] + '.wav')).as_posix()}'\n" for b in beats), encoding="utf-8")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out / "narration.wav"])
    try:
        words = captions.whisper_words_np(out / "narration.wav", CFG["captions"]["whisper_model"])
    except Exception as e:  # noqa: BLE001
        print("whisper unavailable, proportional timing:", e)
        words = captions.proportional_words(beats)
    lines = captions.group(words, CFG["captions"]["max_words_per_line"])
    (out / "words.json").write_text(json.dumps(words), encoding="utf-8")
    (out / "lines.json").write_text(json.dumps(lines), encoding="utf-8")
    captions.write_srt(lines, out / f"{spec['id']}.srt")
    print(f"AUDIO DONE {t:.1f}s -> {out}/timing.json (feed to the Blender shot script)")


def stage_words(ep: Path, heard_json: Path):
    """Use WhisperX timing but the TRUE script text (ASR mishears names/type codes): per beat, align script words to heard words."""
    out = ep / "out"
    timing = json.loads((out / "timing.json").read_text(encoding="utf-8"))
    heard = json.loads(heard_json.read_text(encoding="utf-8"))
    words = []
    for b in timing["beats"]:
        t0, t1 = b["start"], b["start"] + b["dur"]
        h = [w for w in heard if t0 - 0.05 <= (w["s"] + w["e"]) / 2 < t1]
        words += captions.align_script(b["say"], h, t0, t1)
    lines = []
    ws = list(words)
    for b in timing["beats"]:
        n = len(b["say"].split())
        bw, ws = ws[:n], ws[n:]
        for ln in captions.group_balanced(bw, CFG["captions"]["max_words_per_line"]):
            ln["who"] = b.get("voice") or ""
            ln["all"] = isinstance(b.get("voice"), list) or b["id"].startswith("all")
            lines.append(ln)
    spec = load(ep)
    (out / "words.json").write_text(json.dumps(words), encoding="utf-8")
    (out / "lines.json").write_text(json.dumps(lines), encoding="utf-8")
    captions.write_srt(lines, out / f"{spec['id']}.srt")
    cards = []
    for sb, b in zip(spec["beats"], timing["beats"]):
        if "card" in sb:
            cards.append({"s": b["start"], "e": b["start"] + b["dur"] + 0.3, **sb["card"]})
    (out / "cards.json").write_text(json.dumps(cards), encoding="utf-8")
    print(f"WORDS DONE {len(words)} words, {len(lines)} caption lines, {len(cards)} cards")


def stage_final(ep: Path):
    spec = load(ep)
    out = ep / "out"
    pic = out / "picture.mp4"
    if not pic.exists():
        raise SystemExit(f"missing {pic}: render the cast in PC Blender first (see docs/PIPELINE.md)")
    timing = json.loads((out / "timing.json").read_text(encoding="utf-8"))
    beats, total = timing["beats"], timing["total"]
    starts = {b["id"]: b["start"] for b in beats}
    words = json.loads((out / "words.json").read_text(encoding="utf-8"))
    cuts = [b["start"] for b in beats[1:]]
    inputs = ["-i", pic, "-i", out / "narration.wav"]
    fc, vlast = [], "0:v"
    cap = out / "captions_hf.webm"
    if cap.exists():
        inputs += ["-c:v", "libvpx-vp9", "-i", cap]
        fc.append("[0:v][2:v]overlay=format=auto:eof_action=pass[ov]"); vlast = "ov"
    fc.append(f"[{vlast}]format=yuv420p[v]")
    n = len([x for x in inputs if x == "-i"])
    bus, cues, credits = sfx.build(spec, beats, starts, cuts, words, total, out)
    # earshot cues named in episode.yaml are laid on top of the automatic cues
    import numpy as np, soundfile as sf
    base, sr = sf.read(bus, always_2d=False)
    base = base if base.ndim == 1 else base.mean(axis=1)
    for c in spec.get("sfx", []):
        y, ysr = sf.read(ROOT / "assets" / "sfx" / "earshot" / f"{c['sound']}.wav", always_2d=False)
        y = (y if y.ndim == 1 else y.mean(axis=1)) * float(c.get("gain", 1.0))
        if ysr != sr:
            y = np.interp(np.linspace(0, len(y), int(len(y) * sr / ysr), endpoint=False), np.arange(len(y)), y)
        i0 = int((starts[c["at"]] + float(c.get("off", 0))) * sr)
        end = min(len(base), i0 + len(y))
        if i0 < len(base):
            base[i0:end] += y[:end - i0]
    sf.write(bus, np.clip(base, -1, 1), sr)
    inputs += ["-i", bus]
    fc.append(f"[1:a]aresample=48000,asplit=2[nar][key];[{n}:a]aresample=48000[fx];"
              f"[fx][key]sidechaincompress=threshold=0.05:ratio=2.5:attack=5:release=250[fxd];"
              f"[nar][fxd]amix=inputs=2:duration=first:normalize=0[mx]")
    bgm = ep / "bgm.mp3"
    if bgm.exists():   # background music from Openverse (credit in out/bgm_credit.txt), ducked under the voices
        inputs += ["-stream_loop", "-1", "-i", bgm]
        fc.append(f"[{n + 1}:a]aresample=48000,volume=0.16[m];[m][key2]sidechaincompress=threshold=0.04:ratio=6:attack=10:release=400[md];"
                  f"[mx][md]amix=inputs=2:duration=first:normalize=0[mx2]")
        fc[-2] = fc[-2].replace("asplit=2[nar][key]", "asplit=3[nar][key][key2]")
        fc.append("[mx2]loudnorm=I=-14:TP=-1.5[a]")
    else:
        fc.append("[mx]loudnorm=I=-14:TP=-1.5[a]")
    final = out / f"{spec['id']}.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
         "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
         "-ar", "48000", final])
    src = "\n".join(f"- {s['title']}: {s['url']}" for s in spec.get("sources", []))
    fx = sfx.credit_lines(credits)
    fx_txt = ("\n\nSound effects (Openverse):\n" + "\n".join(fx)) if fx else ""
    (out / "description.txt").write_text(
        f"{spec['title']}\n\n{spec.get('description', '').strip()}\n\nSources:\n{src}{fx_txt}\n", encoding="utf-8")
    print("FINAL DONE", final)
    run([sys.executable, "-m", "tm.qa", final, out / "qa", str(t_total) if (t_total := json.loads((out / "timing.json").read_text())["total"]) else ""])
    print("QA sheets in", out / "qa", "- VIEW EVERY SHEET before reporting; fix arm/hand/face artifacts, never report unseen frames")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["audio", "words", "final"])
    ap.add_argument("episode")
    ap.add_argument("--tts", default=None)
    ap.add_argument("--heard", default=None, help="WhisperX words json for the words stage")
    a = ap.parse_args()
    ep = Path(a.episode).resolve()
    if a.stage == "audio": stage_audio(ep, a.tts)
    elif a.stage == "words": stage_words(ep, Path(a.heard))
    else: stage_final(ep)


if __name__ == "__main__":
    main()
