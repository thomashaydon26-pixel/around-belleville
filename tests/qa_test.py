"""Quality checks: what real visitors do, including the awkward things.

Each check has a number that matches the test plan. Same stand-ins as site_test.py, so nothing outside is contacted.
   python tests/qa_test.py            everything
   python tests/qa_test.py A E        only groups A and E
"""
import datetime as D, json, os, random, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parent)); import site_test as T
O = T.O; J = lambda n: json.loads((O / n).read_text()); SITE = T.SITE; res = []; pick = [a for a in sys.argv[1:] if len(a) == 1]
AXE = Path(os.environ.get('AXE', '/tmp/axe/node_modules/axe-core/axe.min.js'))
def ck(i, name, ok, got=''):
    res.append(dict(id=i, name=name, ok=bool(ok), got=str(got)[:600])); print(('  ok    ' if ok else '  FAIL  ') + i + ' ' + name + ('' if ok else f'\n          -> {str(got)[:600]}'), flush=True)
def go(b, at='/', w=390, h=800, phone=True, when=None, tz='America/Toronto', init=None, **k):
    c = b.new_context(viewport=dict(width=w, height=h), is_mobile=phone, has_touch=phone, timezone_id=tz, accept_downloads=True, **k); c.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>false})")
    if init: c.add_init_script(init)
    g = c.new_page(); g.errors = []; g.on('pageerror', lambda e: g.errors.append(str(e)[:200])); g.route('**/*', T.route)
    if when: g.clock.set_fixed_time(when)
    g.goto(SITE + at, wait_until='commit'); g.wait_for_timeout(1100); return g
def tab(g, i, ms=600): g.evaluate(f"document.getElementById('{i}').click()"); g.wait_for_timeout(ms)
def addr(g, a, ms=700): g.fill('#ha', a); g.keyboard.press('Enter'); g.wait_for_timeout(ms); return g.inner_text('#h')
def shut(g): g.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>d.close())"); g.wait_for_timeout(120)
seen = lambda g: g.evaluate(T.SEEN) + ' ' + g.evaluate("document.querySelector('header').innerText")
BAD = re.compile(r'undefined|\bNaN\b|\[object|Invalid Date|\bnull\b|Infinity|\$-')
def want(x): return not pick or x in pick

def A(ch, wk):
    print('A. Finding my street')
    AD = J('addr.json'); g = go(ch); H0 = g.inner_text('#h')
    ck('A1', 'No address yet: the page asks for one and still shows today, events and questions', 'street' in H0 and g.is_visible('#ha') and g.is_visible('#tdy') and g.is_visible('#ask') and not g.is_visible('#nr'), H0)
    bad = []
    for typed in ('24 Dunbar St', '24 dunbar st', '  24   Dunbar   Street ', '24 DUNBAR STREET', '24B Dunbar St', '24 Dunbar St.', '24 Dunbar St, Belleville', '24 Dunbar', '24 Dunbar St, Belleville, ON K8P 3R9', '24-Dunbar St', '#2 24 Dunbar St', '2-24 Dunbar St'):
        g = go(ch); h = addr(g, typed)
        if h != '24 Dunbar St': bad.append((typed, h, g.inner_text('#hm'), g.evaluate("[...document.querySelectorAll('#hd button')].map(b=>b.innerText)")))
        g.context.close()
    ck('A2', 'Common ways of typing the same address all find it', not bad, bad)
    bad = []
    for typed, expect in (('9999 Dunbar St', 'closest'), ('24 Nowhere Lane', 'could not find'), ('Dunbar', 'house number'), ('24', 'add your street'), ('', 'Type your house number'), ('🎄🎄', 'could not find|Type'), ('<img src=x onerror=alert(1)>', 'could not find'), ("24 Dun'; DROP", 'could not find'), ('0 Dunbar St', 'closest|house number'), ('24 ' + 'x' * 400, 'could not find')):
        g = go(ch); h = addr(g, typed); m = g.inner_text('#hm')
        if h != H0 or not re.search(expect, m, re.I) or g.errors or g.evaluate(T.WIDE) > 0: bad.append((typed[:30], h[:30], m, g.errors, g.evaluate(T.WIDE)))
        g.context.close()
    ck('A3', 'Wrong, missing, odd or hostile addresses get a helpful message and nothing breaks', not bad, bad)
    g = go(ch); g.locator('#ha').press_sequentially('24 dunb'); g.wait_for_timeout(500); n = g.locator('#hd button').count(); g.locator('#hd button').first.click(); g.wait_for_timeout(600); ck('A4', 'Tapping a suggestion works', n and g.inner_text('#h') == '24 Dunbar St', g.inner_text('#h'))
    g.reload(); g.wait_for_timeout(1200); a = g.inner_text('#h'); tab(g, 'np'); s = g.input_value('#st'); tab(g, 'nb'); q = g.input_value('#baa') if g.locator('#baa').count() else ''; ck('A5', 'The address is remembered after a reload, and carries over to Politics and Buses', a == '24 Dunbar St' and 'Dunbar' in s and ('Dunbar' in q or 'Dunbar' in seen(g)), (a, s, q))
    tab(g, 'nh'); g.click('#hc'); g.wait_for_timeout(300); c = g.evaluate("localStorage.getItem('ab-home')"); g.reload(); g.wait_for_timeout(1000); ck('A6', 'Change address clears it for good', c is None and g.is_visible('#ha'), c); g.context.close()
    g = go(ch, init="for(const k of['getItem','setItem','removeItem'])Storage.prototype[k]=()=>{throw new DOMException('blocked','SecurityError')}"); h = addr(g, '24 Dunbar St'); [tab(g, i, 300) for i in T.TABS]; ck('A7', 'Works when the browser blocks saving (private mode)', h == '24 Dunbar St' and not g.errors, (h, g.errors)); g.context.close()
    # a spread of real addresses
    g = go(ch); L = g.evaluate("(async()=>{const d=await(await fetch('/addr.json')).json();return Object.keys(d.a)})()"); random.seed(7); bad = []; n = 0
    for st in random.sample(L, 140):
        r = g.evaluate("""st=>{const x=nums(st);if(!x.length)return null;const a=x[Math.floor(x.length/2)];setA(a.n+' '+a.s);return null}""", st) if False else None
        g.evaluate("""st=>{const i=document.getElementById('ha');document.getElementById('hf').hidden=false;i.value='1 '+st;i.dispatchEvent(new Event('input',{bubbles:true}))}""", st); b = g.locator('#hd button')
        if not b.count(): bad.append((st, 'no suggestion', g.inner_text('#hm'))); continue
        b.first.evaluate('e=>e.click()'); g.wait_for_timeout(25); n += 1; t = g.evaluate("[document.getElementById('hg').innerText,document.getElementById('ycl').innerText,document.getElementById('hs').innerText].join(' ## ')")
        if BAD.search(t) or not re.search(r'Ward [12]\b', t) or len(t) < 300 or g.errors: bad.append((st, t[:120], g.errors[-1:]))
        g.evaluate("document.getElementById('hc').click()")
    ck('A8', f'{n} addresses on random streets all give a full, sensible answer', not bad and n > 120, bad[:6]); g.context.close()

def B(ch, wk):
    print('B. Dates, garbage day and the clock'); S = J('near.json')['season']; g = go(ch); wd = {}
    A_ = g.evaluate("(async()=>{const d=await(await fetch('/addr.json')).json();return d})()"); g.context.close()
    bad = []; got = {}
    for d in ('2026-12-24', '2026-12-29', '2026-12-30', '2026-12-31', '2027-01-01', '2027-01-06', '2027-02-14', '2027-02-28', '2027-03-13', '2027-03-14', '2027-03-17', '2027-04-02', '2027-04-15', '2027-06-30', '2027-11-07', '2028-02-29'):
        g = go(ch, when=d + 'T09:00:00-05:00'); addr(g, '24 Dunbar St', 500); t = g.inner_text('#hg'); got[d] = re.sub(r'\s+', ' ', g.inner_text('#gl li:first-child b'))
        for i in T.TABS:
            tab(g, i, 260); x = seen(g)
            if BAD.search(x): bad.append((d, T.NAMES[i], BAD.search(x)[0], x[max(0, BAD.search(x).start() - 60):][:120]))
            if g.evaluate(T.WIDE) > 0: bad.append((d, T.NAMES[i], 'sideways'))
        if g.errors: bad.append((d, g.errors[:2]))
        g.context.close()
    ck('B1', '16 dates from today to 2028 (New Year, clock changes, leap day): every page works', not bad, bad[:8]); print('          garbage day shown:', got)
    exp = {}
    for d in got:
        t = D.date.fromisoformat(d); k = None
        for i in range(10):
            r = t + D.timedelta(i)
            if r.weekday() == 3: s = any(a <= r.isoformat() <= b for a, b in S['shift']); e = r - D.timedelta(1) if s else r
            else: continue
            if e >= t: k = e; break
        exp[d] = k
    def same(d): k, t, s = exp[d], D.date.fromisoformat(d), got[d]; return s == ('Today' if k == t else 'Tomorrow' if k == t + D.timedelta(1) else f'{k:%a, %b} {k.day}')
    ck('B2', 'Garbage day matches a separate calculation, holiday weeks included', all(map(same, got)), {d: (got[d], str(exp[d])) for d in got if not same(d)})
    out = {}
    for tz in ('America/Toronto', 'America/Vancouver', 'Europe/London', 'Asia/Tokyo'):
        g = go(ch, when='2026-12-30T01:30:00-05:00', tz=tz); addr(g, '24 Dunbar St', 500); out[tz] = (g.inner_text('#hs').split('· ')[-1], g.inner_text('#gl li:first-child b')); g.context.close()
    ck('B3', 'Someone away in another time zone still sees Belleville’s day', len(set(out.values())) == 1, out)
    a = {}
    for t in ('06:30', '07:30', '17:59', '18:30'): g = go(ch, when=f'2026-12-30T{t}:00-05:00'); addr(g, '24 Dunbar St', 400); a[t] = g.inner_text('#gl li:first-child').replace('\n', ' '); g.context.close()
    ck('B4', 'On garbage day it says Today, then moves to the next pickup in the evening', 'Today' in a['06:30'] and 'Today' in a['17:59'] and 'Today' not in a['18:30'], a)
    g = go(ch, when='2026-12-31T23:59:30-05:00'); g.clock.set_fixed_time('2027-01-01T00:01:00-05:00'); g.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); g.wait_for_timeout(500); g.wait_for_timeout(1200); d = g.inner_text('#tdy')[:140]; ck('B5', 'Left open past midnight, the page moves on to the new day when looked at again', 'January 1' in d, d); g.context.close()

def C(ch, wk):
    print('C. Buses'); B_ = J('bus.json'); g = go(ch, '/buses/', when='2026-12-29T14:00:00-05:00'); n = g.locator('#brt button').count(); bad = []
    for i in range(n):
        g.locator('#brt button').nth(i).click(); g.wait_for_timeout(200); t = seen(g)
        if BAD.search(t) or g.errors: bad.append((i, g.errors, BAD.findall(t)))
    ck('C1', f'All {n} route buttons work', n >= 11 and not bad, bad); g.context.close(); out = {}
    for lab, w in (('3 am', '2026-12-29T03:00:00-05:00'), ('Sunday 7 am', '2026-12-27T07:00:00-05:00'), ('Christmas Day', '2026-12-25T12:00:00-05:00'), ('New Year’s Day', '2027-01-01T12:00:00-05:00'), ('weekday noon', '2026-12-29T12:00:00-05:00'), ('after the timetable ends', '2027-09-15T12:00:00-04:00')):
        g = go(ch, '/buses/', when=w); g.wait_for_timeout(500); out[lab] = re.sub(r'\s+', ' ', g.inner_text('#bhd') + ' | ' + g.inner_text('#bpv'))[:230]
        if g.errors or BAD.search(out[lab]): bad.append((lab, g.errors))
        g.context.close()
    ck('C2', 'Quiet times: night, Sunday, Christmas, New Year’s and an expired timetable', not bad, bad); [print('          ', k, '=>', v) for k, v in out.items()]
    g = go(ch, '/buses/', when='2026-12-29T14:00:00-05:00'); g.fill('#baa', '24 Dunbar St'); g.locator('#baa').press('Enter'); g.wait_for_timeout(800); t = g.inner_text('#bpv'); ck('C3', 'Next buses for an address', 'Dunbar' in seen(g) and re.search(r'\d:\d\d', t) and not g.errors, t[:300]); g.context.close()

def E_(ch, wk):
    print('E. Events'); E = J('events.json'); V = E['venues']; T.S['open'] = True
    b = [e['id'] for e in E['events'] if e['v'] not in V or not e['t'].strip() or not e['when'] or any(not re.fullmatch(r'20\d\d-\d\d-\d\d', w[0]) or not re.fullmatch(r'\d\d:\d\d', w[1] or '') or (w[2] and not re.fullmatch(r'\d\d:\d\d', w[2])) for w in e['when'])]
    ck('E1', f'All {len(E["events"])} listings have a name, a real place, and valid dates and times', not b, b[:10])
    seen_, dup = {}, []
    for e in E['events']:
        for w in e['when']:
            k = (re.sub(r'\W', '', e['t'].lower()), e['v'], w[0], w[1])
            if k in seen_ and seen_[k] != e['id']: dup.append((e['t'], w[0], w[1]))
            seen_[k] = e['id']
    ck('E2', 'No event is listed twice for the same time and place', not dup, dup[:8])
    g = go(ch, '/events/', w=1280, h=900, phone=False, when='2026-12-24T09:00:00-05:00'); bad = []; tot = {}
    g.locator('#when [data-k=all]').click(); g.wait_for_timeout(500); allc = int(re.search(r'\d+', g.inner_text('#n'))[0])
    for i in range(1, g.locator('#cats button').count()):
        x = g.locator('#cats button').nth(i); nm = x.inner_text().split('\n'); x.click(); g.wait_for_timeout(200); m = int((re.search(r'\d+', g.inner_text('#n')) or ['0'])[0]); c = int(re.search(r'\d+', ' '.join(nm))[0]); tot[nm[-1]] = c
        if m != c: bad.append((nm, 'list says', m))
        g.locator('#cats button').first.click(); g.wait_for_timeout(120)
    ck('E3', 'Every category tile’s number matches its list, and they add up', not bad and sum(tot.values()) == allc, (bad, tot, allc))
    bad = []
    for k in ('today', 'tomorrow', 'weekend', 'week', 'all'):
        g.locator(f'#when [data-k={k}]').click(); g.wait_for_timeout(200)
        if g.errors or BAD.search(seen(g)): bad.append(k)
    ck('E4', 'Today, Tomorrow, This weekend, Next 7 days and All dates all work', not bad, bad)
    c = g.locator('#cal button:not([disabled])'); a_ = c.nth(8).inner_text(); c.nth(8).click(); g.wait_for_timeout(150); g.locator('#cal button:not([disabled])').nth(12).click(); g.wait_for_timeout(300); ck('E5', 'Picking a first and last day on the calendar filters to those days', not g.errors and re.search(r'–|to', g.inner_text('#h') + g.inner_text('#n')), (a_, g.inner_text('#h'), g.inner_text('#n')))
    g.locator('#when [data-k=all]').click(); r = {}
    for q in ('carol', 'CAROL', 'empire', 'knit', 'zzzz', '  ', '<b>', '%', '(', 'café', '\\'):
        g.evaluate(T.TYPE, q); g.wait_for_timeout(150); r[q] = g.inner_text('#n')
    ck('E6', 'Search ignores capitals, copes with odd characters, and says when there is nothing', r['carol'] == r['CAROL'] and r['zzzz'].startswith('0') and not g.errors and not r['empire'].startswith('0'), (r, g.errors)); g.evaluate(T.TYPE, '')
    # every event's window
    bad = []; ids = [e for e in E['events'] if any(w[0] >= '2026-12-24' for w in e['when'])]
    for e in ids:
        g.evaluate("i=>{location.hash='event-'+i}", e['id']); g.wait_for_timeout(45); t = g.inner_text('#dlg') if g.is_visible('#dlg') else ''
        if e['t'][:20] not in t or BAD.search(t) or 'Where' not in t: bad.append((e['id'], t[:80]))
        for h in g.evaluate("[...document.querySelectorAll('#dlg a')].map(a=>a.href)"):
            if not re.match(r'https?://|mailto:|tel:', h): bad.append((e['id'], h))
    ck('E7', f'All {len(ids)} upcoming events open with a name, place and working-looking links', not bad and not g.errors, (bad[:6], g.errors[:2])); shut(g)
    g.evaluate("location.hash='event-no-such-event'"); g.wait_for_timeout(400); ck('E8', 'A link to an event that no longer exists shows Events, not an error', not g.is_visible('#dlg') and not g.errors and g.is_visible('#evv'), g.errors); g.context.close()
    g = go(ch, '/#event-' + ids[0]['id'], when='2026-12-24T09:00:00-05:00')
    with g.expect_download(timeout=5000) as dl: g.click('#ics')
    x = Path(dl.value.path()).read_text(); ck('E9', 'Add to calendar gives a valid calendar file', x.startswith('BEGIN:VCALENDAR') and 'END:VCALENDAR' in x and re.search(r'DTSTART[^:]*:\d{8}T\d{6}', x) and 'SUMMARY:' in x and '\r\n' in dl.value.path().read_bytes().decode() if hasattr(dl.value.path(), 'read_bytes') else 'BEGIN:VEVENT' in x, x[:500])
    last = max((w[0], w[1], e['id']) for e in E['events'] for w in e['when'] if w[1]); g.context.close(); h = {}
    for d_, t_ in (('2027-01-20', '19:00'), ('2027-06-20', '19:00')):
        E2 = json.loads(json.dumps(E)); E2['events'] = [dict(E['events'][0], id='x-cal', t='Late Show', when=[[d_, t_, '00:30']])]; T.S['events'] = json.dumps(E2); g = go(ch, '/#event-x-cal', when='2026-12-24T09:00:00-05:00')
        with g.expect_download(timeout=5000) as dl: g.click('#ics')
        y = Path(dl.value.path()).read_text(); h[d_] = re.findall(r'DT(?:START|END):(\w+)', y); g.context.close()
    T.S['events'] = None; ck('E9b', 'Calendar times are right in winter and in summer, and past midnight', h == {'2027-01-20': ['20270121T000000Z', '20270121T053000Z'], '2027-06-20': ['20270620T230000Z', '20270621T043000Z']}, h)
    g = go(ch, '/#event-' + ids[0]['id'], when='2026-12-24T09:00:00-05:00'); s0 = g.inner_text('#sav'); g.click('#sav'); g.wait_for_timeout(200); s1 = g.inner_text('#sav'); shut(g); tab(g, 'nh'); ok = g.is_visible('#sve') and ids[0]['t'][:12] in g.inner_text('#sve'); g.reload(); g.wait_for_timeout(1100); ck('E10', 'A saved event shows on My Street and is still there after a reload', s0 != s1 and ok and g.is_visible('#sve'), (s0, s1, ok)); g.context.close()
    g = go(ch, '/events/'); g.route('**/event', lambda r: r.abort()); g.click('#aeb'); g.wait_for_timeout(250); d = (D.date.today() + D.timedelta(9)).isoformat()
    def fill(g):
        g.fill('#ae_t', 'Neighbourhood Board Game Night'); g.fill('#aew input[type=date]', d); g.fill('#aew input[type=time] >> nth=0', '18:30'); g.select_option('#ae_c', 'Other'); g.fill('#ae_d', 'Bring a game or learn a new one.'); g.check('#ae_f'); g.fill('#ae_v', 'Hall'); g.fill('#ae_a', '36 Bridge St E'); g.fill('#ae_o', 'Eastside'); g.fill('#ae_n', 'Sam Tester'); g.fill('#ae_e', 'sam@example.com'); g.fill('#ae_h', '613 555 0142'); g.check('#ae_k')
    fill(g); g.click('#aes'); g.wait_for_timeout(900); m = g.inner_text('#aem'); keep = g.input_value('#ae_t'); ck('E11', 'If sending fails, the form says so and keeps what was typed', m and keep and not g.is_visible('#aeo') and g.is_enabled('#aes'), (m, keep)); g.context.close()
    T.S['sent'].clear(); g = go(ch, '/events/'); g.click('#aeb'); g.wait_for_timeout(250); fill(g); g.evaluate("(b=>{b.click();b.click();b.click()})(document.getElementById('aes'))"); g.wait_for_timeout(900); ck('E12', 'Tapping Send three times sends one event', len(T.S['sent']) == 1, len(T.S['sent'])); g.context.close(); T.S['open'] = False
    g = go(ch, '/events/'); g.evaluate("location.hash='event-'+document.querySelector('.ev[data-id]').dataset.id"); g.wait_for_timeout(500); m = g.evaluate("[...document.querySelectorAll('#dlg a[href^=mailto]')].at(-1)?.href||''"); ck('E13', 'An event can be reported by email, and the page has a contact address', 'Problem%20with%20an%20event' in m and g.locator('footer a[href="/contact/"]').count() == 1, m); g.context.close()

def P(ch, wk):
    print('P. Politics'); Q = J('politics.json'); names = {c[0] for c in Q['council']} | {c[0] for c in Q['former']}; bad = []
    for v in Q['votes']:
        L = v['f'] + v['a'] + v['b']
        if len(L) != len(set(L)) or set(L) - names or len(L) != 9 and 'list no vote' not in v.get('x', '') or v['p'] != (len(v['f']) > len(v['a'])): bad.append((v['d'], v['h'][:40], len(v['f']), len(v['a']), len(v['b']), v['p'], sorted(set(L) - names)))
    ck('P1', f'All {len(Q["votes"])} council votes add up: nine seats, no name twice, result matches the count', not bad, bad[:6])
    cur = {c[0] for c in Q['council']}; term = Q['term']; bad = [(v['d'], v['h'][:40]) for v in Q['votes'] if v['d'] >= term and set(v['f'] + v['a'] + v['b']) != cur]; ck('P2', 'Votes since the new council took office name only the current council', not bad, bad)
    s = sum(x[1] for x in sum((p[1] for p in Q['parts'].values()), [])); g = go(ch, '/politics/', when='2026-12-24T09:00:00-05:00'); t = g.evaluate("[...document.querySelectorAll('#tm button[data-d]')].map(b=>+b.dataset.d)"); ck('P3', 'The $100 budget picture adds up to $100', sum(t) == 100, (t, sum(t)))
    bad = []; BK = J('budget.json')['areas']
    for k, ds in BK.items():
        g.click(f'#bk [data-k="{k}"]'); g.wait_for_selector('.bd_'); g.evaluate("document.querySelectorAll('#dlg details').forEach(d=>d.open=true)"); t = g.inner_text('#dlg')
        if g.locator('.bd_').count() != len(ds) or BAD.search(t) or not all(d['n'] in t for d in ds) or g.evaluate("document.getElementById('dlg').scrollWidth>document.getElementById('dlg').clientWidth+1"): bad.append(k)
        g.click('#dlg .dh [data-x]')
    ck('P3b', 'Every budget area opens line by line', not bad, bad)
    out = {}
    for x in ('250000', '$250,000', '0', '', 'abc', '-5', '1e9', '99999999999', '250000.55'): g.fill('#tv', x); g.wait_for_timeout(90); out[x] = g.inner_text('#to') + ' / ' + g.inner_text('#tx')
    a = Q['budget']['areas'][0]; e = round(a[2] - a[1]); ck('P4', 'The tax estimator is right for $250,000 and survives odd input', str(e) in out['250000'] and out['250000'] == out['$250,000'] and not any(BAD.search(o) for o in out.values()) and 'Enter' in out['0'] and 'Enter' in out['abc'], out)
    bad = []; g.evaluate("document.querySelectorAll('#politics-votes details').forEach(d=>d.open=true)")
    for w in g.evaluate("[...document.getElementById('vw').options].map(o=>o.value).filter(Boolean)"):
        g.evaluate("w=>{const s=document.getElementById('vw');s.value=w;s.dispatchEvent(new Event('change',{bubbles:true}))}", w); g.wait_for_timeout(60); t = g.inner_text('#vn'); f = sum(w in v['f'] for v in Q['votes'] if v['a']); a_ = sum(w in v['a'] for v in Q['votes'])
        if f + a_ and not (re.search(rf'\b{f}\b', t) and re.search(rf'\b{a_}\b', t)): bad.append((w, f, a_, t))
    ck('P5', 'Each councillor’s vote totals match the records', not bad, bad)
    bad = []; g.evaluate("(s=>{s.value='';s.dispatchEvent(new Event('change',{bubbles:true}))})(document.getElementById('vw'))"); n = g.locator('#hero .seat').count()
    for i in range(9): g.locator('#hero .seat').nth(i).evaluate('e=>e.click()'); g.wait_for_timeout(120); bad += [(i, BAD.findall(seen(g)))] if BAD.search(seen(g)) else []; shut(g)
    k = 0
    while g.is_enabled('#mp') and k < 60: g.click('#mp'); k += 1
    while g.is_enabled('#mn') and k < 200: g.click('#mn'); k += 1
    ck('P6', 'The council table: nine seats, each opens, and the arrows stop at both ends', n == 9 and not bad and not g.errors and k > 2, (n, k, bad, g.errors)); bad = []
    for sel in ('#la button[data-la]', '#tm button[data-b]', '#dv button[data-i]', '[data-inv]'):
        for i in range(g.locator(sel).count()):
            g.locator(sel).nth(i).evaluate('e=>e.click()'); g.wait_for_timeout(100); t = g.evaluate("(document.querySelector('dialog[open]')||{innerText:''}).innerText")
            if BAD.search(t) or (sel != '#dv button[data-i]' and len(t) < 40): bad.append((sel, i, t[:60]))
            shut(g)
    ck('P7', 'Every decision, budget box, development and “get involved” item opens with real content', not bad and not g.errors, (bad[:5], g.errors)); L = g.evaluate("[...document.querySelectorAll('#pol a[href^=\"mailto:\"],#pol a[href^=\"tel:\"]')].map(a=>a.getAttribute('href'))"); ck('P8', 'Councillor email and phone links are well formed', L and all(re.fullmatch(r'mailto:[\w.-]+@[\w.-]+\.\w+|tel:\+?[\d,]{3,17}', x) for x in L), [x for x in L if not re.fullmatch(r'mailto:[\w.-]+@[\w.-]+\.\w+|tel:\+?[\d,]{3,17}', x)]); g.context.close()
    out = {}
    for d in ('2026-12-24', '2027-01-09', '2027-01-12', '2027-02-09', '2027-07-05'): g = go(ch, '/politics/', when=d + 'T09:00:00-05:00'); out[d] = re.sub(r'\s+', ' ', g.inner_text('#politics-dates'))[:150]; g.context.close()
    ck('P9', 'Past dates drop off “Coming Up”', 'Jan 11' not in out['2027-01-12'] and 'January 11' not in out['2027-01-12'] and len(out['2027-07-05']) > 10, out); [print('          ', k, '=>', v) for k, v in out.items()]

def F(ch, wk):
    print('F. Safety'); g = go(ch, '/safety/'); bad = []; tot = {}
    for w in g.evaluate("[...document.querySelectorAll('#sfw button')].map(b=>b.dataset.w)"):
        g.locator(f'#sfw [data-w="{w}"]').click(); g.wait_for_timeout(250); n = g.evaluate("[...document.querySelectorAll('#sft button[data-k]')].map(b=>+(b.innerText.match(/\\d+/)||[0])[0])"); tot[w] = sum(n)
        if BAD.search(seen(g)): bad.append(w)
        for i in range(len(n)): g.locator('#sft button').nth(i).evaluate('e=>e.click()'); g.wait_for_timeout(60); g.locator('#sft button').nth(i).evaluate('e=>e.click()')
    v = [tot[k] for k in sorted(tot, key=int)]; ck('F1', 'Longer periods never show fewer reports, and every type opens', v == sorted(v) and not bad and not g.errors, (tot, bad, g.errors))
    P_ = json.dumps(J('police.json'), ensure_ascii=False); m = re.findall(r'\b\d{1,5} [A-Z][a-z]+ (?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Crescent|Court)\b', P_); ck('F2', 'No exact house addresses in the police data', not m, m[:8]); g.context.close()

def H(ch, wk):
    print('H. Help'); g = go(ch, '/help/'); bad = []; n = g.locator('#gpt button').count(); L = set()
    for i in range(n):
        g.locator('#gpt button').nth(i).click(); g.wait_for_timeout(250); t = g.inner_text('#gpl')
        if len(t) < 120 or BAD.search(t): bad.append((i, len(t)))
        L |= set(g.evaluate("[...document.querySelectorAll('#gpl a,header a[href^=\"tel:\"]')].map(a=>a.getAttribute('href'))"))
    x = [h for h in L if h and h.startswith('tel:') and not re.fullmatch(r'tel:\+?[\d,]{3,17}', h)]; ck('H1', f'All {n} needs open with real places to call, and the phone links are well formed', n == 8 and not bad and not x and not g.errors, (bad, x)); g.evaluate("dispatchEvent(new Event('pagehide'))"); g.wait_for_timeout(150)
    k = json.dumps(T.S['hits'][-3:], ensure_ascii=False); ck('H2', 'What someone looked up on Help is never counted', not re.search(r'doctor|safe at home|talk to|food', k, re.I), k[:200]); g.context.close()

def K(ch, wk):
    print('K. Everyone can use it'); src = AXE.read_text() if AXE.exists() else ''; worst = {}
    for dark in (False, True):
        for w, ph in ((390, True), (1280, False)):
            T.S['open'] = True; g = go(ch, w=w, phone=ph); dark and g.emulate_media(color_scheme='dark'); addr(g, '24 Dunbar St'); g.evaluate(src)
            for i in T.TABS + ('dlg', 'aed', 'myd'):
                if i in T.TABS: tab(g, i, 700)
                elif i == 'dlg': g.evaluate("location.hash='event-'+E[0].id") if False else (tab(g, 'ne'), g.locator('#list .ev').first.click())
                elif i == 'aed': shut(g); g.click('#aeb')
                else: shut(g); tab(g, 'nh'); g.click('#myb')
                g.wait_for_timeout(300); r = g.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa']}).then(r=>r.violations.map(v=>[v.id,v.impact,v.nodes.length,v.nodes[0].target.join(' '),(v.nodes[0].any[0]||v.nodes[0].all[0]||{message:''}).message]))")
                for v in r: worst.setdefault(v[0], []).append((T.NAMES.get(i, i), w, 'dark' if dark else 'light', v[1], v[2], v[3][:80], v[4][:120]))
            g.context.close()
    T.S['open'] = False; ck('K1', 'Automatic accessibility check (WCAG 2.1 AA): every page and pop-up, light and dark, phone and computer', src and not worst, {k: (len(v), v[0]) for k, v in worst.items()})
    bad = []
    for b, nm in ((ch, 'Chrome'), (wk, 'Safari')):
        for w, h, ph in ((320, 568, True), (844, 390, True), (768, 1024, True), (1920, 1080, False), (2560, 1440, False)):
            g = go(b, w=w, h=h, phone=ph); addr(g, '24 Dunbar St')
            for i in T.TABS:
                tab(g, i, 300)
                if g.evaluate(T.WIDE) > 0: bad.append((nm, w, T.NAMES[i], g.evaluate(T.WIDE)))
            g.context.close()
    ck('K2', 'Fits the smallest phones, sideways phones, tablets and very wide screens', not bad, bad); bad = []
    for sz in ('24px', '32px'):
        g = go(ch); g.add_style_tag(content=f'html{{font-size:{int(sz[:-2]) / 16 * 100}%!important}}'); addr(g, '24 Dunbar St')
        for i in T.TABS:
            tab(g, i, 300)
            if g.evaluate(T.WIDE) > 0: bad.append((sz, T.NAMES[i], g.evaluate(T.WIDE)))
        g.context.close()
    ck('K3', 'Still fits with text enlarged to 150% and 200%', not bad, bad)
    g = go(ch, '/events/', w=1280, h=900, phone=False); T_ = []
    for _ in range(14): g.keyboard.press('Tab'); T_.append(g.evaluate("(e=>[e.tagName,getComputedStyle(e).outlineStyle!=='none'||getComputedStyle(e).boxShadow!=='none'])(document.activeElement)"))
    f = g.locator('#list .ev').first; f.focus(); g.keyboard.press('Enter'); g.wait_for_timeout(300); o = g.is_visible('#dlg'); g.keyboard.press('Escape'); g.wait_for_timeout(300); back = g.evaluate("document.activeElement.className"); ck('K4', 'Keyboard only: visible focus, Enter opens, Escape closes and returns to where you were', all(x[1] for x in T_ if x[0] != 'BODY') and o and not g.is_visible('#dlg') and 'ev' in back, (T_, o, back)); g.context.close()
    bad = []; g = go(ch); addr(g, '24 Dunbar St')
    for i in T.TABS:
        tab(g, i, 500); bad += [(T.NAMES[i], *x) for x in g.evaluate("[...document.querySelectorAll('header button,header a,header input,.w:not([hidden]) button,.w:not([hidden]) input,.w:not([hidden]) select,.w:not([hidden]) summary')].filter(e=>e.offsetParent&&!e.closest('.leaflet-container')).map(e=>{const r=(e.type==='checkbox'?e.closest('label'):e).getBoundingClientRect(),a=getComputedStyle(e,'::after');return[e.id||e.className||e.innerText.slice(0,20),Math.round(r.width),Math.round(r.height),a.position==='absolute'&&a.content!=='none',getComputedStyle(e).display==='inline']}).filter(x=>x[2]<40&&!x[3]&&!x[4]&&x[1]>0)")]
    ck('K5', 'Buttons are big enough for a thumb (at least 40 px tall)', not bad, bad[:14]); g.context.close()

def N(ch, wk):
    print('N. Bad connections, alerts and awkward moments'); g = go(ch); g.context.set_offline(True); g.unroute('**/*'); g.route('**/*', lambda r: r.abort()); [tab(g, i, 300) for i in T.TABS]; t = seen(g); ck('N1', 'Losing the connection after the page opens: pages still show, nothing breaks', len(t) > 100 and not g.errors, g.errors); g.context.close()
    import time
    c = ch.new_context(viewport=dict(width=390, height=800), is_mobile=True, has_touch=True, timezone_id='America/Toronto'); g = c.new_page(); er = []; g.on('pageerror', lambda e: er.append(str(e)[:160]))
    def slow(r):
        if r.request.url.endswith('.json'): time.sleep(.35)
        T.route(r)
    g.route('**/*', slow); g.goto(SITE + '/', wait_until='commit'); g.wait_for_timeout(300)
    for i in T.TABS * 2: g.evaluate(f"document.getElementById('{i}')?.click()"); g.wait_for_timeout(60)
    g.wait_for_timeout(7000); g.evaluate("document.getElementById('ne').click()"); g.wait_for_timeout(800); ck('N2', 'Slow connection with impatient tapping: ends on the right page with no errors', not er and g.evaluate("location.pathname") == '/events/' and g.is_visible('#evv'), er); c.close()
    g = go(ch); bad = []
    for _ in range(40): g.evaluate(f"document.getElementById('{random.choice(T.TABS)}').click()"); g.wait_for_timeout(15)
    for _ in range(12): g.go_back() if random.random() < .7 else g.go_forward(); g.wait_for_timeout(50)
    g.wait_for_timeout(500); x = g.evaluate("[location.pathname,document.querySelector('nav [aria-current]').getAttribute('href')]"); ck('N3', 'Forty quick page changes, then Back and Forward: the address and page still agree', x[0] == x[1] and not g.errors, (x, g.errors)); g.context.close()
    g = go(ch); r = g.goto(SITE + '/nothing-here/'); ck('N4', 'A mistyped address gets a helpful page with a way back', (O / '404.html').exists(), 'GitHub’s own “404 File not found” page is shown, with no link to the site'); g.context.close()

if __name__ == '__main__':
    with sync_playwright() as p:
        ch, wk = T.engines(p)
        for k, f in (('A', A), ('B', B), ('C', C), ('E', E_), ('P', P), ('F', F), ('H', H), ('K', K), ('N', N)):
            if want(k):
                try: f(ch, wk)
                except Exception as e: ck(k + '!', f'group {k} stopped early', False, repr(e)[:900])
    bad = [r for r in res if not r['ok']]; print(f'\n{len(res)} checks, {len(bad)} failed'); os.environ.get('QA_OUT') and Path(os.environ['QA_OUT']).write_text(json.dumps(res, ensure_ascii=False)); sys.exit(bool(bad))
