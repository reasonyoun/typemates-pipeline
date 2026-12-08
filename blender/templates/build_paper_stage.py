"""Builds the reusable paper-diorama stage: blender/templates/paper_stage.blend.
Run once (or after changing this file):  blender -b -P blender/templates/build_paper_stage.py
The .blend holds only the parts every paper shot shares: render settings, lights, cameras, a backdrop
whose colours are swapped per shot, and a hidden paper sign card. Set pieces stay unique per episode
(props script), so episodes don't turn into one template with the topic swapped (YPP repetition risk)."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import bpy
import ff3d as K
import paper3d as P
from paper3d import cut, rrect

sc = K.setup("/tmp/ff_stage", 720, 1280, 1, samples=48)
e = sc.eevee
e.use_soft_shadows = True; e.shadow_cube_size = "2048"; e.shadow_cascade_size = "4096"
e.use_shadow_high_bitdepth = True; e.gtao_distance = 0.25; e.gtao_factor = 1.6; e.bloom_intensity = 0.04
K.world(sc, K.hexc("#3A3046"), 0.35)
sc.world.name = "STAGE_world"


def coll(name):
    c = bpy.data.collections.new(name); sc.collection.children.link(c)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[name]
    return c


def named_mat(o, name):
    """Give the backdrop its own material so shot.py can recolour it without touching shared paper mats."""
    m = o.data.materials[0].copy(); m.name = name; o.data.materials[0] = m


coll("STAGE")
wall = cut(rrect(0, 2.2, 8, 5.2, 0.01), 2.9, "#F0D2A8", jitter=0, tilt=0, name="STAGE_wall"); named_mat(wall, "M_wall")
floor = cut(rrect(0, -0.2, 8, 0.9, 0.01), 0.0, "#C98B57", jitter=0, tilt=0, name="STAGE_floor")
floor.rotation_euler.x = math.radians(90); floor.location = (0, 1.2, 0.0); floor.scale.z = 4.0; named_mat(floor, "M_floor")

coll("LIGHTS")
key = K.area("Key", (-2.4, -3.2, 4.2), (0, 1.0, 1.3), 900, 0.6, K.hexc("#FFE2BE"))
key.data.use_contact_shadow = True; key.data.contact_shadow_distance = 0.1
K.area("Fill", (3.0, -3.5, 1.8), (0, 1.0, 1.2), 160, 5.0, K.hexc("#B9C8FF"))
K.area("Rim", (0.0, 3.5, 3.5), (0, 0.5, 1.2), 120, 2.0, K.hexc("#FFF4E0"))

coll("CAMS")
PRESETS = {  # name: (location, target, lens)
    "CAM_wide":  ((0.3, -3.6, 1.05), (0.05, 0.8, 1.35), 38),
    "CAM_mid":   ((0.1, -2.4, 1.25), (0.0, 0.8, 1.3), 45),
    "CAM_close": ((0.0, -1.5, 1.45), (0.0, 0.8, 1.45), 60),
    "CAM_top":   ((0.0, -1.2, 4.2), (0.0, 0.9, 0.6), 35),
}
for n, (loc, tgt, lens) in PRESETS.items():
    o, t = K.camera(loc, tgt, lens=lens)
    o.name = n; o.data.name = n; t.name = n + "_target"
    o.data.dof.use_dof = True; o.data.dof.focus_object = t; o.data.dof.aperture_fstop = 2.4
sc.camera = bpy.data.objects["CAM_wide"]

coll("SIGN")  # paper sign card for in-scene words ("Got it!", "0.006 s"); hidden unless a shot uses it
card = cut(rrect(0, 0, 1.4, 0.42, 0.06), 0, "#FFFDF7", tilt=0, jitter=0.002, name="SIGN_card"); named_mat(card, "M_sign")
bpy.ops.object.text_add(location=(0, -0.012, 0)); txt = bpy.context.object
txt.name = "SIGN_text"; txt.data.body = "Text"; txt.data.align_x = "CENTER"; txt.data.align_y = "CENTER"
txt.data.size = 0.2; txt.data.extrude = 0.003; txt.rotation_euler.x = math.radians(90)
mt = bpy.data.materials.new("M_sign_text"); mt.use_nodes = True
mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = K.hexc("#1C1A22"); txt.data.materials.append(mt)
root = K.empty("SIGN_root", (0, 0.2, 2.6)); card.parent = root; txt.parent = root
bpy.data.collections["SIGN"].hide_render = True

coll("PROPS")  # episode set pieces land here
out = os.path.join(HERE, "paper_stage.blend")
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print("saved", out)
