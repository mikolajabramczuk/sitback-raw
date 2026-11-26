# -*- coding: utf-8 -*-
"""Widok transkrypcji do czytania: jedna linia = fraza (przerwa >= 0.5 s), prefiks [id_pierwszego_słowa czas].
Użycie: python3 frazy.py FOLDER_PROJEKTU KEY"""
import sys
from pathlib import Path
rows = [l.split('\t') for l in (Path(sys.argv[1]) / sys.argv[2] / 'slowa.txt').read_text().splitlines()]
out, cur, prev = [], [], None
for i, t, w in rows:
    t = float(t)
    if cur and t - prev > 0.5:
        out.append(cur); cur = []
    cur.append((int(i), t, w)); prev = t + 0.25
if cur: out.append(cur)
for c in out: print(f"[{c[0][0]} {c[0][1]:.1f}] " + ' '.join(w for _, _, w in c))
