# sitback-raw

Skill dla Claude Code do surowego montażu nagrań „gadającej głowy”: wycina powtórki, falstarty, wtrącenia, pauzy i odgłosy, skleja kilka nagrań, otwiera studio w przeglądarce do przejrzenia cięć i renderuje gotowy plik.

## Wymagania

- Silnik SitBack (`scribe_pipeline` i studio) w folderze wskazanym przez zmienną `SITBACK_DIR` (domyślnie `~/sitback/aplikacja`). Skill sam w sobie nie zawiera silnika ani przepisu planowania cięć.
- Python z whisperx w `.venv` w folderze skilla, ffmpeg, macOS (`afconvert`).
- Klucz ElevenLabs (`ELEVENLABS_API_KEY`) w środowisku albo w pliku `.env` w folderze skilla.

## Instalacja

```bash
git clone https://github.com/mikolajabramczuk/sitback-raw ~/.claude/skills/sitback-raw
```

Instrukcja działania: [SKILL.md](SKILL.md).
