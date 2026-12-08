"""Paper-diorama kit: everything is cut from coloured card and stacked in real depth.

Handmade feel comes from: jittered cut edges, a lighter paper core on the cut rim, per-sheet colour
mottling + fibre bump, tiny random tilts, and real gaps between layers so a hard-ish key light drops
shadows from each layer onto the one behind.

Coordinates: x = left/right, z = up, y = depth (negative = toward camera). Shapes are drawn in (x, z).
"""
import bpy, bmesh, math, random
from mathutils import Vector
import ff3d as K

RND = random.Random(11)
_M = {}


def paper(color, core=None):
    key = (color, core)
    if key in _M:
        return _M[key]
    c = K.hexc(color)
    m = bpy.data.materials.new("P" + color); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.9
    b.inputs["Subsurface Weight"].default_value = 0.06
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mot = nt.nodes.new("ShaderNodeTexNoise"); mot.inputs["Scale"].default_value = 3.0; mot.inputs["Detail"].default_value = 4
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.inputs["Factor"].default_value = 0.0
    dark = tuple(x * 0.86 for x in c[:3]) + (1,)
    rmp = nt.nodes.new("ShaderNodeMapRange"); rmp.inputs["From Min"].default_value = 0.35; rmp.inputs["From Max"].default_value = 0.65
    rmp.inputs["To Max"].default_value = 0.35
    nt.links.new(tc.outputs["Object"], mot.inputs["Vector"]); nt.links.new(mot.outputs["Fac"], rmp.inputs["Value"])
    nt.links.new(rmp.outputs["Result"], mix.inputs["Factor"])
    mix.inputs[6].default_value = c; mix.inputs[7].default_value = dark
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    fib = nt.nodes.new("ShaderNodeTexNoise"); fib.inputs["Scale"].default_value = 260; fib.inputs["Detail"].default_value = 10
    fib.inputs["Roughness"].default_value = 0.7
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.12; bump.inputs["Distance"].default_value = 0.002
    nt.links.new(tc.outputs["Object"], fib.inputs["Vector"]); nt.links.new(fib.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    _M[key] = m
    return m


def core_mat(color):
    """Cut rim: the paper's lighter inner core."""
    c = K.hexc(color)
    light = tuple(min(1, x * 0.55 + 0.45) for x in c[:3]) + (1,)
    key = ("core", color)
    if key not in _M:
        m = bpy.data.materials.new("Core" + color); m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = light
        b.inputs["Roughness"].default_value = 1.0
        _M[key] = m
    return _M[key]


def _jitter(pts, amt):
    if amt <= 0:
        return pts
    out = []
    n = len(pts); ph = RND.uniform(0, 6.28)
    for i, (x, z) in enumerate(pts):
        # low-frequency wobble + tiny high-frequency nicks, like scissors on card
        j = amt * (0.6 * math.sin(i * 0.9 + ph) + 0.4 * RND.uniform(-1, 1))
        px, pz = pts[(i - 1) % n]; nx, nz = pts[(i + 1) % n]
        tx, tz = nx - px, nz - pz; L = math.hypot(tx, tz) or 1
        out.append((x + j * (-tz / L), z + j * (tx / L)))
    return out


def cut(points, y, color, thick=0.008, jitter=0.0025, tilt=0.6, name="cut", pivot=None, rot=0.0, core=True):
    """One paper piece. `rot` (degrees) spins it in the picture plane around `pivot` (x, z)."""
    pts = _jitter(points, jitter)
    if pivot is not None and rot:
        a = math.radians(rot); cx, cz = pivot
        pts = [(cx + (x - cx) * math.cos(a) - (z - cz) * math.sin(a), cz + (x - cx) * math.sin(a) + (z - cz) * math.cos(a))
               for x, z in pts]
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    vs = [bm.verts.new((x, 0, z)) for x, z in pts]
    try:
        bm.faces.new(vs)
    except ValueError:
        pass
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    o.location.y = y
    o.rotation_euler = (math.radians(RND.uniform(-tilt, tilt)), math.radians(RND.uniform(-tilt, tilt) * 0.5), 0)
    me.materials.append(paper(color))
    if core:
        me.materials.append(core_mat(color))
    sd = o.modifiers.new("t", "SOLIDIFY"); sd.thickness = thick; sd.offset = 0
    sd.use_rim = True; sd.material_offset_rim = 1 if core else 0
    bv = o.modifiers.new("b", "BEVEL"); bv.width = thick * 0.3; bv.segments = 1; bv.limit_method = "ANGLE"
    return o


# ------------------------------------------------------------------ 2D shapes (lists of (x, z))
def circ(cx, cz, r, n=56, sx=1.0, a0=0.0, a1=2 * math.pi, rz=None):
    rz = r if rz is None else rz
    full = abs(a1 - a0) >= 6.28
    k = n if full else n + 1
    return [(cx + sx * r * math.cos(a0 + (a1 - a0) * i / n), cz + rz * math.sin(a0 + (a1 - a0) * i / n)) for i in range(k)]


def rrect(cx, cz, w, h, r, n=8):
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    pts = []
    for (qx, qz, a) in ((cx + w / 2 - r, cz + h / 2 - r, 0), (cx - w / 2 + r, cz + h / 2 - r, 90),
                        (cx - w / 2 + r, cz - h / 2 + r, 180), (cx + w / 2 - r, cz - h / 2 + r, 270)):
        for i in range(n + 1):
            t = math.radians(a + 90 * i / n); pts.append((qx + r * math.cos(t), qz + r * math.sin(t)))
    return pts


def limb(a, b, w, n=10):
    """Rounded stroke from point a to b with width w (arms, legs, cords)."""
    ax, az = a; bx, bz = b
    ang = math.atan2(bz - az, bx - ax); r = w / 2
    pts = []
    for i in range(n + 1):
        t = ang - math.pi / 2 + math.pi * i / n
        pts.append((bx + r * math.cos(t), bz + r * math.sin(t)))
    for i in range(n + 1):
        t = ang + math.pi / 2 + math.pi * i / n
        pts.append((ax + r * math.cos(t), az + r * math.sin(t)))
    return pts


def blob(cx, cz, r, bumps=7, amp=0.18, n=70, sx=1.0, seed=0, a_range=(0, 2 * math.pi)):
    """Scalloped outline (curly hair, clouds, leaves)."""
    rnd = random.Random(seed); ph = rnd.uniform(0, 6)
    pts = []
    for i in range(n):
        t = a_range[0] + (a_range[1] - a_range[0]) * i / n
        rr = r * (1 + amp * abs(math.sin(bumps * t / 2 + ph)))
        pts.append((cx + sx * rr * math.cos(t), cz + rr * math.sin(t)))
    return pts


def wave_rect(x0, x1, ztop, zbot, waves=5, amp=0.03, n=60):
    """Curtain: straight top, wavy sides/bottom."""
    pts = [(x0, ztop), (x1, ztop)]
    for i in range(n + 1):
        z = ztop - (ztop - zbot) * i / n
        pts.append((x1 + amp * 0.3 * math.sin(i / n * waves * math.pi), z))
    for i in range(n + 1):
        x = x1 - (x1 - x0) * i / n
        pts.append((x, zbot + amp * math.sin(i / n * waves * 2 * math.pi)))
    for i in range(n + 1):
        z = zbot + (ztop - zbot) * i / n
        pts.append((x0 + amp * 0.3 * math.sin(i / n * waves * math.pi), z))
    return pts


def leaf(cx, cz, length, width, ang_deg):
    a = math.radians(ang_deg); pts = []
    for i in range(24):
        t = i / 23
        w = width * math.sin(math.pi * t) * (1 - 0.3 * t)
        pts.append((t * length, w / 2))
    for i in range(23, -1, -1):
        t = i / 23
        w = width * math.sin(math.pi * t) * (1 - 0.3 * t)
        pts.append((t * length, -w / 2))
    return [(cx + x * math.cos(a) - z * math.sin(a), cz + x * math.sin(a) + z * math.cos(a)) for x, z in pts]


# ------------------------------------------------------------------ character
class PaperKid:
    """Layered cut-paper kid. Pose with arm angles (degrees from straight down, + = outward/up)."""

    def __init__(self, cx, y, s, look):
        self.cx, self.y, self.s, self.look = cx, y, s, look
        self.d = 0.016 * s   # gap between layers

    def L(self, k):
        return self.y - k * self.d

    def build(self, arm_l=12, arm_r=12, mouth="smile", eyes="open", head_tilt=0.0, hold=None):
        cx, s, lk = self.cx, self.s, self.look
        C = lk["shirt"]; S = lk["skin"]; Hc = lk["hair"]; P = lk.get("pants", "#2F3B57")
        L = self.L
        # legs / shoes (mostly hidden by the table in the bet shot but kept for other shots)
        for x in (-0.075, 0.075):
            cut(limb((cx + x * s, 0.1 * s), (cx + x * s, 0.34 * s), 0.085 * s), L(0), P)
            cut(rrect(cx + x * s + 0.012 * s, 0.045 * s, 0.14 * s, 0.075 * s, 0.035 * s), L(1), "#F7F4EC")
            cut(rrect(cx + x * s + 0.012 * s, 0.018 * s, 0.145 * s, 0.025 * s, 0.012 * s), L(1.6), lk.get("sole", "#E05A47"))
        # arms behind body start at shoulders
        sh_z = 0.64 * s
        hands = []
        for side, ang in ((-1, arm_l), (1, arm_r)):
            a = math.radians(ang)
            sx = cx + side * 0.15 * s
            ex = sx + side * math.sin(a) * 0.3 * s; ez = sh_z - math.cos(a) * 0.3 * s
            up = ang > 90
            k = 5.2 if up else 0.6   # raised arm goes in front of the head layers
            cut(limb((sx, sh_z - 0.02 * s), (ex, ez), 0.085 * s), L(k), C)
            cut(circ(ex + side * math.sin(a) * 0.03 * s, ez - math.cos(a) * 0.03 * s, 0.05 * s), L(k + 0.5), S)
            hands.append((ex + side * math.sin(a) * 0.03 * s, ez - math.cos(a) * 0.03 * s, L(k + 0.5)))
        # torso: t-shirt silhouette with sleeves
        tw, tb, tt = 0.17 * s, 0.30 * s, 0.68 * s
        torso = [(cx - tw, tb), (cx + tw, tb), (cx + tw * 1.02, tt - 0.08 * s), (cx + tw * 0.75, tt), (cx - tw * 0.75, tt),
                 (cx - tw * 1.02, tt - 0.08 * s)]
        cut(rrect(cx, (tb + tt) / 2, 2 * tw, tt - tb, 0.06 * s), L(1), C)
        if lk.get("stripes"):
            for i in range(3):
                cut(rrect(cx, tb + 0.07 * s + i * 0.09 * s, 2 * tw * 0.98, 0.028 * s, 0.01 * s), L(1.6), lk["stripes"], thick=0.004)
        if lk.get("hoodie"):
            cut(rrect(cx, tb + 0.1 * s, 0.2 * s, 0.09 * s, 0.03 * s), L(1.6), lk["hoodie"])          # pocket
            for x in (-0.04, 0.04):
                cut(limb((cx + x * s, tt - 0.02 * s), (cx + x * s, tt - 0.12 * s), 0.014 * s), L(2.2), "#F7F4EC", thick=0.004)
        cut(circ(cx, tt + 0.005 * s, 0.075 * s, a0=math.pi, a1=2 * math.pi, n=24), L(1.5), lk.get("collar", "#FFFFFF"))
        # neck
        cut(rrect(cx, tt + 0.03 * s, 0.07 * s, 0.08 * s, 0.03 * s), L(0.9), S)
        # head group
        hz = 0.93 * s; R = 0.235 * s
        piv = (cx, tt + 0.02 * s)
        rot = head_tilt
        def H(points, k, color, **kw):
            return cut(points, L(k), color, pivot=piv, rot=rot, **kw)
        if lk["hair_style"] == "bob":
            H(rrect(cx, hz - 0.02 * s, R * 2.5, R * 2.35, R * 1.0), 1.2, Hc)                      # back of the bob
        else:
            H(blob(cx, hz + 0.03 * s, R * 1.08, bumps=9, amp=0.16, seed=3), 1.2, Hc)
        for x in (-1, 1):
            H(circ(cx + x * R * 0.97, hz - 0.02 * s, R * 0.19), 1.8, S)                             # ears
        H(circ(cx, hz, R, sx=1.04), 2.2, S)                                                          # face
        if lk["hair_style"] == "bob":
            fr = circ(cx, hz + R * 0.05, R * 1.06, a0=0.2, a1=math.pi - 0.2, n=30)       # over the top, right -> left
            for i in range(9):                                                           # zig-zag fringe, left -> right
                t = i / 8
                fr.append((cx - R * 1.0 + 2 * R * t, hz + R * (0.42 if i % 2 else 0.28)))
            H(fr, 3.0, Hc)
            for x in (-1, 1):
                H(rrect(cx + x * R * 1.0, hz - R * 0.35, R * 0.32, R * 1.3, R * 0.15), 3.0, Hc)         # side locks
            H(limb((cx - R * 0.6, hz + R * 0.95), (cx + R * 0.1, hz + R * 1.05), R * 0.09), 3.5, lk.get("hair_hi", "#6B4630"),
              thick=0.004)
            H(rrect(cx + R * 0.62, hz + R * 0.72, R * 0.34, R * 0.16, R * 0.07), 3.8, lk.get("clip", "#F2545B"))
        else:
            H(blob(cx, hz + R * 0.2, R * 0.95, bumps=9, amp=0.2, seed=5, a_range=(0.25, math.pi - 0.25), n=48)
              + [(cx - R * 0.8, hz + R * 0.42), (cx - R * 0.3, hz + R * 0.55), (cx + R * 0.3, hz + R * 0.5), (cx + R * 0.8, hz + R * 0.42)], 3.0, Hc)
        # face details
        ey = hz - R * 0.02
        for x in (-0.36, 0.36):
            if eyes == "happy":
                H(circ(cx + x * R, ey - R * 0.02, R * 0.11, n=16, a0=0.15, a1=math.pi - 0.15) +
                  circ(cx + x * R, ey - R * 0.02, R * 0.07, n=16, a0=math.pi - 0.15, a1=0.15), 3.2, "#1C1A22", thick=0.004)
            else:
                H(circ(cx + x * R, ey, R * 0.115, sx=0.82), 3.2, "#1C1A22", thick=0.005)
                H(circ(cx + x * R + R * 0.035, ey + R * 0.05, R * 0.04), 3.8, "#FFFFFF", thick=0.003)
            H(limb((cx + x * R - R * 0.1, ey + R * 0.26), (cx + x * R + R * 0.1, ey + R * 0.29 - 0.0 * x), R * 0.045),
              3.2, lk.get("brow", "#3A2519"), thick=0.003)
            H(circ(cx + x * R * 1.6, ey - R * 0.32, R * 0.13, sx=1.2), 3.0, "#F59C93", thick=0.003)
        H(circ(cx, ey - R * 0.15, R * 0.05, sx=1.3), 3.0, lk.get("nose", "#E9A98B"), thick=0.003)
        if mouth == "laugh":
            H(circ(cx, ey - R * 0.36, R * 0.26, n=28, a0=math.pi, a1=2 * math.pi, rz=R * 0.3), 3.2, "#5A1E22", thick=0.004)
            H(circ(cx, ey - R * 0.55, R * 0.12, n=20, a0=math.pi * 1.1, a1=math.pi * 1.9, rz=R * 0.08), 3.7, "#E8707A", thick=0.003)
        elif mouth == "o":
            H(circ(cx, ey - R * 0.42, R * 0.08, sx=0.8), 3.2, "#5A1E22", thick=0.004)
        else:
            H(circ(cx, ey - R * 0.38, R * 0.15, n=24, a0=math.pi * 1.05, a1=math.pi * 1.95, rz=R * 0.1)
              + circ(cx, ey - R * 0.38, R * 0.1, n=24, a0=math.pi * 1.9, a1=math.pi * 1.1, rz=R * 0.05), 3.2, "#5A1E22", thick=0.004)
        self.hands = hands
        return self
