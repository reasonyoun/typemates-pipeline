"""Build one episode end to end.

    python -m ff.produce episodes/s001-paper-fold [--tts espeak] [--draft]

Steps
  1. read episode.yaml (beats: id, say, pad)
  2. TTS each beat -> audio/<beat>.wav, measure durations -> timing.json
  3. Manim renders scene.py using timing.json (picture locked to voice)
  4. concat narration, word timing (Whisper, fallback proportional) -> captions .ass/.srt
  5. ffmpeg: video + narration (+ optional BGM ducked) + burned captions -> out/<id>.mp4
  6. writes description.txt (title, sources) for upload review
Nothing is uploaded. Output stays in the episode's out/ folder / CI artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import yaml

from . import captions, policy, sfx, tts

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config" / "channel.yaml").read_text(encoding="utf-8"))


def run(cmd, **kw):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(cmd, check=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--tts", default=None, help="override provider (e.g. espeak for a quick local test)")
    ap.add_argument("--draft", action="store_true", help="low-res fast render")
    ap.add_argument("--no-whisper", action="store_true")
    ap.add_argument("--no-sfx", action="store_true", help="narration only (before/after comparisons)")
    ap.add_argument("--skip-policy", action="store_true", help="never use for anything that will be uploaded")
    args = ap.parse_args()

    ep = Path(args.episode).resolve()
    spec = yaml.safe_load((ep / "episode.yaml").read_text(encoding="utf-8"))
    if not args.skip_policy:
        errs = policy.check(ep)
        if errs:
            raise SystemExit("policy gate failed:\n  - " + "\n  - ".join(errs))
    fmt = CFG["formats"][spec["format"]]
    W, H, FPS = fmt["width"], fmt["height"], fmt["fps"]
    if args.draft:
        W, H, FPS = W // 2, H // 2, 15
    out = ep / "out"
    audio = out / "audio"
    audio.mkdir(parents=True, exist_ok=True)

    # 1-2. narration per beat
    beats = []
    for b in spec["beats"]:
        wav = audio / f"{b['id']}.wav"
        tts.synth(b["say"].strip(), wav, CFG["tts"], args.tts)
        pad = float(b.get("pad", 0.25))
        if pad:
            padded = audio / f"{b['id']}.pad.wav"
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", f"apad=pad_dur={pad}", padded])
            padded.replace(wav)
        beats.append({"id": b["id"], "say": b["say"].strip(), "dur": tts.duration(wav), "pad": pad})
    total = sum(b["dur"] for b in beats)
    print(f"narration {total:.1f}s")
    if total > fmt["max_seconds"]:
        raise SystemExit(f"too long for {spec['format']}: {total:.1f}s > {fmt['max_seconds']}s — tighten the script")
    timing = out / "timing.json"
    timing.write_text(json.dumps({"beats": beats}, indent=1), encoding="utf-8")

    lst = out / "concat.txt"
    lst.write_text("".join(f"file '{(audio / (b['id'] + '.wav')).as_posix()}'\n" for b in beats), encoding="utf-8")
    narration = out / "narration.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", narration])

    # 3a. Blender hero shots for beats that ask for one (beat.blender: script name in blender/)
    starts, t = {}, 0.0
    for b in beats:
        starts[b["id"]] = t
        t += b["dur"]
    hero_clips = []
    durs = {x["id"]: x["dur"] for x in beats}
    runs, prev = [], None   # consecutive beats with the same blender script share one continuous shot
    for b in spec["beats"]:
        scr = b.get("blender")
        if scr and prev == scr:
            runs[-1][1].append(b["id"])
        elif scr:
            runs.append((scr, [b["id"]]))
        prev = scr
    for scr, ids in runs:
        n = max(2, round(sum(durs[i] for i in ids) * FPS / 2))   # rendered at half the frame rate (paper stop-motion look), doubled on encode
        frames = out / f"blender_{ids[0]}"
        bs = CFG.get("blender", {}).get("render_scale", 1.0)  # render smaller, upscale: ~2x faster on CPU
        bw, bh = int(W * bs) // 2 * 2, int(H * bs) // 2 * 2
        clip = out / f"blender_{ids[0]}.mp4"
        name, *bargs = scr.split()
        spath = ep / "blender" / name if (ep / "blender" / name).exists() else ROOT / "blender" / name
        tpl = spath.suffix == ".json"   # paper shot spec -> shared stage template (blender/templates)
        kit = (ROOT / "blender" / "ff3d.py").read_bytes() if (tpl or b"ff3d" in spath.read_bytes()) else b""
        if tpl:
            T = ROOT / "blender" / "templates"
            props = json.loads(spath.read_text()).get("props")
            kit += b"".join(f.read_bytes() for f in (T / "shot.py", T / "paper_stage.blend", ROOT / "blender" / "paper3d.py", ROOT / "blender" / "anime_kid.py")
                            + ((spath.parent / props,) if props else ()))
        stamp = hashlib.sha1(spath.read_bytes() + kit + (f"{n}|{bw}x{bh}|{W}x{H}" + (f"|{scr}" if bargs else "")).encode()).hexdigest()
        stamp_f = out / f"blender_{ids[0]}.stamp"
        if clip.exists() and stamp_f.exists() and stamp_f.read_text() == stamp:
            print(f"blender {scr}: unchanged, reusing {clip.name}")
            hero_clips.append((starts[ids[0]], clip))
            continue
        shutil.rmtree(frames, ignore_errors=True)
        if tpl and json.loads(spath.read_text()).get("stills"):
            # stills mode: render a few keyframes only, then ffmpeg zoompan (paper scenes are nearly static; full render took 80 min/shot)
            sj = json.loads(spath.read_text())
            tdur = sum(durs[i] for i in ids)
            nfr = max(2, round(tdur * FPS / 2))
            if sj.get("fold_anim"):
                fl = [2] + [int(nfr * (0.08 + 0.72 * i / 7)) + 2 for i in range(1, 8)]
            else:
                fl = [1]
            frames.mkdir(parents=True, exist_ok=True)
            cmd = ["blender", "-b", "--python-exit-code", "1", ROOT / "blender" / "templates" / "paper_stage.blend", "-P",
                   ROOT / "blender" / "templates" / "shot.py", "--", frames, str(bw), str(bh), str(nfr), "BLENDER_EEVEE", spath]
            if shutil.which("xvfb-run") and not os.environ.get("DISPLAY"):
                cmd = ["xvfb-run", "-a"] + cmd
            run(cmd, stdout=subprocess.DEVNULL, env=dict(os.environ, FF_PREVIEW=",".join(map(str, fl))))
            seg = tdur / len(fl)
            mv = sj.get("move", {}).get("type", "static")
            zf = 0.07 if mv in ("push", "rise") else 0.0
            parts = []
            for k, f in enumerate(fl):
                png = frames / f"preview_{f:04d}.png"
                part = frames / f"part_{k}.mp4"
                nf = max(2, round(seg * FPS))
                z = f"zoompan=z='{'1+%.3f*on/%d' % (zf, nf) if mv in ('push', 'rise') else ('1.07-0.07*on/%d' % nf if mv == 'pull' else '1.0')}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={nf}:s={W}x{H}:fps={FPS}"
                run(["ffmpeg", "-y", "-loglevel", "error", "-i", png, "-vf", f"scale={W*2}:{H*2}:flags=lanczos,{z}",
                     "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", part])
                parts.append(part)
            (frames / "parts.txt").write_text("".join(f"file '{q.as_posix()}'\n" for q in parts))
            run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", frames / "parts.txt", "-c", "copy", clip])
            stamp_f.write_text(stamp)
            hero_clips.append((starts[ids[0]], clip))
            continue
        if tpl:
            cmd = ["blender", "-b", "--python-exit-code", "1", ROOT / "blender" / "templates" / "paper_stage.blend", "-P",
                   ROOT / "blender" / "templates" / "shot.py", "--", frames, str(bw), str(bh), str(n), "BLENDER_EEVEE", spath]
        else:
            cmd = ["blender", "-b", "--python-exit-code", "1", "-P", spath, "--", frames, str(bw), str(bh), str(n), "BLENDER_EEVEE", *bargs]
        if shutil.which("xvfb-run") and not os.environ.get("DISPLAY"):
            cmd = ["xvfb-run", "-a"] + cmd
        run(cmd, stdout=subprocess.DEVNULL)
        run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS // 2), "-i", frames / "f_%04d.png",
             "-vf", f"scale={W}:{H}:flags=lanczos,fps={FPS}", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", clip])
        stamp_f.write_text(stamp)
        hero_clips.append((starts[ids[0]], clip))

    # 3b. Moving background (slow drifting gradient + grain) under everything
    bg = out / "bg.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
         f"gradients=s={W}x{H}:r={FPS}:d={total + 0.5}:c0=0x0A0F1E:c1=0x131A36:nb_colors=2:speed=0.01:type=linear",
         "-vf", "noise=alls=6:allf=t,format=yuv420p", "-c:v", "libx264", "-crf", "20", bg])

    # 3c. Manim overlay, transparent, picture locked to the narration timing
    media = out / "manim"
    env = dict(os.environ, FF_TIMING=str(timing), PYTHONPATH=str(ROOT))
    run(["manim", "render", "--disable_caching", "-t", "-r", f"{W},{H}", "--fps", str(FPS), "--media_dir", media,
         "-o", "picture", ep / "scene.py", "Episode"], env=env)
    picture = next(media.rglob("picture.mov"))

    # 4. captions
    words = None
    if not args.no_whisper:
        try:
            words = captions.whisper_words(narration, CFG["captions"]["whisper_model"])
        except Exception as e:  # noqa: BLE001
            print("whisper unavailable, using proportional timing:", e)
    if not words:
        words = captions.proportional_words(beats)
    lines = captions.group(words, CFG["captions"]["max_words_per_line"])
    ass, srt = out / "captions.ass", out / f"{spec['id']}.srt"
    captions.write_ass(lines, ass, W, H)
    captions.write_srt(lines, srt)
    hf = os.environ.get("FF_HF_CAPTIONS") == "1"   # paper-label captions (HyperFrames) are burned in by the workflow
    if hf:
        (out / "lines.json").write_text(json.dumps(lines), encoding="utf-8")

    # 5. compose: bg -> hero clips -> manim overlay -> captions ; audio: narration + whooshes (+ BGM)
    final = out / (f"{spec['id']}.nocap.mp4" if hf else f"{spec['id']}.mp4")
    inputs = ["-i", bg]
    fc, last = [], "0:v"
    for k, (st, clip) in enumerate(hero_clips, start=1):
        inputs += ["-itsoffset", f"{st:.3f}", "-i", clip]
        fc.append(f"[{last}][{k}:v]overlay=eof_action=pass[h{k}]")
        last = f"h{k}"
    mi = len(hero_clips) + 1
    inputs += ["-i", picture, "-i", narration]
    fc.append(f"[{last}][{mi}:v]overlay=format=auto[ov]")
    fc.append("[ov]format=yuv420p[v]" if hf else f"[ov]ass={ass.as_posix()}:fontsdir=/usr/share/fonts,format=yuv420p[v]")
    # sound effects (ff/sfx.py): cuts, number reveals, script tags -> one SFX bus, ducked under the narration
    bl = {b["id"]: b.get("blender") for b in spec["beats"]}
    cuts = [starts[beats[i]["id"]] for i in range(1, len(beats))
            if not (bl[beats[i]["id"]] and bl[beats[i]["id"]] == bl[beats[i - 1]["id"]])]
    ni = mi + 1
    amain = f"{ni}:a"
    sfx_credits = []
    if not args.no_sfx:
        salt = int(hashlib.sha1(spec["id"].encode()).hexdigest(), 16) % 997
        bus, cues, sfx_credits = sfx.build(spec, beats, starts, cuts, words, total, out, salt)
        print(f"sfx: {len(cues)} cues", ", ".join(f"{c['kind']}@{c['event']}" for c in cues))
        inputs += ["-i", bus]
        si = ni + 1
        fc.append(f"[{ni}:a]aresample=48000,asplit=2[nar][key];"
                  f"[{si}:a]aresample=48000[fx];[fx][key]sidechaincompress=threshold=0.05:ratio=2.5:attack=5:release=250[fxd];"
                  f"[nar][fxd]amix=inputs=2:duration=first:normalize=0[mixa]")
        amain = "mixa"
    bgm = ep / "bgm.mp3"
    if bgm.exists():
        inputs += ["-i", bgm]
        bi = len([x for x in inputs if x == "-i"]) - 1
        fc.append(f"[{bi}:a]volume=0.12,aloop=loop=-1:size=2e9[m];[m][{amain}]sidechaincompress=threshold=0.03:ratio=8[d];"
                  f"[{amain}][d]amix=inputs=2:duration=first:normalize=0[am]")
        amain = "am"
    fc.append(f"[{amain}]loudnorm=I=-14:TP=-1.5[a]")
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(fc),
         "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", final])

    # 6. description for review
    src = "\n".join(f"- {s['title']}: {s['url']}" for s in spec.get("sources", []))
    fx = sfx.credit_lines(sfx_credits)
    fx_txt = ("\n\nSound effects (Openverse):\n" + "\n".join(fx)) if fx else ""
    (out / "description.txt").write_text(
        f"{spec['title']}\n\n{spec.get('description', '').strip()}\n\nSources:\n{src}{fx_txt}\n", encoding="utf-8")
    shutil.copy(ep / "episode.yaml", out / "episode.yaml")
    print("DONE", final, f"{tts.duration(final):.1f}s")


if __name__ == "__main__":
    main()
