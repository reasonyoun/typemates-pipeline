"""Automated 16-bit Pixel Cast Renderer + Full-Resolution Sitcom Typography for Typemates.

Usage:
    python -m tm.pixel_scene episodes/e001-bread-test          # builds out/picture.mp4 (with crisp captions)
    python -m tm.pixel_scene episodes/e001-bread-test --silent # builds silent picture without captions

Reads:
    - episodes/<id>/episode.yaml
    - episodes/<id>/out/timing.json
    - episodes/<id>/out/lines.json
    - episodes/<id>/out/narration.wav
    - assets/pixel_cast/ (6 standardized Nano Banana 16-bit pixel characters + Corner Cup background)
    - assets/fonts/{Fredoka-Bold.ttf, Outfit-ExtraBold.ttf}

Works completely standalone for ANY future episode by automatically parsing each beat's `voice:`, `say:`,
and `screen:` notes into camera angles (full-body wide, single bust close-up, two-shot, or 6-cast climax grid),
real-time RMS lip-sync (`closed` <-> `open`), natural deterministic eye-blinks (`blink`), pose transitions
(`idle`, `talk`, `prop`, `react`), stamp pop-ins (`T`, `TF`, `F`, `Q`, `WIN`, `DOT`), and full-res 1080x1920
craft-paper / speaker-badged captions.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSET_DIR = ROOT / "assets" / "pixel_cast"
FONT_DIR = ROOT / "assets" / "fonts"

W, H, FPS = 1080, 1920, 30
CAST_ORDER = ["junie", "theo", "mara", "kai", "noor", "rex"]
PHASE = {"junie": 0.0, "theo": 1.7, "mara": 3.1, "kai": 0.9, "noor": 2.4, "rex": 4.0}

SPEAKER_STYLE = {
    "junie":    {"badge": (236, 122, 36),  "hi": (255, 220, 102), "label": "JUNIE · ENFP"},
    "theo":     {"badge": (52, 126, 152),  "hi": (166, 232, 252), "label": "THEO · INTP"},
    "mara":     {"badge": (168, 44, 84),   "hi": (255, 182, 206), "label": "MARA · ESTJ"},
    "kai":      {"badge": (84, 138, 102),  "hi": (184, 240, 198), "label": "KAI · ISFP"},
    "noor":     {"badge": (122, 78, 134),  "hi": (228, 198, 255), "label": "NOOR · INFJ"},
    "rex":      {"badge": (44, 106, 214),  "hi": (164, 212, 255), "label": "REX · ESTP"},
    "everyone": {"badge": (220, 52, 52),   "hi": (255, 214, 92),  "label": "EVERYONE"},
}

BG_PAN_SLOT = {
    "theo": 0.10,
    "junie": 0.45,
    "kai": 0.52,
    "noor": 0.35,
    "mara": 0.72,
    "rex": 0.88,
}


def clamp(v: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, v))


def ease_out(x: float) -> float:
    x = clamp(x)
    return 1.0 - (1.0 - x) ** 3


def ease_back(x: float, s: float = 1.65) -> float:
    x = clamp(x)
    return 1.0 + (s + 1.0) * (x - 1.0) ** 3 + s * (x - 1.0) ** 2


def load_fonts():
    fredoka = str(FONT_DIR / "Fredoka-Bold.ttf")
    outfit = str(FONT_DIR / "Outfit-ExtraBold.ttf")
    return {
        "cap": ImageFont.truetype(fredoka, 56),
        "badge": ImageFont.truetype(outfit, 27),
        "top_pill": ImageFont.truetype(outfit, 34),
        "stamp_big": ImageFont.truetype(outfit, 98),
        "stamp_med": ImageFont.truetype(outfit, 68),
        "panel_tag": ImageFont.truetype(outfit, 26),
        "banner": ImageFont.truetype(outfit, 58),
    }


class AssetPack:
    def __init__(self):
        self.sprites: dict[str, dict[str, Image.Image]] = {}
        for ch in CAST_ORDER:
            cdir = ASSET_DIR / ch
            d = {}
            for slot in ("idle", "talk", "prop", "react"):
                d[f"body_{slot}"] = Image.open(cdir / f"body_{slot}.png").convert("RGBA")
            for slot in ("closed", "open", "blink", "shock"):
                d[f"bust_{slot}"] = Image.open(cdir / f"bust_{slot}.png").convert("RGBA")
            self.sprites[ch] = d

        # Prepare pan-ready cafe background (1320 x 1920)
        bg = Image.open(ASSET_DIR / "corner_cup_bg.png").convert("RGB")
        self.bg_wide = bg.resize((1320, 1920), Image.Resampling.NEAREST)
        self.fonts = load_fonts()


def compute_rms_envelope(wav_path: Path, fps: int = FPS) -> np.ndarray:
    y, sr = sf.read(wav_path, always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
    hop = max(1, int(sr / fps))
    n_frames = int(math.ceil(len(y) / hop)) + 2
    env = np.zeros(n_frames, dtype=np.float32)
    for i in range(n_frames):
        seg = y[i * hop : (i + 1) * hop]
        if len(seg):
            env[i] = float(np.sqrt(np.mean(seg * seg)))
    p95 = float(np.percentile(env[env > 1e-4], 92)) if np.any(env > 1e-4) else 0.1
    return np.clip(env / max(p95, 1e-3), 0.0, 1.0)


def infer_beat_plan(beat: dict, idx: int, all_beats: list[dict], spec: dict) -> dict:
    """Automatically infer camera framing, pose, stamp, and reaction partner from episode.yaml beat."""
    bid = beat["id"]
    who = beat.get("voice") or "junie"
    if isinstance(who, list):
        who = who[0]
    scr = (beat.get("screen") or "").lower()
    say = (beat.get("say") or "").strip()

    is_all = bid.startswith("all") or "wide shot all six" in scr or "everyone turns" in scr
    if is_all:
        return {"mode": "everyone", "who": "junie", "stamp": None}

    # Detect stamp from screen note
    stamp = None
    m_st = re.search(r"\bstamp\s+(tf|t|f|q|win|dot)\b", scr)
    if m_st:
        stamp = m_st.group(1).upper()
    elif "sparkle win" in scr or "noor wins" in say.lower():
        stamp = "WIN"
    elif "big '1' bubble" in scr or "'1' bubble" in scr:
        stamp = "1"

    # Determine framing: full-body wide vs two-shot vs bust close-up
    prev_who = all_beats[idx - 1].get("voice") if idx > 0 else None
    if isinstance(prev_who, list):
        prev_who = prev_who[0]

    # Short verdict/reaction beat right after another character spoke -> lively 2-shot!
    is_verdict_two = (
        stamp in ("T", "F", "TF", "WIN")
        and prev_who
        and prev_who != who
        and len(say.split()) <= 4
    )
    is_full = (
        idx == 0
        or bid in ("setup", "loop")
        or "walks in" in scr
        or "faces camera" in scr
        or ("bread bag" in scr and who == "junie")
    )

    # Determine pose / expression mood
    shock = any(k in scr for k in ("surprised", "shock", "panic", "worried")) or say.startswith("No!")
    # Only use prop pose on hook_1 if explicitly bread bag, not phone (so Junie gestures on hook_1 and holds bread on setup/loop!)
    use_prop = any(k in scr for k in ("bread bag", "holds bread", "arms crossed", "slides cup", "puts cup")) or (
        "holds phone" in scr and who != "junie"
    )

    # Top banner / CTA pill (pure ASCII/Latin supported by Outfit-ExtraBold)
    top_pill = None
    if idx == 0:
        top_pill = ("KOREA'S VIRAL T/F TEST", (232, 114, 34))
    elif "what would you say" in scr:
        top_pill = ("WHAT WOULD YOU SAY?", (232, 114, 34))
    elif "how fast do you reply" in scr:
        top_pill = ("HOW FAST DO YOU REPLY?", (52, 126, 152))
    elif stamp == "WIN":
        top_pill = ("NOOR WINS!", (204, 142, 28))

    if is_verdict_two:
        return {
            "mode": "two",
            "who": who,
            "left": prev_who if prev_who in ("theo", "mara", "rex") else who,
            "right": who if prev_who in ("theo", "mara", "rex") else prev_who,
            "speaker": who,
            "stamp": stamp,
            "shock": shock,
            "top_pill": top_pill,
        }

    return {
        "mode": "full" if is_full else "bust",
        "who": who,
        "stamp": stamp,
        "shock": shock,
        "use_prop": use_prop,
        "top_pill": top_pill,
    }


def draw_cafe_backdrop(pack: AssetPack, pan_x: float, t: float, counter_bar: bool = True) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    max_dx = pack.bg_wide.width - W
    drift = math.sin(t * 0.45) * 14.0
    x0 = int(clamp(pan_x * max_dx + drift, 0, max_dx))
    # Quantize pan to 4px pixel grid so background pixels stay crispy
    x0 = (x0 // 4) * 4
    frame = pack.bg_wide.crop((x0, 0, x0 + W, H)).convert("RGBA")
    draw = ImageDraw.Draw(frame)

    # Subtle warm floating pixel dust motes in upper sunlight
    for i in range(14):
        mx = int(((i * 97) + math.sin(t * 0.7 + i) * 20) % (W - 8))
        my = int(((i * 131) - t * (16 + (i % 4) * 5)) % 1150)
        mx = (mx // 6) * 6
        my = (my // 6) * 6
        col = (255, 224, 128, 175) if (i + int(t * 2)) % 2 == 0 else (255, 244, 214, 135)
        draw.rectangle([mx, my, mx + 5, my + 5], fill=col)

    return frame, draw


def draw_foreground_desk(draw: ImageDraw.ImageDraw, y: int = 1356):
    """Crisp 16-bit pixel wooden cafe counter/table anchored neatly beneath bust sprites."""
    # Soft drop shadow above bar
    draw.rectangle([0, y - 10, W, y], fill=(28, 16, 12, 90))
    # Pixel outline + wood bevels (6px pixel grid)
    draw.rectangle([0, y, W, y + 6], fill=(38, 22, 16, 255))
    draw.rectangle([0, y + 6, W, y + 18], fill=(214, 152, 96, 255))
    draw.rectangle([0, y + 18, W, y + 72], fill=(162, 102, 58, 255))
    draw.rectangle([0, y + 72, W, y + 84], fill=(116, 68, 38, 255))
    draw.rectangle([0, y + 84, W, y + 90], fill=(38, 22, 16, 255))
    # Apron panel below counter lip so lower area behind captions looks rich & cohesive
    draw.rectangle([0, y + 90, W, H], fill=(86, 50, 30, 255))
    for vx in range(36, W, 108):
        draw.rectangle([vx, y + 90, vx + 6, H], fill=(64, 36, 22, 255))
        draw.rectangle([vx + 6, y + 90, vx + 12, H], fill=(102, 62, 38, 255))


def pick_bust_sprite(pack: AssetPack, who: str, speaking: bool, rms: float, shock: bool, t: float, dt: float) -> Image.Image:
    sp = pack.sprites[who]
    if shock and dt < 1.35:
        return sp["bust_shock"]
    if speaking and rms > 0.20:
        # Crisp syllable toggle so mouth opens/closes rhythmically even during sustained vowels
        syllable_open = rms > 0.34 or (int(t * 11) % 2 == 0)
        return sp["bust_open"] if syllable_open else sp["bust_closed"]
    # Natural periodic blink every ~3.4s
    cyc = (t + PHASE[who]) % 3.4
    if 3.22 <= cyc <= 3.38:
        return sp["bust_blink"]
    return sp["bust_closed"]


def pick_body_sprite(pack: AssetPack, who: str, speaking: bool, rms: float, shock: bool, use_prop: bool, t: float, dt: float) -> Image.Image:
    sp = pack.sprites[who]
    if shock and dt < 1.5:
        return sp["body_react"]
    if use_prop:
        # Alternate gently between prop and talk during active speech if not holding bread
        if who == "junie":
            return sp["body_prop"]
        return sp["body_prop"] if (not speaking or int(t * 2.5) % 2 == 0) else sp["body_talk"]
    if speaking and rms > 0.22:
        return sp["body_talk"] if (rms > 0.32 or int(t * 4) % 2 == 0) else sp["body_idle"]
    return sp["body_idle"]


def paste_animated(
    canvas: Image.Image,
    spr: Image.Image,
    cx: int,
    bottom_y: int,
    scale: float,
    dt: float,
    rms: float,
    speaking: bool,
    slide_dx: int = 0,
    shock: bool = False,
    t: float = 0.0,
):
    sw = max(1, int(round(spr.width * scale)))
    sh = max(1, int(round(spr.height * scale)))
    im = spr.resize((sw, sh), Image.Resampling.NEAREST)

    # Entrance pop / slide
    enter = ease_out(dt / 0.18)
    dx = int(round(slide_dx * (1.0 - enter)))

    # Talk bounce + idle breathing (quantized to 3px so pixel art stays sharp, anchored at bottom_y)
    bounce = 0
    if speaking and rms > 0.20:
        bounce = int(round(abs(math.sin(t * 15.0)) * 10.0 * rms))
    else:
        bounce = int(round((math.sin(t * 2.4) * 0.5 + 0.5) * 4.0))
    if shock and dt < 0.45:
        dx += int(round(math.sin(dt * 55.0) * 10.0 * (1.0 - dt / 0.45)))
        bounce += int(round(math.sin(clamp(dt / 0.25) * math.pi) * 22.0))

    bounce = (bounce // 3) * 3
    x = cx - sw // 2 + dx
    y = bottom_y - sh - bounce
    canvas.alpha_composite(im, (x, y))


def _draw_vector_heart(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int, col: tuple):
    r = max(4, size // 2)
    draw.ellipse([cx - size + 1, cy - r, cx + 1, cy + r - 2], fill=col)
    draw.ellipse([cx - 1, cy - r, cx + size - 1, cy + r - 2], fill=col)
    draw.polygon([(cx - size, cy), (cx + size, cy), (cx, cy + size + 3)], fill=col)


def _draw_vector_star(draw: ImageDraw.ImageDraw, cx: int, cy: int, r_out: int, col: tuple):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rr = r_out if i % 2 == 0 else r_out * 0.45
        pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
    draw.polygon(pts, fill=col)


def draw_stamp_badge(draw: ImageDraw.ImageDraw, fonts: dict, kind: str, cx: int, cy: int, dt: float):
    s = clamp(ease_back(dt / 0.24, 2.1), 0.0, 1.25)
    if s <= 0.02:
        return
    styles = {
        "T":   ((37, 99, 235),   (255, 255, 255), "T!"),
        "TF":  ((147, 51, 234),  (255, 243, 176), "1/2 T"),
        "F":   ((225, 49, 98),   (255, 255, 255), "F!"),
        "Q":   ((71, 85, 105),   (255, 234, 138), "?!"),
        "WIN": ((217, 148, 18),  (255, 253, 240), "WIN!"),
        "1":   ((250, 204, 21),  (30, 27, 24),    "1"),
    }
    bg, fg, txt = styles.get(kind, styles["T"])
    r = int(round(108 * s))
    # Crisp shadow + cream outer sticker ring + colored core
    draw.ellipse([cx - r + 6, cy - r + 10, cx + r + 6, cy + r + 10], fill=(24, 18, 16, 150))
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 253, 247, 255), outline=(38, 28, 24, 255), width=7)
    ir = max(12, r - 13)
    draw.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=(*bg, 255))

    fnt = fonts["stamp_big"] if len(txt) <= 3 else fonts["stamp_med"]
    bb = draw.textbbox((0, 0), txt, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = cx - tw // 2 - bb[0]
    ty = cy - th // 2 - bb[1]
    draw.text((tx + 3, ty + 4), txt, font=fnt, fill=(24, 18, 16, 175))
    draw.text((tx, ty), txt, font=fnt, fill=(*fg, 255))
    if kind == "F" and s > 0.7:
        _draw_vector_heart(draw, cx + int(68 * s), cy - int(62 * s), int(18 * s), (255, 224, 236, 255))
    elif kind == "WIN" and s > 0.7:
        _draw_vector_star(draw, cx + int(72 * s), cy - int(64 * s), int(22 * s), (255, 244, 164, 255))


def draw_top_pill(draw: ImageDraw.ImageDraw, fonts: dict, text: str, accent: tuple[int, int, int], dt: float):
    pop = clamp(ease_back(dt / 0.25, 1.5), 0.0, 1.15)
    fnt = fonts["top_pill"]
    bb = draw.textbbox((0, 0), text, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pw = int((tw + 76) * pop)
    ph = int((th + 36) * pop)
    cx, cy = W // 2, 162
    x0, y0 = cx - pw // 2, cy - ph // 2
    x1, y1 = cx + pw // 2, cy + ph // 2
    draw.rounded_rectangle([x0 + 4, y0 + 8, x1 + 4, y1 + 8], radius=999, fill=(26, 18, 14, 145))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=999, fill=(*accent, 255), outline=(38, 26, 22, 255), width=6)
    if pop > 0.7:
        tx = cx - tw // 2 - bb[0]
        ty = cy - th // 2 - bb[1]
        draw.text((tx + 2, ty + 3), text, font=fnt, fill=(26, 18, 14, 170))
        draw.text((tx, ty), text, font=fnt, fill=(255, 253, 247, 255))


def render_everyone_climax(pack: AssetPack, t: float, dt: float, rms: float) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    """Dynamic 5-friend comic panel chorus + Junie stunned center spotlight."""
    frame = Image.new("RGBA", (W, H), (30, 20, 28, 255))
    draw = ImageDraw.Draw(frame)

    friends = [
        ("theo", (36, 240, 526, 680)),
        ("mara", (554, 240, 1044, 680)),
        ("kai",  (36, 704, 358, 1144)),
        ("rex",  (379, 704, 701, 1144)),
        ("noor", (722, 704, 1044, 1144)),
    ]
    for idx, (ch, (x0, y0, x1, y1)) in enumerate(friends):
        st = SPEAKER_STYLE[ch]
        pw, ph = x1 - x0, y1 - y0
        panel = Image.new("RGBA", (pw, ph), (*st["badge"], 255))
        pdraw = ImageDraw.Draw(panel)
        # Subtle diagonal comic stripes
        for sx in range(-ph, pw + ph, 44):
            pdraw.line([(sx, 0), (sx + ph, ph)], fill=(255, 255, 255, 26), width=14)
        spr = pack.sprites[ch]["bust_open" if rms > 0.18 else "bust_closed"]
        sc = (ph * 0.90) / spr.height
        sw, sh = int(spr.width * sc), int(spr.height * sc)
        sim = spr.resize((sw, sh), Image.Resampling.NEAREST)
        panel.alpha_composite(sim, ((pw - sw) // 2, ph - sh))
        # Crisp dark border + name tag
        pdraw.rectangle([0, 0, pw - 1, ph - 1], outline=(34, 22, 20, 255), width=7)
        frame.alpha_composite(panel, (x0, y0))

    # Bottom reaction bar featuring shocked Junie
    draw.rectangle([36, 1168, 1044, 1460], fill=(248, 224, 172, 255), outline=(34, 22, 20, 255), width=7)
    jspr = pack.sprites["junie"]["bust_shock"]
    jsc = 285 / jspr.height
    jsw, jsh = int(jspr.width * jsc), int(jspr.height * jsc)
    jim = jspr.resize((jsw, jsh), Image.Resampling.NEAREST)
    shake = int(round(math.sin(dt * 48.0) * 8.0 * clamp(1.0 - dt / 0.8)))
    frame.alpha_composite(jim, (W // 2 - jsw // 2 + shake, 1454 - jsh))

    # Top comic shout banner
    draw_top_pill(draw, pack.fonts, "WAIT... ARE YOU A T?!", (220, 52, 52), dt)
    return frame, draw


def draw_fullres_caption(draw: ImageDraw.ImageDraw, fonts: dict, lines: list[dict], t: float):
    """Crisp 1080x1920 craft-paper caption card + speaker badge + golden active-word pill."""
    active = None
    for idx, ln in enumerate(lines):
        s0 = ln["s"] - 0.05
        e0 = ln["e"] + 0.24
        if idx + 1 < len(lines):
            e0 = min(e0, lines[idx + 1]["s"] - 0.03)
        if s0 <= t <= e0:
            active = (ln, s0, e0)
            break
    if not active:
        return

    ln, s0, e0 = active
    who = ln.get("who") or "junie"
    if isinstance(who, list):
        who = who[0]
    if ln.get("all"):
        who = "everyone"
    st = SPEAKER_STYLE.get(who, SPEAKER_STYLE["junie"])

    f_cap = fonts["cap"]
    f_badge = fonts["badge"]
    words = ln.get("words") or [{"w": w, "s": s0, "e": e0} for w in ln["text"].split()]

    # Find currently spoken word
    act_idx = -1
    for i, w in enumerate(words):
        if w["s"] - 0.04 <= t <= w["e"] + 0.12:
            act_idx = i
    if act_idx == -1 and words:
        if t < words[0]["s"]:
            act_idx = 0
        elif t >= words[-1]["s"]:
            act_idx = len(words) - 1

    # Wrap words into at most 2 balanced rows within max width 880px
    space_w = draw.textlength(" ", font=f_cap)
    w_widths = [draw.textlength(w["w"], font=f_cap) for w in words]
    rows: list[list[int]] = []
    cur_row: list[int] = []
    cur_w = 0.0
    for i, ww in enumerate(w_widths):
        add = ww if not cur_row else space_w + ww
        if cur_row and (cur_w + add > 850 or len(cur_row) >= 4):
            rows.append(cur_row)
            cur_row = [i]
            cur_w = ww
        else:
            cur_row.append(i)
            cur_w += add
    if cur_row:
        rows.append(cur_row)

    row_h = 74
    pad_x, pad_y = 48, 30
    max_rw = max(sum(w_widths[i] for i in r) + space_w * max(0, len(r) - 1) for r in rows)
    card_w = int(max(340, min(970, max_rw + pad_x * 2)))
    card_h = int(len(rows) * row_h + pad_y * 2)

    pop = clamp(ease_back((t - s0) / 0.16, 1.35), 0.85, 1.04)
    cy = 1585
    cx = W // 2
    x0 = int(cx - (card_w * pop) / 2)
    x1 = int(cx + (card_w * pop) / 2)
    y0 = int(cy - (card_h * pop) / 2)
    y1 = int(cy + (card_h * pop) / 2)

    # Craft-paper card with warm drop shadow & crisp dark espresso outline
    draw.rounded_rectangle([x0 + 6, y0 + 10, x1 + 6, y1 + 10], radius=36, fill=(24, 16, 14, 155))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=36, fill=(255, 253, 247, 255), outline=(46, 37, 32, 255), width=6)

    # Speaker badge pill perched on top-left/center of card
    btxt = st["label"]
    bbb = draw.textbbox((0, 0), btxt, font=f_badge)
    btw, bth = bbb[2] - bbb[0], bbb[3] - bbb[1]
    bw, bh = btw + 42, bth + 20
    bx0, by0 = cx - bw // 2, y0 - bh // 2 - 4
    draw.rounded_rectangle([bx0 + 3, by0 + 4, bx0 + bw + 3, by0 + bh + 4], radius=999, fill=(24, 16, 14, 130))
    draw.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=999, fill=(*st["badge"], 255), outline=(46, 37, 32, 255), width=5)
    draw.text((cx - btw // 2 - bbb[0], by0 + (bh - bth) // 2 - bbb[1]), btxt, font=f_badge, fill=(255, 253, 247, 255))

    # Render words with golden rounded highlight pill behind the active word
    start_y = y0 + pad_y + 6
    for ri, r_indices in enumerate(rows):
        rw = sum(w_widths[i] for i in r_indices) + space_w * max(0, len(r_indices) - 1)
        wx = cx - rw / 2.0
        wy = start_y + ri * row_h
        for idx_w in r_indices:
            w_str = words[idx_w]["w"]
            ww = w_widths[idx_w]
            wbb = draw.textbbox((0, 0), w_str, font=f_cap)
            if idx_w == act_idx:
                hx0 = int(wx - 12)
                hy0 = int(wy + wbb[1] - 8)
                hx1 = int(wx + ww + 12)
                hy1 = int(wy + wbb[3] + 10)
                draw.rounded_rectangle([hx0, hy0, hx1, hy1], radius=18, fill=(252, 211, 77, 255))
                tcol = (32, 22, 18, 255)
            else:
                tcol = (46, 37, 32, 255)
            draw.text((int(wx), int(wy)), w_str, font=f_cap, fill=tcol)
            wx += ww + space_w


def render_episode(ep_dir: Path, include_captions: bool = True, out_mp4: Path | None = None) -> Path:
    spec = yaml.safe_load((ep_dir / "episode.yaml").read_text(encoding="utf-8"))
    out = ep_dir / "out"
    timing = json.loads((out / "timing.json").read_text(encoding="utf-8"))
    lines = json.loads((out / "lines.json").read_text(encoding="utf-8"))
    beats = timing["beats"]
    total_dur = float(timing["total"])
    total_frames = int(round(total_dur * FPS))

    pack = AssetPack()
    rms_env = compute_rms_envelope(out / "narration.wav", FPS)
    plans = [infer_beat_plan(b, i, beats, spec) for i, b in enumerate(beats)]

    target = out_mp4 or (out / "picture.mp4")
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
        str(target),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()

    b_idx = 0
    for fi in range(total_frames):
        t = fi / FPS
        while b_idx + 1 < len(beats) and t >= beats[b_idx + 1]["start"]:
            b_idx += 1
        beat = beats[b_idx]
        plan = plans[b_idx]
        dt = t - beat["start"]
        rms = float(rms_env[min(fi, len(rms_env) - 1)])

        if plan["mode"] == "everyone":
            frame, draw = render_everyone_climax(pack, t, dt, rms)
        else:
            who = plan["who"]
            pan_x = BG_PAN_SLOT.get(who, 0.45)
            frame, draw = draw_cafe_backdrop(pack, pan_x, t)

            if plan["mode"] == "full":
                # Ground floor shadow under sneakers (drawn BEFORE character sprite!)
                draw.ellipse([W // 2 - 140, 1442, W // 2 + 140, 1480], fill=(28, 16, 12, 95))
                spr = pick_body_sprite(pack, who, True, rms, plan["shock"], plan["use_prop"], t, dt)
                paste_animated(
                    frame, spr, W // 2, 1460, scale=1.82, dt=dt, rms=rms,
                    speaking=True, shock=plan["shock"], t=t
                )
            elif plan["mode"] == "bust":
                spr = pick_bust_sprite(pack, who, True, rms, plan["shock"], t, dt)
                paste_animated(
                    frame, spr, W // 2, 1362, scale=1.95, dt=dt, rms=rms,
                    speaking=True, shock=plan["shock"], t=t
                )
                draw_foreground_desk(draw, y=1356)
            elif plan["mode"] == "two":
                l_ch, r_ch, spk = plan["left"], plan["right"], plan["speaker"]
                lspr = pick_bust_sprite(pack, l_ch, spk == l_ch, rms if spk == l_ch else 0.0, False, t, dt)
                rspr = pick_bust_sprite(pack, r_ch, spk == r_ch, rms if spk == r_ch else 0.0, plan["shock"], t, dt)
                paste_animated(frame, lspr, 300, 1362, scale=1.52, dt=dt, rms=rms, speaking=(spk == l_ch), slide_dx=-48, t=t)
                paste_animated(frame, rspr, 780, 1362, scale=1.52, dt=dt, rms=rms, speaking=(spk == r_ch), slide_dx=48, t=t)
                draw_foreground_desk(draw, y=1356)

            if plan.get("stamp"):
                sx = W // 2 if plan["mode"] == "two" else 875
                sy = 540 if plan["mode"] == "two" else 590
                draw_stamp_badge(draw, pack.fonts, plan["stamp"], sx, sy, dt)
            if plan.get("top_pill"):
                txt, col = plan["top_pill"]
                draw_top_pill(draw, pack.fonts, txt, col, dt)

        if include_captions:
            draw_fullres_caption(draw, pack.fonts, lines, t)

        proc.stdin.write(frame.convert("RGB").tobytes())
        if (fi + 1) % 300 == 0 or fi == total_frames - 1:
            fps_now = (fi + 1) / max(1e-3, time.time() - t0)
            print(f"  [pixel_scene] {fi + 1}/{total_frames} frames ({fps_now:.1f} fps)", flush=True)

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with {ret}")
    print(f"PIXEL SCENE DONE -> {target}")
    return target


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode", help="Path to episodes/<id>")
    ap.add_argument("--silent", action="store_true", help="Omit burned-in full-res captions")
    ap.add_argument("-o", "--out", default=None)
    args = ap.parse_args()
    render_episode(Path(args.episode).resolve(), include_captions=not args.silent, out_mp4=Path(args.out) if args.out else None)


if __name__ == "__main__":
    main()
