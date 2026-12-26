# e001 "bread test" picture: dot B rig cast in the Gemini cafe, one camera per beat, lip sync from the voice track
import json, os, subprocess, math, numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
PX = '/home/user/e001/px'; E = os.environ.get('E', '/mnt/project-files/typemates/e001_out'); OUT = os.environ.get('OUTD', '/home/user/e001/out'); os.makedirs(f'{OUT}/f', exist_ok=True)
T = json.load(open(f'{E}/timing.json')); BEATS = T['beats']; TOTAL = T['total']
HANDS = json.load(open(f'{PX}/hands.json'))
FPS = 30; VW, VH = 1080, 1920
BG = Image.open('/home/user/ep/bg/cafe_px.png').convert('RGBA'); WW, WH = BG.size
FG = Image.new('RGBA', BG.size, (0, 0, 0, 0)); FG.paste(BG.crop((403, 183, WW, WH)), (403, 183))   # counter in front of Noor
# ---- voice envelope -> mouth openness
y, sr = sf.read(f'{E}/narration.wav', always_2d=False); y = y if y.ndim == 1 else y.mean(1)
hop = sr // FPS; RMS = np.array([np.sqrt(np.mean(y[i * hop:(i + 1) * hop] ** 2)) for i in range(len(y) // hop + 1)])
RMS = np.convolve(RMS, [0.25, 0.5, 0.25], 'same'); REF = np.percentile(RMS[RMS > 0.005], 80)
def level(t):
    i = min(len(RMS) - 1, int(t * FPS)); r = RMS[i] / REF
    return 0 if r < 0.12 else 1 if r < 0.45 else 2 if r < 0.8 else 3
# ---- cast layout (body centre x, feet y); seated = lower behind the table
POS = {'theo': (212, 322), 'junie': (292, 286), 'rex': (372, 286), 'noor': (474, 274)}
NAME = {k: k.capitalize() for k in POS}
BOT, BCX = {}, {}
for _w in POS:   # body bottom row and body centre column, measured on the rest frame (canvas padding independent)
    _a = np.array(Image.open(f'{PX}/{_w.capitalize()}_rest_0.png'))[..., 3] > 0
    _ys = np.where(_a.any(1))[0]; _xs = np.where(_a[_ys[0]:_ys[0] + 40].any(0))[0]
    BOT[_w] = int(_ys[-1]); BCX[_w.capitalize()] = int((_xs[0] + _xs[-1]) / 2)
def face_y(w): return POS[w][1] - BOT[w] + 31
CACHE = {}
def img(p):
    if p not in CACHE: CACHE[p] = Image.open(p).convert('RGBA') if os.path.exists(p) else None
    return CACHE[p]
# ---- per-beat direction: pose, expression (eyes, silent mouth), camera
D = {
 'hook_1':  dict(cam=('med', 'junie'), then=(2.4, ('phone',)), chat=('bell', 2.4), pose={'junie': 'hold'}, prop={'junie': 'phone'}, face={'junie': ('wide', 'grin')}),
 'theo_1':  dict(cam=('med', 'theo'), face={'theo': ('n', 'flat')}, face2={'theo': ('think', 'flat')}, stamp=('Q', 'theo'), stamp_at=0.35),
 'junie_1': dict(cam=('two', 292), solo='junie', pose={'junie': 'wide'}, face={'junie': ('n', 'grin')}),
 'theo_2':  dict(cam=('close', 'theo'), face={'theo': ('think', 'flat')}),
 'junie_2': dict(cam=('med', 'junie', 4), solo='junie', pose={'junie': 'hold'}, prop={'junie': 'phone'}, face={'junie': ('n', 'grin')}, bell=1.2),
 'rex_1':   dict(cam=('med', 'rex', 16), pose={'rex': 'handup'}, face={'rex': ('n', 'grin')}),
 'noor_1':  dict(cam=('med', 'noor', -10), face={'noor': ('n', 'closed')}, cup=True),
 'theo_3':  dict(cam=('close', 'theo'), face={'theo': ('dead', 'flat')}, cupdone=True),
 'theo_4':  dict(cam=('med', 'theo'), pose={'theo': 'hold'}, prop={'theo': 'phone'}, face={'theo': ('n', 'grin')}, cupdone=True, freeze=0.6),
}
SPEAK = {b['id']: (D[b['id']].get('chorus') or [b['voice']]) for b in BEATS}
SE = {}
def speech_end(b):
    if b['id'] not in SE:
        fr = [f for f in range(int(b['start'] * FPS), int((b['start'] + b['dur']) * FPS)) if level(f / FPS) > 0]
        SE[b['id']] = (fr[-1] / FPS + 0.05) if fr else b['start'] + b['dur']
    return SE[b['id']]
PHASE = {'junie': 0, 'theo': 3, 'mara': 5, 'kai': 1, 'noor': 6, 'rex': 2}
def hoff(n, body):   # frames rendered on a wider canvas: shift so the head lands where it is on the rest frame
    k = body if body in HANDS[n] else 'rest_0'
    return int(round(HANDS[n][k][2][0] - HANDS[n]['rest_0'][2][0])), int(round(HANDS[n][k][2][1] - HANDS[n]['rest_0'][2][1]))
def sprite(who, b, t):
    n = NAME[who]; d = D[b['id']]; tb = t - b['start']; talking = who in SPEAK[b['id']]
    lv = level(t) if talking and tb < b['dur'] - b.get('pad', 0.1) + 0.05 else 0
    pose = d.get('pose', {}).get(who)
    if d.get('walk') and who == 'junie' and tb < 1.0: body, key = f'walk_{int(tb * 12) % 12}', None
    elif pose: body = f'{pose}_0'
    elif talking and lv: body = f'talk_{min(7, int(tb * 8)) if tb < 1 else 2 + int(tb * 8) % 6}'
    else: body = 'rest_0'
    im = img(f'{PX}/{n}_{body}.png') or img(f'{PX}/{n}_rest_0.png')
    eyes, sil = d.get('face', {}).get(who, ('n', 'n'))
    if 'face2' in d and who in d['face2'] and tb > b['dur'] * 0.5: eyes, sil = d['face2'][who]
    if eyes == 'n' and int((t + PHASE[who] * 0.7) * 10) % 37 == 0: eyes = 'blink'
    mouth = sil if lv == 0 else ['closed', 'closed', 'half', 'open'][lv]
    fc = img(f'{PX}/face/{n}_{eyes}_{mouth}.png')
    if fc is not None:
        dx, dy = hoff(n, body); im = im.copy(); tmp = Image.new('RGBA', im.size, (0, 0, 0, 0)); tmp.paste(fc, (dx, dy)); im.alpha_composite(tmp)
    return im, body
# ---- props & stamps
def mk(w, h, fn):
    p = Image.new('RGBA', (w, h), (0, 0, 0, 0)); fn(ImageDraw.Draw(p)); return p
PHONE = mk(11, 18, lambda d: (d.rounded_rectangle([0, 0, 10, 17], 2, fill=(40, 36, 48)), d.rectangle([1, 2, 9, 15], fill=(255, 214, 120)),
                               d.rectangle([3, 6, 7, 11], fill=(214, 71, 107)), d.rectangle([4, 12, 6, 13], fill=(250, 246, 236))))
def bag(d):
    d.polygon([(2, 6), (15, 6), (16, 22), (1, 22)], fill=(196, 150, 96)); d.line([(2, 6), (15, 6)], fill=(160, 116, 70), width=1)
    d.line([(1, 22), (16, 22)], fill=(150, 108, 64)); d.rectangle([5, 12, 12, 15], fill=(236, 212, 170))
    d.rounded_rectangle([4, 0, 8, 8], 2, fill=(214, 150, 70), outline=(150, 92, 40)); d.rounded_rectangle([9, 1, 13, 8], 2, fill=(226, 166, 84), outline=(150, 92, 40))
BAG = mk(18, 23, bag)
CUP = mk(9, 8, lambda d: (d.rectangle([1, 1, 6, 7], fill=(246, 240, 230), outline=(120, 90, 70)), d.rectangle([7, 3, 8, 5], outline=(120, 90, 70)),
                           d.line([(2, 2), (5, 2)], fill=(150, 100, 60))))
TEA = mk(14, 11, lambda d: (d.ellipse([0, 8, 13, 10], fill=(236, 230, 220), outline=(120, 90, 70)), d.rounded_rectangle([2, 1, 10, 9], 2, fill=(246, 240, 230), outline=(120, 90, 70)),
                             d.line([(3, 2), (9, 2)], fill=(170, 110, 70)), d.arc([8, 3, 13, 7], 270, 90, fill=(120, 90, 70))))
LAPTOP = mk(30, 19, lambda d: (d.rectangle([2, 0, 27, 15], fill=(150, 156, 168), outline=(70, 72, 84)), d.ellipse([12, 5, 17, 10], fill=(200, 204, 214)),
                                d.rectangle([0, 15, 29, 18], fill=(110, 114, 126))))
def table(d):
    d.rounded_rectangle([0, 0, 213, 12], 5, fill=(150, 96, 56), outline=(92, 58, 34)); d.line([(3, 3), (210, 3)], fill=(176, 120, 72))
    d.rectangle([2, 12, 211, 17], fill=(120, 76, 44)); d.line([(2, 17), (211, 17)], fill=(80, 50, 30))
    for x in (30, 176): d.rectangle([x, 18, x + 7, 64], fill=(92, 58, 34)); d.rectangle([x + 2, 18, x + 3, 64], fill=(120, 78, 46))
TABLE = mk(214, 66, table)
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def stamp(kind):
    s = Image.new('RGBA', (40, 40), (0, 0, 0, 0)); d = ImageDraw.Draw(s)
    col = {'T': (40, 150, 230), 'TF': (150, 110, 230), 'F': (236, 72, 120), 'Q': (120, 120, 130)}.get(kind, (255, 200, 40))
    if kind == 'WIN':
        for (x, y, r) in [(20, 18, 12), (7, 8, 5), (33, 30, 6), (31, 6, 4)]:
            d.polygon([(x, y - r), (x + r * .3, y - r * .3), (x + r, y), (x + r * .3, y + r * .3), (x, y + r), (x - r * .3, y + r * .3), (x - r, y), (x - r * .3, y - r * .3)], fill=(255, 214, 60), outline=(170, 110, 20))
        return s
    d.ellipse([1, 1, 38, 38], fill=(255, 250, 240), outline=col, width=3)
    fnt = ImageFont.truetype(FONT, 22 if kind != 'TF' else 15)
    txt = {'T': 'T', 'F': 'F', 'Q': '?', 'TF': 'T|F'}[kind]
    bb = d.textbbox((0, 0), txt, font=fnt); d.text((20 - (bb[2] + bb[0]) / 2, 19 - (bb[3] + bb[1]) / 2), txt, font=fnt, fill=col)
    if kind == 'F': d.polygon([(30, 9), (33, 6), (36, 9), (33, 13)], fill=(236, 72, 120)); d.polygon([(30, 9), (27, 6), (24, 9), (27, 13)], fill=(236, 72, 120))
    return s
STAMPS = {k: stamp(k) for k in ['T', 'TF', 'F', 'Q', 'WIN']}
def world(b, t):
    d = D[b['id']]; tb = t - b['start']; c = BG.copy()
    order = ['noor', 'rex', 'theo', 'junie']
    for who in order:
        if d.get('solo') and who != d['solo']: continue
        im, body = sprite(who, b, t); n = NAME[who]; cx, fy = POS[who]
        if who == 'junie' and d.get('walk') and tb < 1.0: cx = cx + int(60 * (1 - tb))
        bob = 1 if (int(t * 2 + PHASE[who]) % 2 and body == 'rest_0') else 0
        se = speech_end(b) - b['start']
        if who in SPEAK[b['id']] and se < tb < se + 0.5: bob = 2 if int((tb - se) * 8) % 2 == 0 else 0   # nod in the pause
        jump = -int(14 * math.sin(min(1, tb / 0.35) * math.pi)) if d.get('jump') and who == 'junie' and tb < 0.35 else 0
        ox, oy = hoff(n, body); x = cx - BCX[n] - ox; y = fy - BOT[who] + bob + jump - oy
        if d.get('wave') and who == 'junie': y += 0; x += (1 if int(tb * 4) % 2 else 0)
        c.alpha_composite(im, (x, y))
        pr = d.get('prop', {}).get(who)
        if pr and body.split('_')[0] in ('hold', 'handup'):
            hx, hy = HANDS[n][body][1]; P = {'phone': PHONE, 'cake': CAKE, 'cal': CALP}.get(pr, BAG)
            jx = (1 if int(tb * 30) % 2 else -1) if (who == 'junie' and 'buzz' in d and d['buzz'] <= tb < d['buzz'] + 0.6) else 0
            c.alpha_composite(P, (int(x + hx - P.width / 2) + jx, int(y + hy - P.height + 4)))
            if jx and (who == 'junie'):
                g_ = ImageDraw.Draw(c); bx, by = int(x + hx + P.width / 2) + 2, int(y + hy - P.height / 2)
                g_.line([(bx, by - 3), (bx + 2, by)], fill=(255, 255, 255)); g_.line([(bx, by + 3), (bx + 2, by)], fill=(255, 255, 255))
        if who == 'noor': c.alpha_composite(FG)
        if who == 'theo':   # table in front of Theo and Kai (drawn after Theo, Kai drawn over table edge then table again)
            pass
    # table covers both seated characters' legs
    c.alpha_composite(TABLE, (138, 238))
    lc = 0.5 if d.get('laptop_half') and 'laptop_close' not in d else (min(0.5, max(0, (tb - b['dur'] * d['laptop_close']) / 0.6)) if 'laptop_close' in d else 0)
    lap = LAPTOP if lc < 1 else LAPTOP_SHUT
    if 0 < lc < 1: lap = LAPTOP.resize((30, max(4, int(19 * (1 - lc)))), Image.NEAREST)
    if not d.get('solo'): c.alpha_composite(lap, (198, 238 - lap.height + 1))
    c.alpha_composite(DESKCAL, (262, 239 - DESKCAL.height))
    if d.get('planner'):
        hx, hy = HANDS['Mara']['rest_0'][0]; hx2, hy2 = HANDS['Mara']['rest_0'][1]; mx = POS['mara'][0] - BCX['Mara']; my = POS['mara'][1] - BOT['mara']
        px_, py_ = int(mx + (hx + hx2) / 2 - 7), int(my + (hy + hy2) / 2 - 15); c.alpha_composite(PLANNER, (px_, py_))
        if 'pcheck' in d and tb >= b['dur'] * d['pcheck']:
            k = min(1, (tb - b['dur'] * d['pcheck']) / 0.15); g = PCHECK if k >= 1 else PCHECK.resize((14, 14), Image.NEAREST)
            c.alpha_composite(g, (px_ + 7 - g.width // 2 + 4, py_ + 9 - g.height // 2))

    c = Image.alpha_composite(c, Image.new('RGBA', c.size, (255, 236, 200, 10)))   # afternoon light
    # Noor's cup slides toward the room
    k = 0 if not (d.get('cup') or d.get('cupdone')) else (1 if d.get('cupdone') else min(1, max(0, (tb - 0.8) / 0.6)))
    c.alpha_composite(TEA, (int(486 - 22 * k), 182))
    return c
def mk_tree(d):
    for k, (y0, w) in enumerate([(0, 6), (6, 10), (13, 14), (21, 18), (29, 22)]):
        d.polygon([(24, y0), (24 - w, y0 + 11), (24 + w, y0 + 11)], fill=(52, 120, 70), outline=(30, 80, 46))
    d.rectangle([21, 41, 27, 47], fill=(120, 78, 46)); d.rectangle([17, 47, 31, 53], fill=(196, 60, 60), outline=(120, 30, 30))
    for (x, y, c_) in [(20, 12, (255, 214, 90)), (29, 20, (255, 90, 90)), (17, 28, (120, 170, 255)), (32, 34, (255, 214, 90)), (22, 37, (255, 90, 90))]: d.rectangle([x, y, x + 1, y + 1], fill=c_)
    d.polygon([(24, -1), (26, 3), (22, 3)], fill=(255, 220, 80))
TREE = mk(49, 54, mk_tree)
def mk_cal(d, w, h):
    d.rectangle([0, 0, w - 1, h - 1], fill=(250, 246, 236), outline=(110, 80, 60)); d.rectangle([0, 0, w - 1, 5], fill=(206, 56, 56))
    for yy in range(8, h - 2, 3):
        for xx in range(2, w - 2, 3): d.point((xx, yy), fill=(150, 140, 130))
    d.rectangle([2, 8, 3, 9], fill=(206, 56, 56))
CALW = mk(18, 22, lambda d: (mk_cal(d, 18, 22), d.point((8, -1), fill=(80, 60, 40))))
CALP = mk(12, 14, lambda d: mk_cal(d, 12, 14))
def mk_pc(d):
    d.ellipse([0, 0, 10, 10], fill=(70, 180, 90), outline=(30, 110, 50)); d.line([(3, 5), (5, 7), (8, 3)], fill=(255, 255, 255), width=1)
PCHECK = mk(11, 11, mk_pc)
DIG = {'1': ['010', '110', '010', '010', '111'], '2': ['111', '001', '111', '100', '111'], '3': ['111', '001', '111', '001', '111']}
def mk_desk(d):
    d.polygon([(2, 21), (4, 0), (18, 0), (20, 21)], fill=(150, 110, 80)); d.rectangle([3, 1, 19, 19], fill=(250, 246, 236), outline=(110, 80, 60)); d.rectangle([3, 1, 19, 5], fill=(206, 56, 56))
    for k, ch in enumerate('31'):
        for yy, row in enumerate(DIG[ch]):
            for xx, v in enumerate(row):
                if v == '1': d.rectangle([5 + k * 7 + xx * 2, 7 + yy * 2, 6 + k * 7 + xx * 2, 8 + yy * 2], fill=(40, 40, 50))
DESKCAL = mk(23, 22, mk_desk)
def mk_bell(d, c=(255, 206, 60), o=(150, 100, 20)):
    d.pieslice([2, 1, 12, 13], 180, 360, fill=c, outline=o); d.rectangle([2, 7, 12, 10], fill=c); d.polygon([(0, 11), (14, 11), (12, 9), (2, 9)], fill=c, outline=o)
    d.ellipse([5, 11, 9, 14], fill=o); d.point((7, 0), fill=o); d.line([(4, 4), (4, 7)], fill=(255, 240, 180))
BELL = mk(15, 15, mk_bell)
TREE_S = TREE.resize((17, 19), Image.NEAREST)
def mk_cake(d):
    d.rectangle([1, 5, 14, 11], fill=(250, 244, 236), outline=(150, 110, 90)); d.line([(2, 8), (13, 8)], fill=(236, 120, 140))
    d.rectangle([1, 4, 14, 5], fill=(255, 255, 255))
    for x in (3, 7, 11): d.rectangle([x, 1, x + 2, 3], fill=(220, 40, 60)); d.point((x + 1, 1), fill=(90, 170, 80))
    d.line([(0, 12), (15, 12)], fill=(200, 200, 210))
CAKE = mk(16, 13, mk_cake)
PLANNER = mk(14, 16, lambda d: (d.rectangle([0, 0, 13, 15], fill=(120, 40, 50), outline=(60, 20, 26)), d.rectangle([3, 3, 10, 6], fill=(240, 220, 180))))
LAPTOP_SHUT = mk(30, 4, lambda d: (d.rectangle([0, 0, 29, 3], fill=(130, 136, 148), outline=(70, 72, 84))))
FS = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 9)
def news(tb):
    # generic news/search card (no brand), green check pops when 'confirmed'
    p = Image.new('RGBA', (180, 320), (40, 34, 44, 255)); d = ImageDraw.Draw(p)
    d.rounded_rectangle([14, 14, 165, 305], 14, fill=(244, 244, 240)); d.rounded_rectangle([60, 18, 120, 24], 3, fill=(40, 34, 44))
    d.rounded_rectangle([24, 36, 156, 52], 8, fill=(226, 228, 232)); d.text((32, 39), 'korean age law', font=FS, fill=(90, 90, 100))
    d.rectangle([24, 64, 156, 66], fill=(210, 210, 214))
    d.text((26, 76), 'JUN 28, 2023', font=FS, fill=(200, 70, 60))
    for k, ln in enumerate(['Old "Korean age"', 'count dropped.', 'Official age =', 'international age.']): d.text((26, 98 + k * 17), ln, font=FS, fill=(30, 30, 40))
    for k in range(4): d.rectangle([26, 178 + k * 12, 150 - (k % 2) * 30, 182 + k * 12], fill=(214, 214, 220))
    if tb > 1.3:
        k = min(1, (tb - 1.3) / 0.15); r = int(26 * (1.3 - 0.3 * k)); cx, cy = 90, 255
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(70, 180, 90), outline=(30, 110, 50), width=2)
        d.line([(cx - r * 0.45, cy), (cx - r * 0.1, cy + r * 0.4), (cx + r * 0.5, cy - r * 0.35)], fill=(255, 255, 255), width=5)
    return p.resize((VW, VH), Image.NEAREST)
def chat(kind, tb, b):
    if kind == 'news': return news(tb)
    if kind == 'bell':
        p = Image.new('RGBA', (180, 320), (40, 34, 44, 255)); g = ImageDraw.Draw(p)
        g.rounded_rectangle([14, 14, 165, 305], 14, fill=(26, 32, 60)); g.rounded_rectangle([60, 18, 120, 24], 3, fill=(40, 34, 44))
        for (x, y) in [(30, 50), (140, 70), (50, 260), (150, 230), (100, 40), (36, 170)]: g.point((x, y), fill=(255, 255, 220))
        f = ImageFont.truetype(FONT, 13); g.text((58, 44), 'DEC 31', font=f, fill=(255, 210, 120))
        el = max(0, tb - D[b['id']]['chat'][1]); sw = int(4 * math.sin(el * 7))
        bb = BELL.rotate(sw * 4, resample=Image.NEAREST, expand=False).resize((90, 90), Image.NEAREST); p.alpha_composite(bb, (45, 90))
        f2 = ImageFont.truetype(FONT, 20); g.text((62, 200), '23:59', font=f2, fill=(250, 250, 250)); g.text((70, 232), 'x 33', font=f, fill=(255, 210, 120))
        return p.resize((VW, VH), Image.NEAREST)
    if kind == 'recap':
        p = Image.new('RGBA', (180, 320), (40, 34, 44, 255)); g = ImageDraw.Draw(p)
        g.rounded_rectangle([14, 14, 165, 305], 14, fill=(255, 226, 120)); g.rounded_rectangle([60, 18, 120, 24], 3, fill=(40, 34, 44))
        g.text((34, 40), 'MY 2026 RECAP', font=FS, fill=(70, 50, 30))
        g.rounded_rectangle([28, 64, 152, 240], 12, fill=(255, 250, 236), outline=(200, 160, 70), width=2)
        g.text((44, 76), 'Top expression', font=FS, fill=(120, 100, 80))
        g.ellipse([62, 100, 118, 156], fill=(255, 214, 90), outline=(150, 110, 30), width=2)
        g.line([(74, 122), (84, 122)], fill=(60, 40, 30), width=2); g.line([(96, 122), (106, 122)], fill=(60, 40, 30), width=2); g.line([(78, 140), (102, 140)], fill=(60, 40, 30), width=2)
        f = ImageFont.truetype(FONT, 15); bb = g.textbbox((0, 0), 'INDIFFERENT', font=f); g.text((90 - (bb[2] + bb[0]) / 2, 170), 'INDIFFERENT', font=f, fill=(40, 40, 60))
        for k, ln in enumerate(['#2  okay', '#3  touched']): g.text((48, 198 + k * 16), ln, font=FS, fill=(130, 120, 110))
        return p.resize((VW, VH), Image.NEAREST)
    if kind == 'timer':
        p = Image.new('RGBA', (180, 320), (40, 34, 44, 255)); g = ImageDraw.Draw(p)
        g.rounded_rectangle([14, 14, 165, 305], 14, fill=(30, 30, 38)); g.rounded_rectangle([60, 18, 120, 24], 3, fill=(40, 34, 44))
        el = max(0, tb - D[b['id']]['chat'][1]); rem = max(0, 600 - int(el)); txt = f'{rem // 60:02d}:{rem % 60:02d}'
        g.arc([40, 90, 140, 190], -90, 270, fill=(70, 70, 84), width=6); g.arc([40, 90, 140, 190], -90, int(-90 + 360 * rem / 600), fill=(255, 170, 60), width=6)
        f = ImageFont.truetype(FONT, 22); bb = g.textbbox((0, 0), txt, font=f); g.text((90 - (bb[2] + bb[0]) / 2, 140 - (bb[3] + bb[1]) / 2), txt, font=f, fill=(250, 250, 250))
        g.text((66, 205), 'TIMER', font=FS, fill=(160, 160, 176)); g.rounded_rectangle([56, 240, 124, 262], 10, fill=(220, 70, 60)); g.text((76, 245), 'STOP', font=FS, fill=(255, 255, 255))
        return p.resize((VW, VH), Image.NEAREST)
    # generic chat app screen (no brand): 180x320 pixel canvas -> x6
    p = Image.new('RGBA', (180, 320), (40, 34, 44, 255)); d = ImageDraw.Draw(p)
    d.rounded_rectangle([14, 14, 165, 305], 14, fill=(186, 206, 224)); d.rectangle([14, 30, 165, 54], fill=(160, 184, 206))
    d.rounded_rectangle([60, 18, 120, 24], 3, fill=(40, 34, 44))
    d.text((30, 36), '< Theo', font=FS, fill=(40, 40, 60))
    def bubble(y, txt, right, col):
        w = d.textlength(txt, font=FS) + 14; x0 = 155 - w if right else 24
        d.rounded_rectangle([x0, y, x0 + w, y + 18], 6, fill=col); d.text((x0 + 7, y + 4), txt, font=FS, fill=(40, 36, 40)); return x0
    bubble(70, 'tea tmrw?', True, (255, 224, 90)); x0 = bubble(96, 'also hi :)', True, (255, 224, 90))
    read = kind == 'reply' or tb > b['dur'] * 0.62
    if not read: d.text((x0 - 9, 104), '1', font=FS, fill=(240, 160, 30))
    else: d.line([(x0 - 11, 109), (x0 - 8, 112), (x0 - 3, 105)], fill=(90, 150, 90), width=2)
    if kind == 'reply' and tb > 0.15: bubble(128, 'Okay.', False, (250, 250, 250))
    if kind == 'reply' and tb <= 0.15: d.text((28, 132), '...', font=FS, fill=(80, 80, 100))
    return p.resize((VW, VH), Image.NEAREST)
def screen(c, b, t):
    d = D[b['id']]; cam = d['cam']; tb = t - b['start']
    if 'then' in d and tb >= d['then'][0]: cam = d['then'][1]
    if cam[0] == 'phone': return chat(d['chat'][0], tb, b), None
    if cam[0] == 'cake':   # insert: the cake in Theo's hands, very close
        S = 20; cw, ch = VW / S, VH / S
        hx, hy = HANDS['Theo']['hold_0'][1]; ox, oy = hoff('Theo', 'hold_0')
        wx = POS['theo'][0] - BCX['Theo'] - ox + hx; wy = POS['theo'][1] - BOT['theo'] - oy + hy - 6
        x0 = int(round(wx - cw / 2)); y0 = int(round(wy - ch * 0.45))
        return c.crop((x0, y0, x0 + int(round(cw)), y0 + int(round(ch)))).resize((VW, VH), Image.NEAREST), (x0, y0, S)
    if cam[0] == 'wide':
        out = Image.new('RGBA', (VW, VH))
        back = c.crop((WW // 2 - 77, 13, WW // 2 + 77, 287)).resize((VW, VH), Image.NEAREST).filter(ImageFilter.GaussianBlur(18))
        out.alpha_composite(ImageEnhance.Brightness(back).enhance(0.55)); out.alpha_composite(c.resize((WW * 2, WH * 2), Image.NEAREST), ((VW - WW * 2) // 2, 610))
        return out, None
    S = {'two': 7, 'med': 10, 'close': 14, 'low': 12, 'xclose': 20}[cam[0]]; cw, ch = VW / S, VH / S
    cx = POS[cam[1]][0] + (cam[2] if len(cam) > 2 else 0) if isinstance(cam[1], str) else cam[1]
    fy = face_y(cam[1]) if isinstance(cam[1], str) else 158
    y0 = min(WH - ch, max(0, fy - {'two': 0.43, 'med': 0.38, 'close': 0.40, 'low': 0.34, 'xclose': 0.42}[cam[0]] * ch)); x0 = min(WW - cw, max(0, cx - cw / 2))
    x0, y0 = int(round(x0)), int(round(y0))
    return c.crop((x0, y0, x0 + int(round(cw)), y0 + int(round(ch)))).resize((VW, VH), Image.NEAREST), (x0, y0, S)
def stamp_on(out, b, t, geo):
    d = D[b['id']]
    if 'stamp' not in d: return out
    kind, who = d['stamp']; tb = t - b['start'] - b['dur'] * d.get('stamp_at', 0) - 0.2
    if tb < 0: return out
    k = min(1, tb / 0.12); sc = 6 * (1.4 - 0.4 * k); st = STAMPS[kind]
    big = st.resize((int(40 * sc), int(40 * sc)), Image.NEAREST).rotate(-12 if kind != 'WIN' else 0, resample=Image.NEAREST, expand=True)
    if geo:
        x0, y0, S = geo; side = 1 if POS[who][0] - x0 < (VW / S) / 2 else -1
        fxs, fys = (POS[who][0] - x0) * S, (face_y(who) - y0) * S          # face centre on screen
        px = fxs + side * (9 * S + big.width / 2); py = fys - 12 * S
    else: px, py = VW / 2, VH / 2
    px = min(VW - big.width / 2 - 30, max(big.width / 2 + 30, px)); py = min(VH * 0.66 - big.height / 2, max(VH * 0.26 + big.height / 2, py))
    # QA: stamp box must not cover any visible face (face box ~ 13x15 world px)
    if geo:
        for w in POS:
            fx_, fy_ = (POS[w][0] - x0) * S, (face_y(w) - y0) * S; hw, hh = 7 * S, 8 * S
            if abs(px - fx_) < big.width / 2 + hw and abs(py - fy_) < big.height / 2 + hh and 0 < fx_ < VW:
                QA.append(f"{b['id']} t={t:.2f}: stamp {kind} overlaps {w} face")
    if kind == 'WIN' and int(t * 6) % 2: big = ImageEnhance.Brightness(big).enhance(1.25)
    out.alpha_composite(big, (int(px - big.width / 2), int(py - big.height / 2)))
    return out
def bubble_on(out, b, t):
    d = D[b['id']]
    if 'bubble' not in d: return out
    kind, at = d['bubble']; tb = t - b['start'] - at
    if tb < 0: return out
    k = min(1, tb / 0.12); sc = 7 * (1.35 - 0.35 * k)
    p = Image.new('RGBA', (30, 26), (0, 0, 0, 0)); g = ImageDraw.Draw(p)
    g.rounded_rectangle([1, 1, 28, 20], 7, fill=(255, 224, 90), outline=(60, 44, 30)); g.polygon([(8, 19), (14, 19), (7, 25)], fill=(255, 224, 90), outline=(60, 44, 30))
    if kind == '1': g.text((11, 2), '1', font=ImageFont.truetype(FONT, 15), fill=(230, 120, 20))
    else: g.line([(8, 11), (13, 16), (22, 6)], fill=(60, 150, 70), width=3)
    big = p.resize((int(30 * sc), int(26 * sc)), Image.NEAREST)
    out.alpha_composite(big, (int(VW * 0.70 - big.width / 2), int(VH * 0.36 - big.height / 2)))
    return out
def heart_on(out, b, t, geo):
    d = D[b['id']]
    if 'heart' not in d or not geo: return out
    tb = t - b['start'] - d['heart']
    if tb < 0: return out
    x0, y0, S = geo
    hx, hy = HANDS['Junie']['hold_0'][1]; ox, oy = hoff('Junie', 'hold_0')
    wx = POS['junie'][0] - BCX['Junie'] - ox + hx + 16; wy = POS['junie'][1] - BOT['junie'] - oy + hy - 12
    h = Image.new('RGBA', (13, 12), (0, 0, 0, 0)); g = ImageDraw.Draw(h)
    g.polygon([(6, 11), (0, 4), (0, 2), (2, 0), (4, 0), (6, 2), (8, 0), (10, 0), (12, 2), (12, 4)], fill=(236, 72, 120), outline=(140, 30, 60)); g.point((3, 2), fill=(255, 200, 220))
    k = min(1, tb / 0.15); sc = max(1, int(S * 1.3 * (1.3 - 0.3 * k))); bob = int(3 * S * math.sin(tb * 4)) if tb > 0.3 else 0
    big = h.resize((13 * sc, 12 * sc), Image.NEAREST); px, py = (wx - x0) * S, (wy - y0) * S - bob
    for fw in ('theo', 'junie'):
        fx_, fy_ = (POS[fw][0] - x0) * S, (face_y(fw) - y0) * S
        if abs(px - fx_) < big.width / 2 + 7 * S and abs(py - fy_) < big.height / 2 + 8 * S: QA.append(f"{b['id']} t={t:.2f}: heart overlaps {fw} face")
    out.alpha_composite(big, (int(px - big.width / 2), int(py - big.height / 2)))
    return out
def bell_on(out, b, t, geo):
    d = D[b['id']]
    if 'bell' not in d or not geo: return out
    tb = t - b['start'] - d['bell']
    if tb < 0: return out
    x0, y0, S = geo
    hx, hy = HANDS['Junie']['hold_0'][1]; ox, oy = hoff('Junie', 'hold_0')
    wx = POS['junie'][0] - BCX['Junie'] - ox + hx + 18; wy = POS['junie'][1] - BOT['junie'] - oy + hy - 14
    k = min(1, tb / 0.15); sc = max(1, int(S * 0.9 * (1.3 - 0.3 * k)))
    big = BELL.rotate(int(14 * math.sin(tb * 9)) if tb > 0.2 else 0, resample=Image.NEAREST).resize((15 * sc, 15 * sc), Image.NEAREST)
    px, py = (wx - x0) * S, (wy - y0) * S
    fx_, fy_ = (POS['junie'][0] - x0) * S, (face_y('junie') - y0) * S
    if abs(px - fx_) < big.width / 2 + 7 * S and abs(py - fy_) < big.height / 2 + 8 * S: QA.append(f"{b['id']} t={t:.2f}: bell overlaps junie face")
    if px + big.width / 2 > VW or px - big.width / 2 < 0: QA.append(f"{b['id']} t={t:.2f}: bell off frame")
    out.alpha_composite(big, (int(px - big.width / 2), int(py - big.height / 2)))
    return out
def beat_at(t):
    for b in BEATS:
        if b['start'] <= t < b['start'] + b['dur']: return b
    return BEATS[-1]
QA = []
N = int(round(TOTAL * FPS))
for fr in range(N):
    t = fr / FPS; b = beat_at(t)
    fz = D[b['id']].get('freeze')
    if fz and t > b['start'] + b['dur'] - fz: t = b['start'] + b['dur'] - fz   # brief freeze at the end
    o, geo = screen(world(b, t), b, t); o = stamp_on(o, b, t, geo); o = bubble_on(o, b, t); o = heart_on(o, b, t, geo); o = bell_on(o, b, t, geo)
    o.convert('RGB').save(f'{OUT}/f/{fr:04d}.png')
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', f'{OUT}/f/%04d.png', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-t', f'{TOTAL:.3f}', f'{OUT}/picture.mp4'], check=True)
print('frames', N, 'total', TOTAL)
qa = sorted(set(q.split(' t=')[0] + ':' + q.split(':', 1)[1] for q in QA))
print('STAMP-FACE QA:', 'PASS' if not qa else 'FAIL', *qa, sep='\n  ')
