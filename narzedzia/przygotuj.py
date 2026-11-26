# -*- coding: utf-8 -*-
"""Krok 1: dźwięk i podgląd.

Dla każdej części: <key>/audio48.wav (afconvert, bo ffmpeg czyta dźwięk z .mov autora jako szum),
<key>/audio.wav (16 kHz mono do Scribe), długość obrazu w projekt.json.
Na końcu podglad.mp4: wszystkie części sklejone w 720p (oś czasu studia = suma długości obrazu).
Użycie: python3 przygotuj.py FOLDER_PROJEKTU [--bez-podgladu]
"""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from wspolne import projekt, zapisz, kadr, wejscie_ramki


def probe(src, entries, stream=None):
    cmd = ['ffprobe', '-v', 'error'] + (['-select_streams', stream] if stream else []) + \
          ['-show_entries', entries, '-of', 'csv=p=0', src]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def czesc(args):
    d, p = args
    k = d / p['key']; k.mkdir(exist_ok=True)
    a48 = k / 'audio48.wav'
    if not a48.exists():
        subprocess.run(['afconvert', '-f', 'WAVE', '-d', 'LEI24@48000', p['src'], str(a48)], check=True)
    if not (k / 'audio.wav').exists():
        subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-i', str(a48), '-ac', '1', '-ar', '16000',
                        '-c:a', 'pcm_s16le', str(k / 'audio.wav')], check=True)
    vdur = float(probe(p['src'], 'stream=duration', 'v:0') or probe(p['src'], 'format=duration'))
    num, den = probe(p['src'], 'stream=r_frame_rate', 'v:0').split('/')
    if p.get('ekran'):
        p = dict(p, ekran_wh=[int(v) for v in probe(p['ekran'], 'stream=width,height', 'v:0').split(',')])
    return dict(p, duration=round(vdur, 5)), round(int(num) / int(den), 3)


def main():
    d, cfg = projekt()
    with ThreadPoolExecutor(3) as ex:
        res = list(ex.map(czesc, [(d, p) for p in cfg['czesci']]))
    cfg['czesci'] = [p for p, _ in res]
    fps = {f for _, f in res}
    if len(fps) > 1: print('UWAGA: różne fps części', fps, '- render przyjmie pierwszą wartość')
    cfg['fps'] = res[0][1]
    zapisz(d, cfg)
    for p in cfg['czesci']: print(p['key'], p['duration'], 's')
    if '--bez-podgladu' in sys.argv: return
    # Obraz składany z odcinków: część bez "ekran_strefy" to jeden odcinek, ze strefami po jednym na strefę
    # (każda strefa ma własny wycinek ekranu i własną ramkę). Dźwięk osobno, cały z audio48.
    args, fc, vl, al, fps = [], '', [], [], cfg['fps']
    for i, p in enumerate(cfg['czesci']):
        segs = [(max(0, za), min(p['duration'], zb), crop) for za, zb, crop in p.get('ekran_strefy') or []] \
            or [(0, p['duration'], p.get('ekran_crop'))]
        for j, (sa, sb, crop) in enumerate(segs):
            if sb - sa < 1 / fps: continue
            q = dict(p, ekran_crop=crop) if crop else p
            cut = ['-ss', f'{sa:.4f}', '-t', f'{sb - sa:.4f}']
            args += [*cut, '-i', p['src'], *cut, '-i', p.get('ekran', p['src'])]
            rm = wejscie_ramki(q, 1280, 720)
            # wejścia: kamera, ekran, (ramka) - numerujemy po kolei
            idx = sum(1 for x in args if x == '-i') - 2
            ir = None
            if rm:
                args += rm; ir = idx + 2
            fc += kadr(q, 1280, 720, fps, idx + 1, idx, f'v{i}_{j}', i_ramka=ir) + \
                  f';[v{i}_{j}]trim=end_frame={round((sb - sa) * fps)},setpts=PTS-STARTPTS[w{i}_{j}];'
            vl.append(f'[w{i}_{j}]')
    for i, p in enumerate(cfg['czesci']):
        args += ['-i', str(d / p['key'] / 'audio48.wav')]
        ai = sum(1 for x in args if x == '-i') - 1
        fc += f'[{ai}:a]apad=whole_dur={p["duration"]},atrim=end={p["duration"]}[a{i}];'
        al.append(f'[a{i}]')
    fc += ''.join(vl) + f'concat=n={len(vl)}:v=1:a=0[v];' + ''.join(al) + f'concat=n={len(al)}:v=0:a=1[a]'
    ramki = []
    subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', *args, *ramki, '-filter_complex', fc, '-map', '[v]', '-map', '[a]',
                    '-c:v', 'h264_videotoolbox', '-b:v', '3M', '-g', '30', '-c:a', 'aac', '-b:a', '128k',
                    '-movflags', '+faststart', str(d / 'podglad.mp4')], check=True)
    tot = sum(p['duration'] for p in cfg['czesci'])
    print('podglad.mp4', probe(str(d / 'podglad.mp4'), 'format=duration'), 's, oczekiwane', round(tot, 3))


if __name__ == '__main__':
    main()
