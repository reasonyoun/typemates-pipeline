"""Word-level timing -> burned-in captions (ASS) + SRT for YouTube's caption track.

Primary: faster-whisper word timestamps on the final narration.
Fallback (no model download possible): spread each beat's known words across
that beat's measured audio duration, weighted by word length.
"""
from __future__ import annotations

import re
from pathlib import Path


def whisper_words(wav: Path, model_name: str) -> list[dict]:
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segs, _ = model.transcribe(str(wav), word_timestamps=True, language="en", vad_filter=False)
    return [{"w": w.word.strip(), "s": w.start, "e": w.end} for s in segs for w in s.words]


def proportional_words(beats: list[dict]) -> list[dict]:
    out, t = [], 0.0
    for b in beats:
        ws = b["say"].split()
        weights = [len(w) + 2 for w in ws]
        total = sum(weights)
        speech = b["dur"] - b.get("pad", 0)
        cur = t
        for w, wt in zip(ws, weights):
            d = speech * wt / total
            out.append({"w": w, "s": cur, "e": cur + d})
            cur += d
        t += b["dur"]
    return out


def group(words: list[dict], max_words: int) -> list[dict]:
    lines, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or re.search(r"[.?!,;:]$", w["w"]):
            lines.append(cur)
            cur = []
    if cur:
        lines.append(cur)
    return [{"text": " ".join(x["w"] for x in l), "s": l[0]["s"], "e": l[-1]["e"], "words": l} for l in lines]


def _ts_ass(t: float) -> str:
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _ts_srt(t: float) -> str:
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"


def write_ass(lines: list[dict], path: Path, w: int, h: int) -> None:
    vertical = h > w
    size = 76 if vertical else 58
    margin_v = int(h * (0.22 if vertical else 0.06))  # Shorts: above the UI overlay zone
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Inter Black,{size},&H00FFFFFF,&H0000E6FF,&H2A2A1A10,&H00000000,-1,0,0,0,100,100,1,0,3,{int(size*0.28)},0,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    hi = "{\\c&H0020B0FF&}"   # amber, slightly larger = the word being spoken
    lo = "{\\c&H00FFFFFF&}"
    for i, l in enumerate(lines):
        end = lines[i + 1]["s"] if i + 1 < len(lines) and lines[i + 1]["s"] - l["e"] < 0.35 else l["e"] + 0.15
        ws = [w["w"].replace("{", "(").replace("}", ")").upper() for w in l["words"]]
        for j, w in enumerate(l["words"]):
            s0 = l["s"] if j == 0 else w["s"]
            e0 = l["words"][j + 1]["s"] if j + 1 < len(l["words"]) else end
            txt = " ".join((hi + x + lo) if k == j else x for k, x in enumerate(ws))
            pop = "{\\fscx90\\fscy90\\t(0,80,\\fscx100\\fscy100)}" if j == 0 else ""
            ev.append(f"Dialogue: 0,{_ts_ass(s0)},{_ts_ass(e0)},Cap,,0,0,0,,{pop}{txt}")
    path.write_text(head + "\n".join(ev) + "\n", encoding="utf-8")


def write_srt(lines: list[dict], path: Path) -> None:
    out = []
    for i, l in enumerate(lines, 1):
        out += [str(i), f"{_ts_srt(l['s'])} --> {_ts_srt(l['e'])}", l["text"], ""]
    path.write_text("\n".join(out), encoding="utf-8")


def whisper_words_np(wav, model_name: str, offset: float = 0.0) -> list[dict]:
    """Whisper word timing on a decoded array (no av.open, so it works with any PyAV version)."""
    import subprocess
    import numpy as np
    from faster_whisper import WhisperModel
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"])
    audio = np.frombuffer(raw, dtype=np.float32)
    model = _model(model_name)
    segs, _ = model.transcribe(audio, word_timestamps=True, language="en", vad_filter=False, beam_size=5)
    return [{"w": w.word.strip(), "s": w.start + offset, "e": w.end + offset} for s in segs for w in s.words]


_M = {}


def _model(name):
    from faster_whisper import WhisperModel
    if name not in _M:
        _M[name] = WhisperModel(name, device="cpu", compute_type="int8")
    return _M[name]


def align_script(script: str, heard: list[dict], t0: float, t1: float) -> list[dict]:
    """Give every word of the true script a time from the Whisper words (matched by text), interpolating gaps."""
    import difflib
    import re
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    sw = script.split()
    a = [norm(w) for w in sw]
    b = [norm(h["w"]) for h in heard]
    st = [None] * len(sw); en = [None] * len(sw)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            st[blk.a + k] = heard[blk.b + k]["s"]; en[blk.a + k] = heard[blk.b + k]["e"]
    # interpolate unmatched runs between known neighbours
    i = 0
    while i < len(sw):
        if st[i] is None:
            j = i
            while j < len(sw) and st[j] is None:
                j += 1
            left = en[i - 1] if i > 0 else t0
            right = st[j] if j < len(sw) else t1
            n = j - i
            for k in range(n):
                st[i + k] = left + (right - left) * k / n
                en[i + k] = left + (right - left) * (k + 1) / n
            i = j
        else:
            i += 1
    return [{"w": w, "s": float(s), "e": float(max(e, s + 0.05))} for w, s, e in zip(sw, st, en)]


def group_balanced(words: list[dict], max_words: int = 5) -> list[dict]:
    """Phrase captions: split at punctuation first, then split long phrases into even parts (no orphan words)."""
    phrases, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.?!,;:]$", w["w"]):
            phrases.append(cur); cur = []
    if cur:
        phrases.append(cur)
    # merge a lone short word into the next phrase when it does not end a sentence
    merged = []
    for p in phrases:
        if merged and len(merged[-1]) == 1 and not re.search(r"[.?!]$", merged[-1][-1]["w"]):
            merged[-1] += p
        else:
            merged.append(p)
    out = []
    for p in merged:
        n = -(-len(p) // max_words)
        size = -(-len(p) // n)
        out += [p[i:i + size] for i in range(0, len(p), size)]
    return [{"text": " ".join(x["w"] for x in l), "s": l[0]["s"], "e": l[-1]["e"], "words": l} for l in out]
