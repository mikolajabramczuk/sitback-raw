# -*- coding: utf-8 -*-
"""Krok 6: lokalne studio montażu SitBack dla projektu.

Adresy:
  /                     -> /studio/
  /studio/*             strona studia (skill, folder studio/)
  /sitback/*            moduły studia SitBack (sitback/aplikacja)
  /projekt/*            pliki projektu (podglad.mp4, eksport/...)
  GET  /api/config      nazwa projektu i adresy
  GET  /api/review      stan montażu (review.json)
  POST /api/review      zapis po każdej zmianie w studiu (poprzedni stan -> historia/)
  POST /api/export      start renderu (render.py), GET /api/export: stan renderu
  GET  /api/film        adres gotowego pliku
Obsługa Range i brak pamięci podręcznej z serwera prób SitBack.
Użycie: python3 studio_serwer.py FOLDER_PROJEKTU [port]
"""
import importlib.util, json, os, subprocess, sys, time
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
from wspolne import projekt, SKILL, SITBACK

spec = importlib.util.spec_from_file_location('serwer_prob', SITBACK / 'narzedzia' / 'serwer-prob.py')
sp = importlib.util.module_from_spec(spec); spec.loader.exec_module(sp)

D, CFG = projekt()
REVIEW, HIST, STATUS = D / 'review.json', D / 'historia', D / 'eksport' / 'status.json'
WYNIK = CFG.get('wynik', D.name + '-surowy.mp4')
ROOTS = {'studio': SKILL / 'studio', 'sitback': SITBACK, 'projekt': D}


class Handler(sp.NoCacheHandler):
    def translate_path(self, path):
        parts = unquote(urlsplit(path).path).lstrip('/').split('/', 1)
        base = ROOTS.get(parts[0])
        if not base: return str(SKILL / 'studio' / '__brak__')
        # normpath zamiast resolve: blokuje „..”, ale pozwala na dowiązania wewnątrz projektu.
        p = os.path.normpath(os.path.join(str(base), parts[1] if len(parts) > 1 else ''))
        return p if p.startswith(str(base)) else str(SKILL / 'studio' / '__brak__')

    def _json(self, obj, code=200):
        raw = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers(); self.wfile.write(raw)

    def send_head(self):
        # Serwer prób czyta zakres do pamięci; otwarty zakres „bytes=N-” przy dużym podglądzie ograniczamy do 8 MB.
        r = (self.headers.get('Range') or '').strip()
        if r.startswith('bytes=') and r.endswith('-') and r[6:-1].isdigit():
            n = int(r[6:-1]); del self.headers['Range']; self.headers['Range'] = f'bytes={n}-{n + 8 * 1024 * 1024 - 1}'
        return super().send_head()

    def do_GET(self):
        if self.path in ('/', '/studio'):
            self.send_response(302); self.send_header('Location', '/studio/'); self.end_headers(); return
        if self.path.startswith('/api/config'):
            return self._json({'name': CFG.get('nazwa', D.name), 'id': D.name, 'preview': '/projekt/podglad.mp4'})
        if self.path.startswith('/api/review'):
            return self._json(json.loads(REVIEW.read_text()))
        if self.path.startswith('/api/export'):
            return self._json(json.loads(STATUS.read_text()) if STATUS.exists() else {'busy': False})
        if self.path.startswith('/api/film'):
            return self._json({'url': '/projekt/eksport/' + WYNIK})
        return super().do_GET()

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        if self.path.startswith('/api/review'):
            data = json.loads(body)
            cur = json.loads(REVIEW.read_text())
            if data.get('revision', 0) <= cur.get('revision', 0):
                return self._json({'error': 'Zmiany zapisano gdzie indziej. Odśwież montaż.'}, 409)
            HIST.mkdir(exist_ok=True)
            (HIST / f'review-{int(time.time() * 1000)}.json').write_text(REVIEW.read_text())
            tmp = REVIEW.with_suffix('.tmp'); tmp.write_text(json.dumps(data, ensure_ascii=False)); tmp.replace(REVIEW)
            return self._json({'ok': True, 'revision': data.get('revision')})
        if self.path.startswith('/api/export'):
            cur = json.loads(STATUS.read_text()) if STATUS.exists() else {}
            if cur.get('busy'): return self._json(cur)
            STATUS.parent.mkdir(exist_ok=True)
            STATUS.write_text(json.dumps({'busy': True, 'label': 'Startuję render…'}))
            subprocess.Popen([sys.executable, str(SKILL / 'narzedzia' / 'render.py'), str(D)], cwd=str(D),
                             stdout=open(D / 'eksport' / 'render.log', 'a'), stderr=subprocess.STDOUT)
            return self._json({'busy': True, 'label': 'Startuję render…'})
        self.send_error(404)


if __name__ == '__main__':
    port = int(sys.argv[2]) if len(sys.argv) > 2 else int(CFG.get('port', 4193))
    srv = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    print(f'Studio: http://localhost:{port}/', flush=True)
    srv.serve_forever()
