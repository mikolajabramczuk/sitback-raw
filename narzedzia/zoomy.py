# -*- coding: utf-8 -*-
"""Przybliżenia ekranu i niebieskie ramki na gotowym filmie sitback-raw.

Użycie: python zoomy.py FOLDER_PROJEKTU EFEKTY.json WEJSCIE.mp4 WYJSCIE.mp4 [--probka OD DO] [--klatki T1,T2,...]
Efekty: [{"od": s, "do": s, "obszary": [{"od": s, "do": s, "rect": [x0, y0, x1, y1]}]}]
Czasy na osi źródła (jak w review.json), rect we współrzędnych nagrania ekranu (Screen.mp4).

Zasady (poprawki autora, 11.2026): efekt tylko przy stałym układzie ekranu (autor sam zmienia
skalę aplikacji i chowa pasek boczny; sprawdź klatki co ~0,3 s w całym oknie), koniec zaraz po
wskazaniu, przed zmianą widoku, zwykle 3–5 s. "stop": true wyłącza przedłużenie końca.
"""
import json, subprocess, sys, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wspolne import zrodlo_na_film, _uklad, keep_ranges

PROJ, EFF, WE, WY = sys.argv[1:5]
args = sys.argv[5:]
review = json.loads((Path(PROJ) / 'review.json').read_text())
cfg = json.loads((Path(PROJ) / 'projekt.json').read_text())
W, H, FPS = 2560, 1440, 30

NIEBIESKI = (59, 130, 246)
T_IN, T_OUT = 0.9, 0.9          # czas wjazdu i wyjazdu przybliżenia
MAX_ZOOM = 1.45
HL_IN, HL_OUT = 0.35, 0.3


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x) if x < 1 else 1.0


def ease_io(x):  # łagodniejszy (cosinus)
    x = min(1, max(0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def strefa(t):
    """Część i wycinek ekranu w chwili t osi źródła."""
    for p in review['parts'][::-1]:
        if t >= p['offset'] - 1e-6:
            lt = t - p['offset']
            crop = p.get('ekran_crop')
            for za, zb, c in p.get('ekran_strefy') or []:
                if za <= lt < zb: crop = c
            return p, crop
    raise ValueError(t)


efekty = []
for e in json.loads(Path(EFF).read_text()):
    p, crop = strefa((e['od'] + e['do']) / 2)
    pp = dict(p, ekran_crop=crop)
    M, C, R, sx, sy, sw, sh = _uklad(pp, W, H)
    cw, ch, cx, cy = crop
    f = lambda x, y: (sx + (x - cx) * sw / cw, sy + (y - cy) * sh / ch)
    obs = []
    for o in e['obszary']:
        x0, y0 = f(o['rect'][0], o['rect'][1]); x1, y1 = f(o['rect'][2], o['rect'][3])
        obs.append(dict(a=zrodlo_na_film(review, o['od']), b=zrodlo_na_film(review, o['do']),
                        r=(x0, y0, x1, y1)))
    # cel przybliżenia: suma obszarów z marginesem, w proporcjach okna ekranu
    ux0 = min(o['r'][0] for o in obs); uy0 = min(o['r'][1] for o in obs)
    ux1 = max(o['r'][2] for o in obs); uy1 = max(o['r'][3] for o in obs)
    rw, rh = ux1 - ux0, uy1 - uy0
    z = min(MAX_ZOOM, 0.75 * sw / rw, 0.75 * sh / rh)
    z = max(1.0, z)
    vw, vh = sw / z, sh / z
    vx = min(max((ux0 + ux1) / 2 - vw / 2, sx), sx + sw - vw)
    vy = min(max((uy0 + uy1) / 2 - vh / 2, sy), sy + sh - vh)
    a = zrodlo_na_film(review, e['od']); b = zrodlo_na_film(review, e['do'])
    # wyjazd przybliżenia po zdaniu, ale nie za cięciem
    granice = [zrodlo_na_film(review, kb) for _, kb in keep_ranges(review)]
    granice += [zrodlo_na_film(review, q['offset'] + za) for q in review['parts'] for za, _, _ in (q.get('ekran_strefy') or [])]
    b = min([b + (0 if e.get('stop') else 0.3)] + [g - 0.03 for g in granice if g > b - 0.05])
    efekty.append(dict(a=a, b=b, box=(sx, sy, sw, sh), R=R, view=(vx, vy, vw, vh), z=z, obs=obs))
    print(f"efekt {e['od']}-{e['do']} -> film {a:.2f}-{b:.2f}, zoom {z:.2f}", flush=True)

# maska okna ekranu z zaokrąglonymi rogami (dla każdego rozmiaru osobno)
_maski = {}
def maska(sw, sh, R):
    k = (round(sw), round(sh), R)
    if k not in _maski:
        s = 3
        m = Image.new('L', (k[0] * s, k[1] * s), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, k[0] * s - 1, k[1] * s - 1], radius=R * s, fill=255)
        _maski[k] = m.resize((k[0], k[1]), Image.LANCZOS)
    return _maski[k]


def ramka(im, r, alfa, skala):
    """Niebieski prostokąt z zaokrąglonymi rogami, wygładzony (rysowany w 4x i zmniejszany)."""
    x0, y0, x1, y1 = r
    pad = 10
    cxr, cyr = (x0 + x1) / 2, (y0 + y1) / 2
    hw, hh = (x1 - x0) / 2 * skala + pad, (y1 - y0) / 2 * skala + pad
    X0, Y0 = int(cxr - hw) - 6, int(cyr - hh) - 6
    X1, Y1 = int(cxr + hw) + 7, int(cyr + hh) + 7
    X0, Y0 = max(X0, 0), max(Y0, 0); X1, Y1 = min(X1, W), min(Y1, H)
    s = 4
    pw, ph = (X1 - X0) * s, (Y1 - Y0) * s
    if pw <= 0 or ph <= 0: return
    warstwa = Image.new('RGBA', (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(warstwa)
    bx0, by0 = (cxr - hw - X0) * s, (cyr - hh - Y0) * s
    bx1, by1 = (cxr + hw - X0) * s, (cyr + hh - Y0) * s
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=16 * s, fill=NIEBIESKI + (int(26 * alfa),),
                        outline=NIEBIESKI + (int(235 * alfa),), width=5 * s)
    warstwa = warstwa.resize((X1 - X0, Y1 - Y0), Image.LANCZOS)
    kawalek = im.crop((X0, Y0, X1, Y1)).convert('RGBA')
    im.paste(Image.alpha_composite(kawalek, warstwa).convert('RGB'), (X0, Y0))


def klatka(arr, t):
    akt = [e for e in efekty if e['a'] - 0.05 <= t <= e['b'] + 0.05]
    if not akt: return arr
    im = Image.fromarray(arr)
    for e in akt:
        sx, sy, sw, sh = e['box']
        # postęp przybliżenia: wjazd od a, wyjazd od b
        k = ease_io((t - e['a']) / T_IN) * (1 - ease_io((t - (e['b'] - T_OUT)) / T_OUT))
        vx, vy, vw, vh = e['view']
        cx_ = sx + (vx - sx) * k; cy_ = sy + (vy - sy) * k
        cw_ = sw + (vw - sw) * k; ch_ = sh + (vh - sh) * k
        if k > 0.001:
            wyc = im.crop((round(cx_), round(cy_), round(cx_ + cw_), round(cy_ + ch_))).resize(
                (round(sw), round(sh)), Image.BICUBIC)
            im.paste(wyc, (round(sx), round(sy)), maska(sw, sh, e['R']))
        mx = lambda X: sx + (X - cx_) * sw / cw_
        my = lambda Y: sy + (Y - cy_) * sh / ch_
        for o in e['obs']:
            a = o['a'] + 0.45  # ramka pojawia się, gdy przybliżenie już jedzie
            hb = min(o['b'], e['b'] - T_OUT + 0.05)
            if t < a or t > hb + HL_OUT: continue
            wej = ease((t - a) / HL_IN)
            wyj = 1 - ease((t - hb) / HL_OUT) if t > hb else 1
            alfa = wej * wyj
            skala = 1.08 - 0.08 * wej
            x0, y0, x1, y1 = o['r']
            ramka(im, (mx(x0), my(y0), mx(x1), my(y1)), alfa, skala)
    return np.asarray(im)


def main():
    probka = None; klatki = None
    if '--probka' in args:
        i = args.index('--probka'); probka = (float(args[i + 1]), float(args[i + 2]))
    if '--klatki' in args:
        klatki = [float(x) for x in args[args.index('--klatki') + 1].split(',')]
    if klatki:
        for t in klatki:
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', WE, '-frames:v', '1',
                                  '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
            arr = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
            Image.fromarray(klatka(arr.copy(), t)).save(f'{WY}-{t:07.2f}.jpg', quality=88)
        return
    pre = ['-ss', str(probka[0]), '-t', str(probka[1] - probka[0])] if probka else []
    t0 = probka[0] if probka else 0.0
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', *pre, '-i', WE, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                            '-r', str(FPS), '-i', '-', *pre, '-i', WE, '-map', '0:v', '-map', '1:a',
                            '-c:v', 'hevc_videotoolbox', '-tag:v', 'hvc1', '-b:v', cfg.get('bitrate_zoom', '4M'),
                            '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', '-shortest', WY],
                           stdin=subprocess.PIPE)
    n = W * H * 3; i = 0
    while True:
        b = dec.stdout.read(n)
        if len(b) < n: break
        t = t0 + i / FPS
        if any(e['a'] - 0.05 <= t <= e['b'] + 0.05 for e in efekty):
            b = klatka(np.frombuffer(b, np.uint8).reshape(H, W, 3).copy(), t).tobytes()
        enc.stdin.write(b); i += 1
        if i % 900 == 0: print(f'{i} klatek', flush=True)
    enc.stdin.close(); enc.wait(); dec.wait()
    print('GOTOWE', WY, i, 'klatek', flush=True)


main()
