# -*- coding: utf-8 -*-
"""Ramka układu „nakładka” (jak w Telli: pionowa kamera po lewej nachodzi na ekran).
Wynik ma wysokość H + ch: na górze tło z cieniem i przezroczystym otworem na ekran,
pod spodem (0..cw, H..H+ch) biała maska kamery z zaokrąglonymi rogami na czarnym tle.
Użycie: PY ramka_nakladka.py TLO.png WYJ.png W H R sx,sy,sw,sh cw,ch"""
import sys
from PIL import Image, ImageDraw, ImageFilter
tlo, wyj = sys.argv[1], sys.argv[2]
W, H, R = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
sx, sy, sw, sh = map(int, sys.argv[6].split(','))
cw, ch = map(int, sys.argv[7].split(','))
S = 4
bg = Image.open(tlo).convert('RGB').resize((W, H), Image.LANCZOS)
# delikatny cień pod ekranem
cien = Image.new('L', (W, H), 0)
off = max(2, H // 180)
ImageDraw.Draw(cien).rounded_rectangle([sx, sy + off, sx + sw, sy + sh + off], radius=R, fill=70)
cien = cien.filter(ImageFilter.GaussianBlur(max(4, H // 60)))
bg = Image.composite(Image.new('RGB', (W, H), (0, 0, 0)), bg, cien)
maska = Image.new('L', (W * S, H * S), 255)
ImageDraw.Draw(maska).rounded_rectangle([sx * S, sy * S, (sx + sw) * S - 1, (sy + sh) * S - 1], radius=R * S, fill=0)
bg.putalpha(maska.resize((W, H), Image.LANCZOS))
km = Image.new('L', (cw * S, ch * S), 0)
ImageDraw.Draw(km).rounded_rectangle([0, 0, cw * S - 1, ch * S - 1], radius=R * S, fill=255)
km = km.resize((cw, ch), Image.LANCZOS)
out = Image.new('RGBA', (W, H + ch), (0, 0, 0, 255))
out.paste(bg, (0, 0))
dol = Image.new('RGBA', (cw, ch), (0, 0, 0, 255)); dol.paste(Image.merge('RGBA', (km, km, km, Image.new('L', (cw, ch), 255))))
out.paste(dol, (0, H))
out.save(wyj)
