# -*- coding: utf-8 -*-
"""Pokazuje poprawki autora: czym obecny review.json różni się od punktu odniesienia.

Punkt odniesienia (domyślnie): eksport/review-render.json (stan ostatniego renderu), a gdy go nie ma,
review-pierwszy-automat.json. --od-automatu: zawsze porównanie z pierwszym wynikiem automatu.
Wypisuje zakresy NOWO WYCIĘTE i PRZYWRÓCONE: część i czas w nagraniu, czas w gotowym filmie, słowa.
Użycie: python3 zmiany.py FOLDER_PROJEKTU [--od-automatu]"""
import json, sys
from wspolne import projekt, gdzie, zrodlo_na_film

d, cfg = projekt()
ref = d / 'eksport' / 'review-render.json'
if '--od-automatu' in sys.argv or not ref.exists(): ref = d / 'review-pierwszy-automat.json'
old, cur = json.loads(ref.read_text()), json.loads((d / 'review.json').read_text())


def merged(r):
    out = []
    for a, b in sorted((c['start'], c['end']) for c in r['cards'] if c['decision'] == 'cut'):
        if out and a <= out[-1][1] + 1e-3: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out


def minus(A, B):
    """Przedziały A bez przedziałów B."""
    res = []
    for a, b in A:
        segs = [[a, b]]
        for c, e in B:
            nxt = []
            for x, y in segs:
                if e <= x or c >= y: nxt.append([x, y]); continue
                if c > x: nxt.append([x, c])
                if e < y: nxt.append([e, y])
            segs = nxt
        res += [s for s in segs if s[1] - s[0] > 0.05]
    return res


def slowa(r, a, b):
    t = ' '.join(w['text'] for w in r['words'] if w['end'] > a + 0.02 and w['start'] < b - 0.02)
    return t if len(t) < 220 else t[:110] + ' … ' + t[-100:]


A, B = merged(old), merged(cur)
cut_new, restored = minus(B, A), minus(A, B)
dl = lambda r: r['duration'] - sum(b - a for a, b in merged(r))
print(f'Odniesienie: {ref.name} (rewizja {old.get("revision")}), teraz rewizja {cur.get("revision")}')
mmss = lambda x: f'{int(x // 60)}:{x % 60:04.1f}'
print(f'Długość filmu: {mmss(dl(old))} -> {mmss(dl(cur))}')
for label, xs, r in (('NOWO WYCIĘTE', cut_new, cur), ('PRZYWRÓCONE', restored, old)):
    big = [x for x in xs if x[1] - x[0] >= 0.3]
    print(f'\n{label}: {len(big)} (+ {len(xs) - len(big)} drobnych przesunięć granic poniżej 0,3 s)')
    for a, b in big:
        f = zrodlo_na_film(old, a)
        print(f'- {gdzie(cur, a)} ({b - a:.1f} s), w poprzednim filmie ok. {int(f // 60)}:{f % 60:04.1f}: {slowa(r, a, b) or "(pauza/dźwięk)"}')
