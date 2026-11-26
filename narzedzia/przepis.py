# -*- coding: utf-8 -*-
"""Wypisuje aktualny przepis planowania cięć z silnika SitBack (PROMPT ze scribe_pipeline) i schemat odpowiedzi,
a po przepisie UZUPEŁNIENIE: własne reguły (mają pierwszeństwo przy pisaniu zostaw.json).
Czytaj go przed przygotowaniem zostaw.json, żeby decyzje były zgodne z SitBack.
Użycie: .venv/bin/python przepis.py"""
import json, sys
from wspolne import BACKEND
sys.path.insert(0, str(BACKEND))
import scribe_pipeline as sp

# Własne reguły montażu (opcjonalne) dopisz tutaj. Mają pierwszeństwo przed przepisem silnika.
UZUPELNIENIE = ''

print(sp.PROMPT)
print(UZUPELNIENIE)
print('\nSCHEMAT:', json.dumps(sp.SCHEMA, ensure_ascii=False))
