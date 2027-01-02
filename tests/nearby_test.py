"""Tests for the Nearby Sites row and the links shown when a street is not found. The other sites are never contacted.
   python tests/nearby_test.py [quick, or a folder for pictures]"""
import re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent)); import site_test as T
fails = []; QUICK = 'quick' in sys.argv; SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 and not QUICK else None; SIZES = [(320, False), (1280, True)] if QUICK else [(w, d) for w in (320, 390, 768, 1280) for d in (False, True)]
SITES = {'Your County': ('Prince Edward County', 'https://yourpec.ca', {'/buses/': '/transit/', '/trains/': '/transit/'})}      # what each live site should be, written out here on purpose
PAGES = ('/', '/buses/', '/trains/', '/events/', '/politics/', '/safety/', '/help/', '/contact/', '/privacy/', '/no-such-page/')
want = lambda n, p: SITES[n][1] + ('/' if p == '/no-such-page/' else SITES[n][2].get(p, p)); BOX = '#nbs a,.nf a'
def check(n, ok, got=''):
    print(('  ok    ' if ok else '  FAIL  ') + n + ('' if ok else f'   -> {str(got)[:400]}'), flush=True); ok or fails.append(n)
def go(b, at, w=390, dark=False):
    c = b.new_context(viewport=dict(width=w, height=850), timezone_id='America/Toronto', color_scheme='dark' if dark else 'light', has_touch=w < 900); g = c.new_page(); g.errors = []; g.asked = []
    g.on('pageerror', lambda e: g.errors.append(str(e)[:200])); g.on('request', lambda r: g.asked.append(r.url)); g.route('**/*', T.route)
    g.route(re.compile(r'https://(yourpec|yourkingston)\.ca/.*'), lambda r: r.fulfill(body='arrived', content_type='text/html')); g.goto(T.SITE + at, wait_until='commit'); g.wait_for_timeout(1500); return g
def run(b, e):
    print(e); bad = []; n = 0
    for w, dark in SIZES:
        for _ in (1,):
            for p in PAGES:
                g = go(b, p, w, dark); L = g.eval_on_selector_all(BOX, "a=>a.map(x=>{const r=x.getBoundingClientRect(),i=x.querySelector('img'),o=x.parentElement.getBoundingClientRect();return[x.querySelector('b').innerText,x.querySelector('span').innerText,x.href,r.height,r.width,o.width,i.naturalWidth,i.getBoundingClientRect().width===i.getBoundingClientRect().height,new URL(i.src).origin]})"); n += len(L)
                top = g.evaluate("(()=>{const f=document.querySelector('footer');return f.firstElementChild.innerText.startsWith('Nearby Sites')})()")
                if [x[0] for x in L] != list(SITES) or not top: bad.append((w, dark, p, 'row', L)); continue
                for x in L:
                    if x[1] != f'{x[0]}\n{SITES[x[0]][0]}' or x[2] != want(x[0], p) or x[3] < 64 or not x[6] or not x[7] or x[8] != T.SITE or (w <= 390 and x[4] < x[5] - 1) or (w >= 768 and x[4] > 500): bad.append((w, dark, p, x))
                if g.evaluate("[...document.querySelectorAll('footer,footer *')].some(e=>e.getBoundingClientRect().right>innerWidth+1)") or g.errors: bad.append((w, dark, p, 'wide or error', g.errors))
                if any('yourpec' in u or 'yourkingston' in u for u in g.asked): bad.append((w, p, 'asked the other site for something'))
                if SHOTS and e == 'webkit' and p in ('/', '/contact/', '/no-such-page/') and w in (390, 1280): g.locator('footer').scroll_into_view_if_needed(); g.evaluate('scrollTo(0,document.body.scrollHeight)'); g.wait_for_timeout(200); g.screenshot(path=str(SHOTS / f"{p.strip('/').replace('/', '') or 'home'}-{w}-{'dark' if dark else 'light'}.png"))
                g.context.close()
    check(f'the row is right on every page, at {len(SIZES)} sizes and colours ({n} buttons)', n == len(PAGES) * len(SIZES) * len(SITES) and not bad, bad[:4])
    bad = []
    for p in PAGES:
        for s in SITES:
            g = go(b, p); g.locator(BOX, has_text=s).click(); g.wait_for_timeout(400); bad += [] if g.url == want(s, p) and g.inner_text('body') == 'arrived' else [(p, s, g.url)]; g.context.close()
    check('tapping each one from each page opens the right page', not bad, bad)
    g = go(b, '/'); bad = []
    for i, p in (('nw', '/news/'), ('nb', '/buses/'), ('hwd', '/trains/'), ('ne', '/events/'), ('np', '/politics/'), ('ny', '/safety/'), ('nz', '/help/'), ('nh', '/')):
        g.click('#' + i); g.wait_for_timeout(500); bad += [(p, h) for s, h in zip(SITES, g.eval_on_selector_all('#nbs a', 'a=>a.map(x=>x.href)')) if h != want(s, '/' if p == '/news/' else p)]   # the sister sites have no News page yet, so home
    check('the links follow as people move between pages', not bad, bad); g.context.close()
    print('Street not found')
    say = 'We could not find that street in Belleville. Check the spelling, or try a nearby site: ' + ' or '.join(SITES) + '.'
    for p, box, out in (('/', '#ha', '#hm'), ('/buses/', '#baa', None), ('/politics/', '#st', '#sm')):
        for w in (320, 1280):
            g = go(b, p, w); g.wait_for_timeout(500); g.click(box); g.wait_for_timeout(500); g.fill(box, '12 Zzyzx Rd'); g.wait_for_timeout(500); o = g.locator(out) if out else g.locator('p:has(a.nbl_)'); t = o.first.inner_text() if o.count() else ''
            check(f'{p} at {w}: the message, word for word', t.replace(' ', '') == say.replace(' ', '') and not g.evaluate('document.documentElement.scrollWidth>innerWidth') and not g.errors, (t, g.errors))
            if SHOTS and e == 'webkit' and p == '/': g.screenshot(path=str(SHOTS / f'street-{w}.png'))
            h = g.eval_on_selector_all('a.nbl_', 'a=>a.map(x=>x.href)'); check('   and its links are clean', h == [want(s, p) for s in SITES], h)
            g.locator('a.nbl_').first.click(); g.wait_for_timeout(300); check('   and tapping works', g.url == want(list(SITES)[0], p), g.url); g.context.close()
    g = go(b, '/'); g.click('#ha'); g.wait_for_timeout(500); g.fill('#ha', '12 Zzyzx Rd'); g.keyboard.press('Enter'); g.wait_for_timeout(400); a = g.inner_text('#hm'); g.fill('#ha', '24 Dunb'); g.wait_for_timeout(400); m = g.inner_text('#hm'); check('pressing Enter keeps the message, and a real street clears it', a.replace(' ', '') == say.replace(' ', '') and 'nearby' not in m, (a, m))
    g.fill('#ha', '24 Dunbar St'); g.wait_for_timeout(300); g.keyboard.press('Enter'); g.wait_for_timeout(1200); h = g.eval_on_selector_all('a[href*="yourpec"],a[href*="yourkingston"]', 'a=>a.map(x=>x.href)'); check('a saved address is never in a link', g.inner_text('#h') == '24 Dunbar St' and h == [want(s, '/') for s in SITES], h); g.context.close()
def main():
    with sync_playwright() as p:
        for e in ('chromium', 'webkit'):
            b = getattr(p, e).launch(proxy={'server': 'http://127.0.0.1:9'}); run(b, e); b.close()
    print(f'\n{len(fails)} failed' if fails else '\nAll Nearby Sites tests passed'); return bool(fails)
if __name__ == '__main__': sys.exit(main())
