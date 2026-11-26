# -*- coding: utf-8 -*-
"""Tworzy ramkę układu Tella: tło (obraz) z przezroczystymi otworami o zaokrąglonych rogach.
Użycie: PY ramka.py TLO.png WYJSCIE.png W H R x1,y1,x2,y2 [x1,y1,x2,y2 ...]"""
import sys
from PIL import Image, ImageDraw
tlo, wyj, W, H, R = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
S = 4  # nadpróbkowanie dla gładkich rogów
bg = Image.open(tlo).convert('RGB').resize((W, H), Image.LANCZOS)
mask = Image.new('L', (W * S, H * S), 255)
dr = ImageDraw.Draw(mask)
for box in sys.argv[6:]:
    x1, y1, x2, y2 = (int(v) * S for v in box.split(','))
    dr.rounded_rectangle([x1, y1, x2 - 1, y2 - 1], radius=R * S, fill=0)
bg.putalpha(mask.resize((W, H), Image.LANCZOS))
bg.save(wyj)
