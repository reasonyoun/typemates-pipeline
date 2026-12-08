import bpy, math
from mathutils import Matrix, Vector, Quaternion

NAMES = ["junie", "theo", "mara", "kai", "noor", "rex"]
def arm(i): return bpy.data.objects["Armature" + ("" if i == 0 else ".%03d" % i)]
def face(i): return bpy.data.objects["Face" + ("" if i == 0 else ".%03d" % i)]

def pose_quat(a, bone, axis, deg):
    """Local quaternion that rotates `bone` by deg about a WORLD axis (armature at rest, no parent posing)."""
    pb = a.pose.bones[bone]
    pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
    bpy.context.view_layer.update()
    m0 = pb.matrix.copy()
    head = m0.translation.copy()
    R = Matrix.Rotation(math.radians(deg), 4, axis)
    # armature object has identity rotation assumed
    m1 = Matrix.Translation(head) @ R @ Matrix.Translation(-head) @ m0
    pb.matrix = m1
    bpy.context.view_layer.update()
    q = pb.rotation_quaternion.copy()
    pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
    bpy.context.view_layer.update()
    return q

def arms_down(a, deg=68):
    # T-pose arms along +-X: rotate about world Y so they hang down
    for side, sgn in (("L", 1), ("R", -1)):
        pass
