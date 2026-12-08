"""Narration only (no video): synthesise each beat of an episode, optionally one shard of the beats.

    python -m ff.narrate episodes/l001-phantom-traffic --shard 0/4 [--tts chatterbox]

Writes <episode>/out/audio/<beat>.wav (24 kHz mono, -14 LUFS). Beats with `voice: <name>` get a slightly
higher pitch (same cloned voice, light change). Existing files are kept so a re-run resumes.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import yaml

from . import tts

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config" / "channel.yaml").read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--tts", default=None)
    a = ap.parse_args()
    i, n = map(int, a.shard.split("/"))
    ep = Path(a.episode).resolve()
    spec = yaml.safe_load((ep / "episode.yaml").read_text(encoding="utf-8"))
    audio = ep / "out" / "audio"
    audio.mkdir(parents=True, exist_ok=True)
    for k, b in enumerate(spec["beats"]):
        if k % n != i:
            continue
        wav = audio / f"{b['id']}.wav"
        if wav.exists():
            continue
        print(f"[{k}] {b['id']}: {b['say'][:60]}", flush=True)
        raw = audio / f"{b['id']}.raw.wav"
        tcfg = CFG["tts"]
        cv = tcfg.get("kokoro", {}).get("cast_voices", {}).get(b.get("voice"))
        if cv:  # per-character voice (kokoro)
            tcfg = {**tcfg, "kokoro": {**tcfg["kokoro"], "voice": cv}}
        tts.synth(b["say"].strip(), raw, tcfg, a.tts)
        shift = {}.get(b.get("voice"))
        if shift:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                            f"asetrate=24000*{shift},aresample=24000,atempo={1 / shift:.4f}", str(wav)], check=True)
            raw.unlink()
        else:
            raw.replace(wav)
        print(f"    {tts.duration(wav):.2f}s", flush=True)


if __name__ == "__main__":
    main()
