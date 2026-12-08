"""Swappable narration.

Every provider takes plain text and writes a mono 24 kHz WAV. Change the
narrator by editing config/channel.yaml -> tts.provider; nothing else changes.

  chatterbox   DEFAULT. User's own cloned voice (Chatterbox TTS, MIT, free). Needs the
               reference clip voice/ref_final.wav (see config tts.chatterbox). GPU recommended
               (Colab T4); CPU works but is slow. Perth watermark is added by the model.
  kokoro       free, local, natural placeholder voice (fallback)
  piper        free, local, lighter fallback
  google_chirp Google Cloud TTS Chirp 3 HD (GOOGLE_TTS_API_KEY)
  elevenlabs   user's cloned voice (ELEVENLABS_API_KEY + tts.elevenlabs.voice_id)
  espeak       robotic, offline; only for testing the pipeline
"""
from __future__ import annotations

import base64
import os
import subprocess
import tempfile
from pathlib import Path

import requests

CACHE = Path(os.environ.get("FF_CACHE", Path.home() / ".cache" / "typemates"))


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


_chatterbox = None


def _chatterbox_tts(text: str, out: Path, cfg: dict) -> None:
    """User's cloned voice (orig10, fixed 2026-12-07). No denoise; loudness -> -14 LUFS only."""
    global _chatterbox
    import re
    import torch
    import torchaudio as ta
    from chatterbox.tts import ChatterboxTTS
    ref = Path(os.environ.get("FF_VOICE_REF", cfg.get("ref_wav", "voice/ref_final.wav")))
    if not ref.exists():
        raise FileNotFoundError(f"cloned-voice reference clip missing: {ref}")
    device = cfg.get("device") or ("cuda" if torch.cuda.is_available() else "cpu")
    if _chatterbox is None:
        _chatterbox = ChatterboxTTS.from_pretrained(device=device)
    # generate sentence by sentence (long inputs drift), same seed for every chunk
    chunks = [c.strip() for c in re.split(r"(?<=[.!?])\s+", text.strip()) if c.strip()]
    gap = torch.zeros(1, int(_chatterbox.sr * cfg.get("gap_seconds", 0.12)))
    parts = []
    for c in chunks:
        torch.manual_seed(int(cfg.get("seed", 42)))
        parts += [_chatterbox.generate(c, audio_prompt_path=str(ref),
                                       exaggeration=float(cfg.get("exaggeration", 0.5)),
                                       cfg_weight=float(cfg.get("cfg_weight", 0.5))).cpu(), gap]
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "raw.wav"
        ta.save(str(raw), torch.cat(parts[:-1], dim=1), _chatterbox.sr)
        lufs = cfg.get("loudness_lufs", -14)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
                        "-af", f"loudnorm=I={lufs}:TP=-1.5:LRA=11", "-ac", "1", "-ar", "24000", str(out)], check=True)


def _google(text: str, out: Path, cfg: dict) -> None:
    key = os.environ["GOOGLE_TTS_API_KEY"]
    voice = cfg["voice"]
    r = requests.post(f"https://texttospeech.googleapis.com/v1/text:synthesize?key={key}", json={
        "input": {"text": text},
        "voice": {"languageCode": "-".join(voice.split("-")[:2]), "name": voice},
        "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 24000},
    }, timeout=120)
    r.raise_for_status()
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "raw.wav"
        raw.write_bytes(base64.b64decode(r.json()["audioContent"]))
        _to_wav24k(raw, out)


def _elevenlabs(text: str, out: Path, cfg: dict) -> None:
    if not cfg.get("voice_id"):
        raise RuntimeError("tts.elevenlabs.voice_id is empty — cloned voice not configured yet")
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{cfg['voice_id']}",
                      headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "accept": "audio/mpeg"},
                      json={"text": text, "model_id": cfg.get("model_id", "eleven_multilingual_v2")}, timeout=180)
    r.raise_for_status()
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "raw.mp3"
        raw.write_bytes(r.content)
        _to_wav24k(raw, out)


def _espeak(text: str, out: Path, cfg: dict) -> None:
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "raw.wav"
        subprocess.run(["espeak-ng", "-v", "en-us", "-s", "165", "-w", str(raw), text], check=True)
        _to_wav24k(raw, out)


PROVIDERS = {"chatterbox": _chatterbox_tts, "kokoro": _kokoro_tts, "piper": _piper, "google_chirp": _google, "elevenlabs": _elevenlabs, "espeak": _espeak}


def synth(text: str, out: Path, tts_cfg: dict, provider: str | None = None) -> None:
    p = provider or os.environ.get("FF_TTS") or tts_cfg["provider"]
    PROVIDERS[p](text, out, tts_cfg.get(p, {}))


def duration(wav: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())
