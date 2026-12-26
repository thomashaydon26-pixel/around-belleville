"""Tests for the Transit pages, the new-student and newcomer guides, and the live train relay. Nothing on the internet is contacted.
   python tests/transit_test.py"""
import json, os, shutil, subprocess as S, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent)); import site_test as T
R = T.O.parent; TR = json.loads((T.O / 'transit.json').read_text()); fails = []; LIVE = {'v': None}
import datetime as D; from zoneinfo import ZoneInfo
BASE = D.date.fromisoformat(max(p['made'] for p in TR['parts'].values())); DAY = next(d for i in range(1, 9) if (d := BASE + D.timedelta(i)).weekday() < 5 and all(d.isoformat() in p['day'] for p in TR['parts'].values()))
AT = lambda h, m=0, d=None: D.datetime.combine(d or DAY, D.time(h, m), ZoneInfo('America/Toronto'))
def check(n, ok, got=''):
    print(('  ok    ' if ok else '  FAIL  ') + n + ('' if ok else f'   -> {str(got)[:400]}'), flush=True); ok or fails.append(n)
def go(b, at, when, w=390, live=None):
    c = b.new_context(viewport=dict(width=w, height=850), timezone_id='America/Toronto'); g = c.new_page(); g.errors = []; g.on('pageerror', lambda e: g.errors.append(str(e)[:200])); g.clock.install(time=when)
    def route(r):
        if r.request.url.endswith('/trains.json') and live is not None: return r.fulfill(body=json.dumps(live), content_type='application/json', headers={'access-control-allow-origin': '*'})
        if r.request.url.split('?')[0].endswith('/config.json') and live is not None: return r.fulfill(body=json.dumps({'bus': T.W + '/buses.json'}), content_type='application/json')
        return T.route(r)
    g.route('**/*', route); g.goto(T.SITE + at, wait_until='commit'); g.wait_for_timeout(1800); return g
def rows(g): return [x.replace('\n', ' ').replace('\xa0', ' ') for x in g.locator('.txr_').all_inner_texts()]
def pages(b, e):
    print(e); g = go(b, '/trains/', AT(9, 0)); L = rows(g); check('the Trains page opens at its own address with times', len(L) == 8 and g.evaluate('location.pathname') == '/trains/' and 'Trains and Buses' in g.title(), (L, g.evaluate('location.href'), g.title()))
    check('Transit is lit in the menu', g.inner_text('nav [aria-current]') == 'Transit')
    if g.locator('.txm_').count(): g.click('.txm_')
    who = {k for k in ('VIA Rail', 'FlixBus', 'Rider Express', 'Megabus', 'Quinte Transit', 'County Transit') if any(k in x for x in rows(g))}; check('all six companies are listed', len(who) == 6, who)
    links = {}
    for k in ('VIA Rail', 'FlixBus', 'Rider Express', 'Megabus', 'Quinte Transit', 'County Transit'):
        g.locator('.txr_', has_text=k).first.click(); t = g.inner_text('dialog[open]'); links[k] = g.eval_on_selector_all('dialog[open] a', 'a=>a.map(x=>x.href)'); check(k + ' opens with its details', 'Board at' in t and not any(x in t for x in ('undefined', 'NaN')), t); g.keyboard.press('Escape')
    n = int(''.join(c for c in next(x for x in rows(g) if 'VIA Rail' in x).split('VIA Rail ')[1].split(' ')[0].split('A')[0] if c.isdigit()))
    check('tracking opens the chosen train or bus', links['VIA Rail'][0].endswith(f'#{n}') and '/track/station/' in links['FlixBus'][0] and f"/{DAY:%d-%m-%Y}" in links['Megabus'][0], links)
    g.click('#txpd9 [data-t]:not([data-t=""])'); g.locator('.txr_', has_text='VIA Rail').first.click(); check('no live tracking for another day', 'rack' not in g.inner_text('dialog[open] '), g.inner_text('dialog[open]')); g.keyboard.press('Escape')
    g.click('#hwc'); g.wait_for_timeout(500); check('City buses is one tap away', g.evaluate('location.pathname') == '/buses/' and g.is_visible('#bpv')); g.go_back(); g.wait_for_timeout(600); check('and Back returns', g.is_visible('#txpv9'), g.evaluate('location.href')); check('no errors', not g.errors, g.errors); g.context.close()
    for w in (320, 768, 1280):
        for at in ('/trains/', '/help/#help-student', '/help/#help-newcomer'):
            g = go(b, at, AT(9, 0), w); check(f'{at} fits {w} wide', g.evaluate('document.documentElement.scrollWidth<=innerWidth') and not g.errors, g.errors); g.context.close()
    g = go(b, '/help/#help-student', AT(9, 0)); n = g.locator('.gi button').count(); bad = []
    for i in range(n):
        g.locator('.gi button').nth(i).click(); t = g.inner_text('dialog[open]'); bad += [t[:60]] if len(t) < 60 or 'undefined' in t else []; g.keyboard.press('Escape')
    check('every guide row opens', n >= 10 and not bad, (n, bad)); g.locator('.gi [data-n=trip]').click(); g.click('dialog[open] a[href="#trains"]'); g.wait_for_timeout(600); check('the guide leads to train times', g.evaluate('location.pathname') == '/trains/' and g.locator('.txr_').count() > 0); g.context.close()
    # live trains
    K = TR['parts']['via']; k = K['kinds'][K['day'][DAY.isoformat()]]; i, m = next((k[j], k[j + 1]) for j in range(0, len(k), 2) if k[j + 1] > 600); s = int(AT(m // 60, m % 60).timestamp()); now = AT((m - 20) // 60, (m - 20) % 60); X = '<img src=x onerror="window.HACK=1">'
    live = lambda at: dict(at=int(at.timestamp()), trains=[dict(n=K['trips'][i][1], s=s, e=s + 1500, go=True, end=False, p=[44.2, -77.0], v=90, m=[X]), None, {}])
    g = go(b, '/trains/', now, live=live(now)); L = [x for x in rows(g) if '25 min late' in x]; check('a late train says so, and shows on the line', len(L) == 1 and g.locator('.txb_').count() == 1, rows(g)[:3]); g.locator('.txb_').first.click(); check('a notice can never run code', X in g.inner_text('dialog[open]') and not g.evaluate('window.HACK')); check('odd train records do no harm', not g.errors, g.errors); g.context.close()
    for nm, v in (('old', live(now - D.timedelta(minutes=20))), ('switched off', dict(at=0, trains=[]))):
        g = go(b, '/trains/', now, live=v); check(f'live trains {nm}: the timetable shows instead', not g.is_visible('#txln9') and g.locator('.txr_').count() > 0 and not g.errors, g.errors); g.context.close()
RELAY = r'''
import { pick, trains } from './trains.mjs';
const out = [], T = (n, c) => out.push([n, !!c]), now = Date.now() / 1e3, iso = s => new Date(s * 1e3).toISOString();
const good = { instance: iso(now).slice(0, 10), departed: true, arrived: false, lat: 44, lng: -77, speed: 100, poll: iso(now - 30), times: [{ code: 'BLVL', scheduled: iso(now + 600), estimated: iso(now + 900) }] };
T('odd records are skipped', [null, {}, { a: null }, { 61: { times: 'x' } }, { 61: { times: [null] } }, { '<b>': good }, { 61: { ...good, times: [{ code: 'BLVL' }] } }].every(x => pick(x, now).length === 0));
T('an old or far-off position is left out', pick({ 61: { ...good, poll: iso(now - 3e3) } }, now)[0].p === null && pick({ 61: { ...good, lat: 10 } }, now)[0].p === null);
const M = new Map; globalThis.caches = { default: { match: async k => M.get(k.url)?.clone(), put: async (k, v) => void M.set(k.url, v) } }; let W = [], n = 0; const ctx = { waitUntil: p => W.push(p) };
const G = (st, body, age = 0) => async () => { n++; if (st === 0) throw 1; return new Response(body, { status: st, headers: { 'last-modified': new Date(Date.now() - age * 1e3).toUTCString() } }); }, Q = (p = '/trains.json', method = 'GET') => new Request('https://x.test' + p, { method }), ask = async g => { const r = await trains(Q(), ctx, g); await Promise.all(W); W = []; return r.json(); };
T('other addresses are left alone', await trains(Q('/buses.json'), ctx, G(200, '{}')) === undefined && (await trains(Q('/trains.json', 'POST'), ctx, G(200, '{}'))).status === 405);
const ok = JSON.stringify({ 61: good }); T('a train comes through', (await ask(G(200, ok))).trains.length === 1); const c = n; for (let i = 0; i < 20; i++) await ask(G(200, '{}')); T('twenty visitors ask VIA only once', n === c);
M.delete('https://x.test/trains.json'); T('a hiccup keeps the last good answer', (await ask(G(0))).trains.length === 1);
let e = true; for (const a of [[0], [500, 'x'], [200, '<html>'], [200, ok, 4e3]]) { M.clear(); e &&= (await ask(G(...a))).at === 0; } T('with nothing usable it says so', e);
console.log(JSON.stringify(out));'''
def main():
    print('Live train relay')
    with tempfile.TemporaryDirectory() as t:
        s = (R / 'worker/trains.js').read_text(); (Path(t) / 'trains.mjs').write_text(s.replace('const ON = false', 'const ON = true')); (Path(t) / 'a.mjs').write_text(RELAY); p = S.run(['node', 'a.mjs'], cwd=t, capture_output=True, text=True, timeout=60)
        check('it runs', p.returncode == 0, p.stderr[-400:]); [check(n, ok) for n, ok in json.loads(p.stdout or '[]')]
    with sync_playwright() as p:
        for e in ('chromium',) if os.environ.get('CHROME_ONLY') else ('chromium', 'webkit'):
            b = getattr(p, e).launch(proxy={'server': 'http://127.0.0.1:9'}); pages(b, e); b.close()
    print(f'\n{len(fails)} failed' if fails else '\nAll Transit tests passed'); return bool(fails)
if __name__ == '__main__': sys.exit(main())
