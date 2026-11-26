# -*- coding: utf-8 -*-
"""Poprawka cięcia z czatu: oznacza zakres jako wycięty lub zostawiony, tak jak przeciągnięcie na osi czasu w studiu.

Zakres podaje się na jeden z trzech sposobów:
  --zrodlo START END      sekundy osi źródła (wszystkie części sklejone, jak w studiu)
  --film START END        sekundy gotowego filmu (po obecnych cięciach)
  --czesc KEY START END   sekundy w nagraniu danej części
Zakres jest rozszerzany do granic słów, których dotyka (nie tnie w środku słowa).
Akcja: --wytnij albo --zostaw. --proba: tylko pokazuje, co by się zmieniło.
Zapis jak w studiu: poprzedni stan do historia/, revision+1. Otwarte studio trzeba odświeżyć.
Przykład: python3 popraw.py FOLDER --czesc intro 62.4 65.0 --wytnij"""
import argparse, json, time
from wspolne import projekt, film_na_zrodlo, gdzie

ap = argparse.ArgumentParser()
ap.add_argument('folder')
g = ap.add_mutually_exclusive_group(required=True)
g.add_argument('--zrodlo', nargs=2, type=float)
g.add_argument('--film', nargs=2, type=float)
g.add_argument('--czesc', nargs=3)
a2 = ap.add_mutually_exclusive_group(required=True)
a2.add_argument('--wytnij', action='store_true')
a2.add_argument('--zostaw', action='store_true')
ap.add_argument('--proba', action='store_true')
args = ap.parse_args()

d, cfg = projekt(args.folder)
R = json.loads((d / 'review.json').read_text())
L, W = R['duration'], R['words']
if args.zrodlo: A, B = args.zrodlo
elif args.film: A, B = film_na_zrodlo(R, args.film[0]), film_na_zrodlo(R, args.film[1])
else:
    p = next(p for p in R['parts'] if p['key'] == args.czesc[0])
    A, B = p['offset'] + float(args.czesc[1]), p['offset'] + float(args.czesc[2])
# Granice słów: słowo przecięte przez brzeg zakresu wchodzi w całości (z 30 ms zapasu).
for w in W:
    if w['start'] < A < w['end']: A = w['start'] - 0.03
    if w['start'] < B < w['end']: B = w['end'] + 0.03
A, B = max(0.0, round(A, 3)), min(L, round(B, 3))
dec = 'cut' if args.wytnij else 'keep'

# Pełna oś czasu: karty + luki jako 'keep'.
segs, cur = [], 0.0
for c in sorted(R['cards'], key=lambda c: c['start']):
    if c['start'] > cur + 1e-3: segs.append({'id': f'keep-{cur:.3f}', 'start': cur, 'end': c['start'], 'decision': 'keep', 'kind': 'manual', 'reason': ''})
    segs.append(dict(c)); cur = max(cur, c['end'])
if cur < L - 1e-3: segs.append({'id': f'keep-{cur:.3f}', 'start': cur, 'end': L, 'decision': 'keep', 'kind': 'manual', 'reason': ''})


def fill(card):
    """Tekst i kontekst karty jak applyTimeline w studiu."""
    idx = [i for i, w in enumerate(W) if w['end'] > card['start'] and w['start'] < card['end']]
    if not idx:
        card.update(text='Pauza', review_text='Pauza', context_start=max(0, card['start'] - 2), context_end=min(L, card['end'] + 2)); return card
    f, l = idx[0], idx[-1]; a, b = max(0, f - 1), min(len(W) - 1, l + 1)
    while a > 0 and not W[a - 1]['text'].endswith(tuple(',;.!?')): a -= 1
    while b + 1 < len(W) and not W[b]['text'].endswith(tuple(',;.!?')): b += 1
    card.update(first=f, last=l, text=' '.join(w['text'] for w in W[f:l + 1]), review_text=' '.join(w['text'] for w in W[a:b + 1]),
                context_first=a, context_last=b, context_start=max(0, W[a]['start'] - .1), context_end=min(L, W[b]['end'] + .15))
    return card


out = []
for s in segs:
    if s['end'] <= A or s['start'] >= B: out.append(s); continue
    if s['start'] < A: out.append(fill(dict(s, end=A, kind='manual', author_decision=True, id=s['id'] + '-a', origin_id=s.get('origin_id', s['id']))))
    if s['end'] > B: out.append(fill(dict(s, start=B, kind='manual', author_decision=True, id=s['id'] + '-b', origin_id=s.get('origin_id', s['id']))))
new = fill({'id': f'claude-{int(time.time())}-{A:.2f}', 'start': A, 'end': B, 'decision': dec, 'kind': 'manual',
            'reason': 'Poprawka z czatu', 'uncertainty': '', 'author_decision': True})
new['origin_id'] = new['id']
out.append(new)
out.sort(key=lambda c: c['start'])
# Sklejenie sąsiednich zakresów o tej samej decyzji nie jest potrzebne: studio i render liczą sumę.
print(f"{'WYTNIJ' if dec == 'cut' else 'ZOSTAW'} {gdzie(R, A)} – {gdzie(R, B)} ({B - A:.2f} s): {new.get('text', '')}")
if args.proba: raise SystemExit
(d / 'historia').mkdir(exist_ok=True)
(d / 'historia' / f'review-{int(time.time() * 1000)}.json').write_text(json.dumps(R, ensure_ascii=False))
R.setdefault('timeline_baseline', [dict(c) for c in R['cards']])
R.setdefault('timeline_history', []).append({'revision': R['revision'] + 1, 'at': int(time.time() * 1000),
                                             'segments': [{k: c[k] for k in ('id', 'start', 'end', 'decision')} for c in out]})
R.update(cards=out, revision=R['revision'] + 1, export_ready=False, timeline_version=1)
tmp = d / 'review.tmp'; tmp.write_text(json.dumps(R, ensure_ascii=False)); tmp.replace(d / 'review.json')
print('zapisano rewizję', R['revision'])
