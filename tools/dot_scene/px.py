# pixelize e001 renders: body pose frames + face patches (diff vs rest inside the face box)
import sys, os, json, glob, numpy as np
sys.path.insert(0, '/home/user/rig'); sys.path.insert(0, '/home/user/kit')
from anim3 import pixelize, TH
from PIL import Image
exec(open('/home/user/kit/facekit.py').read().split("if __name__")[0].split("DK = ")[0])  # F dict
HR = '/home/user/e001/hr'; O = '/home/user/e001/px'; os.makedirs(f'{O}/face', exist_ok=True)
meta = {}
for n in ['Junie', 'Theo', 'Mara', 'Kai', 'Noor', 'Rex']:
    rest = Image.open(f'{HR}/{n}_rest_0.png').convert('RGBA'); H0 = rest.height
    th = round(TH * H0 / (H0 - 70)); f = th / H0
    rp, pal = pixelize(rest, th); rp.save(f'{O}/{n}_rest_0.png'); R = np.array(rp)
    for p in sorted(glob.glob(f'{HR}/{n}_*_*.png')):
        q, _ = pixelize(Image.open(p).convert('RGBA'), th, pal); q.save(f'{O}/{os.path.basename(p)}')
    # face box in pixel coords (eyes + mouth, padded) ; body texture coords + PADL/PADT
    fx = F[n]; xs = [e[0] for e in fx['eyes']] + [e[2] for e in fx['eyes']] + [fx['m'][0] - fx['m'][2] - 3, fx['m'][0] + fx['m'][2] + 3]
    ys = [e[1] - 10 for e in fx['eyes']] + [fx['m'][1] + fx['m'][2] + 2]
    x0, x1 = int((min(xs) + 130) * f), int((max(xs) + 130) * f) + 3; y0, y1 = int((min(ys) + 60) * f), int((max(ys) + 60) * f) + 3
    for p in sorted(glob.glob(f'{HR}/face/{n}_*.png')):
        q, _ = pixelize(Image.open(p).convert('RGBA'), th, pal); A = np.array(q)
        d = np.zeros(A.shape[:2], bool); d[y0:y1, x0:x1] = (A[y0:y1, x0:x1] != R[y0:y1, x0:x1]).any(-1)
        out = np.zeros_like(A); out[d] = A[d]
        Image.fromarray(out).save(f'{O}/face/{os.path.basename(p)}')
    hj = json.load(open(f'{HR}/{n}_hands.json'))
    meta[n] = {k: [[round(x * f + 1, 1), round(y * f + 1, 1)] for x, y in v] for k, v in hj.items()}
    print(n, 'faces', len(glob.glob(f'{HR}/face/{n}_*.png')))
json.dump(meta, open(f'{O}/hands.json', 'w'))
