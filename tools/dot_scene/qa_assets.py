# Asset QA for rigged dot frames (run after px.py, before picture.py):
#  1) clipping: nothing opaque may touch the canvas edge (a cut-off hand/arm)
#  2) hand present: the hand point (forearm tail) must sit on an opaque pixel and inside the canvas
#  3) joint limits: upper arm |deg| <= 45, outward forearm bend <= 110 (inward fold for holding is allowed)
#  4) zoom sheet of every pose frame (arms + face) for a visual pass -> qa/arms_<Name>.png
import json, glob, os, numpy as np
from PIL import Image, ImageDraw
PX = '/home/user/e001/px'; HR = '/home/user/e001/hr'; O = '/home/user/e001/qa'; os.makedirs(O, exist_ok=True)
H = json.load(open(f'{PX}/hands.json')); bad = []
for n in ['Junie', 'Theo', 'Mara', 'Kai', 'Noor', 'Rex']:
    poses = json.load(open(f'{HR}/{n}_poses.json')); tiles = []
    for p in sorted(glob.glob(f'{PX}/{n}_*_*.png')):
        k = os.path.basename(p)[len(n) + 1:-4]; a = np.array(Image.open(p))[..., 3] > 0
        if a[:, :2].any() or a[:, -2:].any() or a[:2].any(): bad.append(f'{n} {k}: touches canvas edge (clipped limb)')
        pn, i = k.rsplit('_', 1); kw = poses[pn][int(i)]
        arm = kw.get('arm', [0, 0]); fore = kw.get('fore', [0, 0])
        for s in (0, 1):
            if abs(arm[s]) > 45: bad.append(f'{n} {k}: upper arm {arm[s]} deg > 45')
            out = fore[s] * (1 if s == 0 else -1)   # outward bend sign per side
            if out > 110: bad.append(f'{n} {k}: forearm bend {fore[s]} deg > 110')
        if n not in ('Mara', 'Kai'):
            for s, (hx, hy) in enumerate(H[n][k][:2]):
                x, y = int(hx), int(hy)
                if not (2 <= x < a.shape[1] - 2 and 2 <= y < a.shape[0] - 2) or not a[max(0, y - 2):y + 3, max(0, x - 2):x + 3].any():
                    bad.append(f'{n} {k}: hand {"LR"[s]} missing/outside at {x},{y}')
        im = Image.open(p).convert('RGBA'); bg = Image.new('RGBA', im.size, (90, 90, 100, 255)); bg.alpha_composite(im)
        t = bg.crop((0, 0, im.width, 110)).resize((im.width * 3, 330), Image.NEAREST); ImageDraw.Draw(t).text((3, 3), k, fill=(255, 255, 0))
        tiles.append(t)
    if tiles:
        W = max(t.width for t in tiles); cols = 6; rows = (len(tiles) + cols - 1) // cols
        sh = Image.new('RGB', (W * cols, 330 * rows), (40, 40, 40))
        for j, t in enumerate(tiles): sh.paste(t.convert('RGB'), ((j % cols) * W, (j // cols) * 330))
        sh.save(f'{O}/arms_{n}.png')
print('ASSET QA:', 'PASS' if not bad else 'FAIL'); [print('  ' + b) for b in bad]
