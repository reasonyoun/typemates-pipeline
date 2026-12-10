"""Write a HyperFrames composition: upgraded craft-paper phrase captions + active golden word highlight + speaker badges!

    python3 hf/gen_captions.py lines.json out_dir [W H] [--cards cards.json]

Drop-in upgraded replacement for Typemates Claude Code automation (`hf/gen_captions.py`) so every future Dot B-rig
episode rendered by Claude automatically gets the crisp craft-paper caption card (`#FFFDF7` fill, `#2E2520` border),
character type badge (`JUNIE · ENFP`, etc.), and golden `#FCD34D` word-by-word highlight pill!
"""
import base64
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "assets" / "fonts"

args = [a for a in sys.argv[1:] if not a.startswith("--")]
lines = json.loads(Path(args[0]).read_text(encoding="utf-8"))
out = Path(args[1])
out.mkdir(parents=True, exist_ok=True)
W = int(args[2]) if len(args) > 2 else 1080
H = int(args[3]) if len(args) > 3 else 1920
cards = []
if "--cards" in sys.argv:
    cards = json.loads(Path(sys.argv[sys.argv.index("--cards") + 1]).read_text(encoding="utf-8"))

t1 = max(l["e"] for l in lines) + 0.5
if cards:
    t1 = max(t1, max(c["e"] for c in cards))

vertical = H > W
fs = 56 if vertical else 44
bottom = int(H * (0.145 if vertical else 0.08))

BADGE = {
    "junie": ("#EC7A24", "JUNIE · ENFP"),
    "theo":  ("#347E98", "THEO · INTP"),
    "mara":  ("#A82C54", "MARA · ESTJ"),
    "kai":   ("#548A66", "KAI · ISFP"),
    "noor":  ("#7A4E86", "NOOR · INFJ"),
    "rex":   ("#2C6AD6", "REX · ESTP"),
}

def font_data_uri(ttf_name: str) -> str:
    p = FONT_DIR / ttf_name
    if not p.exists():
        return ""
    b64 = base64.b64encode(p.read_bytes()).decode()
    return f"data:font/ttf;base64,{b64}"

fredoka_uri = font_data_uri("Fredoka-Bold.ttf")
outfit_uri = font_data_uri("Outfit-ExtraBold.ttf")
font_faces = ""
if fredoka_uri:
    font_faces += f"@font-face{{font-family:'FredokaBold';src:url('{fredoka_uri}') format('truetype');font-weight:700;}}"
if outfit_uri:
    font_faces += f"@font-face{{font-family:'OutfitExtra';src:url('{outfit_uri}') format('truetype');font-weight:800;}}"

els, js = [], []
prev_end = -1.0
for k, l in enumerate(lines):
    s0 = max(l["s"] - 0.05, prev_end + 0.02)
    e0 = l["e"] + 0.24
    if k + 1 < len(lines):
        e0 = min(e0, lines[k + 1]["s"] - 0.03)
    e0 = max(e0, l["e"] + 0.05)
    prev_end = e0

    who = l.get("who") or "junie"
    who = who[0] if isinstance(who, list) else who
    if l.get("all"):
        bcol, blbl = "#DC3434", "EVERYONE"
    else:
        bcol, blbl = BADGE.get(who, ("#EC7A24", who.upper()))

    w_spans = []
    words = l.get("words") or [{"w": w, "s": s0, "e": e0} for w in l["text"].split()]
    for wi, w in enumerate(words):
        wid = f"w_{k}_{wi}"
        w_spans.append(f'<span class="w" id="{wid}">{html.escape(w["w"])}</span>')
        ws = max(s0, float(w["s"]) - 0.03)
        we = float(words[wi + 1]["s"]) - 0.03 if wi + 1 < len(words) else e0
        if we > ws:
            js.append(f'tl.set("#{wid}",{{backgroundColor:"#FCD34D",color:"#201612"}},{ws:.3f});')
            if wi + 1 < len(words):
                js.append(f'tl.set("#{wid}",{{backgroundColor:"transparent",color:"#2E2520"}},{we:.3f});')

    pill = f'<div class="pill" style="background:{bcol}">{html.escape(blbl)}</div>'
    els.append(
        f'<div class="cap" id="c{k}" data-start="{s0:.3f}" data-duration="{e0 - s0:.3f}" data-track-index="{k % 2 + 1}">'
        f'<div class="card-box">{pill}<p>{" ".join(w_spans)}</p></div></div>'
    )
    js.append(
        f'tl.fromTo("#c{k}",{{opacity:0,y:16,scale:.88}},{{opacity:1,y:0,scale:1,duration:.16,ease:"back.out(1.7)"}},{s0:.3f});'
        f'tl.to("#c{k}",{{opacity:0,y:6,duration:.09,ease:"power1.in"}},{e0 - .09:.3f});'
    )

for c, cd in enumerate(cards):
    els.append(
        f'<div class="card" id="k{c}" data-start="{cd["s"]:.3f}" data-duration="{cd["e"] - cd["s"]:.3f}" data-track-index="3">'
        f'<b>{html.escape(cd["big"])}</b><span>{html.escape(cd["text"])}</span><i>{html.escape(cd["tag"])}</i></div>'
    )
    js.append(
        f'tl.fromTo("#k{c}",{{opacity:0,y:-24,scale:.9}},{{opacity:1,y:0,scale:1,duration:.22,ease:"back.out(1.8)"}},{cd["s"]:.3f});'
        f'tl.to("#k{c}",{{opacity:0,duration:.15}},{cd["e"] - .15:.3f});'
    )

(out / "index.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width={W}, height={H}">
<script src="./gsap.min.js"></script>
<style>{font_faces}
*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:{W}px;height:{H}px;overflow:hidden;background:transparent}}
#root{{position:relative;width:{W}px;height:{H}px;font-family:'FredokaBold','Inter','Helvetica Neue',Arial,sans-serif}}
.cap{{position:absolute;left:50%;bottom:{bottom}px;transform:translateX(-50%);max-width:{int(W*0.89)}px;text-align:center;opacity:0}}
.card-box{{position:relative;display:inline-block;background:#FFFDF7;border:6px solid #2E2520;border-radius:36px;padding:30px 44px 26px;box-shadow:6px 10px 0 rgba(24,16,14,.55)}}
.cap p{{font-size:{fs}px;font-weight:700;line-height:1.30;color:#2E2520;letter-spacing:.005em}}
.cap .w{{display:inline-block;padding:2px 11px 4px;margin:0 1px;border-radius:16px}}
.pill{{position:absolute;left:50%;top:0;transform:translate(-50%,-56%);white-space:nowrap;padding:6px 24px 7px;border-radius:999px;border:5px solid #2E2520;font-family:'OutfitExtra','Inter',sans-serif;font-size:26px;font-weight:800;color:#FFFDF7;letter-spacing:.05em;box-shadow:3px 4px 0 rgba(24,16,14,.45)}}
.card{{position:absolute;left:50%;top:{int(H*0.09)}px;transform:translateX(-50%);opacity:0;width:{int(W*0.78)}px;text-align:center;background:#FFFDF7;color:#2E2520;border:6px solid #2E2520;border-radius:32px;padding:26px 30px 20px;box-shadow:6px 10px 0 rgba(24,16,14,.5)}}
.card b{{display:block;font-size:{int(fs*1.3)}px;font-weight:800;line-height:1.05}}.card span{{display:block;font-size:{int(fs*0.62)}px;font-weight:700;margin-top:8px}}.card i{{display:block;font-size:{int(fs*0.44)}px;font-style:normal;font-weight:600;opacity:.75;margin-top:10px}}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{t1:.3f}" data-width="{W}" data-height="{H}">
{chr(10).join(els)}
</div>
<script>const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"]=tl;tl.seek(0);</script></body></html>""", encoding="utf-8")
print("wrote", out / "index.html", len(lines), "lines", len(cards), "cards", round(t1, 2), "s")
