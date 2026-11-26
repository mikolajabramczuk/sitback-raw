# -*- coding: utf-8 -*-
"""Nagrania Tella: wykrywa, kiedy na nagraniu ekranu jest przeglądarka (pasek adresu), i zapisuje w części
"ekran_strefy": [[od_s, do_s, [w, h, x, y]], ...]. W przeglądarce wycina pasek kart i adresu (ekran jest wtedy niższy),
poza nią (pulpit, inne aplikacje) pokazuje cały ekran. Szerokość okna ekranu jest ta sama, zmienia się tylko jego wysokość.
Wzorzec przeglądarki: klatka z sekundy --wzor (domyślnie pierwsza z paskiem adresu, podaj ręcznie po obejrzeniu).
Użycie: python3 strefy_ekranu.py FOLDER_PROJEKTU KEY --wzor 100 [--obciecie 164]"""
import json, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from wspolne import projekt, zapisz

key = sys.argv[2]
arg = lambda n, dom: float(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else dom
wzor, cut = arg('--wzor', 100), int(arg('--obciecie', 164))
d, cfg = projekt(sys.argv[1]); p = next(c for c in cfg['czesci'] if c['key'] == key)
ew, eh = p['ekran_wh']; FPS = 2; W, H = 96, 6
y0 = int(cut * 0.62)  # pasek adresu (dolna część paska przeglądarki)
with tempfile.NamedTemporaryFile(suffix='.raw') as t:
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p['ekran'], '-vf',
                    f'fps={FPS},crop={ew}:{cut - y0}:0:{y0},scale={W}:{H},format=gray', '-f', 'rawvideo', t.name], check=True)
    b = Path(t.name).read_bytes()
n = W * H; fr = [b[i:i + n] for i in range(0, len(b) - n + 1, n)]
ref = fr[int(wzor * FPS)]
jest = [sum(abs(x - y) for x, y in zip(f, ref)) / n < 14 for f in fr]
# wygładzanie: wyspy krótsze niż 1,5 s przejmują stan otoczenia
k = 3
for i in range(len(jest)):
    if 0 < i < len(jest) - 1 and jest[i] != jest[i - 1]:
        j = i
        while j < len(jest) and jest[j] == jest[i]: j += 1
        if j - i < k and j < len(jest): 
            for q in range(i, j): jest[q] = jest[i - 1]
h = eh - cut; m = (eh - h) // 2
strefy, a = [], 0
for i in range(1, len(jest) + 1):
    if i == len(jest) or jest[i] != jest[a]:
        strefy.append([a / FPS, i / FPS if i < len(jest) else p['duration'] + 1, [ew, h, 0, cut] if jest[a] else [ew, eh, 0, 0]])
        a = i
p['ekran_crop'] = [ew, h, 0, cut]; p['ekran_strefy'] = strefy
zapisz(d, cfg)
for s in strefy: print(f'{s[0]:7.1f}-{s[1]:7.1f}', 'przeglądarka' if s[2][3] == cut else 'cały ekran')
