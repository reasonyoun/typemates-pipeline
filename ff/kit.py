"""Manim helpers shared by every episode scene.

An episode's scene.py subclasses FFScene and defines one method per beat:

    class Episode(FFScene):
        def beat_hook(self): ...
        def beat_wrong(self): ...

FFScene reads the narration timing (FF_TIMING json) and, after each beat
method, waits out whatever is left of that beat's audio, so picture and voice
stay locked no matter which TTS voice produced the audio. Inside a beat use
self.left() to size animations to the time remaining.

The kit deliberately offers only primitives (palette, number counters, labels,
a safe-area frame). Each episode builds its own visuals — no shared template
layout — so episodes don't look alike.
"""
from __future__ import annotations

import json
import os

from manim import (MovingCameraScene, always_redraw, ORIGIN, DOWN, LEFT, RIGHT, UP, UL, UR, Create, DecimalNumber, FadeIn, FadeOut, Line,
                   Rectangle, Scene, Text, VGroup, ValueTracker, Write, config, rate_functions, ApplyMethod, Restore, Succession)

BG = "#0E1116"
INK = "#F2F4F8"
DIM = "#8A93A6"
AMBER = "#FFB020"
CYAN = "#4CC9F0"
RED = "#FF5D5D"
GREEN = "#5BE49B"
FONT = "Inter"

config.background_color = BG
config.background_opacity = 0.0 if config.transparent else 1.0
if config.pixel_height > config.pixel_width:
    # Shorts: 8 units wide x 14.22 tall. Keep visuals in y ∈ [-2.5, 6.4];
    # the lower band is for captions and the Shorts UI overlay.
    config.frame_width = 8.0
    config.frame_height = 8.0 * config.pixel_height / config.pixel_width


def T(s: str, size: float = 48, color: str = INK, weight: str = "BOLD", shadow: bool = True, **kw):
    """Text with a soft dark outline so it reads over any background (3D shots included)."""
    t = Text(s, font=FONT, font_size=size, color=color, weight=weight, **kw)
    if shadow:
        t.set_stroke(color="#05070C", width=max(2, size / 9), background=True)
    return t


class FFScene(MovingCameraScene):
    def setup(self):
        super().setup()
        with open(os.environ["FF_TIMING"], encoding="utf-8") as f:
            self.timing = json.load(f)
        self.vertical = config.pixel_height > config.pixel_width
        self._beat_end = 0.0

    # time helpers ---------------------------------------------------------
    def now(self) -> float:
        return self.renderer.time

    def left(self, reserve: float = 0.0) -> float:
        return max(0.05, self._beat_end - self.now() - reserve)

    def construct(self):
        t = 0.0
        for b in self.timing["beats"]:
            t += b["dur"]
            self._beat_end = t
            getattr(self, f"beat_{b['id']}")()
            rest = self._beat_end - self.now()
            if rest > 0.01:
                self.wait(rest)

    # layout helpers -------------------------------------------------------
    def safe_width(self) -> float:
        return config.frame_width * (0.86 if self.vertical else 0.9)

    def fit(self, mob, frac: float = 1.0):
        if mob.width > self.safe_width() * frac:
            mob.scale_to_fit_width(self.safe_width() * frac)
        return mob

    def counter(self, start: float, end: float, run_time: float, decimals=0, unit: str = "", size=96,
                color=AMBER, rate=rate_functions.ease_in_expo, at=None):
        """Animated number that runs from start to end (Text-based: no LaTeX needed)."""
        at = ORIGIN if at is None else at
        tr = ValueTracker(start)

        def build():
            num = T(f"{tr.get_value():,.{decimals}f}", size, color)
            if unit:
                u = T(unit, size * 0.4, DIM, weight="NORMAL")
                g = VGroup(num, u).arrange(DOWN, buff=0.25)
            else:
                g = VGroup(num)
            return self.fit(g.move_to(at))

        grp = always_redraw(build)
        self.add(grp)
        self.play(tr.animate.set_value(end), run_time=run_time, rate_func=rate)
        grp.clear_updaters()
        return grp


# ---------------------------------------------------------------- characters
# Our own simple cartoon cast (no real people). Built from shapes so they
# animate cleanly: blink(), talk bubble, bounce, lean.
from manim import (Arc, Circle, Dot, Ellipse, Polygon, RoundedRectangle, Group, AnimationGroup, Succession,  # noqa: E402
                   Indicate, Rotate, ApplyMethod)
import numpy as _np  # noqa: E402

SKIN = ["#F2C6A0", "#C98E62", "#8D5A3B"]


class Kid(VGroup):
    def __init__(self, shirt="#FF6B6B", hair="#2B1B12", skin=SKIN[0], height=3.0, hair_style="bob", **kw):
        super().__init__(**kw)
        s = height / 3.0
        body = RoundedRectangle(width=1.3 * s, height=1.35 * s, corner_radius=0.5 * s, fill_color=shirt,
                                fill_opacity=1, stroke_width=0).shift(DOWN * 0.75 * s)
        head = Circle(radius=0.62 * s, fill_color=skin, fill_opacity=1, stroke_width=0).shift(UP * 0.45 * s)
        if hair_style == "bob":
            hr = Arc(radius=0.68 * s, start_angle=-0.15, angle=3.45, fill_color=hair, fill_opacity=1,
                     stroke_width=0).shift(UP * 0.5 * s)
        else:  # short spiky
            hr = Polygon(*[[0.68 * s * _np.cos(a), 0.45 * s + 0.68 * s * _np.sin(a) + (0.12 * s if i % 2 else 0), 0]
                           for i, a in enumerate(_np.linspace(0.05, 3.09, 11))],
                         fill_color=hair, fill_opacity=1, stroke_width=0)
        eyes = VGroup(*[VGroup(Ellipse(width=0.2 * s, height=0.26 * s, fill_color=WHITE_, fill_opacity=1, stroke_width=0),
                               Dot(radius=0.06 * s, color="#1A1A1A")).shift([x * s, 0.5 * s, 0]) for x in (-0.22, 0.22)])
        mouth = Arc(radius=0.18 * s, start_angle=PI_ * 1.15, angle=PI_ * 0.7, color="#5A2A1A", stroke_width=5 * s
                    ).shift(UP * 0.2 * s)
        legs = VGroup(*[RoundedRectangle(width=0.32 * s, height=0.6 * s, corner_radius=0.14 * s, fill_color="#2D3A5A",
                                         fill_opacity=1, stroke_width=0).shift([x * s, -1.6 * s, 0]) for x in (-0.28, 0.28)])
        self.add(legs, body, head, hr, eyes, mouth)
        self.body_, self.head_, self.eyes_, self.mouth_, self.s = body, head, eyes, mouth, s

    def blink(self):
        # ApplyMethod builds its target when it starts (not at construction), so step 2 sees step 1's result.
        self.eyes_.save_state()
        return Succession(ApplyMethod(self.eyes_.stretch, 0.1, 1, run_time=0.08),
                          Restore(self.eyes_, run_time=0.08))

    def bounce(self, h=0.3):
        return Succession(ApplyMethod(self.shift, UP * h * self.s, run_time=0.15, rate_func=rate_functions.ease_out_quad),
                          ApplyMethod(self.shift, DOWN * h * self.s, run_time=0.2, rate_func=rate_functions.ease_in_quad))


WHITE_ = "#FFFFFF"
PI_ = 3.141592653589793


def bubble(text: str, size=40, width_max=5.0, tail=DOWN + LEFT):
    t = T(text, size, "#14161C", shadow=False)
    if t.width > width_max:
        t.scale_to_fit_width(width_max)
    box = RoundedRectangle(width=t.width + 0.6, height=t.height + 0.5, corner_radius=0.3, fill_color=WHITE_,
                           fill_opacity=1, stroke_width=0)
    c = box.get_bottom() + (LEFT * box.width * 0.25 if tail[0] < 0 else RIGHT * box.width * 0.25)
    tip = Polygon(c + LEFT * 0.18, c + RIGHT * 0.18, c + DOWN * 0.4 + (LEFT * 0.25 if tail[0] < 0 else RIGHT * 0.25),
                  fill_color=WHITE_, fill_opacity=1, stroke_width=0)
    return VGroup(box, tip, t.move_to(box))


def card(text: str, size: float = 46, color: str = "#22252E", accent: str | None = None, pad=(0.5, 0.3)):
    """Paper label card (cream, dark ink, optional accent underline) - replaces bare outlined text for top labels.
    Text may hold two lines separated by '\\n'; keeps inside the safe width."""
    lines = text.split("\n")
    t = VGroup(*[Text(l, font=FONT, font_size=size, color=color, weight="BOLD") for l in lines]).arrange(DOWN, buff=0.12)
    box = RoundedRectangle(width=t.width + pad[0] * 2, height=t.height + pad[1] * 2, corner_radius=0.22,
                           fill_color="#FFF6E0", fill_opacity=1, stroke_color="#FFFFFF", stroke_width=4)
    shadow = box.copy().set_fill("#3C2814", 0.35).set_stroke(width=0).shift(DOWN * 0.07)
    g = VGroup(shadow, box, t.move_to(box))
    if accent:
        t[-1].set_color(accent)
    if g.width > config.frame_width * 0.86:
        g.scale_to_fit_width(config.frame_width * 0.86)
    return g
