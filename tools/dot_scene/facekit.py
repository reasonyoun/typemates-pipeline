# code-drawn expressions on the full-body sheet fronts (B rig textures)
import os, math, numpy as np
from PIL import Image, ImageDraw, ImageFilter
BODY = '/home/user/blrig'; OUT = '/home/user/kit/tex'; os.makedirs(OUT, exist_ok=True)
# mouth (cx, cy, half_w), cover box, eyes boxes (x0,y0,x1,y1)  -- measured on blcut/full/{n}_front.png
F = {
 'Junie': dict(m=(130, 98, 10), cover=(116, 89, 145, 108), eyes=[(104, 71, 122, 84), (138, 71, 157, 84)]),
 'Theo':  dict(m=(109, 87, 7), cover=(99, 82, 119, 93), keep_closed=True, eyes=[(85, 57, 100, 63), (112, 56, 127, 62)]),
 'Mara':  dict(m=(110, 97, 10), cover=[(93, 92), (100, 89), (121, 89), (125, 96), (121, 105), (100, 105), (93, 99)], keep_closed=True, eyes=[(90, 71, 106, 77), (117, 70, 133, 76)]),
 'Kai':   dict(m=(99, 82, 9), cover=(87, 77, 111, 88), keep_closed=True, eyes=[(76, 53, 92, 60), (101, 53, 116, 60)]),
 'Noor':  dict(m=(105, 82, 8), cover=(93, 76, 117, 89), keep_closed=True, eyes=[(85, 53, 100, 60), (112, 53, 128, 60)]),
 'Rex':   dict(m=(107, 77, 12), asym=0.8, tilt=2, cover=[(91, 70), (99, 67), (124, 67), (126, 72), (121, 83), (100, 85), (91, 78)], eyes=[(83, 50, 98, 56), (112, 49, 127, 55)]),
}
DK = (58, 24, 34, 255); TE = (244, 238, 230, 255); TG = (200, 96, 108, 255); WH = (255, 255, 255, 255)
def patch(im, box, dy=0):
    import cv2
    POLY = None
    if isinstance(box, list): POLY = box; xs_ = [p[0] for p in box]; ys_ = [p[1] for p in box]; box = (min(xs_), min(ys_), max(xs_), max(ys_))
    x0, y0, x1, y1 = [int(v) for v in box]
    arr = np.array(im); m = np.zeros(arr.shape[:2], np.uint8)
    mm = Image.new('L', (arr.shape[1], arr.shape[0]), 0)
    (ImageDraw.Draw(mm).polygon(POLY, fill=255) if POLY else ImageDraw.Draw(mm).ellipse((x0, y0, x1, y1), 255)); m = np.array(mm)
    src = arr[..., :3].copy(); ring = (np.array(mm.filter(ImageFilter.MaxFilter(7))) > 0) & (m == 0) & (arr[..., 3] > 200)
    skin = np.median(src[ring], 0) if ring.any() else np.array([200, 160, 140])
    src[arr[..., 3] < 200] = skin
    rp = src[ring].astype(float); lum = rp.mean(1); keep = rp[lum >= np.percentile(lum, 35)] if len(rp) > 10 else rp
    fillc = np.median(keep, 0) if len(keep) else skin
    src2 = src.copy(); src2[ring & (src.astype(float).mean(-1) < np.percentile(lum, 35))] = fillc  # dark ring pixels (smirk ends, hair) don't bleed in
    rgb = cv2.inpaint(np.ascontiguousarray(src2), m, 5, cv2.INPAINT_TELEA)
    soft = np.array(mm.filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)[..., None] / 255
    arr[..., :3] = (rgb * soft + arr[..., :3] * (1 - soft)).astype(np.uint8)
    im.paste(Image.fromarray(arr))
def ss(im, fn, S=4):
    big = Image.new('RGBA', (im.width * S, im.height * S), (0, 0, 0, 0)); fn(ImageDraw.Draw(big), S)
    im.alpha_composite(big.resize(im.size, Image.LANCZOS))
def mouth(im, f, st):
    cx, cy, w = f['m']
    if st == 'closed' and f.get('keep_closed'): return
    patch(im, f['cover'])
    def dr(d, S):
        if st == 'closed':   d.arc(((cx - w) * S, (cy - w * .5) * S, (cx + w) * S, (cy + w * .35) * S), 20, 160, DK, width=int(1.6 * S))
        elif st == 'half':   d.ellipse(((cx - w * .6) * S, (cy - 1.5) * S, (cx + w * .6) * S, (cy + 2.5) * S), DK)
        elif st == 'open':
            h = w * .8; d.ellipse(((cx - w * .85) * S, (cy - h * .35) * S, (cx + w * .85) * S, (cy + h * .65) * S), DK)
            d.chord(((cx - w * .7) * S, (cy - h * .35) * S, (cx + w * .7) * S, (cy + h * .15) * S), 180, 360, TE)
            d.ellipse(((cx - w * .4) * S, (cy + h * .15) * S, (cx + w * .4) * S, (cy + h * .55) * S), TG)
        elif st == 'O':
            d.ellipse(((cx - w * .45) * S, (cy - w * .4) * S, (cx + w * .45) * S, (cy + w * .7) * S), DK)
            d.ellipse(((cx - w * .25) * S, (cy + w * .25) * S, (cx + w * .25) * S, (cy + w * .6) * S), TG)
        elif st == 'frown':  d.arc(((cx - w * .8) * S, (cy) * S, (cx + w * .8) * S, (cy + w * 1.0) * S), 200, 340, DK, width=int(1.6 * S))
        elif st == 'flat':   d.line(((cx - w * .55) * S, (cy + .5) * S, (cx + w * .55) * S, (cy + .5) * S), DK, int(1.6 * S))
        elif st == 'grin':
            d.chord(((cx - w * .95) * S, (cy - w * .45) * S, (cx + w * .95) * S, (cy + w * .75) * S), 0, 180, DK)
            d.chord(((cx - w * .8) * S, (cy - w * .3) * S, (cx + w * .8) * S, (cy + w * .35) * S), 0, 180, TE)
        elif st == 'grit':
            d.rounded_rectangle(((cx - w * .8) * S, (cy - 2) * S, (cx + w * .8) * S, (cy + 3) * S), 2 * S, TE, outline=DK, width=int(1.3 * S))
            d.line(((cx - w * .8) * S, (cy + .5) * S, (cx + w * .8) * S, (cy + .5) * S), DK, int(1 * S))
    if 'asym' not in f and 'tilt' not in f: ss(im, dr); return
    # 3/4 face: squash the far (right) half and tilt to follow the face plane
    S = 4; big = Image.new('RGBA', (im.width * S, im.height * S), (0, 0, 0, 0)); dr(ImageDraw.Draw(big), S)
    X = int(cx * S); r = f.get('asym', 1.0); rh = big.crop((X, 0, big.width, big.height))
    out = Image.new('RGBA', big.size, (0, 0, 0, 0)); out.paste(big.crop((0, 0, X, big.height)), (0, 0))
    out.alpha_composite(rh.resize((max(1, int(rh.width * r)), rh.height), Image.LANCZOS), (X, 0))
    out = out.rotate(f.get('tilt', 0), resample=Image.BICUBIC, center=(cx * S, cy * S))
    im.alpha_composite(out.resize(im.size, Image.LANCZOS))
def eyes(im, f, st):
    E = f['eyes']
    if st == 'blink':
        for (x0, y0, x1, y1) in E:
            patch(im, (x0 - 1, y0 - 1, x1 + 1, y1 + 1), int((y1 - y0) * 1.3))
            ss(im, lambda d, S, b=(x0, y0, x1, y1): d.arc((b[0] * S, (b[1] - (b[3] - b[1]) * .3) * S, b[2] * S, (b[3] + 1) * S), 25, 155, DK, width=int(1.8 * S)))
    if st == 'wide':
        for (x0, y0, x1, y1) in E:
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            ss(im, lambda d, S, cx=cx, cy=cy: (d.ellipse(((cx - 2.2) * S, (cy - 2.2) * S, (cx + 2.2) * S, (cy + 2.2) * S), WH)))
    if st == 'think':
        for i, (x0, y0, x1, y1) in enumerate(E):
            by = y0 - 4
            pts = ((x0, by - 3), (x1, by - 2)) if i == 0 else ((x0, by + 1), (x1, by + 1))
            ss(im, lambda d, S, p=pts: d.line([(p[0][0] * S, p[0][1] * S), (p[1][0] * S, p[1][1] * S)], DK, int(2.2 * S)))
    if st == 'dead':
        for (x0, y0, x1, y1) in E:
            yh = y0 + (y1 - y0) * .45
            patch(im, [(x0 - 1, y0 - 2), (x1 + 1, y0 - 2), (x1 + 1, yh), (x0 - 1, yh)])
            ss(im, lambda d, S, a=(x0, yh, x1): d.line([(a[0] * S, a[1] * S), (a[2] * S, a[1] * S)], DK, int(1.8 * S)))
    if st in ('angry', 'sad'):
        for i, (x0, y0, x1, y1) in enumerate(E):
            inner = x1 if i == 0 else x0; outer = x0 if i == 0 else x1
            by = y0 - 4
            if st == 'angry': pts = ((outer, by - 3), (inner, by + 2))
            else: pts = ((outer, by + 1), (inner, by - 4))
            ss(im, lambda d, S, p=pts: d.line([(p[0][0] * S, p[0][1] * S), (p[1][0] * S, p[1][1] * S)], DK, int(2.4 * S)))
EXPR = {  # name: (eyes, mouth)
 'talk_closed': (None, 'closed'), 'talk_half': (None, 'half'), 'talk_open': (None, 'open'), 'blink': ('blink', 'closed'),
 'surprised': ('wide', 'O'), 'angry': ('angry', 'grit'), 'sad': ('sad', 'frown'),
}
EYES = ['n', 'wide', 'sad', 'think', 'dead', 'blink']
MOUTHS = ['n', 'closed', 'half', 'open', 'O', 'frown', 'flat', 'grin']
def combo(n, base, e, m):
    a = base.copy(); f = dict(F[n])
    if m != 'n':
        if m == 'closed' and f.get('keep_closed'): pass
        else: f.pop('keep_closed', None); mouth(a, f, m)
    if e != 'n': eyes(a, F[n], e)
    return a
def make_combos(n, out='/home/user/kit/combo'):
    os.makedirs(out, exist_ok=True); base = Image.open(f'{BODY}/{n}_body.png').convert('RGBA')
    for e in EYES:
        for m in MOUTHS: combo(n, base, e, m).save(f'{out}/{n}_{e}_{m}.png')
def make(n):
    base = Image.open(f'{BODY}/{n}_body.png').convert('RGBA'); out = {}
    for k, (e, m) in EXPR.items():
        a = base.copy()
        if m: mouth(a, F[n], m)
        if e: eyes(a, F[n], e)
        a.save(f'{OUT}/{n}_body_{k}.png'); out[k] = a
    return out
if __name__ == '__main__':
    import sys
    sys.path.insert(0, '/home/user/rig'); from joints import J
    rows = []
    for n in F:
        o = make(n); hx, hy = J[n]['head']; box = (hx - 45, max(0, hy - 25), hx + 45, hy + 65)
        row = []
        for k in EXPR:
            bg = Image.new('RGBA', o[k].size, (120, 120, 120, 255)); bg.alpha_composite(o[k]); row.append(bg.crop(box).resize((180, 180), Image.LANCZOS))
        rows.append(row)
    c = Image.new('RGB', (180 * len(EXPR), 180 * len(rows)))
    for r, row in enumerate(rows):
        for i, im in enumerate(row): c.paste(im.convert('RGB'), (i * 180, r * 180))
    c.save('/tmp/kit.png'); print(c.size)
