"""Chatterbox emotional TTS (free, CPU). python -m tm.chatterbox_tts <episode_dir> <out_dir>
Voice = zero-shot clone of assets/voices/ref_<name>.wav; emotion via exaggeration/cfg per sentence (or beat `emo:`)."""
import re, sys, yaml
from pathlib import Path
import torchaudio as ta
from chatterbox.tts import ChatterboxTTS

ep, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
spec = yaml.safe_load((ep / "episode.yaml").read_text(encoding="utf-8"))
m = ChatterboxTTS.from_pretrained(device="cpu")

def emo(s, b):
    e = b.get("emo") or {}
    if s.endswith("!"): ex, cf = 0.85, 0.3
    elif s.endswith("?"): ex, cf = 0.7, 0.4
    elif s.endswith("..."): ex, cf = 0.6, 0.5
    else: ex, cf = 0.55, 0.5
    return e.get("exag", ex), e.get("cfg", cf)

for b in spec["beats"]:
    who = b["voice"][0] if isinstance(b["voice"], list) else b["voice"]
    ref = f"assets/voices/ref_{who}.wav"
    for i, s in enumerate([x for x in re.split(r"(?<=[.!?…])\s+", b["say"].strip()) if x]):
        ex, cf = emo(s, b)
        w = m.generate(s, audio_prompt_path=ref, exaggeration=ex, cfg_weight=cf)
        ta.save(str(out / f"{b['id']}.s{i}.wav"), w, m.sr)
        print(b["id"], i, s, ex, cf, flush=True)
