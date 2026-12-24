# e001 assets on the B rig: CHAR=<name> python3 render.py
#  1) rest pose with every face combo (eyes x mouth) -> faces patched in at pixel level later
#  2) body pose clips with head/spine fixed (face stays at rest position), base texture
import os, sys, json, math, glob
src = open('/home/user/blrig/blrig.py').read().split("if __name__ == '__main__':")[0].replace('PADL, PADT, PADR, PADB = 70, 60, 70, 10', 'PADL, PADT, PADR, PADB = %s, 60, %s, 10' % (os.environ.get('PAD', '130'), os.environ.get('PAD', '130')))
assert 'PADL, PADT, PADR, PADB = ' + os.environ.get('PAD', '130') in src
os.environ['OUT'] = '/home/user/e001/hr'; exec(src)
CL = N in ('Mara', 'Kai')
def talkkw(i):
    k = min(1, i / 2); w = math.sin(i * math.pi / 2)
    if CL: return dict(shrug=6 * k + 2 * w, hands=10 * k, arm=(6 * k, -6 * k))
    if N == 'Theo': return dict(arm=(10 * k + 3 * w, -2), shrug=3 * k)
    if N in ('Noor', 'Junie'): return dict(arm=(2, -10 * k), fore=(0, -18 * k + 6 * w))
    return dict(arm=(2, -12 * k), fore=(0, -28 * k + 8 * w))
POSES = {'rest': [dict()], 'talk': [talkkw(i) for i in range(8)]}
if not CL:
    POSES['react'] = [dict(arm=(8, -8), fore=(-70, 70), leg=(-3, 3))] if N == 'Junie' else [dict(arm=(14, -14), fore=(-12, 12), leg=(-3, 3))]
    POSES['handup'] = [dict(arm=(2, -18), fore=(0, -60))] if N == 'Junie' else [dict(arm=(2, -30), fore=(0, -80))]
    POSES['hold'] = [dict(arm=(2, -12), fore=(0, 140))]
    POSES['reach'] = [dict(arm=(2, -40), fore=(0, 20))]
if N == 'Junie':
    POSES['wide'] = [dict(arm=(22, -22), fore=(45, -45))]
    W_ = []
    for i in range(12):
        ph = i / 6 * 2 * math.pi; s_ = math.sin(ph)
        W_.append(dict(leg=(3 * s_, 3 * s_), knee=(-6 * max(0, s_), 6 * max(0, -s_)), lift=(10 * max(0, s_), 10 * max(0, -s_)), arm=(-10 * s_, -10 * s_)))
    POSES['walk'] = W_
def px(v): return [round(v.x / S + W / 2 + PADL, 1), round(H - v.z / S + PADT, 1)]
tex = next(nd for nd in bpy.data.materials['body'].node_tree.nodes if nd.type == 'TEX_IMAGE'); BASE = tex.image
ONLY = os.environ.get('ONLY')
mp = f'{OUT}/{N}_hands.json'; meta = json.load(open(mp)) if ONLY and os.path.exists(mp) else {}
for pn, frames in POSES.items():
    if ONLY and pn != ONLY: continue
    for i, kw in enumerate(frames):
        setp(**{('arm_' if a == 'arm' else a): b for a, b in kw.items()})
        meta[f'{pn}_{i}'] = [px(arm.matrix_world @ arm.pose.bones[b].tail) for b in ('foL', 'foR', 'head')]
        sc.render.filepath = f'{OUT}/{N}_{pn}_{i}.png'; bpy.ops.render.render(write_still=True)
json.dump(meta, open(mp, 'w'))
setp()
for p in ([] if ONLY else sorted(glob.glob(f'/home/user/kit/combo/{N}_*.png'))):
    tex.image = bpy.data.images.load(p)
    sc.render.filepath = f'{OUT}/face/{os.path.basename(p)}'; bpy.ops.render.render(write_still=True)
json.dump({k: v for k, v in [(p, f) for p, f in POSES.items()]}, open(f'{OUT}/{N}_poses.json', 'w'), default=list)
print('DONE', N)
