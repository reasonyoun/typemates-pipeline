"""WhisperX large-v3 word timing: python -m tm.whisperx_words <narration.wav> <out words.json>"""
import json, sys
import whisperx
wav, out = sys.argv[1], sys.argv[2]
dev = "cpu"
audio = whisperx.load_audio(wav)
m = whisperx.load_model("large-v3", dev, compute_type="int8", language="en")
res = m.transcribe(audio, batch_size=4, language="en")
a, meta = whisperx.load_align_model(language_code="en", device=dev)
res = whisperx.align(res["segments"], a, meta, audio, dev, return_char_alignments=False)
words = [{"w": w["word"], "s": float(w["start"]), "e": float(w["end"])} for s in res["segments"] for w in s["words"] if "start" in w]
json.dump(words, open(out, "w"))
print("WORDS", len(words))
