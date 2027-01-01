"""Breaks every source on purpose and checks that visitors would still see the last good copy.   python tests/broken_test.py KEEP_FOLDER

Each round every website the updaters read "fails" in a different way: no answer, a dropped connection, an error page, an empty page,
or an empty list. Nothing real is contacted and nothing in the project is changed: it all runs in a throwaway copy.
"""
import json, os, shutil, subprocess as S, sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parent.parent; KEEP = Path(sys.argv[1]); fails = []
FAKE = '''
import io, os, time, urllib.error, urllib.request as Q
HOW = os.environ['BREAK']; time.sleep = lambda s: None
class A(io.BytesIO):
    status = 200; headers = {}; url = 'https://example.test/'
def broken(r, *a, **k):
    u = r if isinstance(r, str) else r.full_url
    if HOW == 'no answer': raise urllib.error.URLError(TimeoutError('timed out'))
    if HOW == 'dropped connection': raise ConnectionResetError(104, 'Connection reset by peer')
    if HOW == 'error page': raise urllib.error.HTTPError(u, 503, 'busy', {}, io.BytesIO(b''))
    return A({'empty page': b'', 'wrong page': b'<!DOCTYPE html><html><h1>Just a moment...</h1><p>December 25, 2026</p></html>', 'empty list': b'[]', 'empty record': b'{}'}[HOW])
Q.urlopen = broken
'''
CURL = '''#!/bin/sh
case "$BREAK" in "empty page") ;; "wrong page") echo "<html><h1>Just a moment...</h1></html>";; "empty list") printf "[]";; "empty record") printf "{}";; *) echo "curl: no answer" >&2; exit 28;; esac
'''
def check(n, ok, got=''):
    print(('  ok    ' if ok else '  FAIL  ') + n + ('' if ok else f'   -> {str(got)[:400]}')); ok or fails.append(n)
def count(p):
    d = json.loads(Path(p).read_text()); return sum(len(e['when']) for e in d['events']) if 'events' in d else sum(len(x['trips']) for x in d['parts'].values()) if 'parts' in d else len(d['skate']) + len(d['swim']) if 'skate' in d else len(d.get('items') or d.get('pats') or [])
with tempfile.TemporaryDirectory() as t:
    t = Path(t); (t / 'lib').mkdir(); (t / 'bin').mkdir(); (t / 'lib/sitecustomize.py').write_text(FAKE); (t / 'bin/curl').write_text(CURL); (t / 'bin/curl').chmod(0o755)
    old = {k: {'at': 'NOW', 'list': [], 'mark': 1} for k in ('wx', 'roads', 'bus', 'water', 'burn', 'river', 'crime')}; old['weather'] = {'lastUpdated': 'NOW', 'mark': 1}
    for how in ('no answer', 'dropped connection', 'error page', 'empty page', 'wrong page', 'empty list', 'empty record'):
        print(how[0].upper() + how[1:]); w, k = t / 's', t / 'k'; shutil.rmtree(w, ignore_errors=True); shutil.rmtree(k, ignore_errors=True); shutil.copytree(KEEP, k); w.mkdir()
        for d in ('scripts', 'data', 'public', 'worker'):
            if (R / d).exists(): shutil.copytree(R / d, w / d, ignore=shutil.ignore_patterns('node_modules', '.wrangler', '__pycache__'))
        env = {**os.environ, 'PYTHONPATH': str(t / 'lib'), 'PATH': f'{t}/bin:' + os.environ['PATH'], 'BREAK': how, 'ONTARIO_511_KEY': 'x', 'COUNCIL_ON': '', 'ANTHROPIC_API_KEY': '', 'BUILD_TMP': str(t / 'tmp')}
        go = lambda *a: S.run([sys.executable, *map(str, a)], cwd=w, env=env, capture_output=True, text=True, timeout=300)
        p = go('scripts/build.py', k, '--all'); check('the update finishes', p.returncode == 0, (p.stdout + p.stderr)[-400:])
        for f in ('police.json', 'events.json', 'bus.json', 'transit.json', 'rec.json'):
            if (KEEP / f).exists():
                a, b = count(KEEP / f), count(w / 'public' / f); check(f'{f} keeps its last good copy', b >= a * .8, (a, b))      # a few events end each day
        st = json.loads((k / 'status.json').read_text())['jobs']; quiet = [v['name'] for v in st.values() if v['name'] in ('Police reports', 'Bus timetable', 'Events', 'Trains and out-of-town buses', 'Skating and swimming') and not (v.get('error') or v.get('note'))]
        check('and the owner is told', not quiet, quiet)
        from datetime import datetime, timedelta, timezone
        at = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ'); (t / 'old.json').write_text(json.dumps(dict(at=at, news=[dict(t='A story', u='https://x.test/1', o='Quinte News', at=at)], **old)).replace('"NOW"', f'"{at}"'))
        p = go('scripts/update_today.py', t / 'new.json'); check('Today finishes', p.returncode == 0, p.stderr[-300:]); p = go('scripts/post.py', 'carry', t / 'new.json', t / 'old.json'); d = json.loads((t / 'new.json').read_text())
        lost = [x for x in old if not (d.get(x) or {}).get('mark')]; check('every part of Today keeps its last good copy', p.returncode == 0 and not lost, (lost, p.stderr[-200:]))
        check('and the news too', [x['t'] for x in d.get('news') or []] == ['A story'], d.get('news'))
print(f'\n{len(fails)} failed' if fails else '\nBroken sources never break the site'); sys.exit(bool(fails))
