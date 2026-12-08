"""Swappable narration.

Every provider takes plain text and writes a mono 24 kHz WAV. Change the
narrator by editing config/channel.yaml -> tts.provider; nothing else changes.

  kokoro       free, local, natural placeholder voice (fallback)
  piper        free, local, lighter fallback
  espeak       robotic, offline; only for testing the pipeline
"""
from __future__ import annotations

import base64
import os
import subprocess
import tempfile
from pathlib import Path

import requests

CACHE = Path(os.environ.get("TM_CACHE", Path.home() / ".cache" / "typemates"))


def _to_wav24k(src: Path, dst: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ac", "1", "-ar", "24000", str(dst)], check=True)


def _piper(text: str, out: Path, cfg: dict) -> None:
    voice = cfg["voice"]
    vdir = CACHE / "piper"
    vdir.mkdir(parents=True, exist_ok=True)
    model = vdir / f"{voice}.onnx"
    if not model.exists():
        lang, name, q = voice.split("-")
        base = f"https://huggingface.co/rhasspy/piper-voices/resolve/main/{lang.split('_')[0]}/{lang}/{name}/{q}/{voice}"
        for ext in (".onnx", ".onnx.json"):
            r = requests.get(base + ext, timeout=120)
            r.raise_for_status()
            (vdir / f"{voice}{ext}").write_bytes(r.content)
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "raw.wav"
        subprocess.run(["python", "-m", "piper", "-m", str(model), "-f", str(raw),
                        "--length-scale", str(cfg.get("length_scale", 1.0))],
                       input=text.encode(), check=True)
        _to_wav24k(raw, out)


KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
_kokoro = None


def _kokoro_tts(text: str, out: Path, cfg: dict) -> None:
    global _kokoro
    import soundfile as sf
    from kokoro_onnx import Kokoro
    kdir = CACHE / "kokoro"
    kdir.mkdir(parents=True, exist_ok=True)
    for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        if not (kdir / name).exists():
            with requests.get(KOKORO_URL + name, stream=True, timeout=600) as r:
                r.raise_for_status()
                with open(kdir / name, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
    if _kokoro is None:
        _kokoro = Kokoro(str(kdir / "kokoro-v1.0.onnx"), str(kdir / "voices-v1.0.bin"))
    samples, sr = _kokoro.create(text, voice=cfg.get("voice", "am_michael"), speed=cfg.get("speed", 1.05), lang="en-us")
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "raw.wav"
        sf.write(raw, samples, sr)
        _to_wav24k(raw, out)






def _espeak(text: str, out: Path, cfg: dict) -> None:
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "raw.wav"
        subprocess.run(["espeak-ng", "-v", "en-us", "-s", "165", "-w", str(raw), text], check=True)
        _to_wav24k(raw, out)


PROVIDERS = { "kokoro": _kokoro_tts, "piper": _piper, "espeak": _espeak}


def synth(text: str, out: Path, tts_cfg: dict, provider: str | None = None) -> None:
    p = provider or os.environ.get("TM_TTS") or tts_cfg["provider"]
    PROVIDERS[p](text, out, tts_cfg.get(p, {}))


def duration(wav: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())
