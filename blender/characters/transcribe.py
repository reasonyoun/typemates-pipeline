import sys, json, subprocess
import numpy as np
from faster_whisper import WhisperModel
wav, out = sys.argv[1], sys.argv[2]
raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", wav, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"])
audio = np.frombuffer(raw, dtype=np.float32)
m = WhisperModel("large-v3", device="cpu", compute_type="int8")
segs, _ = m.transcribe(audio, word_timestamps=True, language="en", beam_size=5, vad_filter=False)
words = [{"w": w.word.strip(), "s": float(w.start), "e": float(w.end)} for s in segs for w in s.words]
json.dump(words, open(out, "w"))
print("WORDS", len(words))
