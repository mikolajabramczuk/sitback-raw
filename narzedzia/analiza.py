# -*- coding: utf-8 -*-
"""Krok 2 i 4: silnik SitBack v2 (scribe_pipeline.analyze_prepared, scribe-astra-v4) na jednej części.

Pierwsze uruchomienie: Scribe v2 + dopasowanie whisperx, zapisuje <key>/slowa.txt i kończy
(plan cięć przygotowuje Claude zamiast GPT przez OpenRouter).
Drugie uruchomienie (gdy jest <key>/plan-claude.json): granice cięć z energii dźwięku, pauzy, kontrole -> <key>/wynik.json.
Transkrypcja jest w pamięci podręcznej (<key>/scribe-astra-v4/), drugie uruchomienie nie płaci za Scribe.
Użycie: .venv/bin/python analiza.py FOLDER_PROJEKTU KEY
"""
import os, sys, wave, json
from pathlib import Path
from wspolne import projekt, BACKEND

ENV = Path(__file__).resolve().parent.parent / '.env'
if not os.environ.get('ELEVENLABS_API_KEY') and ENV.exists():
    for line in ENV.read_text().splitlines():
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            if k.strip() == 'ELEVENLABS_API_KEY': os.environ['ELEVENLABS_API_KEY'] = v.strip().strip('"').strip("'")
sys.path.insert(0, str(BACKEND))
import scribe_pipeline as sp

d, cfg = projekt()
folder = d / sys.argv[2]


def plan(words, out, log, recipe=None):
    f = folder / 'plan-claude.json'
    if not f.exists():
        (folder / 'slowa.txt').write_text('\n'.join(f"{w['id']}\t{w['start']:.2f}\t{w['text']}" for w in words))
        print(folder.name, 'TRANSKRYPCJA GOTOWA, czekam na plan-claude.json', flush=True); sys.exit(0)
    a = json.loads(f.read_text()); a['planner'] = 'claude (ręcznie, schemat SitBack)'; return a


sp.plan = plan
sp.audit = lambda data, out, log: None
with wave.open(str(folder / 'audio.wav')) as f: dur = f.getnframes() / f.getframerate()
data = sp.analyze_prepared(folder, dur, lambda m: print(folder.name, '|', m, flush=True))
(folder / 'wynik.json').write_text(json.dumps(data, ensure_ascii=False))
c = data['cards']
print(folder.name, 'GOTOWE', len(data['words']), 'słów', len(c), 'kart', sum(x['decision'] == 'cut' for x in c), 'cut',
      sum(x['decision'] == 'pending' for x in c), 'pending', data.get('checks'), flush=True)
