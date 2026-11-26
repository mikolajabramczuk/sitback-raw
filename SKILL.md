---
name: sitback-raw
description: Surowy montaż nagrań autora według receptury SitBack, lokalnie. Wycina tylko powtórki, falstarty, wtrącenia, pauzy i odgłosy (silnik SitBack v2: Scribe v2, whisperx, granice z energii dźwięku), skleja kilka nagrań w podanej kolejności, uruchamia studio SitBack w przeglądarce do przejrzenia całego filmu i poprawiania cięć, renderuje gotowy plik i nanosi poprawki autora (ze studia albo z czatu). Używaj, gdy autor daje nagranie lub kilka nagrań i prosi o surowy montaż, „zmontuj jak w SitBack”, „wytnij powtórki”, „zrób podgląd do przejrzenia”, „popraw cięcia”, „widzisz moje poprawki?”, „wyrenderuj z moimi poprawkami”. Także /sitback-raw.
---

# sitback-raw

Surowy montaż: zostaje cały materiał poza powtórkami i śmieciami. Nic nie jest przestawiane ani skracane redakcyjnie. Gdy autor mówi, żeby nie pytać, nie pytaj: pracuj do gotowego studia.

Skrypty są w `~/.claude/skills/sitback-raw/narzedzia/` (dalej `N`). Python ze whisperx: `~/.claude/skills/sitback-raw/.venv/bin/python` (dalej `PY`). Pozostałe skrypty działają też na systemowym `python3`. Każdy skrypt przyjmuje folder projektu jako pierwszy argument.

## Zasady, których nie łamać

- Dźwięk z `.mov` autora dekoduj tylko przez `afconvert` (robi to `przygotuj.py`). ffmpeg czyta go jako szum.
- Plan cięć przygotowujesz Ty, w schemacie SitBack. Najpierw przeczytaj aktualny przepis: `PY N/przepis.py`. Zostaje ostatnie pełne podejście każdej myśli. Nie skleja się hybryd z kilku podejść.
- Poprawek autora w `review.json` nigdy nie nadpisuj. `scal.py` odmawia bez `--wymus`. Przed `--wymus` zapytaj.
- Gdy autor poprawia w studiu, jego decyzja jest ostateczna. Nie cofaj jej przy kolejnych zmianach.
- Pliki: tylko aktualny render. Kawałki w `eksport/kawalki/` to pamięć podręczna, zostaw je do końca pracy nad filmem.

## Układ projektu

Folder montażu, np. `filmy/<film>/montaz/`:

```
projekt.json             konfiguracja (tworzysz w kroku 0)
podglad.mp4              720p, wszystkie części sklejone (oś czasu studia)
<key>/                   audio48.wav, audio.wav, slowa.txt, zostaw.json, plan-claude.json, wynik.json, scribe-astra-v4/
review.json              stan montażu = to, co widzi i zmienia studio
review-pierwszy-automat.json
historia/                stan sprzed każdej zmiany
eksport/<wynik>.mp4      gotowy film, eksport/review-render.json = stan z ostatniego renderu
project.md               notatki z sesji (dopisuj)
```

## Proces

### 0. Konfiguracja

```json
{"nazwa": "Mój film", "wynik": "moj-film-surowy.mp4", "port": 4193,
 "czesci": [{"key": "intro", "name": "Intro", "src": "/abs/intro.mov"},
            {"key": "czym-jest", "name": "Część druga", "src": "/abs/czym-jest.mov"}]}
```

Kolejność `czesci` to kolejność w filmie, tak jak podał autor. Port wybierz wolny (kolejne filmy: 4193, 4194, …).

### 1. Dźwięk i podgląd

`python3 N/przygotuj.py DIR` dekoduje dźwięk, zapisuje długości i fps, robi `podglad.mp4`. Długie nagrania: uruchom w tle.

### 2. Transkrypcja

Dla każdej części równolegle: `PY N/analiza.py DIR KEY > DIR/KEY/analiza.log 2>&1`. Pierwsze uruchomienie kończy się po transkrypcji komunikatem „czekam na plan-claude.json” i zapisuje `KEY/slowa.txt`. Klucz `ELEVENLABS_API_KEY` ustaw w zmiennej środowiskowej albo w pliku `.env` w folderze skilla.

### 3. Plan cięć (Twoja praca)

1. `PY N/przepis.py`: przepis SitBack i uzupełnienie z poprawek autora (ma pierwszeństwo).
2. `python3 N/frazy.py DIR KEY`: transkrypcja frazami z id pierwszego słowa i czasem.
3. Przeczytaj całość. Napisz `KEY/zostaw.json`:
   ```json
   {"keep": [[12, 85], [140, 402]], "aside": [[86, 99]], "summary": "Jedno zdanie tematu."}
   ```
   `keep` to zakresy id słów, które zostają (włącznie, rosnąco). Wszystko pomiędzy zostaje wycięte jako wcześniejsze podejście. `aside` to wycinane wtrącenia spoza filmu (rozmowa z kimś, komentarz do kamery).
4. `python3 N/plan_z_zostaw.py DIR KEY`, potem znowu `PY N/analiza.py DIR KEY`. Transkrypcja jest w pamięci podręcznej. Silnik ustala granice, pauzy i karty „do decyzji”, wynik w `KEY/wynik.json`.

Przy łączeniu części sprawdź styki. Gdy koniec jednej części zapowiada to, co następna powtarza (np. „więc zaczynamy z pierwszą kwestią”), wytnij powtórzenie.

### 4. Studio

1. `python3 N/scal.py DIR` tworzy `review.json`.
2. Serwer uruchom przez `.claude/launch.json` projektu (`preview_start`):
   ```json
   {"name": "montaz-<film>", "runtimeExecutable": "python3",
    "runtimeArgs": ["~/.claude/skills/sitback-raw/narzedzia/studio_serwer.py", "<DIR>"], "port": <port>}
   ```
3. Sprawdź w przeglądarce, że kadr jest cały, a taśma i tekst się wczytały.

W studiu autor przegląda film, zmienia decyzje i przeciąga zakresy na taśmie. Każda zmiana zapisuje się od razu do `review.json`, poprzedni stan trafia do `historia/`. Przycisk „Pobierz film” uruchamia render.

### 5. Render

`python3 N/render.py DIR` (albo „Pobierz film” w studiu). Kawałki z oryginału w pełnej jakości, 30 ms wyciszenia na złączach, -14 LUFS. Ponowny render przelicza tylko zmienione kawałki.

Kontrola po renderze: długość obrazu i dźwięku z `ffprobe` mają być równe. Długość ma się zgadzać z `expected` w `eksport/status.json`.

### 6. Poprawki

- „Widzisz moje poprawki?” Uruchom `python3 N/zmiany.py DIR`. Pokazuje wycięte i przywrócone fragmenty względem ostatniego renderu (`--od-automatu`: względem pierwszego wyniku) i zmianę długości. Odpowiedz krótko, co widzisz. Napisz też, czy plik mp4 je zawiera (porównaj `revision` w `eksport/status.json` z `review.json`).
- Poprawka opisana w czacie, np. „wytnij w intro od 1:02 do 1:05” albo „w filmie 4:10–4:13 zostaw”:
  `python3 N/popraw.py DIR --czesc KEY 62 65 --wytnij`
  albo `--film 250 253 --zostaw`, albo `--zrodlo A B`.
  Najpierw z `--proba`, żeby zobaczyć tekst zakresu. Brzegi rozszerzają się do całych słów. Po zapisie otwarte studio trzeba odświeżyć, inaczej odrzuci zapis jako nieaktualny.
- Gdy autor opisuje miejsce słowami, znajdź je w `review.json` (`words`: text, start, end na osi źródła) i użyj `--zrodlo`.
- Po poprawkach wyrenderuj ponownie (krok 5). Wzorzec, który autor poprawia wielokrotnie (np. zawsze wycina „dobra, więc”), dopisz do sekcji „Wnioski” niżej.

### 7. Na koniec

Dopisz do `project.md`: co zrobiono, długość przed i po, nierozstrzygnięte miejsca (drobne potknięcia wewnątrz zachowanych zdań, brakujące treści). Podaj autorowi link do studia i ścieżkę do pliku.

## Wnioski z poprzednich montaży

Tu dopisuj wzorce, które autor poprawia wielokrotnie.
