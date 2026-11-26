# -*- coding: utf-8 -*-
"""Krok 3: zamienia <key>/zostaw.json na <key>/plan-claude.json w schemacie SitBack (SCHEMA ze scribe_pipeline).

zostaw.json: {"keep": [[od_id, do_id], ...], "aside": [[od_id, do_id], ...], "summary": "..."}
- keep: zakresy ZOSTAWIONYCH słów (id włącznie, rosnąco).
- Wszystko pomiędzy to wcześniejsze podejścia i falstarty (kind=restart, alternatywa = następny zostawiony zakres).
- aside: wycinane wtrącenia spoza filmu (kind=aside), muszą leżeć poza keep.
Dźwięki w nawiasach [..] na brzegach cięć są pomijane (obsługuje je silnik).
Użycie: python3 plan_z_zostaw.py FOLDER_PROJEKTU KEY"""
import json, sys
from pathlib import Path
folder = Path(sys.argv[1]) / sys.argv[2]
spec = json.loads((folder / 'zostaw.json').read_text())
rows = [l.split('\t') for l in (folder / 'slowa.txt').read_text().splitlines()]
n = len(rows); ev = {int(r[0]) for r in rows if r[2].startswith('[')}
keep = set()
for a, b in spec['keep']: keep.update(range(a, b + 1))
aside = set()
for a, b in spec.get('aside', []): aside.update(range(a, b + 1))
runs, cur = [], None
for i in range(n):
    if i in keep:
        if cur: runs.append(cur); cur = None
        continue
    if cur is None: cur = [i, i]
    else: cur[1] = i
if cur: runs.append(cur)
cuts = []
for a, b in runs:
    while a <= b and a in ev: a += 1
    while b >= a and b in ev: b -= 1
    if a > b: continue
    nxt = [k for k in spec['keep'] if k[0] > b]
    is_aside = a in aside
    text = ' '.join(rows[i][2] for i in range(a, b + 1))
    cuts.append(dict(first=a, last=b, action='cut', kind='aside' if is_aside else 'restart',
                     reason=('Wtrącenie spoza filmu: ' if is_aside else 'Wcześniejsze podejście lub falstart; zostaje późniejsze pełne podejście: ') + text[:120],
                     alternative_first=-1 if is_aside or not nxt else nxt[0][0],
                     alternative_last=-1 if is_aside or not nxt else nxt[0][1], usable_take=False))
(folder / 'plan-claude.json').write_text(json.dumps(dict(cuts=cuts, summary=spec['summary']), ensure_ascii=False, indent=1))
print(folder.name, len(cuts), 'cięć,', len(keep), 'z', n, 'słów zostaje')
