"""Tests for the website itself, run in real browser engines (Chrome's and Safari's).

Opens the pages in public/ the way a visitor's phone or computer would, with every outside service replaced
by a stand-in, so the result never depends on the weather office, the bus feed or anyone else being up.
   python tests/site_test.py            everything
   python tests/site_test.py quick      skips the slow "each file missing" runs
"""
import datetime, json, mimetypes, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
O = Path(__file__).resolve().parent.parent / 'public'; SITE = 'https://yourbelleville.ca'; W = 'https://stand-in-worker.test'
TABS = ('nh', 'nw', 'nb', 'ne', 'np', 'ny', 'nz'); NAMES = dict(nh='My Street', nw='News', nb='Buses', ne='Events', np='Politics', ny='Safety', nz='Help')
UA = {'Facebook on Android': ('Mozilla/5.0 (Linux; Android 13; SM-A536W; wv) AppleWebKit/537.36 Version/4.0 Chrome/120 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/500.0;]', 360, 680),
      'Facebook on iPhone': ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_5) AppleWebKit/605.1.15 Mobile/15E148 [FBAN/FBIOS]', 390, 700)}
fails = []; S = dict(fail=None, events=None, open=False, hits=[], sent=[], flaky=0)
def check(name, ok, got=''):
    print(('  ok    ' if ok else '  FAIL  ') + name + ('' if ok else f'   -> {str(got)[:400]}'), flush=True)
    if not ok: fails.append(name)

def route(r):
    u = r.request.url; cors = {'access-control-allow-origin': '*'}
    if u.endswith('/hit'): S['hits'].append(json.loads(r.request.post_data)); return r.fulfill(status=204, headers=cors)
    if u.startswith(W):
        p = u[len(W):].split('?')[0]
        if p == '/event/open' and S['flaky'] > 0: S['flaky'] -= 1; return r.abort()
        if p == '/event/open': return r.fulfill(body=json.dumps({'open': S['open'], 'waiting': 0}), content_type='application/json', headers=cors)
        if p == '/event' and r.request.method == 'POST': S['sent'].append(json.loads(r.request.post_data)); return r.fulfill(body='{"ok":1}', content_type='application/json', headers=cors)
        return r.abort()
    if u.startswith(SITE + '/'):
        n = u[len(SITE) + 1:].split('?')[0].split('#')[0] or 'index.html'
        if n.endswith('/'): n += 'index.html'
        if n == S['fail'] or S['fail'] == 'ALL' and n.endswith('.json'): return r.abort()
        if n == 'config.json': return r.fulfill(body=json.dumps({'bus': W + '/buses.json'} if S['open'] else {}), content_type='application/json')
        if n == 'events.json' and S['events']: return r.fulfill(body=S['events'], content_type='application/json')
        return r.fulfill(body=(O / n).read_bytes(), content_type=mimetypes.guess_type(n)[0] or 'text/plain') if (O / n).is_file() else r.fulfill(status=404, body=(O / '404.html').read_bytes() if (O / '404.html').exists() else b'Not found', content_type='text/html')      # as GitHub does
    return r.abort()          # nothing else on the internet is reached

def page(b, w, h, ua=None, phone=False, at='/'):
    c = b.new_context(viewport=dict(width=w, height=h), is_mobile=phone, has_touch=phone, timezone_id='America/Toronto', **({'user_agent': ua} if ua else {}))
    c.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>false})"); g = c.new_page(); g.errors = []
    g.on('pageerror', lambda e: g.errors.append(str(e)[:160])); g.route('**/*', route); g.goto(SITE + at, wait_until='commit'); g.wait_for_timeout(1500); return g
LONG = ('Bring a game or learn a new one. All ages welcome. ' * 12)[:490].strip() + ' End.'
TYPE = "v=>{const q=document.getElementById('q');q.value=v;q.dispatchEvent(new Event('input',{bubbles:true}))}"
WIDE = "document.documentElement.scrollWidth-innerWidth"
SEEN = "[...document.querySelectorAll('body>.w:not(footer),main>.w')].filter(e=>!e.hidden&&e.id!=='alb').map(e=>e.innerText).join(' ')"

def every_page(b, label, w, h, ua=None, phone=False, press=False):
    g = page(b, w, h, ua, phone); pressed = 0; short = []; odd = []; side = []
    for i in TABS:
        g.evaluate(f"document.getElementById('{i}').click()"); g.wait_for_timeout(700)
        t = g.evaluate(SEEN)
        if len(t) < (40 if i == 'nw' else 400): short.append(f'{NAMES[i]} ({len(t)} letters)')
        if re.search(r'\bundefined\b|\bNaN\b|\[object Object\]|\bnull\b', t): odd.append(NAMES[i] + ': ' + re.search(r'.{0,40}(\bundefined\b|\bNaN\b|\[object Object\]|\bnull\b).{0,40}', t)[0])
        if press:                                                    # tap every button a visitor can see, once
            n = g.evaluate("(window._b=[...document.querySelectorAll('main button,.w button,header button,summary')].filter(e=>e.offsetParent&&e.id!=='cto')).length")
            for j in range(min(n, 70)): g.evaluate(f"(e=>{{if(e.isConnected)e.click();document.querySelectorAll('dialog[open]').forEach(d=>d.close())}})(window._b[{j}])"); pressed += 1
            g.wait_for_timeout(200)
        if g.evaluate(WIDE) > 0: side.append(f'{NAMES[i]} by {g.evaluate(WIDE)}px')
    lend = 'Lend a Hand' in g.evaluate('document.body.innerText'); e = list(g.errors); g.context.close()
    check(f'{label}: all six pages open with no errors' + (f', {pressed} buttons pressed' if press else ''), not e, e)
    check(f'{label}: every page has real content', not short and not odd, short + odd)
    check(f'{label}: nothing scrolls sideways', not side, side)
    check(f'{label}: Lend a Hand stays hidden', not lend)

# The test browsers have no way onto the internet. Without this, Safari's engine sends one last visit count as a page closes,
# after the tests have stopped catching them, and the real visitor counter counted it as a person.
NOWHERE = {'server': 'http://127.0.0.1:9'}
def chrome(p): return p.chromium.launch(channel='chrome' if os.environ.get('CHROME_ONLY') else None, proxy=NOWHERE)
def engines(p):
    """Chrome's engine and Safari's. When Safari's could not be downloaded (CHROME_ONLY), Chrome stands in for it, so the site is still tested."""
    return chrome(p), chrome(p) if os.environ.get('CHROME_ONLY') else p.webkit.launch(proxy=NOWHERE)
def run(quick):
    d = (datetime.date.today() + datetime.timedelta(days=9)).isoformat(); E = json.loads((O / 'events.json').read_text())
    with sync_playwright() as p:
        ch, wk = engines(p)
        print('Every page, on phones and a computer')
        every_page(ch, 'Facebook on Android', UA['Facebook on Android'][1], UA['Facebook on Android'][2], UA['Facebook on Android'][0], True, press=True)
        every_page(wk, 'Facebook on iPhone (Safari engine)', UA['Facebook on iPhone'][1], UA['Facebook on iPhone'][2], UA['Facebook on iPhone'][0], True, press=True)
        every_page(ch, 'Computer, Chrome engine', 1440, 850); every_page(wk, 'Computer, Safari engine', 1280, 800)

        print('Every tab has its own address')
        PG = json.loads(re.search(r'id="pages">(.*?)</script>', (O / 'index.html').read_text(), re.S)[1]); ids = dict(home='nh', lnews='nw', buses='nb', trips='nb', paths='nb', events='ne', politics='np', safety='ny', help='nz')
        now_ = "[location.pathname+location.hash,document.querySelector('nav [aria-current]')?.id,document.title]"
        for label, b in (('Chrome engine', ch), ('Safari engine', wk)):
            bad = []
            g = page(b, 390, 800, phone=True, at='/budget/'); g.wait_for_timeout(900); x = g.evaluate(now_)   # opens the budget on the Politics page
            if x[:2] != ['/politics/#politics-budget', 'np'] or g.errors or abs(g.evaluate("document.getElementById('politics-budget').getBoundingClientRect().top")) > 40: bad.append(('budget', x, g.errors))
            g.context.close()
            for k, v in PG.items():
                if k == 'budget': continue
                g = page(b, 390, 800, phone=True, at=v[0]); x = g.evaluate(now_)
                if x != [v[0], ids[k], v[2]] or g.errors or len(g.evaluate(SEEN)) < (40 if k == 'lnews' else 400): bad.append((k, x, g.errors))
                g.reload(); g.wait_for_timeout(900); x = g.evaluate(now_)
                if x != [v[0], ids[k], v[2]]: bad.append(('reload ' + k, x))
                g.context.close(); g = page(b, 390, 800, phone=True, at='/?g=test' + v[1]); x = g.evaluate(now_)
                if x != [v[0], ids[k], v[2]] or g.evaluate('location.search') != '?g=test': bad.append(('old link ' + k, x))
                g.context.close()
            check(f'{label}: all six addresses, reloads and older # links open the right tab', not bad, bad)
            g = page(b, 390, 800, phone=True); trail = []
            for i in ('ne', 'nb', 'np'): g.click('#' + i); g.wait_for_timeout(500); trail.append(g.evaluate(now_)[:2])
            g.go_back(); g.wait_for_timeout(500); trail.append(g.evaluate(now_)[:2]); g.go_back(); g.wait_for_timeout(500); trail.append(g.evaluate(now_)[:2])
            check(f'{label}: tapping tabs changes the address, and Back works', trail == [['/events/', 'ne'], ['/buses/', 'nb'], ['/politics/', 'np'], ['/buses/', 'nb'], ['/events/', 'ne']] and not g.errors, (trail, g.errors)); g.context.close()
            e = next(e for e in E['events']); g = page(b, 390, 800, phone=True, at='/#event-' + e['id']); a = g.is_visible('#dlg') and g.evaluate(now_)[0]; g.evaluate("document.querySelector('#dlg [data-x]').click()"); g.wait_for_timeout(500); z = g.evaluate(now_)[:2]
            check(f'{label}: a shared event link opens the event, and closing it leaves you on Events', a == '/events/#event-' + e['id'] and z == ['/events/', 'ne'] and not g.is_visible('#dlg') and not g.errors, (a, z, g.errors)); g.context.close()
            g = page(b, 390, 800, phone=True, at='/#politics-votes'); a = g.evaluate(now_)[:2]; check(f'{label}: links to one part of Politics still work', a == ['/politics/#politics-votes', 'np'], a); g.context.close()
        print('Help: the emergency numbers')
        for w in (1440, 820, 390):
            g = page(ch, w, 850, phone=w < 500); g.evaluate("document.getElementById('nz').click()"); g.wait_for_timeout(600)
            t = g.evaluate("[...document.querySelectorAll('header a[href^=\"tel:\"]')].filter(e=>e.offsetParent).map(e=>{const r=e.getBoundingClientRect(),k=document.createRange();k.selectNodeContents(e);const q=k.getBoundingClientRect();return{n:e.innerText.slice(0,3),x:Math.round(r.left),y:Math.round(r.top),w:Math.round(r.width),h:Math.round(r.height),pad:Math.round(Math.min(q.left-r.left,r.right-q.right))}})")
            same = len({x['w'] for x in t}) == 1 and (len({x['y'] for x in t}) == 1 if w > 700 else len({x['x'] for x in t}) == 1)
            check(f'{w} wide: 911, 988 and 211 are even boxes, lined up, with space around the words', [x['n'] for x in t] == ['911', '988', '211'] and same and all(x['pad'] >= 10 and x['h'] >= 44 for x in t), t); g.context.close()

        print('The main things people do')
        g = page(ch, 390, 800, phone=True)
        g.fill('#ha', '24 Dunbar St'); g.keyboard.press('Enter'); g.wait_for_timeout(1200); t = g.evaluate(SEEN)
        check('My Street: an address brings up its garbage day and ward', re.search(r'garbage|collection', t, re.I) and re.search(r'ward', t, re.I), t[:300])
        g.evaluate("document.getElementById('nb').click()"); g.wait_for_timeout(900); check('Buses: the map and the route list show', g.locator('.leaflet-container').count() > 0 and 'Bus Map' in g.evaluate(SEEN))
        g.evaluate("document.getElementById('ne').click()"); g.wait_for_timeout(900); n = g.inner_text('#n'); check('Events: the list has events in it', re.search(r'[1-9]\d*', n) and len(E['events']) > 20, n)
        g.evaluate(TYPE, 'zzzz-nothing-matches'); g.wait_for_timeout(500); check('Events: a search with no match says so, without errors', not g.errors and re.search(r'\b0\b|no events|nothing', g.inner_text('#n') + g.evaluate(SEEN), re.I), g.inner_text('#n'))
        check('Add an Event stays hidden when it is switched off', not g.is_visible('#aeb'))
        g.evaluate("dispatchEvent(new Event('pagehide'))"); g.wait_for_timeout(200); h = S['hits'][-1] if S['hits'] else {}
        check('the visit counter sends pages and taps, and nothing personal', set(h.get('p', {})) >= {'My Street', 'Buses', 'Events'} and 'Dunbar' not in json.dumps(h) and not re.search(r'cookie|@', json.dumps(h)), h)
        check('no errors along the way', not g.errors, g.errors); g.context.close()
        S['hits'].clear(); g = page(ch, 390, 800, phone=True, at='/#help'); g.wait_for_timeout(600)
        k = g.evaluate("(()=>{addEventListener('click',e=>e.preventDefault());const L=[...document.querySelectorAll('a[href^=\"tel:\"],a[target=_blank]')].filter(a=>a.offsetParent);L.forEach(a=>a.click());return L.length})()")
        g.evaluate("dispatchEvent(new Event('pagehide'))"); g.wait_for_timeout(200); h = S['hits'][-1] if S['hits'] else {}
        check('nothing tapped on Community Support is recorded', k > 2 and list(h.get('p', {})) == ['Help'] and not re.search(r'phone number|Followed a link', json.dumps(h)), (k, h)); g.context.close()
        S['hits'].clear(); g = page(ch, 390, 800, phone=True, at='/?count=off'); g.evaluate("document.getElementById('ne').click()"); g.wait_for_timeout(300); g.evaluate("dispatchEvent(new Event('pagehide'))"); g.wait_for_timeout(200)
        check('“Don’t count my visits” is respected', not S['hits'], S['hits']); g.context.close()
        g = page(ch, 390, 800, phone=True, at='/#all-events'); form = g.evaluate("[...document.querySelectorAll('#ae_c option')].map(o=>o.textContent).slice(1).sort().join()"); tiles = g.evaluate("[...document.querySelectorAll('#cats button')].map(b=>b.dataset.c).filter(Boolean).sort().join()")
        check('the kinds of event in the form match the tiles, with Other as a choice', form == tiles and 'Other' in form and form.count(',') == 11, (form, tiles)); g.context.close()

        print('Add an Event')
        S['open'] = True
        for label, b, w in (('phone', ch, 390), ('computer', ch, 1280), ('iPhone engine', wk, 390)):
            g = page(b, w, 900, phone=w < 500, at='/#all-events'); S['sent'].clear()
            ok = g.is_visible('#aeb'); g.click('#aeb'); g.wait_for_timeout(300); g.click('#aes'); a = g.inner_text('#aem'); near = g.evaluate("(m=>m.previousElementSibling.id==='ae_t'&&document.getElementById('ae_t').getAttribute('aria-invalid')==='true'&&m.getBoundingClientRect().bottom<innerHeight&&m.getBoundingClientRect().top>0)(document.getElementById('aem'))")
            g.fill('#ae_t', 'Neighbourhood Board Game Night'); g.fill('#aew input[type=date]', d); g.fill('#aew input[type=time] >> nth=0', '18:30'); g.select_option('#ae_c', 'Clubs & social'); g.fill('#ae_d', LONG); g.check('#ae_f')
            g.fill('#ae_v', 'Quinte Arts Council'); g.fill('#ae_a', '36 Bridge St E'); g.fill('#ae_o', 'Eastside Neighbours'); g.fill('#ae_n', 'Sam Tester'); g.fill('#ae_e', 'sam@example.com'); g.fill('#ae_h', '613 555 0142')
            g.click('#aes'); c = g.inner_text('#aem'); g.check('input[name=ae_s][value="1"]'); g.click('#aes'); e = g.inner_text('#aem'); g.check('#ae_sp'); g.check('#ae_k'); wide = g.evaluate(WIDE)
            note = g.locator('.aep').count() == 1 and 'deleted 30 days after' in g.locator('.aep').text_content(); g.click('#aes'); g.wait_for_timeout(700); s = S['sent'][-1] if S['sent'] else {}
            check(f'{label}: the button shows and the form guides the person step by step', ok and 'event name' in a and 'open to the public' in c and 'which details' in e, (ok, a, c, e))
            check(f'{label}: the message shows on screen, right under the box that needs fixing', near)
            check(f'{label}: the privacy note is there and the form fits the screen', note and wide <= 0, (note, wide))
            check(f'{label}: it sends exactly what was typed, then says to check email', s.get('t') == 'Neighbourhood Board Game Night' and s.get('when') == [[d, '18:30', None]] and s.get('d') == LONG and s.get('cost') == 'Free' and s.get('show') == {'on': True, 'name': False, 'email': False, 'phone': True} and s.get('website2') == '' and g.is_visible('#aeo') and 'sam@example.com' in g.inner_text('#aeo') and not g.errors, (s, g.errors))
            g.context.close()

        for label, b in (('phone', ch), ('iPhone engine', wk)):
            S['flaky'] = 2; g = page(b, 390, 800, phone=True, at='/#all-events'); first = g.is_visible('#aeb'); g.wait_for_timeout(8000)
            check(f'{label}: the button still appears when the first two checks fail', not first and g.is_visible('#aeb') and not g.errors, (first, g.errors)); g.context.close(); S['flaky'] = 0
        print('A resident’s event with code hidden in it')
        X = '"><img src=x onerror="window.__x=1"><script>window.__x=1</script>'
        E2 = json.loads(json.dumps(E)); E2['events'].append(dict(id='res-test', t='Game Night ' + X, v=next(iter(E['venues'])), cat='Clubs & social', cost='Free ' + X, free=True, d='Bring a game. ' + X, when=[[d, '18:30', None]], inn=None, fam=0, dated=0, note='', url='res-test', src='A resident', also=[], link='https://example.org/"onmouseover="window.__x=1', by='Eastside ' + X, pc={'name': 'Sam ' + X, 'email': 'sam@example.com' + X, 'phone': '613-555-0142' + X})); S['events'] = json.dumps(E2)
        for label, b in (('Chrome engine', ch), ('Safari engine', wk)):
            g = page(b, 390, 900, phone=True, at='/#event-res-test'); g.wait_for_timeout(600); t = g.inner_text('#dlg') if g.is_visible('#dlg') else ''
            ran = g.evaluate("window.__x") or g.evaluate("[...document.querySelectorAll('*')].some(e=>[...e.attributes].some(a=>/^on/i.test(a.name)&&/__x/.test(a.value))||(e.tagName==='IMG'&&e.getAttribute('src')==='x'))")
            check(f'{label}: the event opens and shows the organizer and contact', 'Game Night' in t and 'Organizer' in t and 'Contact' in t and 'Added by a resident' in t, t[:300])
            check(f'{label}: the hidden code is shown as plain text and never runs', not ran and '<script>' in t and not g.errors, (ran, g.errors))
            g.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close());document.getElementById('ne').click()"); g.wait_for_timeout(700); g.evaluate(TYPE, 'Game Night'); g.wait_for_timeout(600)
            check(f'{label}: same in the list and in search', not g.evaluate("window.__x") and not g.errors, g.errors); g.context.close()
        S['events'] = None; S['open'] = False

        if not quick:
            print('The site stays up when a file does not load')
            for f in ['leaflet.js', 'leaflet.css', 'visits.js', 'config.json'] + sorted(x.name for x in O.glob('*.json') if x.name not in ('config.json', 'status.json')) + ['ALL']:
                S['fail'] = f; g = page(ch, 360, 680, UA['Facebook on Android'][0], True); bad = []
                for i in TABS:
                    g.evaluate(f"document.getElementById('{i}').click()"); g.wait_for_timeout(350)
                    if g.evaluate(WIDE) > 0: bad.append('sideways on ' + NAMES[i])
                    if len(g.evaluate('document.body.innerText')) < 200: bad.append('blank on ' + NAMES[i])
                check(f'without {"any data files" if f == "ALL" else f}', not g.errors and not bad, g.errors + bad); g.context.close()
            S['fail'] = None
        ch.close(); wk.close()
    print(f'\n{len(fails)} failed' if fails else '\nAll site tests passed'); return bool(fails)

if __name__ == '__main__': sys.exit(run('quick' in sys.argv))
