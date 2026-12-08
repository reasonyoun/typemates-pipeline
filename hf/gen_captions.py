"""Write a HyperFrames composition for animated boxed captions (transparent overlay).

    python3 hf/gen_captions.py lines.json out_dir [W H] [--start S --end E]

lines.json = [{"s","e","words":[{"w","s","e"}]}] from Whisper word timing. Each phrase pops in inside a paper-style
colour box, the word being spoken turns yellow-on-navy, then the box drops out. Background stays unpainted (alpha).
"""
import html, json, shutil, sys
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
opts = dict(zip([a for a in sys.argv[1:] if a.startswith("--")], [None] * 9))
lines = json.loads(Path(args[0]).read_text())
out = Path(args[1]); out.mkdir(parents=True, exist_ok=True)
W = int(args[2]) if len(args) > 2 else 1920
H = int(args[3]) if len(args) > 3 else 1080
t0 = 0.0; t1 = None
for i, a in enumerate(sys.argv):
    if a == "--start": t0 = float(sys.argv[i + 1])
    if a == "--end": t1 = float(sys.argv[i + 1])
if t1 is None:
    t1 = max(l["e"] for l in lines) + 0.5
lines = [l for l in lines if l["e"] > t0 and l["s"] < t1]
dur = t1 - t0
vertical = H > W
fs = 84 if vertical else 56
bottom = int(H * (0.30 if vertical else 0.075))
els, js = [], []
prev_end = -1.0
for k, l in enumerate(lines):
    s0 = max(l["s"] - 0.08, prev_end + 0.02)
    e0 = l["e"] + 0.25
    if k + 1 < len(lines):
        e0 = min(e0, lines[k + 1]["s"] - 0.1)
    e0 = max(e0, l["e"] + 0.04)
    prev_end = e0
    ws = "".join(f'<span class="w"><i class="hl" id="h{k}_{j}"></i>{html.escape(w["w"])}</span>' for j, w in enumerate(l["words"]))
    els.append(f'<div class="cap clip" id="c{k}" data-start="{max(0, s0 - t0):.3f}" data-duration="{(e0 - s0):.3f}" data-track-index="{k % 2 + 1}">{ws}</div>')
    s = s0 - t0; e = e0 - t0
    js.append(f'tl.fromTo("#c{k}",{{opacity:0,y:26,scale:.86}},{{opacity:1,y:0,scale:1,duration:.2,ease:"back.out(2.2)"}},{max(0, s):.3f});')
    for j, w in enumerate(l["words"]):
        ws_, we_ = w["s"] - t0, w["e"] - t0
        js.append(f'tl.fromTo("#h{k}_{j}",{{scaleX:0}},{{scaleX:1,duration:.1,ease:"power2.out"}},{max(0, ws_):.3f});tl.to("#h{k}_{j}",{{opacity:0,duration:.1}},{max(0, we_):.3f});')
    js.append(f'tl.to("#c{k}",{{opacity:0,y:14,duration:.12,ease:"power2.in"}},{max(0, e - .12):.3f});')
(out / "index.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width={W}, height={H}">
<script src="./gsap.min.js"></script>
<style>*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:{W}px;height:{H}px;overflow:hidden;background:transparent}}
#root{{position:relative;width:{W}px;height:{H}px;font-family:'Inter','Helvetica Neue',Arial,sans-serif}}
.cap{{position:absolute;left:50%;bottom:{bottom}px;transform:translateX(-50%);white-space:{'normal' if vertical else 'nowrap'};max-width:{int(W*0.9)}px;text-align:center;opacity:0;
 background:#FFF6E0;border-radius:16px;padding:14px 44px 18px;font-weight:900;font-size:{fs}px;color:#22252E;
 box-shadow:0 10px 0 rgba(60,40,20,.35),inset 0 0 0 5px #fff;rotate:-1deg}}
.w{{display:inline-block;margin:0 .14em;position:relative;z-index:1}}
.w.on::before{{transform:rotate(-1.5deg) scaleX(1)}}
.hl{{position:absolute;left:-.12em;right:-.12em;top:.1em;bottom:-.02em;background:#FFC233;border-radius:.1em;transform:rotate(-1.5deg) scaleX(0);transform-origin:left;z-index:-1}}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.3f}" data-width="{W}" data-height="{H}">
{chr(10).join(els)}
</div>
<script>const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"]=tl;tl.seek(0);</script></body></html>""", encoding="utf-8")
print("wrote", out / "index.html", len(lines), "lines", round(dur, 2), "s")
