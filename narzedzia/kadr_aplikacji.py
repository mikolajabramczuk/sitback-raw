# -*- coding: utf-8 -*-
"""Kadr okna aplikacji (Claude desktop) w strefach, które pokazują cały ekran.

Użycie: python kadr_aplikacji.py FOLDER_PROJEKTU KEY [--zapisz] [--przegladarka EKRAN.mp4 SEKUNDA]

Nagrania Tella 2384x1544: na górze pasek menu macOS i pasek widżetów na tapecie,
niżej zmaksymalizowane okno aplikacji. W strefach z całym ekranem ([2384,1536,0,0])
skrypt co 0,5 s szuka górnej krawędzi okna (koniec kolorowej tapety, początek jasnego,
szarego albo ciemnego okna; działa też przy przyciemnieniu pod oknem dialogowym) i ustawia kadr [2384, 1536-top, 0, top]. Klatki, w których okna nie
widać na całej szerokości (okno przesuwane, inna aplikacja), zostają z całym ekranem.
Strefy przeglądarki ([2384,1372,0,164]) zostają bez zmian, a klatki bez tapety u góry
(aplikacja na pełnym ekranie macOS) zostają z całym ekranem. Przeglądarkę rozpoznaje tylko po wzorcu:
--przegladarka podaje nagranie i sekundę z widocznym paskiem adresu; klatki z podobnym pasem
101–164 px dostają kadr przeglądarki. UWAGA: w 4.10 (11.2026) wzorzec łapał też aplikację Claude
na pełnym ekranie (biały pas), więc tej opcji nie używać bez sprawdzenia klatek. Krótkie wahnięcia (< 1,5 s)
są scalane z sąsiednią strefą. Bez --zapisz tylko wypisuje wynik.
Zapis: projekt.json i review.json (kopie w historia/*-przed-kadrem-aplikacji.json).
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np

PROJ = Path(sys.argv[1]); KEY = sys.argv[2]; ZAPISZ = '--zapisz' in sys.argv
PELNY = [2384, 1536, 0, 0]
PRZEGL = [2384, 1372, 0, 164]
KROK = 0.5


def czesc(cfg):
    for c in cfg['czesci']:
        if c['key'] == KEY: return c
    raise SystemExit('brak części ' + KEY)


def gora_okna(fr):
    """Górna krawędź okna aplikacji w pikselach oryginału albo None."""
    f = fr.astype(np.float32) / 255
    mx, mn = f.max(2), f.min(2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    jasne = (sat < 0.06) & (mx > 0.86)          # okno: biel / jasna szarość
    tapeta = sat > 0.15                          # tapeta: ciepłe, nasycone kolory
    fj = jasne.mean(1); ft = tapeta.mean(1)
    h = fr.shape[0]; s = 2384 / fr.shape[1]
    if ft[2:int(150 / s)].max() < 0.05:
        return 'B'                               # brak tapety u góry: aplikacja albo przeglądarka na pełnym ekranie
    for y in range(int(30 / s), int(260 / s)):   # od 30 px: okno tuż pod paskiem menu (pełny ekran aplikacji)
        # koniec tapety na całej szerokości: okno jasne, ciemne (VS Code) albo przyciemnione (okno dialogowe)
        if ft[y - 2] > 0.35 and ft[y:y + 6].max() < 0.08:
            return round(y * s)
    return None


def main():
    cfg = json.loads((PROJ / 'projekt.json').read_text())
    c = czesc(cfg)
    dur = c['duration']
    strefy = c.get('ekran_strefy') or [[0, dur + 1, c.get('ekran_crop', PELNY)]]
    W, H = 596, 386
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', c['ekran'], '-vf', f'fps={1 / KROK},scale={W}:{H}',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    kl = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    gory = [gora_okna(k) for k in kl]
    pas = lambda k: k[int(101 * H / 1544):int(164 * H / 1544)].mean(2)
    if '--przegladarka' in sys.argv:
        i = sys.argv.index('--przegladarka'); src, sek = sys.argv[i + 1], float(sys.argv[i + 2])
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(sek), '-i', src, '-frames:v', '1', '-vf', f'scale={W}:{H}',
                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
        wz = pas(np.frombuffer(r, np.uint8).reshape(H, W, 3).astype(np.float32))
        for j, k in enumerate(kl):
            if gory[j] in (None, 'B') and np.abs(pas(k.astype(np.float32)) - wz).mean() < 14: gory[j] = 'P'
    # wynik na siatce 0,5 s: crop dla każdej próbki
    def crop_t(i):
        t = i * KROK
        for a, b, cr in strefy:
            if a <= t < b:
                if cr != PELNY: return cr
                g = gory[i]
                if g is None: return PELNY
                if g == 'P': return PRZEGL
                if g == 'B': return PELNY
                g = int(round(g / 2) * 2)
                return [2384, 1536 - g, 0, g]
        return PELNY
    cr = [crop_t(i) for i in range(len(gory))]
    # krawędzie różniące się o kilka pikseli (szum wykrywania) sprowadź do najczęstszej
    from collections import Counter
    licz = Counter(x[3] for x in cr if x != PELNY and x[3] != 164)
    for i, x in enumerate(cr):
        if x != PELNY and x[3] != 164:
            g = max((v for v in licz if abs(v - x[3]) <= 6), key=lambda v: licz[v])
            cr[i] = [2384, 1536 - g, 0, g]
    # wygładzenie: drobne różnice krawędzi (±6 px) do wartości dominującej w biegu
    for i in range(1, len(cr)):
        if cr[i] != PELNY and cr[i - 1] != PELNY and cr[i][3] != 164 and cr[i - 1][3] != 164 \
                and abs(cr[i][3] - cr[i - 1][3]) <= 6:
            cr[i] = cr[i - 1]
    # strefy z biegów
    biegi = []
    for i, x in enumerate(cr):
        if biegi and biegi[-1][2] == x: biegi[-1][1] = (i + 1) * KROK
        else: biegi.append([i * KROK, (i + 1) * KROK, x])
    # scal krótkie biegi z dłuższym sąsiadem
    zmiana = True
    while zmiana:
        zmiana = False
        for j, (a, b, x) in enumerate(biegi):
            if b - a < 1.5 and len(biegi) > 1:
                k = j - 1 if j > 0 and (j == len(biegi) - 1 or biegi[j - 1][1] - biegi[j - 1][0] >= biegi[j + 1][1] - biegi[j + 1][0]) else j + 1
                if k < j: biegi[k][1] = b
                else: biegi[k][0] = a
                del biegi[j]; zmiana = True; break
        for j in range(len(biegi) - 1, 0, -1):
            if biegi[j][2] == biegi[j - 1][2]:
                biegi[j - 1][1] = biegi[j][1]; del biegi[j]
    biegi[-1][1] = dur + 1
    for a, b, x in biegi: print(f'{a:7.1f}-{b:7.1f} {x}')
    if not ZAPISZ: return
    hist = PROJ / 'historia'; hist.mkdir(exist_ok=True)
    for nazwa in ['projekt.json', 'review.json']:
        p = PROJ / nazwa
        if not p.exists(): continue
        (hist / f'{p.stem}-przed-kadrem-aplikacji.json').write_text(p.read_text())
        d = json.loads(p.read_text())
        lista = d['czesci'] if nazwa == 'projekt.json' else d['parts']
        for q in lista:
            if q['key'] == KEY: q['ekran_strefy'] = [[a, b, x] for a, b, x in biegi]
        p.write_text(json.dumps(d, ensure_ascii=False, indent=2))
    print('zapisano')


main()
