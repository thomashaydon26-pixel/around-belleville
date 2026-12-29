"""Collects events from sites that allow it, and joins them to the hand-made list.

  python scripts/update_events.py HAND.json KEPT.json OUT.json

HAND  the list in the repo. Its wording, prices and types are kept, and new dates are added to it.
KEPT  what each site gave last time. If a site is down, or suddenly lists far fewer events, last time's copy is used.
OUT   what the site shows.

Only the name, time, place, a one-line description and a link back are taken. No AI is used on them.
Sites that refuse automated visits (Bay of Quinte, the library, Downtown Belleville) are not read: their events are added by hand.
"""
import datetime as D, html, json, re, sys, time, urllib.error, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
TZ = ZoneInfo('America/Toronto'); NOW = D.datetime.now(TZ); TODAY = NOW.date().isoformat(); LAST = (NOW.date() + D.timedelta(days=120)).isoformat()
ADDED = 'https://your-belleville-buses.ryan-c11.workers.dev/events/added.json'
AGENT = 'YourBelleville/1.0 (community events list; https://yourbelleville.ca)'

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=40) as r: return r.read(8_000_000).decode('utf-8', 'replace')
def clean(s):
    s = html.unescape(html.unescape(str(s or ''))).replace('\\n', ' ')
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', s)).strip()
def short(s):
    s = clean(s); m = re.match(r'(.{20,140}?[.!?])(\s|$)', s); return m[1] if m else ''
def when(a, b=None):
    a = D.datetime.fromisoformat(a.replace('Z', '+00:00')).astimezone(TZ); b = b and D.datetime.fromisoformat(b.replace('Z', '+00:00')).astimezone(TZ)
    end = b.strftime('%H:%M') if b and b > a and (b - a) < D.timedelta(hours=16) and b.strftime('%H:%M') != '23:59' else None
    return [a.date().isoformat(), a.strftime('%H:%M'), end]
def ld(page):
    for x in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S):
        try: j = json.loads(x)
        except ValueError: continue
        for e in j if isinstance(j, list) else [j]:
            if isinstance(e, dict) and str(e.get('@type', '')).endswith('Event'): yield e

SEEN = {}
def downtown():
    out = []; m = NOW.date().replace(day=1)
    for i in range(4):
        if i: time.sleep(4)                                     # their site asks for a pause between visits
        try: page = get('https://downtownbelleville.ca/events-bdia/' + (f'{m:%Y-%m}/' if i else ''))
        except urllib.error.HTTPError as x:
            if x.code == 404 and i: break                       # nothing is listed that far ahead yet
            raise
        if not i: SEEN['downtown'] = f'. The page was {len(page)} characters, titled "{clean((re.search(r"<title>(.*?)</title>", page, re.S) or [0, ""])[1])[:70]}"'
        for e in ld(page):
            if 'Cancel' in str(e.get('eventStatus')) or 'Postpone' in str(e.get('eventStatus')): continue
            p = e.get('location') or {}; p = p[0] if isinstance(p, list) else p; a = p.get('address') or {}; o = e.get('offers') or {}; o = o[0] if isinstance(o, list) else o
            pr = str(o.get('price', '')).strip()
            out.append(dict(t=clean(e.get('name')), w=when(e['startDate'], e.get('endDate')), p=clean(p.get('name')), s=clean(a.get('streetAddress')), c=clean(a.get('addressLocality')).split(',')[0],
                            u=e.get('url', ''), d=short(e.get('description')), f=pr == '0', m=f'${float(pr):g}' if re.fullmatch(r'\d+(\.\d+)?', pr) and float(pr) else ''))
        m = (m + D.timedelta(days=32)).replace(day=1)
    return out
def empire():
    return [dict(t=clean(e.get('name')), w=when(e['startDate']), p='Empire Theatre', s='', c='Belleville', u='https://theempiretheatre.com/events', d='', f=False, m='')
            for e in ld(get('https://theempiretheatre.com/events')) if 'Cancel' not in str(e.get('eventStatus'))]
def senators():
    y = NOW.year if NOW.month >= 7 else NOW.year - 1
    page = get('https://bellevillesens.com/schedule/'); m = re.search(r'https://bellevillesens\.com/wp-content/uploads/[^"\']+?\.ics', page)
    if not m: raise ValueError('no calendar file on the schedule page')
    out = []
    for b in get(m[0]).split('BEGIN:VEVENT')[1:]:
        f = {k.split(';')[0]: v.strip() for k, _, v in (l.partition(':') for l in b.splitlines())}
        if not f.get('SUMMARY', '').endswith('@ Belleville Senators') or not re.search('CAA|CIBC', f.get('LOCATION', '')): continue
        z = lambda s: f'{s[:4]}-{s[4:6]}-{s[6:8]}T{s[9:11]}:{s[11:13]}:00+00:00'
        out.append(dict(t='Belleville Senators vs ' + f['SUMMARY'].split(' @ ')[0], w=when(z(f['DTSTART']), z(f['DTEND'])), p='CAA Arena', s='', c='Belleville', u='https://bellevillesens.com/schedule/', d='Belleville Sens home game.', f=False, m=''))
    return out
def loyalist():
    j = json.loads(get('https://loyalistcollege.com/wp-json/tribe/events/v1/events?per_page=50')); out = []
    for e in j['events']:                                      # most of the college calendar is for students only
        t = clean(e['title'])
        if not re.search(r'\bvs\b|open house|concert|public lecture|art show', t, re.I): continue
        z = lambda s: D.datetime.fromisoformat(s).replace(tzinfo=TZ).isoformat()
        out.append(dict(t='Loyalist ' + t if ' vs' in t else 'Loyalist College ' + t, w=when(z(e['start_date']), z(e['end_date'])), p='Loyalist College', s='', c='Belleville', u=e['url'], d='', f=False, m=''))
    return out
# Downtown Belleville's calendar answers GitHub's servers with a "prove you are human" page, so it is not collected: its events are added by hand.
SOURCES = {'senators': ('Belleville Senators', senators), 'empire': ('Empire Theatre', empire), 'loyalist': ('Loyalist College', loyalist)}

PLACES = [('kaf', 'kafana'), ('market', 'farmers.? market'), ('g121', 'gallery 121'), ('pin', 'pinnacle playhouse'), ('emp', 'empire theatre'), ('upf', 'upfront cafe'), ('wng', 'theatre in the wings'), ('gal', 'parrott'),
          ('lib', 'public library'), ('caa', 'caa arena|cibc place'), ('mey', 'meyers creek'), ('loy', 'loyalist college'), ('gln', 'glanmore'), ('jfp', 'jane forrester'), ('sig', 'signal brew'), ('qac', 'quinte arts council'), ('lan', r'the landing\b'), ('ppc', 'press play'), ('grk', 'greek hall'), ('tex', 'little texas')]
CATS = [('Sports', r'\bvs\.?\b|hockey|basketball|volleyball|curling|\brace\b|wrestling'), ('Kids & family', r'storytime|babytime|\bkids?\b|\bfamily|toddler|children|youth|\bteens?\b'), ('Art & film', r'\bfilm|movie|screening|art show|exhibit|gallery'),
        ('Pets & animals', r'(?<!hot )\b(dogs?|cats?|pupp(y|ies)|kittens?|pets?|animal|humane society|doggie)\b(?! (house|days))'), ('Health & outdoors', r'yoga|meditation|mobility|wellness|\bretreat|\bhike|\bwalk\b|fitness|pilates|blood donor'), ('Community & causes', r'fundrais|charity|\bgala\b|town hall|public meeting|volunteer|church|memorial|remembrance|(food|toy|blood) drive'),
        ('Food & drink', r'\bdinner|supper|brunch|breakfast|\blunch|tasting|fondue|potluck|food (truck|fest)|cook-off'), ('Classes & talks', r'workshop|\bclass|lesson|learn|\btalk\b|lecture|open house|book club|\btour\b'), ('Seasonal & markets', r'market|festival|christmas|holiday|parade|savour|craft (show|sale)|halloween|easter|santa'),
        ('Music & shows', r'concert|\bband\b|singalong|tribute|\bplay\b|comedy|open mic|poetry|dance|music|live|symphony|choir|opera|theatre')]
NEW = ('Pets & animals', 'Food & drink', 'Health & outdoors', 'Community & causes')
HOME = dict(emp='Music & shows', pin='Music & shows', wng='Music & shows', g121='Art & film', gal='Art & film', lib='Classes & talks')
STOP = set('a an the at in on of and with for by to play show night presents live new'.split())
words = lambda t: {w for w in re.sub(r"[^a-z0-9 ]", ' ', t.lower().replace('’', '').replace("'", '')).split() if w not in STOP}
def alike(a, b):
    a, b = words(a), words(b); n = len(a & b); return a == b and bool(a) or min(len(a), len(b)) >= 2 and n / min(len(a), len(b)) >= .75
mins = lambda h: int(h[:2]) * 60 + int(h[3:5])

def spot(o, V, addr):
    """The venue's id. A new place is added, and put on the map only if its street address is a real one here."""
    for k, r in PLACES:
        if k in V and re.search(r, o['p'], re.I): return k
    name = re.split(r' [–-] \d', o['p'])[0].strip() or 'Place to be confirmed'; k = 'x-' + re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:40]
    if k not in V:
        m = re.match(r'(\d+)\s+(.+?)(?:,|#|$)', o['s']); at = addr(m[1], m[2]) if m else None
        V[k] = [name, o['s'].split(',')[0], o['c'] or 'Belleville', *(at or (None, None))]
    return k
def finder():
    A = json.loads((Path(__file__).resolve().parent.parent / 'public' / 'addr.json').read_text())['a']; ab = dict(street='st', avenue='ave', road='rd', drive='dr', east='e', west='w', north='n', south='s', boulevard='blvd', court='ct')
    k = lambda s: ' '.join(ab.get(w, w) for w in re.sub(r'[.,]', '', s.lower()).split()); S = {k(n): v for n, v in A.items()}
    def f(n, st):
        a = S.get(k(st)); c = y = x = 0
        for i in range(0, len(a or []), 4):
            c += a[i]; y += a[i + 1]; x += a[i + 2]
            if c == int(n): return y / 1e5, x / 1e5
    return f

def join(hand, got):
    V, E = hand['venues'], hand['events']; addr = finder(); log = []
    for sid, (name, _) in SOURCES.items():
        for o in got.get(sid, {}).get('e', []):
            if not (TODAY <= o['w'][0] <= LAST) or not (4 < len(o['t']) < 110): continue
            k = spot(o, V, addr); same = [e for e in E if e['v'] == k]
            hit = next((e for e in same if any(w[0] == o['w'][0] and abs(mins(w[1]) - mins(o['w'][1])) <= 15 for w in e['when']) and (k not in ('lib', 'loy') or alike(e['t'], o['t']))), None)
            if hit: continue                                    # already listed at that place and time
            t = re.sub(r'\s+at (the )?' + re.escape(re.sub(r'^the ', '', V[k][0], flags=re.I)) + '$', '', o['t'], flags=re.I).strip(' -–')
            e = next((e for e in same if alike(e['t'], t)), None)
            if e: e['when'].append(o['w']); continue
            if len(t) > 60 and ': ' in t: t = t.split(': ')[0]
            stage = k in ('emp', 'pin', 'wng')                  # at a theatre it is a show, unless it is a film or for children
            cat = next((c for c, r in CATS if re.search(r, t, re.I) and not (stage and c in ('Classes & talks', 'Seasonal & markets', 'Kids & family', *NEW) and not re.search(r'\bkids?\b|children|storytime', t, re.I))), HOME.get(k, 'Other'))
            i = sid + '-' + re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')[:60]; ids = {e['id'] for e in E}
            while i in ids: i += '-2'
            E.append(dict(id=i, t=t, v=k, cat=cat, cost='Free' if o['f'] else o['m'], free=o['f'], d=o['d'], when=[o['w']], inn='in' if V[k][3] and k not in ('jfp', 'market') and not k.startswith('x-') else None, fam=1 if cat == 'Kids & family' else 0, dated=0, note='', url=i, src=name, also=[], link=o['u'])); log.append(t)
    # events residents added through the site, after they were approved. Their organizer and any public contact come along.
    kinds = {c for c, _ in CATS} | {'Clubs & social', 'Other'}
    for r in got.get('resident', {}).get('e', []):
        k = spot(dict(p=r['place'], s=r['addr'], c=r['town']), V, addr); w = [x for x in r['when'] if TODAY <= x[0] <= LAST]
        if not w or any(e['v'] == k and alike(e['t'], r['t']) and any(a[0] == b[0] and a[1] == b[1] for a in e['when'] for b in w) for e in E): continue
        cat = r['cat'] if r['cat'] in kinds else 'Other'
        E.append(dict(id=r['id'], t=r['t'], v=k, cat=cat, cost=r['cost'], free=r['cost'].strip().lower() == 'free', d=r['d'], when=w, inn=None, fam=1 if cat == 'Kids & family' else 0, dated=0, note='', url=r['id'], src='A resident', also=[], link=r.get('link') or '', by=r['org'], pc=r.get('pc') or {}, **({'biz': r['biz']} if 'biz' in r else {}))); log.append(r['t'])
    y = (NOW.date() - D.timedelta(days=1)).isoformat(); out = []
    for e in E:
        e['when'] = sorted((w for w in e['when'] if w[0] >= y), key=lambda w: (w[0], w[1]))
        if e['when']: out.append(e)
    used = {e['v'] for e in out}; return dict(updated=TODAY, venues={k: v for k, v in V.items() if k in used}, events=out), log

def main(hand, kept, out, how=''):
    kept = Path(kept); old = json.loads(kept.read_text()) if kept.exists() else {}; bad = []
    old = {k: v for k, v in old.items() if k in SOURCES or k == 'resident'}
    for sid, (name, f) in SOURCES.items() if how != '--join' else ():   # --join: use what was kept, visit no sites
        was = [o for o in old.get(sid, {}).get('e', []) if o['w'][0] >= TODAY]
        try:
            e = [o for o in f() if o['w'][0] >= TODAY]
            if len(was) >= 6 and len(e) < len(was) * .4: raise ValueError(f'only {len(e)} events, down from {len(was)}')
            if not e: raise ValueError('no events found' + SEEN.pop(sid, ''))   # an empty answer is never trusted
            old[sid] = dict(at=NOW.isoformat(timespec='minutes'), e=e); print(f'{name}: {len(e)} dates')
        except Exception as x:
            old[sid] = dict(at=old.get(sid, {}).get('at', ''), e=was); bad.append(f'{name} ({str(x)[:90]})'); print(f'KEPT LAST COPY of {name}: {x}')
    if how != '--join':                                         # an empty list is a fine answer here: it means no resident events
        try:
            e = json.loads(get(ADDED)); assert isinstance(e, list) and all(isinstance(x.get('when'), list) and x.get('t') for x in e)
            old['resident'] = dict(at=NOW.isoformat(timespec='minutes'), e=e); print(f'Residents: {len(e)} events')
        except Exception as x: bad.append(f'Residents’ events ({str(x)[:90]})'); print('KEPT LAST COPY of residents’ events:', x)
    D_, new = join(json.loads(Path(hand).read_text()), old); n = sum(len(e['when']) for e in D_['events'])
    if len(D_['events']) < 5: sys.exit(f'STOPPED: only {len(D_["events"])} events')
    kept.write_text(json.dumps(old, ensure_ascii=False, separators=(',', ':'))); Path(out).write_text(json.dumps(D_, ensure_ascii=False, separators=(',', ':')))
    print(len(D_['events']), 'events,', n, 'dates, last', max(w[0] for e in D_['events'] for w in e['when']), '| added:', '; '.join(new))
    if bad: print('NOTE: ' + '; '.join(bad)); sys.exit(4 if len(bad) > len(SOURCES) else 3)
if __name__ == '__main__': main(*sys.argv[1:5])
