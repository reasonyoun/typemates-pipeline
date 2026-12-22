"""Write a HyperFrames composition: game-dialogue-box phrase captions + info cards (transparent overlay).

    python3 hf/gen_captions.py lines.json out_dir [W H] [--cards cards.json]

lines.json = [{"s","e","text","words":[{"w","s","e"}],"who":"junie","all":false}]. Each phrase pops in as a pixel-art
game dialogue box (user pick 2026-12-22, "게임 대사창"): Jersey 10 pixel font, dark plum box with stepped corners and
a speaker-coloured border, "NAME · TYPE" tag on the top-left, numbers / type codes in yellow, a blinking "next" arrow,
then it drops out. Never word by word. cards.json = [{"s","e","big","text","tag"}] yellow info cards at the top.
Reference look: docs/STYLE.md "Captions" (sizes are for a 1080x1920 frame and scale with W).
"""
import html, json, re, shutil, sys
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
lines = json.loads(Path(args[0]).read_text())
out = Path(args[1]); out.mkdir(parents=True, exist_ok=True)
W = int(args[2]) if len(args) > 2 else 1080
H = int(args[3]) if len(args) > 3 else 1920
cards = []
if "--cards" in sys.argv:
    cards = json.loads(Path(sys.argv[sys.argv.index("--cards") + 1]).read_text())
t1 = max(l["e"] for l in lines) + 0.5
if cards:
    t1 = max(t1, max(c["e"] for c in cards))
vertical = H > W
u = W / 1080 if vertical else H / 1920 * 0.8       # px scale against the 1080x1920 reference
fs = round(112 * u)                                # dialogue text (Jersey 10)
ns = round(56 * u)                                 # name tag
cfs = round(76 * u)                                # info cards (Inter, unchanged)
box_top = int(H * (1437 / 1920 if vertical else 0.70))   # box + tag sit in ~1375-1700 px of 1920
shutil.copy(Path(__file__).with_name("fonts") / "Jersey10-Regular.ttf", out / "Jersey10-Regular.ttf")

TYPE = {"junie": "ENFP", "theo": "INTP", "mara": "ESTJ", "kai": "ISFP", "noor": "INFJ", "rex": "ESTP"}
COL = {"junie": "#FF9A3C", "theo": "#3FB6C9", "mara": "#D6476B", "kai": "#8CC48C", "noor": "#B9C0E8", "rex": "#4F7BFF"}
EM_CS = re.compile(r"^(?:[A-Z]{4}s?|T)\W*$")   # type codes (ENTJ, ESFJs) and the letter T, case-sensitive
EM_CI = re.compile(r"\d|percent|million|third|sixteen|three|point", re.I)


def px(v):
    return f"{round(v * u)}px"


def step(r):
    """clip-path polygon for a pixel panel: every corner cut in 3 square steps of r/3 (reference px)."""
    q = round(r * u / 3)
    R = lambda n: f"calc(100% - {n}px)" if n else "100%"
    pts = [f"0 {3*q}px", f"{q}px {3*q}px", f"{q}px {2*q}px", f"{2*q}px {2*q}px", f"{2*q}px {q}px", f"{3*q}px {q}px", f"{3*q}px 0",
           f"{R(3*q)} 0", f"{R(3*q)} {q}px", f"{R(2*q)} {q}px", f"{R(2*q)} {2*q}px", f"{R(q)} {2*q}px", f"{R(q)} {3*q}px", f"100% {3*q}px",
           f"100% {R(3*q)}", f"{R(q)} {R(3*q)}", f"{R(q)} {R(2*q)}", f"{R(2*q)} {R(2*q)}", f"{R(2*q)} {R(q)}", f"{R(3*q)} {R(q)}", f"{R(3*q)} 100%",
           f"{3*q}px 100%", f"{3*q}px {R(q)}", f"{2*q}px {R(q)}", f"{2*q}px {R(2*q)}", f"{q}px {R(2*q)}", f"{q}px {R(3*q)}", f"0 {R(3*q)}"]
    return "polygon(" + ",".join(pts) + ")"


els, js = [], []
prev_end = -1.0
for k, l in enumerate(lines):
    s0 = max(l["s"] - 0.06, prev_end + 0.02)
    e0 = l["e"] + 0.22
    if k + 1 < len(lines):
        e0 = min(e0, lines[k + 1]["s"] - 0.04)
    e0 = max(e0, l["e"] + 0.05)
    prev_end = e0
    ws = [f'<span class="e">{html.escape(w["w"])}</span>' if (EM_CS.search(w["w"].strip("\"'")) or EM_CI.search(w["w"])) else html.escape(w["w"]) for w in l["words"]]
    n = -(-len(ws) // 4)                             # max 4 words per line, lines balanced (8 words -> 4+4, 5 -> 3+2)
    cut = [round(i * len(ws) / n) for i in range(n + 1)]
    words = "<br>".join(" ".join(ws[cut[i]:cut[i + 1]]) for i in range(n))
    who = l.get("who") or ""
    who = who[0] if isinstance(who, list) else who
    col = "#FFF6E6" if l.get("all") else COL.get(who, "#FFF6E6")
    label = "EVERYONE" if l.get("all") else (who.upper() + (" \u00b7 " + TYPE[who] if who in TYPE else ""))
    tag = f'<div class="tag"><span>{html.escape(label)}</span></div>' if label else ""
    els.append(f'<div class="cap" id="c{k}" style="--c:{col}" data-start="{s0:.3f}" data-duration="{e0 - s0:.3f}" data-track-index="{k % 2 + 1}">'
               f'<div class="in"><i class="sh"></i><i class="b1"></i><i class="b2"></i><div class="box"><p>{words}</p></div><i class="nx" id="a{k}"></i>{tag}</div></div>')
    js.append(f'tl.fromTo("#c{k}",{{opacity:0,y:{round(26 * u)},scale:.86}},{{opacity:1,y:0,scale:1,duration:.18,ease:"back.out(1.9)"}},{s0:.3f});'
              f'tl.to("#c{k}",{{opacity:0,duration:.08,ease:"none"}},{e0 - .08:.3f});')
    b = s0 + 1 / 3                                   # "next" arrow blinks (1/3 s off, 1/3 s on) while the box is up
    while b < e0 - .08:
        js.append(f'tl.set("#a{k}",{{opacity:0}},{b:.3f});tl.set("#a{k}",{{opacity:1}},{min(b + 1 / 3, e0):.3f});')
        b += 2 / 3
for c, cd in enumerate(cards):
    els.append(f'<div class="card" id="k{c}" data-start="{cd["s"]:.3f}" data-duration="{cd["e"] - cd["s"]:.3f}" data-track-index="3"><b>{html.escape(cd["big"])}</b><span>{html.escape(cd["text"])}</span><i>{html.escape(cd["tag"])}</i></div>')
    js.append(f'tl.fromTo("#k{c}",{{opacity:0,y:-24,scale:.9}},{{opacity:1,y:0,scale:1,duration:.22,ease:"back.out(1.8)"}},{cd["s"]:.3f});tl.to("#k{c}",{{opacity:0,duration:.15}},{cd["e"] - .15:.3f});')
(out / "index.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width={W}, height={H}">
<script src="./gsap.min.js"></script>
<style>@font-face{{font-family:'Jersey 10';src:url('./Jersey10-Regular.ttf') format('truetype')}}
*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:{W}px;height:{H}px;overflow:hidden;background:transparent}}
#root{{position:relative;width:{W}px;height:{H}px;font-family:'Inter','Helvetica Neue',Arial,sans-serif}}
.cap{{position:absolute;left:50%;top:{box_top}px;margin-left:-{W}px;width:{2 * W}px;display:flex;justify-content:center;opacity:0;pointer-events:none}}
.cap .in{{position:relative;isolation:isolate}}
.box{{position:relative;min-width:{px(430)};padding:{px(4)} {px(55)} {px(46)};text-align:center;background:#342034;clip-path:{step(18)}}}
.box::before{{content:"";position:absolute;left:{px(18)};right:{px(18)};top:{px(6)};height:{px(6)};background:#5C3E56}}
.box p{{font-family:'Jersey 10',monospace;font-size:{fs}px;line-height:{px(94)};color:#FFF6E6;white-space:nowrap;word-spacing:.04em}}
.box .e{{color:#FFD648}}
.in>i{{position:absolute;display:block}}
.sh{{left:{px(-12)};right:{px(-12)};top:{px(2)};bottom:{px(-24)};background:rgba(24,14,26,.6);clip-path:{step(24)}}}
.b1{{inset:{px(-12)};background:#241426;clip-path:{step(24)}}}
.b2{{inset:{px(-6)};background:var(--c);clip-path:{step(24)}}}
.in>i.nx{{right:{px(16)};bottom:{px(10)};width:{px(30)};height:{px(17)};background:var(--c);clip-path:polygon(0 0,100% 0,100% 35%,80% 35%,80% 70%,60% 70%,60% 100%,40% 100%,40% 70%,20% 70%,20% 35%,0 35%)}}
.tag{{position:absolute;left:{px(20)};top:{px(-46)};padding:{px(6)};background:#241426;clip-path:{step(12)}}}
.tag span{{display:block;padding:0 {px(15)};height:{px(50)};line-height:{px(52)};font-family:'Jersey 10',monospace;font-size:{ns}px;color:#241426;background:var(--c);clip-path:{step(12)};white-space:nowrap}}
.card{{position:absolute;left:50%;top:{int(H*0.09)}px;transform:translateX(-50%);opacity:0;width:{int(W*0.78)}px;text-align:center;background:#FFC233;color:#14204A;border-radius:28px;padding:26px 30px 20px;box-shadow:0 8px 0 #14204A}}
.card b{{display:block;font-size:{int(cfs*1.3)}px;font-weight:900;line-height:1.05}}.card span{{display:block;font-size:{int(cfs*0.58)}px;font-weight:700;margin-top:8px}}.card i{{display:block;font-size:{int(cfs*0.4)}px;font-style:normal;font-weight:600;opacity:.75;margin-top:10px}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{t1:.3f}" data-width="{W}" data-height="{H}">
{chr(10).join(els)}
</div>
<script>const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"]=tl;tl.seek(0);</script></body></html>""", encoding="utf-8")
print("wrote", out / "index.html", len(lines), "lines", len(cards), "cards", round(t1, 2), "s")
