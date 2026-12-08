"""Render one paper shot from the shared stage with per-shot values.
  blender -b blender/templates/paper_stage.blend -P blender/templates/shot.py -- OUT W H FRAMES ENGINE SPEC.json
SPEC (JSON, every key optional):
  {"wall": "#F0D2A8", "floor": "#C98B57", "world": ["#3A3046", 0.35],
   "camera": "CAM_mid", "move": {"type": "push|pull|pan|rise|static", "amount": 0.6},
   "sign": {"text": "Got it!", "card": "#FFFDF7", "ink": "#1C1A22", "at": [0, 0.2, 2.0], "in": 10, "out": 80, "size": 0.2},
   "kids": [{"look": "mia", "x": -0.5, "y": 0.75, "s": 1.32, "pose": {"arm_r": 150, "mood": "smile|grin|o|happy"}}],
   "props": "props_kitchen.py",          # this episode's own set pieces (path relative to SPEC)
   "samples": 48}
Preview: env FF_PREVIEW="1,45,90" renders only those frames (check a few stills before the full render)."""
import os, sys, json, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import bpy
import ff3d as K
import paper3d as P

out, w, h, N, extra = K.args()
spec_path = os.path.abspath(extra[0]) if extra else None
S = json.load(open(spec_path)) if spec_path else {}
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = w, h
sc.frame_start, sc.frame_end = 1, max(1, N)
sc.eevee.taa_render_samples = int(os.environ.get("FF_SAMPLES", S.get("samples", 48)))
sc.render.filepath = out + "/f_"

LOOKS = {
    "mia": {"shirt": "#F6B62B", "skin": "#F8D4B6", "hair": "#4A2C1F", "hair_style": "bob", "stripes": "#FFF3D2",
            "collar": "#FFFFFF", "clip": "#E8545A", "brow": "#3A2519", "hair_hi": "#6E4631"},
    "leo": {"shirt": "#3B8FE0", "skin": "#B07650", "hair": "#1D1820", "hair_style": "curly", "hoodie": "#2F76C4",
            "collar": "#2A6AB0", "brow": "#1D1820", "nose": "#93603F", "sole": "#F2B52A"},
}


def recolor(mat_name, hexcol):
    b = bpy.data.materials[mat_name].node_tree.nodes["Principled BSDF"]
    mix = [n for n in bpy.data.materials[mat_name].node_tree.nodes if n.type == "MIX"]
    c = K.hexc(hexcol)
    if mix:  # paper mottling mix: base + darker
        mix[0].inputs[6].default_value = c; mix[0].inputs[7].default_value = tuple(x * 0.86 for x in c[:3]) + (1,)
    else:
        b.inputs["Base Color"].default_value = c


for key, m in (("wall", "M_wall"), ("floor", "M_floor")):
    if key in S:
        recolor(m, S[key])
if "world" in S:
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = K.hexc(S["world"][0]); bg.inputs["Strength"].default_value = S["world"][1]

# camera preset + move
cam = bpy.data.objects[S.get("camera", "CAM_wide")]; sc.camera = cam
if "lens" in S:   # shorter lens = wider view (9:16 frames only see about +-1 unit at the default 38mm)
    cam.data.lens = S["lens"]
mv = S.get("move", {"type": "static"}); a = mv.get("amount", 0.5)
d = {"push": (0, a, 0), "pull": (0, -a, 0), "pan": (a, 0, 0), "rise": (0, 0, a)}.get(mv.get("type"), None)
if d and N > 1:
    p0 = cam.location.copy(); cam.keyframe_insert("location", frame=1)
    cam.location = (p0.x + d[0], p0.y + d[1], p0.z + d[2]); cam.keyframe_insert("location", frame=N)
    K.ease_all()

# sign card
sg = S.get("sign")
if sg:
    bpy.data.collections["SIGN"].hide_render = False
    t = bpy.data.objects["SIGN_text"]; t.data.body = sg.get("text", ""); t.data.size = sg.get("size", 0.2)
    recolor("M_sign", sg.get("card", "#FFFDF7"))
    bpy.data.materials["M_sign_text"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = K.hexc(sg.get("ink", "#1C1A22"))
    r = bpy.data.objects["SIGN_root"]; r.location = sg.get("at", (0, 0.2, 2.0))
    f_in, f_out = sg.get("in", 1), sg.get("out", N)
    for f, s in ((f_in - 6, 0.001), (f_in, 1.0), (f_out, 1.0), (f_out + 6, 0.001)):
        if 1 <= f <= N or s == 1.0:
            r.scale = (s, s, s); r.keyframe_insert("scale", frame=max(1, f))

# kids + episode props go into PROPS
bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children["PROPS"]
HANDS = {}
import anime_kid as AK   # final character design (2026-12-07); "style": "paperkid" keeps the old look
for k in S.get("kids", []):
    pose = dict(k.get("pose", {}))
    if k.get("style") == "paperkid":
        P.PaperKid(k.get("x", 0), k.get("y", 0.75), k.get("s", 1.4), LOOKS[k.get("look", "mia")]).build(**pose)
        continue
    mood = pose.get("mood") or {"laugh": "grin", "o": "o"}.get(pose.get("mouth"), None)
    if pose.get("eyes") == "happy":
        mood = "happy"
    HANDS[k.get("look", "mia")] = AK.build(k.get("look", "mia"), k.get("x", 0), k.get("y", 0.75), k.get("s", 1.4), mood=mood,
             arm_l=pose.get("arm_l", 25), arm_r=pose.get("arm_r"))
if S.get("props"):
    pf = os.path.join(os.path.dirname(spec_path), S["props"])
    g = {"bpy": bpy, "K": K, "P": P, "S": S, "N": N, "sc": sc, "HANDS": HANDS, "__file__": pf}
    exec(compile(open(pf).read(), pf, "exec"), g)

pv = os.environ.get("FF_PREVIEW")
if pv:
    for f in [int(x) for x in pv.split(",")]:
        sc.frame_set(f); sc.render.filepath = f"{out}/preview_{f:04d}.png"
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
