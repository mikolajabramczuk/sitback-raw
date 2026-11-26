# -*- coding: utf-8 -*-
"""Krok 5: skleja wyniki silnika ze wszystkich części (kolejność z projekt.json) w review.json, stan studia.
Czasy przesunięte o długość obrazu poprzednich części (tak jak w podglad.mp4), id słów przenumerowane.
Zapisuje też review-pierwszy-automat.json (punkt odniesienia dla zmiany.py).
Nie nadpisuje istniejącego review.json z poprawkami bez --wymus.
Użycie: python3 scal.py FOLDER_PROJEKTU [--wymus]"""
import base64, json, sys
from wspolne import projekt, keep_ranges

d, cfg = projekt()
if (d / 'review.json').exists() and json.loads((d / 'review.json').read_text()).get('revision', 0) > 0 and '--wymus' not in sys.argv:
    sys.exit('review.json ma już poprawki ze studia. Uruchom z --wymus, jeśli na pewno chcesz zacząć od nowa.')
words, cards, takes, wave, parts = [], [], [], bytearray(), []
off = 0.0
for p in cfg['czesci']:
    key, vdur = p['key'], p['duration']
    r = json.loads((d / key / 'wynik.json').read_text())
    wo = len(words)
    for w in r['words']:
        words.append(dict(id=w['id'] + wo, text=w['text'], start=round(w['start'] + off, 3), end=round(w['end'] + off, 3)))
    for c in r['cards']:
        c = dict(c); c['id'] = f'{key}:{c["id"]}'
        for f in ('start', 'end', 'context_start', 'context_end'):
            if f in c: c[f] = round(c[f] + off, 3)
        for f in ('first', 'last', 'context_first', 'context_last'):
            if isinstance(c.get(f), int): c[f] += wo
        # Obraz bywa dłuższy od dźwięku o ułamek sekundy: końcowa cisza sięga do końca obrazu.
        if c['id'].endswith('v2-trailing'): c['end'] = round(off + vdur, 3)
        c['end'] = min(c['end'], round(off + vdur, 3))
        cards.append(c)
    for t in r.get('takes', []):
        takes.append(dict(t, id=f'{key}:{t["id"]}', parts=[[a + off, b + off] for a, b in t['parts']]))
    wb = base64.b64decode(r['wave']['data']); need = round(vdur / 0.04)
    wave += wb[:need] + bytes(max(0, need - len(wb)))
    parts.append(dict(key=key, name=p['name'], offset=round(off, 5), duration=vdur, src=p['src'], audio=str(d / key / 'audio48.wav'),
                      **{k: p[k] for k in ('ekran', 'ekran_wh', 'kamera_crop', 'tlo', 'ekran_crop', 'ekran_strefy') if k in p}))
    off += vdur
review = dict(duration=round(off, 5), words=words, cards=cards, takes=takes,
              wave=dict(step=0.04, data=base64.b64encode(bytes(wave)).decode()),
              summary=cfg.get('nazwa', ''), chapters=[], alternatives=[], pipeline='scribe-astra-v4',
              planner='claude (ręcznie, schemat SitBack)', asr='elevenlabs/scribe_v2', recipe=[], parts=parts,
              analysis_id=d.name + '-1', revision=0, history=[])
for f in ('review.json', 'review-pierwszy-automat.json'):
    (d / f).write_text(json.dumps(review, ensure_ascii=False))
kept = sum(b - a for a, b in keep_ranges(review))
print('słów', len(words), 'kart', len(cards), 'źródło', round(off, 1), 's, po cięciach', round(kept, 1), 's,',
      sum(c['decision'] == 'pending' for c in cards), 'do decyzji')
