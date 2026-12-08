"""Sound effects: license-safe library + automatic placement.

HQ order 20261207-1655-junk-order-02 (2026-12-07).

Library
  `python -m ff.sfx fetch` searches Openverse (CC0 first, CC BY allowed with credit; NC/ND never),
  downloads, trims, band-limits to 400 Hz-4 kHz, peak-normalises and writes
  assets/sfx/<kind>/<id>.wav + assets/sfx/library.json (title, creator, license, URLs).
  Openverse is blocked from the cloud thread container, so this runs on GitHub Actions (sfx-fetch.yml).
  If a kind has no downloaded sound, a synthesised one is used (no licence needed).

Events (what deserves a sound)
  automatic: every visual cut -> whoosh; first spoken number of a beat -> pop
  script tags in episode.yaml, per beat:
      sfx:
        - {kind: riser}                       # builds into the start of this beat (the "wow" fact)
        - {kind: pop, at: "Twenty-seven"}     # on a word
        - {kind: appear, at: 1.2}             # seconds into the beat (motion start)
      surprise: true                          # shorthand for a riser into this beat

Placement rules
  click / pop        start on the event frame
  whoosh             loudest point 100-250 ms before the cut (we use 170 ms)
  appear (entrance)  starts 250 ms after the motion starts
  riser              ends 80 ms before the impact
  impact             starts on the event frame
  one event -> one sound (events closer than 150 ms collapse, higher priority wins)
  all SFX band-limited 400 Hz-4 kHz and ducked under the narration (sidechain in produce.py)
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import requests
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
LIB_DIR = ROOT / "assets" / "sfx"
LIB_JSON = LIB_DIR / "library.json"
SR = 48000
FPS = 30

KINDS = {   # search terms, max length (s), mix gain (linear), priority (higher wins a collision)
    "whoosh": {"q": ["whoosh", "swoosh", "swish transition"], "max": 1.2, "gain": 0.45, "prio": 2},
    "pop": {"q": ["pop", "bubble pop", "cork pop"], "max": 0.5, "gain": 0.75, "prio": 3},
    "click": {"q": ["click", "ui click", "tick"], "max": 0.3, "gain": 0.55, "prio": 1},
    "appear": {"q": ["chime short", "sparkle", "ding"], "max": 1.0, "gain": 0.6, "prio": 2},
    "riser": {"q": ["riser", "rising tension", "build up sweep"], "max": 3.0, "gain": 0.35, "prio": 4},
    "impact": {"q": ["impact hit", "thud", "boom short"], "max": 1.0, "gain": 0.45, "prio": 5},
}
WHOOSH_LEAD = 0.170     # peak this long before the cut (rule: 100-250 ms)
APPEAR_DELAY = 0.250
RISER_GAP = 0.080
MERGE = 0.150

OK_LICENSES = {"cc0": None, "pdm": None, "by": "CC BY"}   # NC / ND / SA never requested
UA = {"User-Agent": "typemates-pipeline/1.0 (sfx fetch; open-source tooling)"}


# ------------------------------------------------------------------ library
def _ffmpeg_prep(src: Path, dst: Path, max_s: float):
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-t", f"{max_s}", "-ac", "1", "-ar", str(SR),
                    "-af", "silenceremove=start_periods=1:start_threshold=-45dB,highpass=f=400,lowpass=f=4000,"
                           f"afade=t=out:st={max(0.05, max_s - 0.08)}:d=0.08", str(dst)], check=True)
    y, _ = sf.read(dst)
    pk = float(np.max(np.abs(y))) if len(y) else 0
    if pk > 0:
        sf.write(dst, (y / pk * 0.89).astype(np.float32), SR)
    return len(y) / SR


def fetch(per_kind=3):
    """Search Openverse and build the local library (run on Actions)."""
    lib = load_library()
    seen = {e["openverse_id"] for e in lib}
    for kind, cfg in KINDS.items():
        have = sum(1 for e in lib if e["kind"] == kind)
        for q in cfg["q"]:
            if have >= per_kind:
                break
            r = requests.get("https://api.openverse.org/v1/audio/", headers=UA, timeout=30, params={
                "q": q, "license": "cc0,pdm,by", "page_size": 20, "duration": "short", "mature": "false"})
            r.raise_for_status()
            for it in r.json().get("results", []):
                lic = (it.get("license") or "").lower()
                if lic not in OK_LICENSES or it["id"] in seen:
                    continue
                url = it.get("url")
                if not url or (it.get("duration") or 99999) > cfg["max"] * 4000:
                    continue
                try:
                    with tempfile.TemporaryDirectory() as td:
                        raw = Path(td) / "raw"
                        raw.write_bytes(requests.get(url, headers=UA, timeout=60).content)
                        dst = LIB_DIR / kind / f"{it['id']}.wav"
                        dur = _ffmpeg_prep(raw, dst, cfg["max"])
                except Exception as e:  # noqa: BLE001
                    print("skip", it.get("title"), e)
                    continue
                if dur < 0.08:
                    (LIB_DIR / kind / f"{it['id']}.wav").unlink(missing_ok=True)
                    continue
                lib.append({"kind": kind, "file": f"{kind}/{it['id']}.wav", "openverse_id": it["id"],
                            "title": it.get("title"), "creator": it.get("creator"), "license": lic,
                            "license_version": it.get("license_version"), "license_url": it.get("license_url"),
                            "source_url": it.get("foreign_landing_url"), "provider": it.get("source"),
                            "attribution": it.get("attribution"), "duration": round(dur, 3)})
                seen.add(it["id"]); have += 1
                print(f"+ {kind:7s} {lic:4s} {it.get('title')!r} by {it.get('creator')}")
                if have >= per_kind:
                    break
    LIB_DIR.mkdir(parents=True, exist_ok=True)
    LIB_JSON.write_text(json.dumps(lib, indent=1, ensure_ascii=False), encoding="utf-8")
    print("library:", {k: sum(1 for e in lib if e["kind"] == k) for k in KINDS})


def load_library():
    return json.loads(LIB_JSON.read_text(encoding="utf-8")) if LIB_JSON.exists() else []


def synth(kind) -> np.ndarray:
    """Fallback sounds made in code (no licence)."""
    rng = np.random.default_rng(7)
    def t(d): return np.arange(int(d * SR)) / SR
    if kind == "whoosh":
        d = 0.5; x = rng.standard_normal(len(t(d)))
        env = np.sin(np.pi * np.clip(t(d) / d, 0, 1)) ** 2
        y = np.convolve(x, np.ones(40) / 40, "same") * env
    elif kind in ("pop", "click"):
        d = 0.08 if kind == "click" else 0.12; tt = t(d)
        f = 1800 if kind == "click" else np.linspace(900, 500, len(tt))
        y = np.sin(2 * np.pi * f * tt) * np.exp(-tt * (60 if kind == "click" else 35))
    elif kind == "appear":
        tt = t(0.6); y = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * 6) for f in (1320, 1760, 2640)) / 3
    elif kind == "riser":
        tt = t(1.8); f = np.linspace(400, 2400, len(tt))
        y = (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.6 + rng.standard_normal(len(tt)) * 0.25) * (tt / tt[-1]) ** 2
    else:  # impact
        tt = t(0.5); y = (np.sin(2 * np.pi * 450 * tt) + rng.standard_normal(len(tt)) * 0.3) * np.exp(-tt * 9)
    y = band(y)
    return (y / (np.max(np.abs(y)) + 1e-9) * 0.89).astype(np.float32)


def band(y):
    """400 Hz - 4 kHz via FFT mask (the synthetic sounds; library files are filtered by ffmpeg)."""
    Y = np.fft.rfft(y); f = np.fft.rfftfreq(len(y), 1 / SR)
    Y[(f < 400) | (f > 4000)] = 0
    return np.fft.irfft(Y, len(y))


def pick(kind, salt: int, lib):
    cands = [e for e in lib if e["kind"] == kind and (LIB_DIR / e["file"]).exists()]
    if not cands:
        return synth(kind), {"kind": kind, "title": f"synthesised {kind}", "license": "own", "creator": "Typemates"}
    e = cands[salt % len(cands)]          # rotate through the library so episodes don't all sound the same
    y, sr = sf.read(LIB_DIR / e["file"], dtype="float32")
    if y.ndim > 1:
        y = y.mean(axis=1)
    return y, e


# ------------------------------------------------------------------ events
NUM = re.compile(r"\b(\d[\d,.]*|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
                 r"sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|"
                 r"thousand|million|billion)\b", re.I)


def _word_time(words, b_start, b_end, text):
    toks = [re.sub(r"[^a-z0-9]", "", x.lower()) for x in text.split()]
    ws = [w for w in words if b_start - 0.05 <= w["s"] < b_end]
    for i in range(len(ws)):
        if all(i + k < len(ws) and re.sub(r"[^a-z0-9]", "", ws[i + k]["w"].lower()) == toks[k] for k in range(len(toks))):
            return ws[i]["s"]
    return None


def plan(spec, beats, starts, cuts, words, total):
    """Return a list of {t, kind, why} event times (before placement offsets)."""
    ev = [{"t": c, "kind": "whoosh", "why": "cut"} for c in cuts]
    ends = {b["id"]: starts[b["id"]] + b["dur"] for b in beats}
    for b in spec["beats"]:
        bid = b["id"]; s0, s1 = starts[bid], ends[bid]
        # first spoken number of the beat -> pop (number reveal)
        if words:
            for w in words:
                if s0 <= w["s"] < s1 and NUM.fullmatch(re.sub(r"[^\w]", "", w["w"])):
                    ev.append({"t": w["s"], "kind": "pop", "why": f"number '{w['w']}'"}); break
        if b.get("surprise"):
            ev.append({"t": s0, "kind": "riser", "why": "surprising fact"})
        for tag in b.get("sfx", []) or []:
            at = tag.get("at", "start")
            if isinstance(at, (int, float)):
                t = s0 + float(at)
            elif at == "start":
                t = s0
            elif at == "end":
                t = s1
            else:
                t = _word_time(words or [], s0, s1, str(at))
                if t is None:
                    print(f"sfx: word {at!r} not found in beat {bid}, using beat start"); t = s0
            ev.append({"t": t, "kind": tag["kind"], "why": f"tag in {bid}"})
    # one event, one sound: collapse near-simultaneous events, keep the higher priority
    ev.sort(key=lambda e: e["t"])
    out = []
    for e in ev:
        if out and abs(e["t"] - out[-1]["t"]) < MERGE:
            def rank(x): return (x["why"].startswith("tag"), KINDS[x["kind"]]["prio"])   # script tags beat automatic events
            if rank(e) > rank(out[-1]):
                out[-1] = e
            continue
        out.append(e)
    return [e for e in out if 0 <= e["t"] <= total]


def place(events, total, salt=0):
    """Mix the events into one mono SFX bus. Returns (bus, cue list, credits)."""
    lib = load_library()
    bus = np.zeros(int((total + 3) * SR), np.float32)
    cues, credits = [], {}
    for i, e in enumerate(events):
        y, meta = pick(e["kind"], salt + i, lib)
        k = e["kind"]
        if k in ("click", "pop", "impact"):
            start = round(e["t"] * FPS) / FPS                       # on the frame
        elif k == "whoosh":
            env = np.convolve(np.abs(y), np.ones(480) / 480, "same")
            peak = int(np.argmax(env)) / SR
            start = e["t"] - WHOOSH_LEAD - peak                     # loudest point 170 ms before the cut
        elif k == "appear":
            start = e["t"] + APPEAR_DELAY
        elif k == "riser":
            start = e["t"] - RISER_GAP - len(y) / SR                # ends 80 ms before the impact
        else:
            start = e["t"]
        if start < 0:
            y = y[int(-start * SR):]; start = 0.0
        a = int(start * SR); bseg = min(len(y), len(bus) - a)
        if bseg <= 0:
            continue
        bus[a:a + bseg] += y[:bseg] * KINDS[k]["gain"]
        cues.append({"kind": k, "start": round(start, 3), "event": round(e["t"], 3), "why": e["why"], "sound": meta.get("title")})
        key = meta.get("file") or meta["title"]
        credits[key] = {x: meta.get(x) for x in ("title", "creator", "license", "license_version", "license_url", "source_url", "kind")}
    pk = float(np.max(np.abs(bus))) or 1
    if pk > 0.95:
        bus *= 0.95 / pk
    return bus[: int((total + 0.5) * SR)], cues, list(credits.values())


def credit_lines(credits):
    """Description text. CC BY needs credit; CC0 / own are listed for transparency."""
    out = []
    for c in credits:
        lic = (c.get("license") or "").lower()
        if lic == "by":
            out.append(f"- \"{c['title']}\" by {c['creator']}, CC BY {c.get('license_version') or ''} ({c['source_url']})".replace("  ", " "))
        elif lic in ("cc0", "pdm"):
            out.append(f"- \"{c['title']}\" by {c['creator']}, {lic.upper()} ({c['source_url']})")
    return out


def build(spec, beats, starts, cuts, words, total, out_dir: Path, salt=0):
    events = plan(spec, beats, starts, cuts, words, total)
    bus, cues, credits = place(events, total, salt)
    wav = out_dir / "sfx_bus.wav"
    sf.write(wav, bus, SR)
    (out_dir / "sfx_cues.json").write_text(json.dumps(cues, indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / "sfx_credits.json").write_text(json.dumps(credits, indent=1, ensure_ascii=False), encoding="utf-8")
    return wav, cues, credits


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch"])
    ap.add_argument("--per-kind", type=int, default=3)
    a = ap.parse_args()
    fetch(a.per_kind)
