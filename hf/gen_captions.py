"""Write a HyperFrames composition for animated boxed captions (transparent overlay).

    python3 hf/gen_captions.py lines.json out_dir [W H] [--start S --end E]

lines.json = [{"s","e","words":[{"w","s","e"}]}] from Whisper word timing. Each phrase (never word by word) fades in
inside a dark-navy rounded box with white text, then out. Background stays unpainted (alpha). Keep inside safe margins.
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
    ws = " ".join(html.escape(w["w"]) for w in l["words"])
    els.append(f'<div class="cap clip" id="c{k}" data-start="{max(0, s0 - t0):.3f}" data-duration="{(e0 - s0):.3f}" data-track-index="{k % 2 + 1}">{ws}</div>')
    s = s0 - t0; e = e0 - t0
    js.append(f'tl.fromTo("#c{k}",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.18,ease:"power2.out"}},{max(0, s):.3f});')
    js.append(f'tl.to("#c{k}",{{opacity:0,y:14,duration:.12,ease:"power2.in"}},{max(0, e - .12):.3f});')
(out / "index.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width={W}, height={H}">
<script src="./gsap.min.js"></script>
<style>*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:{W}px;height:{H}px;overflow:hidden;background:transparent}}
#root{{position:relative;width:{W}px;height:{H}px;font-family:'Inter','Helvetica Neue',Arial,sans-serif}}
.cap{{position:absolute;left:50%;bottom:{bottom}px;transform:translateX(-50%);white-space:{'normal' if vertical else 'nowrap'};max-width:{int(W*0.9)}px;text-align:center;opacity:0;
 background:#14204A;border-radius:22px;padding:16px 40px 20px;font-weight:800;font-size:{fs}px;color:#fff;line-height:1.2}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.3f}" data-width="{W}" data-height="{H}">
{chr(10).join(els)}
</div>
<script>const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"]=tl;tl.seek(0);</script></body></html>""", encoding="utf-8")
print("wrote", out / "index.html", len(lines), "lines", round(dur, 2), "s")
