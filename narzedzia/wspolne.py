# -*- coding: utf-8 -*-
"""Wspólne ścieżki i konfiguracja projektu sitback-raw.

Projekt to folder montażu z plikiem projekt.json:
{
  "nazwa": "Mój film",                 # tytuł w studiu
  "wynik": "moj-film-surowy.mp4",      # nazwa pliku w eksport/
  "port": 4193,
  "czesci": [{"key": "intro", "name": "Intro", "src": "/abs/sciezka/intro.mov"}, ...]
}
przygotuj.py dopisuje do części "duration" (długość obrazu), a do projektu "fps".
"""
import json, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
import os
SITBACK = Path(os.environ.get('SITBACK_DIR', '~/sitback/aplikacja')).expanduser()
BACKEND = SITBACK / 'montaz' / 'backend'
PY = SKILL / '.venv' / 'bin' / 'python'


def projekt(arg=None):
    d = Path(arg or sys.argv[1]).expanduser().resolve()
    cfg = json.loads((d / 'projekt.json').read_text())
    return d, cfg


def zapisz(d, cfg):
    (d / 'projekt.json').write_text(json.dumps(cfg, ensure_ascii=False, indent=2))


def keep_ranges(review):
    """Zakresy zostawione na osi źródła (wszystko poza kartami 'cut')."""
    cuts = sorted((c['start'], c['end']) for c in review['cards'] if c['decision'] == 'cut')
    keep, cur = [], 0.0
    for a, b in cuts:
        if a > cur: keep.append((cur, a))
        cur = max(cur, b)
    # końcówka krótsza niż 0,1 s to resztka po cięciu (render zawiesza się na kawałku z 1 klatki za końcem nagrania)
    if review['duration'] - cur > 0.1: keep.append((cur, review['duration']))
    return keep


def gdzie(review, t):
    """Czas osi źródła -> 'Nazwa części m:ss'."""
    for p in review['parts'][::-1]:
        if t >= p['offset'] - 1e-6:
            x = t - p['offset']
            return f"{p['name']} {int(x // 60)}:{x % 60:04.1f}"
    return f'{t:.1f}'


def film_na_zrodlo(review, t):
    """Czas gotowego filmu (po cięciach) -> czas osi źródła."""
    acc = 0.0
    for a, b in keep_ranges(review):
        if t <= acc + (b - a): return a + (t - acc)
        acc += b - a
    return review['duration']


def zrodlo_na_film(review, t):
    acc = 0.0
    for a, b in keep_ranges(review):
        if t < a: return acc
        if t <= b: return acc + (t - a)
        acc += b - a
    return acc


def _ramka(tlo, W, H, R, boksy):
    """Tło z przezroczystymi otworami (zaokrąglone rogi). Tworzone raz, trzymane w SKILL/cache/."""
    import hashlib, subprocess, os, threading
    klucz = hashlib.md5(repr((str(tlo), Path(tlo).stat().st_mtime, W, H, R, boksy)).encode()).hexdigest()[:12]
    wyj = SKILL / 'cache' / f'ramka-{klucz}.png'
    if not wyj.exists():
        wyj.parent.mkdir(exist_ok=True)
        # Zapis przez plik tymczasowy: równoległe kawałki nie przeczytają niedokończonej ramki.
        tmp = wyj.with_name(f'{wyj.stem}.{os.getpid()}.{threading.get_ident()}.png')
        subprocess.run([str(PY), str(Path(__file__).parent / 'ramka.py'), str(tlo), str(tmp), str(W), str(H), str(R)]
                       + [','.join(map(str, b)) for b in boksy], check=True)
        os.replace(tmp, wyj)
    return wyj


def _nakladka(p, W, H):
    """Układ „nakładka” (p["uklad"] == "nakladka", jak w Telli): ekran na środku-prawo na ok. 87% wysokości,
    pionowa kamera 9:16 po lewej, wyśrodkowana w pionie, nachodzi na ekran. Proporcje zmierzone z Telli."""
    ew, eh = (p.get('ekran_crop') or p['ekran_wh'])[:2]
    ev = lambda v: int(round(v)) // 2 * 2
    sw = ev(0.749 * W); sh = ev(sw * eh / ew)
    if sh > 0.87 * H: sh = ev(0.87 * H); sw = ev(sh * ew / eh)
    sx, sy = ev(0.154 * W), ev((H - sh) / 2)
    cw = ev(0.164 * W); ch = ev(cw * 16 / 9)
    cx, cy = ev(0.017 * W), ev((H - ch) / 2)
    R = max(2, round(14 * W / 1920))
    return dict(sx=sx, sy=sy, sw=sw, sh=sh, cx=cx, cy=cy, cw=cw, ch=ch, R=R)


def _uklad(p, W, H):
    if p.get('uklad') == 'nakladka':
        u = _nakladka(p, W, H)
        return u['cx'], u['cw'], u['R'], u['sx'], u['sy'], u['sw'], u['sh']
    ew, eh = p.get('ekran_crop', p['ekran_wh'])[:2]
    f = W / 1920
    ev = lambda v: int(round(v)) // 2 * 2
    M, G, C, R = ev(28 * f), ev(20 * f), ev(262 * f), max(2, round(18 * f))
    sh = H - 2 * M; sw = ev(sh * ew / eh)
    if M + C + G + sw > W - M:
        sw = W - 2 * M - C - G; sh = ev(sw * eh / ew)
    return M, C, R, W - M - sw, M, sw, sh


def wejscie_ramki(p, W, H):
    """Argumenty ffmpeg dodatkowego wejścia z ramką (tło z otworami) albo [] gdy części nie trzeba ramki.
    Wywołujący dodaje je jako ostatnie wejście i podaje jego numer jako i_ramka."""
    if not (p.get('ekran') and p.get('tlo')): return []
    if p.get('uklad') == 'nakladka':
        import hashlib, subprocess, os, threading
        u = _nakladka(p, W, H)
        boks = f"{u['sx']},{u['sy']},{u['sw']},{u['sh']}"; kam = f"{u['cw']},{u['ch']}"
        klucz = hashlib.md5(repr(('nakl1', str(p['tlo']), Path(p['tlo']).stat().st_mtime, W, H, u)).encode()).hexdigest()[:12]
        r = SKILL / 'cache' / f'ramka-nakl-{klucz}.png'
        if not r.exists():
            r.parent.mkdir(exist_ok=True)
            tmp = r.with_name(f'{r.stem}.{os.getpid()}.{threading.get_ident()}.png')
            subprocess.run([str(PY), str(Path(__file__).parent / 'ramka_nakladka.py'), str(p['tlo']), str(tmp),
                            str(W), str(H), str(u['R']), boks, kam], check=True)
            os.replace(tmp, r)
        return ['-loop', '1', '-framerate', str(p.get('_fps', 30)), '-i', str(r)]
    M, C, R, sx, sy, sw, sh = _uklad(p, W, H)
    r = _ramka(p['tlo'], W, H, R, [(M, M, M + C, M + C), (sx, sy, sx + sw, sy + sh)])
    return ['-loop', '1', '-framerate', str(p.get('_fps', 30)), '-i', str(r)]


def kadr(p, W, H, fps, i_ekran, i_kam, out='v', i_ramka=None):
    """Filtr obrazu części. Bez "ekran": samo nagranie (src) przeskalowane do WxH.
    Z "ekran" (nagrania Tella: osobno ekran i kamera), układ jak w Telli:
    kamera w kwadracie w lewym górnym rogu, ekran po prawej na pełną wysokość.
    Z p["tlo"] (obraz) i wejściem z wejscie_ramki() pod numerem i_ramka: tło z obrazu i zaokrąglone rogi.
    Nic na siebie nie zachodzi.
    p["kamera_crop"] = [w, h, x, y] kwadratowy wycinek z kamery (domyślnie 960x960 z nagrania 1920x1080).
    p["ekran_crop"] = [w, h, x, y] wycinek z nagrania ekranu, np. bez paska kart i adresu przeglądarki."""
    if not p.get('ekran'):
        return f'[{i_kam}:v]scale={W}:{H},setsar=1,fps={fps}[{out}]'
    if p.get('uklad') == 'nakladka' and i_ramka is not None:
        u = _nakladka(p, W, H)
        ec = p.get('ekran_crop')
        ecrop = f'crop={ec[0]}:{ec[1]}:{ec[2]}:{ec[3]},' if ec else ''
        cr = p.get('kamera_crop', [608, 1080, 656, 0])
        return (f'[{i_ekran}:v]setpts=PTS-STARTPTS,fps={fps},{ecrop}scale={u["sw"]}:{u["sh"]}:flags=lanczos,'
                f'pad={W}:{H}:{u["sx"]}:{u["sy"]}:color=0x111111,setsar=1[e_{out}];'
                f'[{i_ramka}:v]format=rgba,setsar=1,split[ra_{out}][rb_{out}];'
                f'[ra_{out}]crop={W}:{H}:0:0[r_{out}];'
                f'[rb_{out}]crop={u["cw"]}:{u["ch"]}:0:{H},format=gray[m_{out}];'
                f'[{i_kam}:v]setpts=PTS-STARTPTS,fps={fps},crop={cr[0]}:{cr[1]}:{cr[2]}:{cr[3]},'
                f'scale={u["cw"]}:{u["ch"]}:flags=lanczos,setsar=1,format=rgba[k0_{out}];'
                f'[k0_{out}][m_{out}]alphamerge[k_{out}];'
                f'[e_{out}][r_{out}]overlay=0:0:shortest=1[er_{out}];'
                f'[er_{out}][k_{out}]overlay={u["cx"]}:{u["cy"]},format=yuv420p[{out}]')
    M, C, R, sx, sy, sw, sh = _uklad(p, W, H)
    ec = p.get('ekran_crop')
    ecrop = f'crop={ec[0]}:{ec[1]}:{ec[2]}:{ec[3]},' if ec else ''
    cr = p.get('kamera_crop', [960, 960, 650, 0])
    base = (f'[{i_ekran}:v]setpts=PTS-STARTPTS,fps={fps},{ecrop}scale={sw}:{sh}:flags=lanczos,pad={W}:{H}:{sx}:{sy}:color=0x111111,setsar=1[e_{out}];'
            f'[{i_kam}:v]setpts=PTS-STARTPTS,fps={fps},crop={cr[0]}:{cr[1]}:{cr[2]}:{cr[3]},scale={C}:{C},setsar=1[k_{out}];')
    if i_ramka is None or not p.get('tlo'):
        return base + f'[e_{out}][k_{out}]overlay={M}:{M},setsar=1[{out}]'
    return (base + f'[e_{out}][k_{out}]overlay={M}:{M}[ek_{out}];'
            f'[{i_ramka}:v]format=rgba,setsar=1[r_{out}];[ek_{out}][r_{out}]overlay=0:0:shortest=1,format=yuv420p[{out}]')
