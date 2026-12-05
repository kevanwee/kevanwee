"""The collection admin: review, edit and re-sort the card collection in a browser, on this machine only.

    python portfolio/scripts/worlds/collection/admin.py        then open http://127.0.0.1:8765

It serves admin.html and a small JSON API over collection.json, listening on 127.0.0.1 only (nothing is deployed:
the live site never runs this). Edits are previewed by re-running the sorter in memory; Save writes collection.json
and pages.json beside it, which you commit like any other change.

  GET  /api/state           the collection, its pages, warnings and the known species
  POST /api/sort            {collection} -> pages and warnings for it, nothing written
  POST /api/save            {collection} -> writes collection.json and pages.json, returns the new state
  GET  /img/<id>.jpg        a card's scan from public/rustboro/museum (if there is one)
"""
import copy, json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sorter  # noqa: E402

COLLECTION, PAGES = HERE / 'collection.json', HERE / 'pages.json'
IMAGES = HERE.parents[2] / 'public/rustboro/museum'      # the card scans (images.json says where each came from)
BASE_S = dict(sorter.S)
PORT = 8765


def run(collection):
    """Sort a collection without touching the module's table between runs."""
    sorter.S.clear(); sorter.S.update(BASE_S)
    cards = sorter.load(copy.deepcopy(collection))
    return dict(pages=sorter.sort_pages(cards), warnings=sorter.check(cards))


def dump(collection):
    """One card per line, as the file is kept (small diffs per edit)."""
    head = {k: v for k, v in collection.items() if k != 'cards'}
    lines = ['{'] + [f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},' for k, v in head.items()]
    cards = [f'  {json.dumps(c, ensure_ascii=False)}' for c in collection['cards']]
    return '\n'.join(lines + [' "cards": [', ',\n'.join(cards), ' ]', '}']) + '\n'


def state():
    collection = json.loads(COLLECTION.read_text(encoding='utf-8'))
    out = run(collection)
    images = sorted(p.stem for p in IMAGES.glob('*.jpg')) if IMAGES.exists() else []
    return dict(collection=collection, species=dict(sorter.S), images=images, **out)


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind='application/json'):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        if self.path in ('/', '/index.html'): return self.send(200, (HERE / 'admin.html').read_bytes(), 'text/html; charset=utf-8')
        if self.path == '/api/state': return self.send(200, state())
        if self.path.startswith('/img/'):
            f = IMAGES / Path(self.path[5:]).name
            if f.suffix == '.jpg' and f.is_file(): return self.send(200, f.read_bytes(), 'image/jpeg')
        self.send(404, {'error': 'not found'})

    def do_POST(self):
        # same-origin only: a page on another site can't post to this server
        if self.headers.get('Origin') not in (None, f'http://127.0.0.1:{PORT}', f'http://localhost:{PORT}'):
            return self.send(403, {'error': 'cross-origin request refused'})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
            collection = body['collection']
            assert isinstance(collection.get('cards'), list)
        except (ValueError, KeyError, AssertionError, AttributeError):
            return self.send(400, {'error': 'expected {"collection": {"cards": [...]}}'})
        try:
            out = run(collection)
        except Exception as e:  # a bad edit (e.g. a malformed species row): report it, don't save
            return self.send(400, {'error': f'sorter failed: {e!r}'})
        if self.path == '/api/sort': return self.send(200, out)
        if self.path == '/api/save':
            COLLECTION.write_text(dump(collection), encoding='utf-8')
            PAGES.write_text(json.dumps(dict(pages=out['pages']), indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
            return self.send(200, state())
        self.send(404, {'error': 'not found'})

    def log_message(self, fmt, *args):
        sys.stderr.write('  ' + fmt % args + '\n')


if __name__ == '__main__':
    if len(sys.argv) > 1: PORT = int(sys.argv[1])
    print(f'Collection admin on http://127.0.0.1:{PORT}  (Ctrl+C to stop)')
    ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
