"""Checks for police requests for help, roads, page links, Community Support, the bin lookup and voting.   python tests/new_test.py [S R C D I U G V]"""
import datetime, json, os, re, sys
from pathlib import Path
import qa_test as Q, site_test as T
from playwright.sync_api import sync_playwright
ck = Q.ck; pick = [a for a in sys.argv[1:] if len(a) == 1]; POL = json.loads(Path(os.environ.get('POL', T.O / 'police.json')).read_text()); PNG = (T.O / 'icon-192.png').read_bytes(); MK = dict(n='Police want information', t='Collision', d='2026-12-01', w='Example Street', x='Police are looking for witnesses to a collision.', a='Anyone with information is asked to call.', c=['613-966-0882', '4221'], e='', g=[], s='ph/00000000.png', u='https://www.bellevilleps.ca/example/'); POL['help'] = POL.get('help') or [MK, dict(MK, t='Do You Recognize This Person?', s='')]; DR = Path(os.environ.get('DRAFT', '/nowhere'))
def go(b, at='/', w=390, h=800, phone=True, when=None, files={}, photo=True, root=None, dark=False):
    c = b.new_context(viewport=dict(width=w, height=h), is_mobile=phone, has_touch=phone, timezone_id='America/Toronto', color_scheme='dark' if dark else 'light'); c.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>false})")
    g = c.new_page(); g.errors = []; g.out = []; g.on('pageerror', lambda e: g.errors.append(str(e)[:200])); g.on('request', lambda r: g.out.append(r.url)); g.route('**/*', T.route)
    if root: g.route(T.SITE + '/**', lambda r: (lambda n: r.fulfill(path=str(root / n)) if (root / n).is_file() else r.fulfill(status=404))(r.request.url[len(T.SITE) + 1:].split('?')[0].split('#')[0] or 'index.html'))
    g.route('**/ph/*', lambda r: r.fulfill(body=PNG, content_type='image/png') if photo else r.abort()); g.route('https://www.bellevilleps.ca/**', lambda r: r.abort())
    def serve(v): g_body = v if isinstance(v, str) else json.dumps(v); return lambda r: r.fulfill(body=g_body, content_type='application/json')
    for n, v in files.items(): g.route('**/' + n, serve(v))
    if when: g.clock.set_fixed_time(when)
    g.goto(T.SITE + at, wait_until='commit'); g.wait_for_timeout(1300); return g
dlgt = lambda g: g.inner_text('#dlg')
def S(b):
    print('S. Police requests for help'); H = POL['help']; F = {'police.json': POL}; bad = []
    g = go(b, '/safety/', files=F); n = g.locator('#spl li').count(); ck('S1', f'Every open request shows ({len(H)}), and the section is near the top', n == len(H) > 0 and g.is_visible('#sph'), n)
    for i, x in enumerate(H):
        g.locator('#spl li').nth(i).click(); g.wait_for_timeout(250); t = dlgt(g); L = g.eval_on_selector_all('#dlg .act a', 'a=>a.map(e=>e.getAttribute("href"))'); sq = lambda s: re.sub(r'\s+', ' ', s)
        if sq(x['x']) not in sq(t) or x['t'] not in t: bad.append(('words', x['t']))
        if not any(l.startswith('tel:' + x['c'][0].replace('-', '')) for l in L) or x['u'] not in L: bad.append(('links', x['t'], L))
        if 'not been found guilty' not in t: bad.append(('note', x['t']))
        if x.get('s') and not g.evaluate("(()=>{const m=document.querySelector('#dlg .phi');return m&&m.complete&&m.naturalWidth>0&&m.alt.length>5})()"): bad.append(('photo', x['t']))
        if g.evaluate("(()=>{const d=document.getElementById('dlg');return d.scrollWidth>d.clientWidth})()"): bad.append(('wide', x['t']))
        Q.shut(g)
    ck('S2', 'Each opens with police’s own words, the right number, their post, the guilt note and its photo', not bad, bad); ck('S3', 'No errors', not g.errors, g.errors)
    g = go(b, '/safety/', files=F, photo=False); g.wait_for_timeout(500); br = g.evaluate("[...document.images].filter(m=>m.offsetParent&&m.complete&&!m.naturalWidth).length"); ck('S4', 'If a photo will not load, no broken picture is left behind', br == 0 and g.locator('#spl li').count() == n, br)
    E = {**POL, 'help': []}; r = []
    for w, ph in ((390, True), (1280, False)):
        g = go(b, '/safety/', w, 900, ph, files={'police.json': E}); r.append((g.is_visible('#sph'), g.evaluate("(()=>{const a=[...document.querySelectorAll('section')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height>0&&e.getBoundingClientRect().height<8).length;return a})()"), g.errors))
    ck('S5', 'With no open requests the section disappears and leaves no gap', all(not x[0] and not x[1] and not x[2] for x in r), r)
    X = dict(H[0], t='<img src=x onerror=window.hit=1>' + 'Long ' * 30, x='<script>window.hit=1</script>' + 'word ' * 400, u=H[0]['u'], s='../../etc/passwd', g=['javascript:alert(1)']); Y = dict(H[0], u='https://evil.example/x', t='EVIL')
    g = go(b, '/safety/', files={'police.json': {**POL, 'help': [X, Y] + H * 5}}); g.locator('#spl li').first.click(); g.wait_for_timeout(300)
    ck('S6', 'Harmful or very long text is shown as plain text, a link that is not the police site is dropped, and it still fits', not g.evaluate('window.hit') and 'EVIL' not in g.inner_text('#spl') and not g.evaluate("[...document.images].some(m=>/passwd|javascript/.test(m.src))") and g.evaluate("(()=>{const d=document.getElementById('dlg');return d.scrollWidth<=d.clientWidth&&document.documentElement.scrollWidth<=innerWidth})()"), g.errors)
    m = [k for x in H for k in x if k not in 'n t w d x a c e u s g'.split()]; Mn = dict(n='Theft', t='A case', w='', d=H[0]['d'], x='Words.', c=['613-966-0882', ''], u=H[0]['u'])
    g = go(b, '/safety/', files={'police.json': {**POL, 'help': [Mn]}}); g.locator('#spl li').first.click(); g.wait_for_timeout(200); t = dlgt(g) + g.inner_text('#spl'); ck('S7', 'A request with only the basics still reads properly', not Q.BAD.search(t) and not g.errors, t[:300])
    ck('S8', 'Photos folder is kept out of search engines, and the site says so', 'Disallow: /ph/' in (T.O / 'robots.txt').read_text())
    old = {k: v for k, v in POL.items() if k != 'help'}; g = go(b, '/safety/', files={'police.json': old}); ck('S9', 'An older data file without requests still opens the page', not g.errors and not g.is_visible('#sph') and len(Q.seen(g)) > 400, g.errors)
def R(b):
    print('R. Roads, page links and folding sections'); r = []
    for w, h, ph in ((360, 640, True), (390, 800, True), (820, 1100, True), (1280, 900, False)):
        now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'); td = json.loads((T.O / 'today.json').read_text()); td['at'] = now      # the saved sample is old, and the site rightly hides old road news
        for k in ('wx', 'roads', 'bus'): td[k]['at'] = now
        g = go(b, '/', w, h, ph, files={'today.json': td}); Q.addr(g, '24 Dunbar St'); g.wait_for_timeout(500)
        if g.locator('#tdb').count(): g.click('#tdb'); g.wait_for_timeout(300); t = dlgt(g); r.append((w, len(t) > 100 and not Q.BAD.search(t) and not re.search(r'\.\.|\s\.', t), t[:160])); Q.shut(g)
        if g.errors: r.append((w, False, g.errors))
    ck('R1', 'The Roads box opens a readable list at every size', r and all(x[1] for x in r), [x for x in r if not x[1]])
    bad = []
    for w, h, ph in ((390, 800, True), (820, 1100, True), (1280, 900, False)):
        g = go(b, '/politics/', w, h, ph); g.wait_for_timeout(500); n = g.locator('#jump a:visible').count()
        for i in range(n):
            a = g.locator('#jump a:visible').nth(i); href = a.get_attribute('href')[1:]; g.evaluate('scrollTo(0,0)'); a.click(); g.wait_for_timeout(700); y = g.evaluate("i=>{const e=document.getElementById(i);if(!e||!e.offsetParent&&getComputedStyle(e).position!=='fixed')return null;return e.getBoundingClientRect().top}", href)
            end = g.evaluate("scrollY+innerHeight>=document.documentElement.scrollHeight-2")
            if y is None or not (-5 <= y <= h * .5 or end and y < h): bad.append((w, href, y))
        if n < 4: bad.append((w, 'links', n))
    ck('R2', 'Every quick link on Politics lands on its section, on phone, tablet and computer', not bad, bad)
    bad = []
    for u in ('politics-dates', 'politics-decisions', 'politics-budget', 'politics-development', 'politics-votes'):
        g = go(b, '/#' + u); g.wait_for_timeout(900); y = g.evaluate("i=>document.getElementById(i)?.getBoundingClientRect().top", u)
        if y is None or not -10 <= y <= 420 or g.errors: bad.append((u, y, g.errors))
    ck('R3', 'A shared link straight to a Politics section opens there', not bad, bad)
    g = go(b, '/politics/', 390, 800); bad = []
    for w in (390, 900, 901, 1280, 899, 701, 700, 390):
        g.set_viewport_size(dict(width=w, height=900)); g.wait_for_timeout(350)
        if g.evaluate(T.WIDE) > 0 or g.errors: bad.append((w, g.evaluate(T.WIDE), g.errors))
        for i in ('pt', 'ct', 'vf'):
            if g.locator('#' + i).count() != 1: bad.append((w, i, g.locator('#' + i).count()))
    ck('R4', 'Turning a phone or resizing a window back and forth loses nothing', not bad, bad)
    g = go(b, '/'); Q.addr(g, '24 Dunbar St'); g.wait_for_timeout(400); d = g.locator('#ycd > summary'); d.click(); g.wait_for_timeout(200); L = g.eval_on_selector_all('#ycl a', 'a=>a.map(e=>e.getAttribute("href"))'); ck('R5', 'Your Councillors opens and has a phone and email for each', len(L) >= 8 and sum(l.startswith('mailto:') for l in L) == sum(l.startswith('tel:') for l in L), L)
    ck('R6', 'The road work section has its new name', 'Road Work and New Buildings' in (T.O / 'index.html').read_text())
def C(b):
    print('C. Community Support'); bad = []
    for u in ('/', '/buses/', '/events/', '/politics/', '/safety/', '/help/', '/privacy/', '/#help', '/#help-food'):
        g = go(b, u); t = g.evaluate("document.body.innerText"); n = re.findall(r'(?m)^\s*Help\s*$|Get help in Belleville', t)
        if n or g.errors or (u != '/privacy/' and 'Community Support' not in t): bad.append((u, n, g.errors))
    ck('C6', 'Every page says Community Support, and nothing still says Help on its own', not bad, bad)
    g = go(b, '/'); g.click('#nz'); g.wait_for_timeout(700); ck('C7', 'The tab opens it, the heading matches, and old links still work', g.inner_text('#h') == 'Community Support in Belleville' and go(b, '/#help').inner_text('#h') == 'Community Support in Belleville', g.inner_text('#h'))
    bad = []
    for w in (320, 344, 360, 375, 390, 430, 700, 701, 768, 900, 1024):
        g = go(b, '/', w, 800, w < 901); g.add_style_tag(content='.top *{font-family:Verdana,"DejaVu Sans",sans-serif!important}' if w < 701 else '/**/'); g.wait_for_timeout(100); q = g.evaluate("(()=>{const a=[...document.querySelectorAll('.top nav a,.brand')].filter(e=>e.offsetParent).map(e=>[e.id||'brand',e.getBoundingClientRect()]);const o=[];for(let i=0;i<a.length;i++)for(let j=i+1;j<a.length;j++){const p=a[i][1],q=a[j][1];if(p.right>q.left+1&&q.right>p.left+1&&p.bottom>q.top+1&&q.bottom>p.top+1)o.push(a[i][0]+'/'+a[j][0])}return[o,document.documentElement.scrollWidth-innerWidth]})()")
        if q[0] or q[1] > 0: bad.append((w, q))
    ck('C8', 'The menu fits without overlapping at 11 widths from 320 to 1024', not bad, bad)
def D(b):
    print('D. Design review fixes'); bad = []
    for w in (360, 390, 768, 1024, 1280):
        for at, sel in (('/politics/', '#la li'), ('/politics/', '#gi li'), ('/safety/', '#spl li')):
            g = go(b, at, w, 900, w < 901, files={'police.json': POL}); g.wait_for_timeout(300); L = g.locator(sel)
            for k in range(L.count()):
                e = L.nth(k)
                if not e.is_visible() or not e.locator('button.gb').count(): continue
                e.scroll_into_view_if_needed(); x = e.bounding_box(); g.mouse.click(x['x'] + 40, x['y'] + x['height'] / 2); g.wait_for_timeout(120)
                if not g.evaluate("(()=>{const d=document.getElementById('dlg'),o=d.open;if(o)d.close();return o})()"): bad.append((w, sel, k))
            g.context.close()
    ck('D1', 'Tapping the words of a decision, a date, or a police request opens it, not only the arrow', not bad, bad)
    g = go(b, '/politics/', 768, 1024); ck('D2', 'Tablets: no empty headings over the votes', g.evaluate("(()=>{const h=document.querySelector('#vt thead');return !h||h.getBoundingClientRect().height<=2})()"))
    bad = []
    for w in (901, 1024, 1100, 1199, 1280):
        g = go(b, '/', w, 900, False); Q.addr(g, '24 Dunbar St'); g.wait_for_timeout(300)
        x = g.evaluate("[...document.querySelectorAll('#ycl a')].filter(a=>a.scrollWidth>a.clientWidth+1||a.getBoundingClientRect().right>innerWidth).map(a=>a.textContent)")
        if x or '<wbr>@' not in g.inner_html('#ycl'): bad.append((w, x))
        g.context.close()
    ck('D3', 'Councillor emails fit and break only before the @', not bad, bad)
    g = go(b, '/buses/', when='2026-12-25T04:00:00Z'); t = g.inner_text('body'); ck('D4', 'With no buses out, the Buses page gives one clear answer', 'No buses right now.' in t and 'start again' in t and 'Live bus locations' not in t and 'Times marked' not in t and 'By the timetable, not live' not in t, t[:300])
def I(b):
    print('I. Ideas from the design review'); bad = []
    for w, h in ((701, 900), (768, 1024), (820, 1180), (844, 390), (900, 700)):
        g = go(b, '/events/', w, h); y = g.evaluate("document.querySelector('#evv .ev').getBoundingClientRect().top"); n = g.locator('#evv .ev').count()
        g.click('#pw'); g.wait_for_timeout(200); g.click('#sw_ [data-k="all"]'); g.wait_for_timeout(200); g.is_visible('#sw_ .go') and g.click('#sw_ .go'); g.wait_for_timeout(300); m = g.locator('#evv .ev').count()
        g.click('#pt2'); g.wait_for_timeout(200); o = g.evaluate("[...document.querySelectorAll('#st_ .ty button')].filter(b=>{const s=b.querySelector('svg')?.getBoundingClientRect(),r=document.createRange();const l=[...b.childNodes].filter(x=>x.nodeName!=='svg').at(-1);r.selectNodeContents(l);const t=r.getBoundingClientRect();return s&&t.right>s.left+1&&t.bottom>s.top+1&&t.top<s.bottom-1}).map(b=>b.textContent)")
        if y > 380 or m <= n or o or g.errors or g.evaluate(T.WIDE) > 0: bad.append((w, y, n, m, o, g.errors))
        g.set_viewport_size(dict(width=1280, height=900)); g.wait_for_timeout(400)
        if g.is_visible('#ph') or not g.is_visible('#cal') or not g.is_visible('#q'): bad.append((w, 'widening loses the calendar'))
        g.context.close()
    ck('I1', 'Tablets: events start near the top, When and What work, and nothing overlaps', not bad, bad)
    bad = [t for t in ('/', '/buses/', '/politics/', '/safety/', '/help/') for w in (390, 768) if go(b, t, w, 900).is_visible('#ph')]; ck('I2', 'When and What show only on Events', not bad, bad)
    g = go(b, '/'); g.fill('#ha', '100 Cannifton Rd N'); g.wait_for_timeout(400); ck('I3', 'An address we do not have: the reason comes before the suggestions', 'We don’t have' in g.inner_text('#hm') and g.locator('#hd button').count() > 0 and g.evaluate("document.getElementById('hm').getBoundingClientRect().bottom<=document.getElementById('hd').getBoundingClientRect().top+1"))
    Q.addr(g, '24 Dunbar St'); g.click('#plw'); g.wait_for_timeout(200); t = dlgt(g); ck('I4', 'Snow plowing explains itself and links to the City', 'cul-de-sac' in t and 'secondary route' in t and not Q.BAD.search(t) and g.locator('#dlg a[href*="winter-control-and-plowing"]').count() == 1, t[:200])
def U(b):
    print('U. Contact Us'); T.S['hits'].clear(); bad = []; axe = []
    for w, ph, dark in ((320, True, 0), (390, True, 1), (820, True, 0), (1280, False, 0)):
        g = go(b, '/events/', w, 800, ph, dark=bool(dark)); a = g.locator('footer a[href="/contact/"]'); a.click(); g.wait_for_timeout(500)
        if g.inner_text('h1') != 'Contact Us' or g.input_value('#p') != 'Events': bad.append((w, 'link or page', g.url, g.input_value('#p')))
        g.evaluate("(()=>{window.M=[];document.addEventListener('click',e=>{const a=e.target.closest('a[href^=mailto]');if(a){M.push(a.href);e.preventDefault()}},true)})()")
        g.click('.go'); 
        if g.evaluate('M.length') or 'tell us' not in g.inner_text('#e') or g.evaluate('document.activeElement.id') != 'w': bad.append((w, 'empty report'))
        g.fill('#w', 'The map & list are blank?\nTry "Zebrafish" #1 <b>é</b>'); g.click('.go'); m = g.evaluate('M'); from urllib.parse import unquote
        if len(m) != 1 or 'to=' in m[0] or not m[0].startswith('mailto:yourcommunitydashboard@gmail.com?subject=Bug%20report%3A%20Events&body=') or 'The map & list are blank?\nTry "Zebrafish" #1 <b>é</b>' not in unquote(m[0]) or 'Device: ' not in unquote(m[0]) or not g.is_visible('#d'): bad.append((w, 'email', m))
        sm = g.evaluate("[...document.querySelectorAll('a,button,select,textarea')].filter(e=>e.offsetParent&&!e.closest('#d p')&&e.getBoundingClientRect().height<43.5).map(e=>e.textContent)")
        if sm or g.evaluate(T.WIDE) > 0 or g.errors: bad.append((w, sm, g.evaluate(T.WIDE), g.errors))
        if [u for u in g.out if 'Zebrafish' in u] or T.S['hits'] and 'Zebrafish' in json.dumps(T.S['hits']): bad.append((w, 'sent somewhere'))
        if Q.AXE.exists(): g.add_script_tag(path=str(Q.AXE)); axe += g.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa']}).then(r=>r.violations.map(x=>x.id+': '+x.nodes[0].target))")
    ck('U1', 'The footer link opens it, the page they came from is filled in, and the report is ready to send', not bad, bad); ck('U2', 'It passes the accessibility check, light and dark', not axe, axe)
    g = go(b, '/contact/'); ck('U3', 'Opened directly it still works, and it is on the site map', g.input_value('#p') == 'Not sure' and '/contact/' in (T.O / 'sitemap.xml').read_text())
def G(b):
    print('G. Which bin'); D = json.loads((T.O / 'bins.json').read_text()); g = go(b, '/'); Q.addr(g, '24 Dunbar St'); g.click('.binb'); g.wait_for_timeout(400); bad = []
    for n, also, k, tip, s in D['items']:
        g.fill('#bnq', n); h = g.locator('.bnl li h3').all_inner_texts()
        if not h or n not in h[:2] or g.locator('.bnr').count(): bad.append((n, h[:3]))
        for a in also.split():
            g.fill('#bnq', a)
            if not g.locator('.bnl li').count() and a not in ('waste', 'bin'): bad.append((n, a))
    ck('G1', f'All {len(D["items"])} items are found by their own name and by every nickname', not bad, bad)
    bad = [i[0] for i in D['items'] if i[2] not in D['kind'] or i[4] not in D['src']] + [k for k, v in D['kind'].items() if len(v) > 3 and v[3] not in D['src']]; ck('G2', 'Every item has a real bin and a source', not bad, bad)
    for dark in (0, 1) if Q.AXE.exists() else ():
        g = go(b, '/', dark=bool(dark)); Q.addr(g, '24 Dunbar St'); g.click('.binb'); g.wait_for_timeout(300); bad = []
        if Q.AXE.exists():
            g.add_script_tag(path=str(Q.AXE))
            for q in ('', 'pizza box', 'batteries', 'zzzz', 'coffee pods', 'garbage'):
                g.fill('#bnq', q); g.wait_for_timeout(100); v = g.evaluate("axe.run('#dlg',{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa']}).then(r=>r.violations.map(x=>x.id+': '+x.nodes[0].target))")
                if v: bad.append((q, v))
        ck('G3' + 'ab'[dark], 'Bin window passes the accessibility check, ' + ('dark' if dark else 'light'), not bad and Q.AXE.exists(), bad)
    g = go(b, '/', 1280, 900, False); Q.addr(g, '24 Dunbar St'); g.focus('.binb'); g.keyboard.press('Enter'); g.wait_for_timeout(300); g.keyboard.press('Tab'); f = g.evaluate("document.activeElement.id"); g.keyboard.type('paint'); g.wait_for_timeout(100); n = g.locator('.bnl li').count(); g.keyboard.press('Escape'); g.wait_for_timeout(100); 
    if g.evaluate("document.getElementById('dlg').open"): g.keyboard.press('Escape'); g.wait_for_timeout(100)
    ck('G4', 'Works by keyboard alone, and closing goes back to the link', n > 0 and g.evaluate("document.activeElement.classList.contains('binb')"), (f, n, g.evaluate("document.activeElement.outerHTML.slice(0,90)")))
    before = len(g.out); g.click('.binb'); g.wait_for_timeout(300); g.fill('#bnq', 'pills'); g.wait_for_timeout(900); ck('G5', 'What someone types is never sent anywhere', not [u for u in g.out[before:] if 'pills' in u] and not any('pills' in json.dumps(x) for x in T.S['hits']), g.out[before:])
    g = go(b, '/'); a = Q.addr(g, '24 Dunbar St'); g.click('.binb'); g.wait_for_timeout(200)
    for _ in range(4): Q.shut(g); g.click('.binb'); g.wait_for_timeout(60)
    g.fill('#bnq', 'x' * 60 + ' ' + '🎄'); g.wait_for_timeout(100); ck('G6', 'Opening and closing fast, very long words and emoji cause no trouble', not g.errors and g.evaluate("(()=>{const d=document.getElementById('dlg');return d.scrollWidth<=d.clientWidth})()"), g.errors)
def V(b):
    print('V. How Would You Vote?'); qs = json.loads((T.O / 'polls.json').read_text()); PD = json.loads((T.O / 'politics.json').read_text())['votes']
    ck('V0', 'Every question matches one recorded council vote', all(sum(v['d'] == q['d'] and v['n'] == q['n'] for v in PD) == 1 for q in qs) and len({q['id'] for q in qs}) == len(qs))
    def open_(mode='ok', w=390, start={}):
        Vt = {k: list(v) for k, v in start.items()}; sent = []
        def h(r):
            q = r.request; H = {'access-control-allow-origin': '*', 'access-control-allow-headers': 'content-type'}
            if q.method == 'OPTIONS': return r.fulfill(status=204, headers=H)
            if mode == 'down': return r.fulfill(status=500, body='x', headers=H)
            if q.method == 'POST':
                b_ = json.loads(q.post_data); sent.append(b_)
                if mode == 'full': return r.fulfill(status=429, body=json.dumps({'error': 'There have already been several votes on this question from your internet connection.'}), headers=H, content_type='application/json')
                t = Vt.setdefault(b_['id'], [0, 0]); t[1 - b_['v']] += 1
            r.fulfill(body=json.dumps({'ok': 1, 't': Vt}), headers=H, content_type='application/json')
        c = b.new_context(viewport=dict(width=w, height=900), is_mobile=w < 900, has_touch=w < 900, timezone_id='America/Toronto'); g = c.new_page(); g.errors = []; g.on('pageerror', lambda e: g.errors.append(str(e)[:200])); g.route('**/*', T.route); g.route('**/config.json', lambda r: r.fulfill(body=json.dumps({'bus': 'https://w.example/buses.json'}), content_type='application/json')); g.route('https://w.example/**', lambda r: r.abort()); g.route('**/poll', h); g.route('**/poll/all', h)
        g.goto(T.SITE + '/politics/', wait_until='commit'); g.wait_for_timeout(1500); return g, sent
    bad = []; T.S['hits'].clear()
    for w in (360, 768, 1280):
        g, sent = open_(w=w, start={qs[0]['id']: [30, 10]})
        if not g.is_visible('#politics-poll'): bad.append((w, 'not shown', g.errors)); continue
        t0 = g.inner_text('#pq')
        if re.search(r'\d+%|\bPassed\b|Defeated', t0): bad.append((w, 'result shows before voting', t0))
        for k, q in enumerate(qs):
            g.locator('#pq [data-v="%d"]' % (k % 2)).click(); g.wait_for_timeout(200); t = g.inner_text('#pq'); v = next(v for v in PD if v['d'] == q['d'] and v['n'] == q['n'])
            if sent[-1] != {'id': q['id'], 'v': k % 2} or f"{len(v['f'])} yes" not in t or f"{len(v['a'])} no" not in t or Q.BAD.search(t) or 'Made-up' in t or bool(v.get('link')) != ('news report' in t): bad.append((w, q['id'], sent[-1], t[:300]))
            if not k and ('30 yes' not in t and '73% yes' not in t or 'agree with council' not in t): bad.append((w, 'totals', t[:300]))
            if g.evaluate(T.WIDE) > 0 or g.errors: bad.append((w, 'wide or error', g.errors))
            if k < len(qs) - 1: g.click('#pq [data-g="1"]'); g.wait_for_timeout(80)
        if 'answered them all' not in g.inner_text('#pq'): bad.append((w, 'end'))
        g.evaluate("dispatchEvent(new Event('pagehide'))"); g.reload(); g.wait_for_timeout(1500)
        if g.locator('#pq [data-v]').count(): bad.append((w, 'answers forgotten'))
        g.context.close()
    ck('V1', 'Voting works from first question to last, with council’s real result, and is remembered', not bad, bad); ck('V3', 'The visit counter never says how anyone voted', not re.search(r'\bYes\b|\bNo\b|poll|vote\W+(yes|no)', json.dumps(T.S['hits']), re.I), T.S['hits'][-1:])
    g, _ = open_('down'); ck('V4', 'If the vote counter is down, the section hides and the rest of Politics is fine', not g.is_visible('#politics-poll') and g.is_visible('#politics-votes') and not g.errors, g.errors)
    g, _ = open_('full'); g.locator('#pq [data-v="1"]').click(); g.wait_for_timeout(300); ck('V5', 'A refused vote says why and is not remembered', 'several votes' in g.inner_text('#pq') and g.locator('#pq [data-v]').count() == 2 and qs[0]['id'] not in (g.evaluate("localStorage.getItem('ab-polls')") or ''))
    if not DR.is_dir(): return
    P = json.loads((DR / 'polls.json').read_text()); qs = P if isinstance(P, list) else P.get('polls') or P.get('q'); bad = []
    for w, ph in ((390, True), (1280, False)):
        g = go(b, '/#politics', w, 900, ph, root=DR); g.wait_for_timeout(700)
        if not g.is_visible('#politics-poll'): bad.append((w, 'not shown')); continue
        t0 = g.inner_text('#politics-poll'); B = g.locator('#politics-poll button:visible'); names = B.all_inner_texts(); v = [i for i, x in enumerate(names) if re.match(r'\s*(Yes|No|For|Against|I would vote)', x)]
        if not v: bad.append((w, 'no vote buttons', names)); continue
        if re.search(r'\d+%', t0): bad.append((w, 'results show before voting'))
        B.nth(v[0]).click(); g.wait_for_timeout(500); t1 = g.inner_text('#politics-poll')
        if t1 == t0 or Q.BAD.search(t1): bad.append((w, 'after vote', t1[:200]))
        pc = [int(x) for x in re.findall(r'(\d+)%', t1)]; print('     after a vote:', re.sub(r'\s+', ' ', t1)[:330])
        g.reload(); g.wait_for_timeout(1500); t2 = g.inner_text('#politics-poll')
        if t2.split('?')[1:2] == t0.split('?')[1:2] or not g.evaluate("localStorage.getItem('ab-polls')"): bad.append((w, 'not remembered', t2[:200]))
        if g.errors or g.evaluate(T.WIDE) > 0: bad.append((w, g.errors))
    ck('V2', 'Draft: vote, see results only afterwards, and it is remembered', not bad, bad)
if __name__ == '__main__':
    with sync_playwright() as p:
        b = T.chrome(p)
        for f in (S, R, C, D, I, U, G, V):
            if not pick or f.__name__ in pick:
                try: f(b)
                except Exception as e: ck(f.__name__ + '!', 'group crashed', False, repr(e)[:500])
        b.close()
    n = sum(not x['ok'] for x in Q.res); print(f'\n{len(Q.res)} checks, {n} failed'); sys.exit(bool(n))
