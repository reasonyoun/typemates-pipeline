"""Write a HyperFrames composition: speaker-coloured phrase captions + info cards (transparent overlay).

    python3 hf/gen_captions.py lines.json out_dir [W H] [--cards cards.json]

lines.json = [{"s","e","text","words":[{"w","s","e"}],"who":"junie","all":false}]. Each phrase pops in as thick-outlined
white text (numbers, type codes and quoted words in yellow) with a small speaker pill above it, then drops out.
Never word by word. cards.json = [{"s","e","big","text","tag"}] yellow info cards at the top.
"""
import html, json, re, sys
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
fs = 76 if vertical else 54
bottom = int(H * (0.19 if vertical else 0.08))
TYPE = {"junie": "ENFP", "theo": "INTP", "mara": "ESTJ", "kai": "ISFP", "noor": "INFJ", "rex": "ESTP"}
COL = {"junie": "#FF9A3C", "theo": "#3FB6C9", "mara": "#D6476B", "kai": "#8CC48C", "noor": "#B9C0E8", "rex": "#4F7BFF"}
EM_CS = re.compile(r"^(?:[A-Z]{4}s?|T)\W*$")   # type codes (ENTJ, ESFJs) and the letter T, case-sensitive
EM_CI = re.compile(r"\d|percent|million|third|sixteen|three|point", re.I)
els, js = [], []
prev_end = -1.0
for k, l in enumerate(lines):
    s0 = max(l["s"] - 0.06, prev_end + 0.02)
    e0 = l["e"] + 0.22
    if k + 1 < len(lines):
        e0 = min(e0, lines[k + 1]["s"] - 0.04)
    e0 = max(e0, l["e"] + 0.05)
    prev_end = e0
    words = " ".join(f'<span class="e">{html.escape(w["w"])}</span>' if (EM_CS.search(w["w"].strip("\"'")) or EM_CI.search(w["w"])) else html.escape(w["w"]) for w in l["words"])
    who = l.get("who") or ""
    who = who[0] if isinstance(who, list) else who
    col = "#FFFFFF" if l.get("all") else COL.get(who, "#FFFFFF")
    label = "EVERYONE" if l.get("all") else (who.upper() + (" \u00b7 " + TYPE[who] if who in TYPE else ""))
    pill = f'<div class="pill" style="background:{col}">{html.escape(label)}</div>' if label else ""
    els.append(f'<div class="cap" id="c{k}" data-start="{s0:.3f}" data-duration="{e0 - s0:.3f}" data-track-index="{k % 2 + 1}">{pill}<p>{words}</p></div>')
    js.append(f'tl.fromTo("#c{k}",{{opacity:0,y:18,scale:.82}},{{opacity:1,y:0,scale:1,duration:.2,ease:"back.out(2.4)"}},{s0:.3f});'
              f'tl.to("#c{k}",{{opacity:0,y:8,duration:.1,ease:"power1.in"}},{e0 - .1:.3f});')
for c, cd in enumerate(cards):
    els.append(f'<div class="card" id="k{c}" data-start="{cd["s"]:.3f}" data-duration="{cd["e"] - cd["s"]:.3f}" data-track-index="3"><b>{html.escape(cd["big"])}</b><span>{html.escape(cd["text"])}</span><i>{html.escape(cd["tag"])}</i></div>')
    js.append(f'tl.fromTo("#k{c}",{{opacity:0,y:-24,scale:.9}},{{opacity:1,y:0,scale:1,duration:.22,ease:"back.out(1.8)"}},{cd["s"]:.3f});tl.to("#k{c}",{{opacity:0,duration:.15}},{cd["e"] - .15:.3f});')
(out / "index.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width={W}, height={H}">
<script src="./gsap.min.js"></script>
<style>*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:{W}px;height:{H}px;overflow:hidden;background:transparent}}
#root{{position:relative;width:{W}px;height:{H}px;font-family:'Inter','Helvetica Neue',Arial,sans-serif}}
.cap{{position:absolute;left:50%;bottom:{bottom}px;transform:translateX(-50%);width:{int(W*0.86)}px;text-align:center;opacity:0}}
.cap p{{font-size:{fs}px;font-weight:900;line-height:1.14;color:#fff;-webkit-text-stroke:{int(fs*0.16)}px #141414;paint-order:stroke fill;text-shadow:0 6px 0 rgba(0,0,0,.35);letter-spacing:.01em;word-spacing:.14em}}
.cap .e{{color:#FFD23F}}
.pill{{display:inline-block;margin-bottom:12px;padding:5px 22px 6px;border-radius:999px;font-size:{int(fs*0.42)}px;font-weight:900;color:#141414;letter-spacing:.08em;box-shadow:0 4px 0 rgba(0,0,0,.35)}}
.card{{position:absolute;left:50%;top:{int(H*0.09)}px;transform:translateX(-50%);opacity:0;width:{int(W*0.78)}px;text-align:center;background:#FFC233;color:#14204A;border-radius:28px;padding:26px 30px 20px;box-shadow:0 8px 0 #14204A}}
.card b{{display:block;font-size:{int(fs*1.3)}px;font-weight:900;line-height:1.05}}.card span{{display:block;font-size:{int(fs*0.58)}px;font-weight:700;margin-top:8px}}.card i{{display:block;font-size:{int(fs*0.4)}px;font-style:normal;font-weight:600;opacity:.75;margin-top:10px}}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{t1:.3f}" data-width="{W}" data-height="{H}">
{chr(10).join(els)}
</div>
<script>const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"]=tl;tl.seek(0);</script></body></html>""", encoding="utf-8")
print("wrote", out / "index.html", len(lines), "lines", len(cards), "cards", round(t1, 2), "s")
