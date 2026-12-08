"""Typemates t001 test render. Run:  blender -b ep_work.blend -P build_ep.py -- [--still N] [--first N]"""
import sys, os, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Quaternion, Matrix
from tm_lib import *

D = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FPS = 15
T = json.load(open(os.path.join(D, "timing.json"), encoding="utf-8"))
beats = T["beats"]; total = T["total"]
NF = int(math.ceil(total * FPS)) + 1
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 720, 1280, 100
sc.render.fps = FPS
try:
    sc.view_settings.view_transform = 'Standard'
except Exception: pass
sc.frame_start, sc.frame_end = 0, NF - 1
sc.render.image_settings.file_format = 'PNG'

# ---------- cafe set ----------
def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
def bg(w):
    return next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")

def box(name, loc, scale, color):
    bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.active_object
    o.name = name; o.scale = scale
    m = bpy.data.materials.new(name); m.use_nodes = True
    bsdf(m).inputs["Base Color"].default_value = color
    o.data.materials.append(m); return o
box("EpFloor", (0, 0.5, -0.05), (9, 6, 0.05), (0.55, 0.38, 0.26, 1))
box("EpWall", (0, 2.2, 2.8), (9, 0.05, 3.0), (0.62, 0.45, 0.30, 1))
box("EpCounter", (-1.6, 1.5, 0.45), (1.7, 0.4, 0.45), (0.35, 0.22, 0.15, 1))
box("EpShelf", (1.5, 2.1, 1.7), (1.3, 0.08, 0.06), (0.30, 0.20, 0.14, 1))
box("EpTable", (2.6, 0.9, 0.38), (0.55, 0.55, 0.04), (0.45, 0.30, 0.20, 1))
for i, x in enumerate((-2.2, 0.3, 2.2)):  # warm pendant lights
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(x, 1.6, 2.9)); o = bpy.context.active_object
    m = bpy.data.materials.new("Glow%d" % i); m.use_nodes = True
    n = bsdf(m); n.inputs["Emission Color"].default_value = (1, 0.8, 0.5, 1); n.inputs["Emission Strength"].default_value = 6
    o.data.materials.append(m)
w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
bg(w).inputs[0].default_value = (0.9, 0.78, 0.6, 1); bg(w).inputs[1].default_value = 0.25
for L in [o for o in bpy.data.objects if o.type == 'LIGHT']: L.hide_render = True
ld = bpy.data.lights.new("EpSun", 'SUN'); ld.energy = 1.1
lo = bpy.data.objects.new("EpSun", ld); sc.collection.objects.link(lo); lo.rotation_euler = (math.radians(55), 0, math.radians(-25))
la = bpy.data.lights.new("EpFill", 'AREA'); la.energy = 250; la.size = 6
lao = bpy.data.objects.new("EpFill", la); sc.collection.objects.link(lao); lao.location = (0, -4, 2.5); lao.rotation_euler = (math.radians(80), 0, 0)

# ---------- cast placement ----------
POS = [(-2.25, 0.25), (-1.35, 0.05), (-0.45, -0.05), (0.45, -0.05), (1.35, 0.05), (2.25, 0.25)]
# order in file: 0 junie 1 theo 2 mara 3 kai 4 noor 5 rex  -> shuffle so the table has a good mix
SLOT = {0: 2, 1: 3, 2: 1, 3: 4, 4: 0, 5: 5}
ARM = {i: arm(i) for i in range(6)}
for i, a in ARM.items():
    a.location = (POS[SLOT[i]][0], POS[SLOT[i]][1], 0); a.rotation_euler = (0, 0, 0)
HEAD = {i: Vector((POS[SLOT[i]][0], POS[SLOT[i]][1], 1.48)) for i in range(6)}
IDX = {n: i for i, n in enumerate(NAMES)}

def F(t): return int(round(t * FPS))
DOWN = {}
TM = {}
for i, a in ARM.items():
    DOWN[i] = {"L": pose_quat(a, "J_Bip_L_UpperArm", "Y", 72), "R": pose_quat(a, "J_Bip_R_UpperArm", "Y", -72)}
    UP = {"L": pose_quat(a, "J_Bip_L_UpperArm", "Y", 40), "R": pose_quat(a, "J_Bip_R_UpperArm", "Y", -40)}
    NOD = {"u": pose_quat(a, "J_Bip_C_Head", "X", 5), "d": pose_quat(a, "J_Bip_C_Head", "X", -3), "n": Quaternion((1, 0, 0, 0))}
    TILT = {"l": pose_quat(a, "J_Bip_C_Head", "Y", 6), "r": pose_quat(a, "J_Bip_C_Head", "Y", -6)}
    TM[i] = (UP, NOD, TILT)

def key_q(a, bone, q, f):
    pb = a.pose.bones[bone]; pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=f)

for i, a in ARM.items():
    for s, b in (("L", "J_Bip_L_UpperArm"), ("R", "J_Bip_R_UpperArm")):
        key_q(a, b, DOWN[i][s], 0)

EXPR = {"junie": ("Fcl_ALL_Fun", .5), "theo": ("Fcl_ALL_Neutral", 0), "mara": ("Fcl_ALL_Angry", .12),
        "kai": ("Fcl_ALL_Sorrow", .2), "noor": ("Fcl_ALL_Joy", .3), "rex": ("Fcl_ALL_Fun", .6)}
SURPRISE = {"hook_2": .55, "theo_4": .8, "theo_2": .3}
VOW = ["Fcl_MTH_A", "Fcl_MTH_I", "Fcl_MTH_U", "Fcl_MTH_E", "Fcl_MTH_O"]
rnd = random.Random(7)
def kb(i): return face(i).data.shape_keys.key_blocks
def keyv(i, name, v, f):
    k = kb(i)[name]; k.value = v; k.keyframe_insert("value", frame=f)

for i in range(6):
    for n in VOW + ["Fcl_ALL_Surprised"]: keyv(i, n, 0, 0)
    e, v = EXPR[NAMES[i]]; keyv(i, e, v, 0)
    f = 20
    while f < NF:  # blinks
        keyv(i, "Fcl_EYE_Close", 0, f - 1); keyv(i, "Fcl_EYE_Close", 1, f); keyv(i, "Fcl_EYE_Close", 0, f + 2)
        f += rnd.randint(40, 70)

cam_d = bpy.data.cameras.new("EpCam"); cam = bpy.data.objects.new("EpCam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.sensor_width = 36; cam_d.sensor_fit = 'HORIZONTAL'

def cam_key(f, loc, lens, rot=(math.pi / 2, 0, 0)):
    cam.location = loc; cam.rotation_euler = rot; cam_d.lens = lens
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f); cam_d.keyframe_insert("lens", frame=f)

for bi, b in enumerate(beats):
    s, e = F(b["start"]), max(F(b["start"] + b["dur"]), F(b["start"]) + 2)
    who = b["voice"]; i = IDX[who]; a = ARM[i]; UP, NOD, TILT = TM[i]
    # --- camera cut ---
    h = HEAD[i]
    if b["id"] == "all_1":
        wide = True
        cam_key(s, (0, -4.6, 1.1), 28); cam_key(e - 1, (0, -4.2, 1.1), 28)
        cam_key_hold = None
    elif b["id"] in ("hook_1", "loop"):
        cam_key(s, (h.x + 0.35, -1.9, 1.22), 70, (math.pi / 2, 0, math.radians(8)))
        cam_key(e - 1, (h.x + 0.2, -1.7, 1.24), 70, (math.pi / 2, 0, math.radians(6)))
    else:
        cam_key(s, (h.x, -2.1, 1.20), 85); cam_key(e - 1, (h.x, -1.75, 1.24), 85)
    # --- speaker performance ---
    # mouth
    f = s
    keyv(i, "Fcl_MTH_Close", 0, s)
    while f < e - 1:
        nm = rnd.choice(VOW); amp = rnd.uniform(.55, .95)
        for n in VOW: keyv(i, n, 0, f) if n != nm else keyv(i, n, amp, f)
        for n in VOW:
            if n != nm: keyv(i, n, 0, f + 1)
        keyv(i, nm, 0.15, f + 1)
        f += 2
    for n in VOW: keyv(i, n, 0, e)
    # surprise
    if b["id"] in SURPRISE:
        keyv(i, "Fcl_ALL_Surprised", 0, s); keyv(i, "Fcl_ALL_Surprised", SURPRISE[b["id"]], s + 2); keyv(i, "Fcl_ALL_Surprised", SURPRISE[b["id"]], e); keyv(i, "Fcl_ALL_Surprised", 0, e + 12)
    # head nod + tilt, gesture
    t = s
    while t < e:
        key_q(a, "J_Bip_C_Head", NOD["n"] if (t - s) % 6 == 0 else NOD["u"], t); t += 3
    key_q(a, "J_Bip_C_Head", TILT["l"] if bi % 2 else TILT["r"], e)
    if b["dur"] > 2.0 or b["id"] in ("theo_2", "kai_1"):
        sd = "R" if bi % 2 else "L"; bone = "J_Bip_%s_UpperArm" % sd
        key_q(a, bone, DOWN[i][sd], s); key_q(a, bone, UP[sd], s + 4); key_q(a, bone, UP[sd], e - 3); key_q(a, bone, DOWN[i][sd], e + 3)
    # listeners: gentle idle, a reaction on the big beats
    for j in range(6):
        if j == i: continue
        aj = ARM[j]; _, NODj, TILTj = TM[j]
        key_q(aj, "J_Bip_C_Head", TILTj["l" if (bi + j) % 2 else "r"], s)

for ob in [cam] + list(ARM.values()):
    if ob.animation_data and ob.animation_data.action:
        pass
# interpolation: camera constant (hard cuts), others linear
def set_interp(idblock, kind):
    ad = idblock.animation_data
    if not ad or not ad.action: return
    try:
        fcs = ad.action.fcurves
    except Exception:
        fcs = []
        for layer in ad.action.layers:
            for strip in layer.strips:
                for cb in strip.channelbags: fcs.extend(cb.fcurves)
    for fc in fcs:
        for kp in fc.keyframe_points: kp.interpolation = kind
set_interp(cam, 'CONSTANT'); set_interp(cam_d, 'CONSTANT')
for i in range(6):
    set_interp(ARM[i], 'LINEAR'); set_interp(face(i).data.shape_keys, 'LINEAR')
# camera push-in: linear within each beat -> rebuild as linear with hold at cut
# (keys: start, end-1 per beat; interpolation constant would kill the push, so use linear and accept 1-frame cut blend)
set_interp(cam, 'LINEAR'); set_interp(cam_d, 'LINEAR')

out = os.path.join(D, "frames"); os.makedirs(out, exist_ok=True)
sc.render.filepath = out + os.sep + "f_"
if "--still" in args:
    sc.frame_set(int(args[args.index("--still") + 1])); sc.render.filepath = os.path.join(D, "still.png"); bpy.ops.render.render(write_still=True)
else:
    if "--first" in args: sc.frame_end = int(args[args.index("--first") + 1])
    sc.render.use_overwrite = False; sc.render.use_placeholder = True   # resume: skip frames already on disk
    bpy.ops.render.render(animation=True)
print("RENDER_DONE")
