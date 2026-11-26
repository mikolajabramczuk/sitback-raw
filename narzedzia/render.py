# -*- coding: utf-8 -*-
"""Krok 7: render surowego montażu z oryginałów według review.json (stan studia).

Zostaje wszystko poza kartami 'cut' (karty 'do decyzji' zostają, jak w eksporcie SitBack).
Kawałki: osobno z oryginału, granice przyciągnięte do siatki klatek, dźwięk z audio48.wav,
30 ms wyciszenia na każdym złączu, apad+atrim (dźwięk = dokładnie długość obrazu, inaczej rozjeżdża się synchron).
Sklejenie concat -c copy, potem loudnorm -14 LUFS i AAC 320k. Kawałki w eksport/kawalki/ są pamięcią podręczną:
po poprawkach przelicza się tylko zmienione.
Wynik: eksport/<wynik>, migawka stanu: eksport/review-render.json (do zmiany.py).
Użycie: python3 render.py FOLDER_PROJEKTU
"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from wspolne import projekt, keep_ranges, kadr, wejscie_ramki

d, cfg = projekt()
FPS = cfg.get('fps', 30)
BR = cfg.get('bitrate', '18M')
# "kodek": "h264" (domyślnie) albo "hevc" (połowa rozmiaru przy tej samej jakości; znacznik hvc1 dla QuickTime i Safari).
KODEK = cfg.get('kodek', 'h264')
VENC = ['-c:v', 'hevc_videotoolbox', '-tag:v', 'hvc1'] if KODEK == 'hevc' else ['-c:v', 'h264_videotoolbox']
# "rozdzielczosc": wysokość filmu (1080 albo 1440), szerokość 16:9.
H_OUT = int(cfg.get('rozdzielczosc', 1080)); W_OUT = H_OUT * 16 // 9
# "przenikanie": sekundy przenikania obrazu na cięciach (0 = twarde cięcie). Dźwięk i długość filmu bez zmian:
# przez pierwsze D sekund kolejnego fragmentu obraz przechodzi z klatek źródła tuż za końcem poprzedniego.
NPRZ = round(float(cfg.get('przenikanie', 0)) * FPS); PRZ = NPRZ / FPS
OUT = d / 'eksport'; SEG = OUT / 'kawalki'; SEG.mkdir(parents=True, exist_ok=True)
STATUS = OUT / 'status.json'
FINAL = OUT / cfg.get('wynik', d.name + '-surowy.mp4')


def status(**k):
    STATUS.write_text(json.dumps(k, ensure_ascii=False))


def jobs_for(review):
    out = []
    for a, b in keep_ranges(review):
        for p in review['parts']:
            s, e = max(a, p['offset']), min(b, p['offset'] + p['duration'])
            if e - s <= 0: continue
            ls, le = round((s - p['offset']) * FPS) / FPS, round((e - p['offset']) * FPS) / FPS
            if le - ls < 1 / FPS: continue
            strefy = p.get('ekran_strefy')
            if not strefy:
                out.append((p, ls, le)); continue
            for za, zb, crop in strefy:  # różne wycinki ekranu w czasie (np. przeglądarka i pulpit)
                cs, ce = round(max(ls, za) * FPS) / FPS, round(min(le, zb) * FPS) / FPS
                if ce - cs >= 1 / FPS: out.append((dict(p, ekran_crop=crop, _bez_fade_in=cs > ls, _bez_fade_out=ce < le), cs, ce))
    if not NPRZ: return out
    res = []
    for k, (p, s, e) in enumerate(out):
        ciecie = k > 0 and not p.get('_bez_fade_in')  # granica strefy ekranu to nie cięcie
        if ciecie and e - s >= PRZ + 2 / FPS:
            pa, _, ea = out[k - 1]
            res.append((dict(p, _bez_fade_out=True, _prz=(pa, ea)), s, round((s + PRZ) * FPS) / FPS))
            res.append((dict(p, _bez_fade_in=True), round((s + PRZ) * FPS) / FPS, e))
        else:
            res.append((p, s, e))
    return res


def extract(job):
    i, (p, s, e) = job
    dest = SEG / f'{i:05d}.mov'
    zk = f'{p.get("_bez_fade_in")}{p.get("_bez_fade_out")}|'
    prz = p.get('_prz')
    pk = f'|prz:{prz[0]["src"]}|{prz[0].get("ekran_crop")}|{prz[1]:.4f}|{PRZ}' if prz else ''
    key = f'v5|{p["src"]}|{p.get("ekran")}|{p.get("kamera_crop")}|{p.get("tlo")}|{p.get("ekran_crop")}|{zk}{KODEK}{BR}|{s:.4f}|{e:.4f}|{FPS}|{W_OUT}x{H_OUT}{pk}'
    meta = dest.with_suffix('.key')
    if dest.exists() and meta.exists() and meta.read_text() == key: return dest
    dur = e - s
    fi = '' if p.get('_bez_fade_in') else 'afade=t=in:st=0:d=0.03,'
    fo = '' if p.get('_bez_fade_out') else f'afade=t=out:st={max(0, dur - 0.03):.4f}:d=0.03,'
    fade = f'{fi}{fo}apad,atrim=end_sample={round(dur * 48000)}'
    wej = ['-ss', f'{s:.4f}', '-i', p['src'], '-ss', f'{s:.4f}', '-i', p['audio'],
           '-ss', f'{s:.4f}', '-i', p.get('ekran', p['src'])]
    rb = wejscie_ramki(p, W_OUT, H_OUT)
    wej += rb; n = 3 + (1 if rb else 0)
    if prz:
        # Poprzedni fragment: klatki źródła od jego końca, przenikają w początek tego fragmentu.
        pa, ea = prz
        t = f'{dur + 0.2:.4f}'
        wej += ['-ss', f'{ea:.4f}', '-t', t, '-i', pa['src'], '-ss', f'{ea:.4f}', '-t', t, '-i', pa.get('ekran', pa['src'])]
        ra = wejscie_ramki(pa, W_OUT, H_OUT); wej += ra
        fv = (kadr(p, W_OUT, H_OUT, FPS, 2, 0, out='vb', i_ramka=3 if rb else None) + ';'
              + kadr(pa, W_OUT, H_OUT, FPS, n + 1, n, out='va', i_ramka=n + 2 if ra else None) + ';'
              f'[va]tpad=stop_mode=clone:stop_duration=1,trim=duration={dur:.4f},setpts=PTS-STARTPTS[va2];'
              f'[vb]trim=duration={dur + 1 / FPS:.4f},setpts=PTS-STARTPTS[vb2];'
              f'[va2][vb2]xfade=transition=fade:duration={dur:.4f}:offset=0,format=yuv420p[v]')
    else:
        fv = kadr(p, W_OUT, H_OUT, FPS, 2, 0, i_ramka=3 if rb else None)
    cmd = ['ffmpeg', '-nostdin', '-y', '-v', 'error', *wej, '-t', f'{dur:.4f}',
           '-filter_complex', fv + f';[1:a]{fade}[a]',
           '-map', '[v]', '-map', '[a]', '-frames:v', str(round(dur * FPS)),
           *VENC, '-b:v', BR, '-pix_fmt', 'yuv420p', '-r', str(FPS),
           '-c:a', 'pcm_s24le', '-ar', '48000', '-ac', '1', str(dest)]
    # Koder sprzętowy (videotoolbox) potrafi się zawiesić: limit czasu i ponowienie.
    for proba in range(3):
        try:
            subprocess.run(cmd, check=True, timeout=120 + dur * 4); break
        except subprocess.TimeoutExpired:
            if proba == 2: raise
    meta.write_text(key)
    return dest


def main():
    review = json.loads((d / 'review.json').read_text())
    jobs = list(enumerate(jobs_for(review)))
    total = sum(e - s for _, (p, s, e) in jobs)
    status(busy=True, label=f'Renderuję 0/{len(jobs)} kawałków')
    t = time.time(); done = 0
    with ThreadPoolExecutor(3) as ex:
        for _ in ex.map(extract, jobs):
            done += 1
            if done % 5 == 0 or done == len(jobs): status(busy=True, label=f'Renderuję {done}/{len(jobs)} kawałków')
    lst = OUT / 'lista.txt'
    lst.write_text(''.join(f"file '{SEG / f'{i:05d}.mov'}'\n" for i, _ in jobs))
    joined = OUT / 'sklejone.mov'
    status(busy=True, label='Sklejam i wyrównuję głośność')
    subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', str(joined)], check=True)
    FINAL.unlink(missing_ok=True)  # nowy plik zamiast nadpisania: kopia w "gotowe" (twarde dowiązanie) zostaje cała do końca renderu
    subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-i', str(joined), '-c:v', 'copy', *VENC[2:],
                    '-af', 'loudnorm=I=-14:TP=-1:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '320k',
                    '-movflags', '+faststart', str(FINAL)], check=True)
    joined.unlink(); lst.unlink()
    for old in SEG.glob('*.mov'):
        if int(old.stem) >= len(jobs): old.unlink(); old.with_suffix('.key').unlink(missing_ok=True)
    shutil.copy(d / 'review.json', OUT / 'review-render.json')
    # "gotowe": gotowy plik poza projektem (twarde dowiązanie, bez zajmowania miejsca drugi raz).
    # Ścieżka do pliku .mp4 albo folder (wtedy nazwa z "gotowe_nazwa").
    if cfg.get('gotowe'):
        g = Path(cfg['gotowe'])
        if g.suffix.lower() != '.mp4': g = g / cfg.get('gotowe_nazwa', FINAL.name)
        g.parent.mkdir(parents=True, exist_ok=True); g.unlink(missing_ok=True); os.link(FINAL, g)
    status(busy=False, url='/api/film', label='Gotowe', seconds=round(time.time() - t), expected=round(total, 2),
           revision=review.get('revision'))
    print('GOTOWE', FINAL, round(total, 2), 's, render', round(time.time() - t), 's', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        status(busy=False, error=f'Render nie wyszedł: {exc}'[:300])
        raise
