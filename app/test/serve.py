"""Test server: the site copy, plus a self-test the app runs inside itself and reports back."""
import http.server, sys, json, os
from pathlib import Path
ROOT, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(); T = (Path(__file__).parent / 'selftest.js').read_text(); os.chdir(ROOT)
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(s, *a): pass
    def do_GET(s):
        p = s.path.split('?')[0].split('#')[0]
        if p in ('/', '/events/', '/buses/', '/politics/', '/safety/', '/help/'):
            b = (ROOT / p.strip('/') / 'index.html').read_text().replace('location.protocol==="http:"&&', 'false&&').replace('</body>', f'<script>{T}</script></body>').encode(); s.send_response(200); s.send_header('content-type', 'text/html; charset=utf-8'); s.send_header('content-length', str(len(b))); s.end_headers(); return s.wfile.write(b)
        super().do_GET()
    def do_POST(s):
        b = s.rfile.read(int(s.headers['content-length'])); OUT.write_bytes(b); print(b.decode()[:3000], flush=True); s.send_response(204); s.end_headers()
http.server.ThreadingHTTPServer(('0.0.0.0', 8080), H).serve_forever()
