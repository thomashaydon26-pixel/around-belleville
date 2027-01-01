"""Belleville police stories from Quinte News and InQuinte, turned into the same kind of entry as the police's own reports:
what kind, when, roughly where, and a link. The story's words, names, ages and charges are never saved.
Anything about children, families or other private matters is left out, by the same rule as the police reports. No AI is used.
Each story is read once. Its entries are then kept for 30 days."""
import datetime as D, html, re, xml.etree.ElementTree as X
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
from police_words import KIND, M, MR, PRIV, place
V = 1          # raise this when the rules below change, so every story is read again
TZ = ZoneInfo('America/Toronto'); HOSTS = {'www.quintenews.com': 'Quinte News', 'www.inquinte.ca': 'InQuinte'}
ABOUT = re.compile(r"\b(polic\w*|charg(?:e[sd]?|ing)|arrest\w*|assault\w*|theft\w*|thie\w+|stolen|robb\w+|break-?ins?|burglar\w*|vandal\w*|mischief|fraud\w*|impaired|warrants?|weapons?|guns?|firearms?|shooting\w*|stab\w*|drugs?|crash\w*|collision\w*|hit-and-run|arson\w*)\b", re.I)
TOWN = re.compile(r"\b(Quinte West|Trenton|Prince Edward County|PEC|Picton|Wellington|Napanee|Cobourg|Port Hope|Brighton|Northumberland|Kingston Police|Peterborough|Tweed|Madoc|Marmora|Bancroft|Tyendinaga|Deseronto|Sharbot Lake|Demorestville|Warkworth|Campbellford|Oshawa|Durham|OPP)\b")
NOT = re.compile(r"survey|budget|board|donat\w*|volunteer|awards?|recruit|reminder|open letter|thank|program|campaign|week\b|sentenc\w*|court\b|trial|guilty|inquest|lawsuit|anniversary|LOOKING (?:BACK|AHEAD)", re.I)
CLOCK = re.compile(r"(?:(about|around|approximately|shortly|just|nearly|before|after|near)\b[^.]{0,14}?)?\b(\d{1,2})(?::(\d\d))? ?([ap])\.?m\b\.?", re.I)
WD = 'monday tuesday wednesday thursday friday saturday sunday'.split(); EVE = {'christmas eve': (12, 24), 'christmas day': (12, 25), 'boxing day': (12, 26), 'new year’s eve': (12, 31), 'new year’s day': (1, 1), 'canada day': (7, 1)}
KINDS = KIND + [(r'vandal', 'Property damage', 'door'), (r'stab|shooting', 'Weapons', 'person')]
# A day the story gives for the incident. Anything that reads like a court date or a reopening is not one.
def days(t, pub):
    o = []; t = t.replace("'", '’')
    def add(y, m, d):
        try: x = D.date(y, m, d)
        except ValueError: return
        o.append(x if x <= pub else x.replace(year=y - 1) if (x - pub).days > 200 else None)
    for m in re.finditer(rf'({MR}|Jan|Feb|Aug|Sept?|Oct|Nov|Dec)\.? (\d{{1,2}})\b(?:, ?(\d{{4}}))?', t): add(int(m[3] or pub.year), next(n for k, n in M.items() if k.startswith(m[1][:3])), int(m[2]))
    for k, (a, b) in EVE.items():
        if k in t.lower(): add(pub.year, a, b)
    o = [x for x in o if x]
    if o: return o
    if re.search(r'\byesterday\b', t, re.I): return [pub - D.timedelta(days=1)]
    for m in re.finditer(r'\b(' + '|'.join(WD) + r')\b', t, re.I): return [pub - D.timedelta(days=(pub.weekday() - WD.index(m[1].lower())) % 7)]
    return [pub] if re.search(r'\b(today|this morning|this afternoon|overnight|early this)\b', t, re.I) else []
def kind(t):
    """The part before "following" or "after" is what it is about: "arrested on a warrant following a traffic stop"."""
    f = lambda t: next(((n, i) for r, n, i in KINDS if re.search(r, re.sub(r'\bcrash', 'collision', t, flags=re.I), re.I)), None)
    return f(re.sub(r'\b(?:following|after|during|from)\b.*', '', t, flags=re.I)) or f(t)
def where(t):
    if re.search(r'Bay Bridge|Norris[ -]Whitney', t): return 'Bay Bridge'
    w = place(t)
    if w: return w
    m = re.search(r"\b(east|west|north|south)[ -]end\b|\b(downtown)\b", t, re.I); return ('Downtown' if m[2] else m[1].title() + ' end') if m else ''
def clock(t):
    """(time as shown, whether it is only rough). Times traffic reopened or an arrest was announced are not the time it happened."""
    for m in CLOCK.finditer(t):
        if re.search(r'\b(until|reopen\w*|as of|by|updated? at)\b[^.]{0,30}$', t[max(0, m.start() - 34):m.start()], re.I) or re.search(r'^as of|^until', m[0], re.I): continue
        return f"{int(m[2])}:{m[3] or '00'} {m[4].lower()}m", bool(m[1])
    return '', False
def entries(title, text, at):
    """The incidents in one story. Most stories have one. A round-up has a paragraph for each, starting with when it happened."""
    pub = at.astimezone(TZ).date(); title = html.unescape(title); P = [p for p in text.split('\n') if p.strip()]; starts = []
    for i, p in enumerate(P):
        if clock(p)[0] and re.search(r'\b(?:polic\w*|officers?|collid\w*|collision|crash|respond\w*|called)\b', p, re.I) and not re.match(r'(?:UPDATE|Update)', p): starts.append(i)
    heads = [p if len(p) < 60 and not p.endswith('.') else '' for p in P]; out = []
    many = re.search(r'\b(?:report|release for|police news)\b', title, re.I)
    chunks = [(s, P[s:e]) for s, e in zip(starts, starts[1:] + [len(P)])] if len(starts) > 1 else [(0, P)]
    if not many and len(chunks) > 1 and not re.search(r'separate|incidents|arrests|crashes|collisions', title, re.I): chunks = [(0, P)]     # one event told in order
    seen = []
    for s, c in chunks:
        b = ' '.join(c); h = heads[s - 1] if s and heads[s - 1] else ''
        k = kind(h) if h else None if many else kind(title)
        if not k or PRIV.search(h + ' ' + b) or (len(chunks) == 1 and PRIV.search(title)) or TOWN.search(h + ' ' + c[0]) and 'Belleville' not in h + c[0]: continue
        first = ' '.join(c[:1]) if len(chunks) > 1 else b; ds = days(first, pub) or days(title, pub) or [pub]; ds = [x for x in ds if x <= pub] or [pub]; old = (max(ds) - min(ds)).days > 1 and k[0] == 'Arrest on a warrant'
        d = max(ds) if old else min(ds)
        if (pub - d).days > 21: continue
        seen.append(dict(k=k[0], i=k[1], e=d.isoformat(), t='' if old else clock(first)[0], r=int(not old and clock(first)[1]), w=where(first) or (where(title) if len(chunks) == 1 else '')))
    return [{k: v for k, v in x.items() if v or k == 't'} for x in seen]
def text(page):
    b = page[max(page.find('<h1'), 0):]; k = re.search(r'class=["\']sc-content["\']>', b); b = '<p>' + b[k.end():] if k else b; b = re.split(r'(?i)<div[^>]*class=["\'][^"\']*(?:post-footer|posts items)', b)[0]; b = re.sub(r'(?is)<(script|style|nav|header|footer|aside|form|figcaption|h1).*?</\1>', ' ', b)
    t = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'(?i)<(?:p|br|li|div|h\d)\b[^>]*>', '\n', b))); L = [re.sub(r'\s+', ' ', l).strip() for l in t.split('\n')]
    L = [l for l in L if l and not re.match(r'By [A-Z]|(?:[A-Z][a-z]{2} \d+, \d{4} \|)|Photo:|\(Photo|See More|Share|Listen', l) and not re.search(r'\b\d+[mhd] ago\b', l)]
    return '\n'.join(L[:L.index('Latest')] if 'Latest' in L else L)
def read(old=None, get=None, now=None):
    if get is None: from update_today import get
    now = now or D.datetime.now(D.timezone.utc); Z = lambda t: t.astimezone(D.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    was = {x['u']: x for x in (old or {}).get('list') or [] if isinstance(x, dict) and x.get('v') == V}; keep = dict(was); ok = 0
    for h, o in HOSTS.items():
        for pg in range(1, 2 if was else 9):      # the first time, look back further. After that, only what is new
            try: items = list(X.fromstring(get(f'https://{h}/feed/' + (f'?paged={pg}' if pg > 1 else ''))).iter('item')); assert items
            except Exception as e: print('police stories skipped:', h, pg, type(e).__name__); break
            ok += 1
            for i in items:
                t = html.unescape(i.findtext('title') or ''); u = (i.findtext('link') or '').strip(); c = [x.text or '' for x in i.findall('category')]; at = parsedate_to_datetime(i.findtext('pubDate'))
                here = 'Belleville' in t or 'Bay Bridge' in t or 'Norris Whitney' in t or 'Belleville' in c
                if u in was and was[u].get('at') == Z(at) or not re.match(rf'https://{re.escape(h)}/20\d\d/\d\d/', u) or not here or {'Opinion', 'Sports'} & set(c) or not ABOUT.search(t) or NOT.search(t) or TOWN.search(re.sub(r'Belleville.*', '', t)) and 'Belleville' not in t or re.search(r'\bin (?:Quinte West|Trenton|PEC|Prince Edward)', t): continue
                try: I = entries(t, text(get(u)), at)
                except Exception as e: print('story skipped:', u, type(e).__name__); continue
                keep[u] = dict(u=u, o=o, at=Z(at), v=V, I=I)
    assert ok, 'neither newsroom answered'
    L = sorted((x for x in keep.values() if Z(now - D.timedelta(days=30)) < x['at'] <= Z(now + D.timedelta(hours=1))), key=lambda x: x['at'], reverse=True)
    return dict(at=Z(now), list=L[:60])
if __name__ == '__main__':
    for x in read()['list']: print(x['at'][:10], x['o'], x['u'].split('/')[-2][:60], '\n      ', x['I'])
